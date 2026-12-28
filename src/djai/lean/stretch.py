"""Bar-wise time warping.

Small tempo changes (|ratio-1| <= ``VARISPEED_MAX``, i.e. the nearby-tempo
blends of DJAI-005) use high-quality bandlimited resampling (libsoxr "VHQ"),
like a turntable/CDJ pitch fader without key lock: transients and peaks are
untouched; pitch moves by 1200*log2(ratio) cents (7–30 cents here). Larger
changes use Rubber Band (via FFmpeg's ``rubberband`` filter) to preserve pitch;
on dense masters that phase vocoder can raise peaks by a few dB.

A whole mix stretched with its pitch kept (``warp`` and ``rubberband`` without a part's settings: the older mix engine,
its key clash and pitch moves, the grid lock of generated mixes) bends notes under about 110 Hz by up to a semitone and more.
Mixes are made in the booth now, which stretches each part by ``part_lock``; those older callers are left as they are.

Each output bar has an exact frame length. Runs of bars that keep their native
length are copied sample-for-sample; other runs are stretched as one chunk
with context padding, trimmed to the exact length and joined to neighbours
with short raised-cosine crossfades. Pitch is preserved by Rubber Band.
"""
from __future__ import annotations

import functools
import importlib.util
import subprocess
import tempfile
from dataclasses import dataclass, replace

import numpy as np

XFADE = 256          # frames of crossfade between independently stretched chunks
PAD_S = 0.25         # seconds of context on each side of a stretched chunk
VARISPEED_MAX = 0.02 # largest |ratio-1| rendered by resampling instead of Rubber Band
COPY_TOL = 2         # frames: a bar this close to native length is copied, not stretched


def varispeed(pcm: np.ndarray, tempo: float, rate: int) -> np.ndarray:
    """Play ``tempo`` times faster by resampling (pitch follows tempo)."""
    import soxr     # deferred: soxr is a lazy native dependency, only varispeed needs it

    return soxr.resample(np.ascontiguousarray(pcm, np.float32), rate * tempo, rate,
                         quality="VHQ").astype(np.float32)


@functools.lru_cache(maxsize=1)
def has_finer_engine() -> bool:
    """True when this FFmpeg's ``rubberband`` filter offers the R3 ("finer") engine. The option comes with
    Rubber Band 3; a build linked to Rubber Band 2 lists no ``engine`` option (the case on the session box)."""
    try:
        help_ = subprocess.run(["ffmpeg", "-hide_banner", "-h", "filter=rubberband"], capture_output=True,
                               text=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        return False
    return "engine" in help_ and "finer" in help_


R3_MISSING = ("stretching the bass needs the Rubber Band 3 command line tool (its finer engine), which is not installed "
              "here (Debian and Ubuntu: rubberband-cli); no other setting holds a bass note's pitch")


@functools.lru_cache(maxsize=1)
def has_r3_cli() -> bool:
    """True when the ``rubberband`` command line tool, version 3 or later, is here."""
    try:
        done = subprocess.run(["rubberband", "-V"], capture_output=True, text=True)
    except OSError:
        return False
    first = (done.stdout + done.stderr).strip().split(".")[0]
    return first.isdigit() and int(first) >= 3


def rubberband_r3(pcm: np.ndarray, tempo: float, rate: int, pitch: float = 1.0) -> np.ndarray:
    """``rubberband`` with its R3 engine and full window, tempo and pitch in one pass; output length ≈ len/tempo.

    R3 loses the pitch of a quiet input (a real bass at a peak of 0.003 came out 100 cents off, like a record), so it is
    fed at a peak near 1 and turned back down: one gain for the whole call."""
    import soundfile as sf      # deferred: only this path reads and writes files

    if not has_r3_cli():
        raise RuntimeError(R3_MISSING)
    pcm = np.asarray(pcm, np.float32)
    peak = float(np.abs(pcm).max(initial=0.0))
    gain = 0.9 / peak if peak > 0 else 1.0
    with tempfile.TemporaryDirectory() as folder:
        source, out = f"{folder}/in.wav", f"{folder}/out.wav"
        sf.write(source, pcm * np.float32(gain), rate, subtype="FLOAT")
        subprocess.run(["rubberband", "-3", "-q", "--ignore-clipping", "-t", f"{1 / tempo:.9f}", "-f", f"{pitch:.9f}",
                        source, out], capture_output=True, check=True)
        return sf.read(out, dtype="float32", always_2d=True)[0] / np.float32(gain)


@dataclass(frozen=True)
class KeyLock:
    """How Rubber Band plays one kind of part, for ``warp``. ``late_s``: this setting plays every hit late by
    ``late_s * (1 - pitch / tempo)``, with ``r3`` by ``late_s * (1 - pitch)`` (only a pitch move shifts it); measured on test
    tones, 27 December 2026, and ``warp`` takes it out. ``r3``: the command line tool's finer engine, ``options`` unused."""
    options: str = "transients=mixed"
    late_s: float = 0.0
    pitch: float = 1.0          # frequency ratio, in the same pass as the tempo
    r3: bool = False
    signalsmith: bool = False   # Signalsmith Stretch (MIT) in place of Rubber Band; it takes its own delay out

    def late(self, tempo: float) -> float:
        return self.late_s * (1 - self.pitch / (1.0 if self.r3 else tempo))


# How each part of a song is stretched with its pitch kept; the drums are not (played at record speed, their pitch moves).
# Voice and melody: the steadiest of four settings on 4 real songs, 27 December 2026. Bass: R3 with its full window, the
# only setting that keeps a low note's pitch (the others were up to 200 cents off on test tones and 100 on real basses); its
# note starts spread more on real basses. Its one limit on test tones: a pure sine under 45 Hz at 6 % faster is up to 54
# cents off (a note with overtones, as a bass has, is within 6). ``late_s`` fitted on test tones, within about 1.5 ms
PART_LOCKS = {"bass": KeyLock(late_s=0.008, r3=True),
              "vocals": KeyLock("transients=crisp", 0.0328), "other": KeyLock("transients=crisp", 0.0328)}
PART_NAMES = {"voice": "vocals", "melody": "other"}


STRETCHERS = ("standard", "signalsmith")
SIGNALSMITH_MISSING = 'the "signalsmith" stretcher needs the package python-stretch, which is not installed here'


@functools.lru_cache(maxsize=1)
def has_signalsmith() -> bool:
    return importlib.util.find_spec("python_stretch") is not None


def signalsmith(pcm: np.ndarray, tempo: float, rate: int, pitch: float = 1.0) -> np.ndarray:
    """Signalsmith Stretch, its own preset, tempo and pitch in one pass; output length ≈ len/tempo. The same input gives
    the same output."""
    if not has_signalsmith():
        raise RuntimeError(SIGNALSMITH_MISSING)
    import python_stretch      # deferred: only this choice needs it

    pcm = np.asarray(pcm, np.float32)
    peak = float(np.abs(pcm).max(initial=0.0))
    gain = np.float32(0.9 / peak if peak > 0 else 1.0)
    engine = python_stretch.Signalsmith.Stretch()
    engine.preset(2, rate)
    engine.setTimeFactor(tempo)
    engine.setTransposeFactor(pitch)
    return np.asarray(engine.process(np.ascontiguousarray((pcm * gain).T)), np.float32).T / gain


def part_lock(part: str, pitch: float = 1.0, stretcher: str = "standard") -> KeyLock | None:
    """The settings for one part (drums, bass, vocals or voice, other or melody) at ``pitch``; None: the drums, by record
    speed. For a whole mix there is none: it holds a bass and a kick at once, and no one setting is right for both.
    ``stretcher`` "signalsmith" is a choice for voice and melody only (on real voices of 8 songs it changed their harmonics
    by 0.06 to 0.28 dB against 0.70 to 0.81 for Rubber Band R2, measured 27 December 2026; nobody has listened yet);
    the bass stays on R3."""
    name = PART_NAMES.get(part, part)
    if name == "drums":
        return None
    if stretcher == "signalsmith" and name != "bass":
        return KeyLock(pitch=pitch, signalsmith=True)
    return replace(PART_LOCKS[name], pitch=pitch)


def rubberband(pcm: np.ndarray, tempo: float, rate: int, pitch: float = 1.0, *, finer: bool = False,
               options: str = "transients=mixed") -> np.ndarray:
    """Time-stretch stereo float32 PCM; output length ≈ len/tempo. ``pitch``: frequency ratio. ``finer``: use the
    R3 engine when ``has_finer_engine()``, the default engine otherwise. ``options``: of FFmpeg's filter."""
    engine = ":engine=finer" if finer and has_finer_engine() else ""
    cmd = ["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(rate), "-ac", "2", "-i", "-",
           "-af", f"rubberband=tempo={tempo:.9f}:pitch={pitch:.9f}:pitchq=quality:{options}{engine}",
           "-f", "f32le", "-ar", str(rate), "-ac", "2", "-"]
    out = subprocess.run(cmd, input=np.ascontiguousarray(pcm, "<f4").tobytes(),
                         capture_output=True, check=True).stdout
    return np.frombuffer(out, "<f4").reshape(-1, 2)


def _stretch_exact(src: np.ndarray, a: int, b: int, out_len: int, rate: int, keep_pitch: bool = False,
                   resample: bool = False, keylock: KeyLock | None = None) -> np.ndarray:
    pad = int(PAD_S * rate)
    a0, b0 = max(0, a - pad), min(len(src), b + pad)
    tempo = (b - a) / out_len
    if not np.any(src[a0:b0]):           # a silent stem bar: nothing for FFmpeg to do
        return np.zeros((out_len + XFADE, 2), np.float32)
    late = 0.0
    shifted = keylock is not None and keylock.pitch != 1
    if resample or (abs(tempo - 1) <= VARISPEED_MAX and not keep_pitch and not shifted):
        y = varispeed(src[a0:b0], tempo, rate)
    elif keylock is not None and keylock.signalsmith:
        y = signalsmith(src[a0:b0], tempo, rate, keylock.pitch)
    elif keylock is not None and keylock.r3:
        y, late = rubberband_r3(src[a0:b0], tempo, rate, keylock.pitch), keylock.late(tempo) * rate
    elif keylock is not None:
        y, late = rubberband(src[a0:b0], tempo, rate, keylock.pitch, options=keylock.options), keylock.late(tempo) * rate
    else:
        y = rubberband(src[a0:b0], tempo, rate)
    start = max(int(round((a - a0) / tempo + late)), 0)
    seg = y[start:start + out_len + XFADE]
    if len(seg) < out_len + XFADE:
        seg = np.concatenate((seg, np.zeros((out_len + XFADE - len(seg), 2), np.float32)))
    return seg


def is_native(src_len: int, out_len: int) -> bool:
    """True when a bar of ``src_len`` source frames played in ``out_len`` frames needs no stretch."""
    return abs(int(src_len) - int(out_len)) <= COPY_TOL


def check_warp(src_bounds, out_lens, n_src: int | None = None) -> None:
    """Raise ``ValueError`` naming the first bad bar of a bar-wise warp map: source bounds that start at >= 0 and strictly
    increase, positive output lengths and (when ``n_src`` is given) no bound past the source end."""
    if len(src_bounds) != len(out_lens) + 1:
        raise ValueError(f"warp map needs len(src_bounds) == len(out_lens) + 1, got {len(src_bounds)} and {len(out_lens)}")
    if src_bounds[0] < 0:
        raise ValueError(f"bar 0: source bound {src_bounds[0]} is before the start")
    for i, ol in enumerate(out_lens):
        if ol <= 0:
            raise ValueError(f"bar {i}: output length {ol} is not positive")
        if src_bounds[i + 1] <= src_bounds[i]:
            raise ValueError(f"bar {i}: source bounds {src_bounds[i]}..{src_bounds[i + 1]} do not increase")
        if n_src is not None and src_bounds[i + 1] > n_src:
            raise ValueError(f"bar {i}: source bound {src_bounds[i + 1]} is past the source end {n_src}")


def warp(src: np.ndarray, src_bounds: list[int], out_lens: list[int], rate: int, keep_pitch: bool = False,
         resample: bool = False, keylock: KeyLock | None = None) -> np.ndarray:
    """Render bars [src_bounds[i], src_bounds[i+1]) to ``out_lens[i]`` frames each.
    ``keep_pitch``: Rubber Band for every stretched bar, however small the move. ``resample``: a record's way for every
    move, however large: hits stay exactly in place and the pitch follows the speed. ``keylock``: settings, pitch and
    steady offset of Rubber Band for this part."""
    check_warp(src_bounds, out_lens)
    shifted = keylock is not None and keylock.pitch != 1        # then no bar can be copied
    total = int(sum(out_lens))
    out = np.zeros((total + XFADE, 2), np.float32)
    # group consecutive bars by "copy" vs "stretch at the same ratio"
    runs = []
    i = 0
    n = len(out_lens)
    while i < n:
        a, b = src_bounds[i], src_bounds[i + 1]
        copy = is_native(b - a, out_lens[i]) and not shifted
        ratio = (b - a) / out_lens[i]
        j = i + 1
        while j < n:
            a2, b2 = src_bounds[j], src_bounds[j + 1]
            c2 = is_native(b2 - a2, out_lens[j]) and not shifted
            # +-1 frame rounding between equal-tempo bars must not split a run
            if c2 != copy or (not copy and abs((b2 - a2) / out_lens[j] - ratio) > 1e-3 * ratio):
                break
            # a copied run reads the source at 1:1, so its bars may not drift apart by more than COPY_TOL in total
            if copy and not is_native(src_bounds[j + 1] - src_bounds[i], sum(out_lens[i:j + 1])):
                break
            j += 1
        runs.append((i, j, copy))
        i = j
    pos = 0
    ramp = (0.5 - 0.5 * np.cos(np.linspace(0, np.pi, XFADE)))[:, None].astype(np.float32)
    for k, (i, j, copy) in enumerate(runs):
        a, b = src_bounds[i], src_bounds[j]
        L = int(sum(out_lens[i:j]))
        if copy:
            seg = src[a:min(len(src), b + XFADE)]
            if len(seg) < L + XFADE:
                seg = np.concatenate((seg, np.zeros((L + XFADE - len(seg), 2), np.float32)))
        else:
            seg = _stretch_exact(src, a, b, L, rate, keep_pitch, resample, keylock)
        seg = seg.astype(np.float32, copy=True)
        if k > 0:
            # previous run wrote XFADE frames of tail beyond pos; crossfade into it
            out[pos:pos + XFADE] *= (1 - ramp)
            seg[:XFADE] *= ramp
            out[pos:pos + L + XFADE] += seg[:L + XFADE]
        else:
            out[pos:pos + L + XFADE] = seg[:L + XFADE]
        pos += L
    return out[:total]
