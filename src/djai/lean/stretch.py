"""Bar-wise time warping.

Small tempo changes (|ratio-1| <= ``VARISPEED_MAX``, i.e. the nearby-tempo
blends of DJAI-005) use high-quality bandlimited resampling (libsoxr "VHQ"),
like a turntable/CDJ pitch fader without key lock: transients and peaks are
untouched; pitch moves by 1200*log2(ratio) cents (7–30 cents here). Larger
changes use Rubber Band (via FFmpeg's ``rubberband`` filter) to preserve pitch;
on dense masters that phase vocoder can raise peaks by a few dB.

Each output bar has an exact frame length. Runs of bars that keep their native
length are copied sample-for-sample; other runs are stretched as one chunk
with context padding, trimmed to the exact length and joined to neighbours
with short raised-cosine crossfades. Pitch is preserved by Rubber Band.

Package D (DJAI build list 23-26): ``warp_keyframes`` renders a whole clip in ONE Rubber Band
pass whose tempo follows a source-frame -> output-frame anchor map (no chunk seams);
``build_anchors`` makes that map from a tempo map; ``PROFILES`` choose Rubber Band options per stem
kind; ``check_warp`` / ``check_anchors`` validate maps; bars within ``COPY_TOL`` frames of native
length are copied. ``warp(..., engine="keyframe")`` selects the single-pass path; the default stays
the chunked path.
"""
from __future__ import annotations

import functools
import os
import subprocess
import tempfile
from dataclasses import dataclass

import numpy as np

XFADE = 256          # frames of crossfade between independently stretched chunks
PAD_S = 0.25         # seconds of context on each side of a stretched chunk
VARISPEED_MAX = 0.02 # largest |ratio-1| rendered by resampling instead of Rubber Band
COPY_TOL = 2         # frames: a bar this close to native length is copied, not stretched (Zrythm's 2-sample rule)
DENSE_S = 0.05       # seconds of source time between anchors across a tempo ramp
CMD_DELAY_S = 0.0    # seconds added to each tempo command time (the stretcher applies a command ahead of the audio it names)
MERGE_REL = 1e-3     # neighbouring keyframe segments whose tempi differ by less than this share one command

# Rubber Band options per kind of material (FFmpeg `rubberband` filter option names). "default" is the
# one command line used before profiles existed, so unprofiled calls render unchanged.
PROFILES: dict[str, dict[str, str]] = {
    "default": {"pitchq": "quality", "transients": "mixed"},
    "full":    {"pitchq": "quality", "transients": "mixed", "detector": "compound"},
    "drums":   {"pitchq": "quality", "transients": "crisp", "detector": "percussive", "window": "short"},
    "vocals":  {"pitchq": "quality", "transients": "smooth", "detector": "soft", "formant": "preserved"},
    "bass":    {"pitchq": "quality", "transients": "mixed", "window": "long"},
}


def _profile(name: str) -> dict[str, str]:
    try:
        return PROFILES[name]
    except KeyError:
        raise ValueError(f"unknown stretch profile {name!r}; choose from {sorted(PROFILES)}") from None


def _opts(profile: str) -> str:
    return ":".join(f"{k}={v}" for k, v in _profile(profile).items())


def varispeed(pcm: np.ndarray, tempo: float, rate: int) -> np.ndarray:
    """Play ``tempo`` times faster by resampling (pitch follows tempo)."""
    import soxr     # deferred: soxr is a lazy native dependency, only varispeed needs it

    return soxr.resample(np.ascontiguousarray(pcm, np.float32), rate * tempo, rate,
                         quality="VHQ").astype(np.float32)


def rubberband(pcm: np.ndarray, tempo: float, rate: int, pitch: float = 1.0, profile: str = "default") -> np.ndarray:
    """Time-stretch stereo float32 PCM; output length ≈ len/tempo. ``pitch``: frequency ratio;
    ``profile``: a key of ``PROFILES``."""
    cmd = ["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(rate), "-ac", "2", "-i", "-",
           "-af", f"rubberband=tempo={tempo:.9f}:pitch={pitch:.9f}:{_opts(profile)}",
           "-f", "f32le", "-ar", str(rate), "-ac", "2", "-"]
    out = subprocess.run(cmd, input=np.ascontiguousarray(pcm, "<f4").tobytes(),
                         capture_output=True, check=True).stdout
    return np.frombuffer(out, "<f4").reshape(-1, 2)


def _stretch_exact(src: np.ndarray, a: int, b: int, out_len: int, rate: int, keep_pitch: bool = False,
                   profile: str = "default") -> np.ndarray:
    pad = int(PAD_S * rate)
    a0, b0 = max(0, a - pad), min(len(src), b + pad)
    tempo = (b - a) / out_len
    if not np.any(src[a0:b0]):           # a silent stem bar: nothing for FFmpeg to do
        return np.zeros((out_len + XFADE, 2), np.float32)
    if abs(tempo - 1) <= VARISPEED_MAX and not keep_pitch:
        y = varispeed(src[a0:b0], tempo, rate)
    else:
        # the profile is passed only when set: callers that stand in for rubberband keep their old signature
        y = rubberband(src[a0:b0], tempo, rate) if profile == "default" else rubberband(src[a0:b0], tempo, rate, profile=profile)
    start = int(round((a - a0) / tempo))
    seg = y[start:start + out_len + XFADE]
    if len(seg) < out_len + XFADE:
        seg = np.concatenate((seg, np.zeros((out_len + XFADE - len(seg), 2), np.float32)))
    return seg


def is_native(src_len: int, out_len: int) -> bool:
    """True when a bar of ``src_len`` source frames played in ``out_len`` frames needs no stretch."""
    return abs(int(src_len) - int(out_len)) <= COPY_TOL


def check_warp(src_bounds, out_lens, n_src: int | None = None) -> None:
    """Raise ``ValueError`` naming the first bad bar of a bar-wise warp map.

    A good map has ``len(src_bounds) == len(out_lens) + 1``, source bounds that start at >= 0 and strictly
    increase, positive output lengths and (when ``n_src`` is given) no bound past the source end.
    """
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


def check_anchors(anchors, n_src: int | None = None, n_out: int | None = None) -> list[tuple[int, int]]:
    """Validate a keyframe map of ``(source_frame, output_frame)`` anchors and return it as int tuples.

    Needs at least two anchors, the first at (0, 0), strict increase in both axes, and (when given) the last
    anchor at (``n_src``, ``n_out``). The error names the first bad anchor.
    """
    a = [(int(s), int(o)) for s, o in anchors]
    if len(a) < 2:
        raise ValueError("anchor map needs at least two anchors")
    if a[0] != (0, 0):
        raise ValueError(f"anchor 0 is {a[0]}, must be (0, 0)")
    for i in range(1, len(a)):
        if a[i][0] <= a[i - 1][0] or a[i][1] <= a[i - 1][1]:
            raise ValueError(f"anchor {i} {a[i]} does not increase on {a[i - 1]}")
    if n_src is not None and a[-1][0] != n_src:
        raise ValueError(f"last anchor source frame {a[-1][0]} != source length {n_src}")
    if n_out is not None and a[-1][1] != n_out:
        raise ValueError(f"last anchor output frame {a[-1][1]} != output length {n_out}")
    return a


def sanitise_anchors(anchors) -> list[tuple[int, int]]:
    """Sort by source frame and drop anchors that do not strictly increase in both axes; the last anchor is
    always kept (it carries the output length) and the origin (0, 0) is added when missing."""
    pts = sorted((int(s), int(o)) for s, o in anchors)
    if not pts:
        raise ValueError("no anchors")
    last = pts[-1]
    out = [(0, 0)]
    for s, o in pts[:-1]:
        if s > out[-1][0] and o > out[-1][1] and s < last[0] and o < last[1]:
            out.append((s, o))
    if last[0] <= out[-1][0] or last[1] <= out[-1][1]:
        raise ValueError(f"terminal anchor {last} does not increase on the origin")
    out.append(last)
    return out


@dataclass(frozen=True)
class TempoEvent:
    """Tempo ``bpm`` from timeline ``beat`` on; ``ramp``: glide linearly in beats to the next event's tempo."""
    beat: float
    bpm: float
    ramp: bool = False


def build_anchors(events, src_bpm: float, start: float, length: float, rate: int, dense_s: float = DENSE_S) -> list[tuple[int, int]]:
    """Warp map for a clip recorded at constant ``src_bpm`` played over a tempo map.

    ``events``: ``TempoEvent`` (or (beat, bpm[, ramp]) tuples); the tempo before the first event is the first
    event's. The clip covers timeline beats ``[start, start + length]``. Returns ``(source_frame, output_frame)``
    anchors from (0, 0) to the clip's end: an exact anchor at every event inside the clip and, across every
    ramp, one every ``dense_s`` seconds of source time (linear lookup between them stays within a sample for
    ordinary ramps). Output time is the closed form: constant segments 60*db/bpm, ramps 60*db/(b1-b0)*ln(b1/b0)
    with tempo linear in beat. Anchors are sanitised (``sanitise_anchors``); the terminal anchor is always kept.
    """
    ev = sorted((e if isinstance(e, TempoEvent) else TempoEvent(*e) for e in events), key=lambda e: e.beat)
    if not ev:
        raise ValueError("need at least one tempo event")
    if length <= 0 or src_bpm <= 0 or any(e.bpm <= 0 for e in ev):
        raise ValueError("length and tempi must be positive")
    end = start + length
    step = dense_s * src_bpm / 60.0                        # beats per dense anchor
    # segment table: (beat0, beat1, bpm0, bpm1) with bpm1 == bpm0 for constant segments
    segs = []
    first = ev[0]
    if first.beat > start:
        segs.append((start, min(first.beat, end), first.bpm, first.bpm))
    for i, e in enumerate(ev):
        b1 = ev[i + 1].beat if i + 1 < len(ev) else float("inf")
        glide = e.ramp and i + 1 < len(ev)
        segs.append((e.beat, b1, e.bpm, ev[i + 1].bpm if glide else e.bpm))
    pts_b, pts_t = [], []
    t_acc = 0.0                                            # output seconds since ``start``
    for b0, b1, v0, v1 in segs:
        lo, hi = max(b0, start), min(b1, end)
        if hi <= lo:
            continue
        full = b1 - b0 if np.isfinite(b1) else None
        slope = (v1 - v0) / full if full else 0.0          # bpm per beat
        v_lo, v_hi = v0 + slope * (lo - b0), v0 + slope * (hi - b0)
        if slope != 0.0:
            n = max(1, int(np.ceil((hi - lo) / step)))
            bs = np.linspace(lo, hi, n + 1)
        else:
            bs = np.array([lo, hi])
        vs = v0 + slope * (bs - b0)
        ts = t_acc + (60.0 * (bs - lo) / vs if slope == 0.0 else 60.0 / slope * np.log(vs / v_lo))
        pts_b.append(bs)
        pts_t.append(ts)
        t_acc = float(ts[-1])
    bs, ts = np.concatenate(pts_b), np.concatenate(pts_t)
    src_f = np.rint((bs - start) * 60.0 / src_bpm * rate).astype(np.int64)
    out_f = np.rint(ts * rate).astype(np.int64)
    return sanitise_anchors(zip(src_f.tolist(), out_f.tolist()))


@functools.lru_cache(maxsize=1)
def keyframe_available() -> bool:
    """True when FFmpeg has the `rubberband` filter and `asendcmd` (the single-pass path needs both)."""
    try:
        out = subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, check=True).stdout.decode("utf8", "replace")
    except (OSError, subprocess.CalledProcessError):
        return False
    return " rubberband " in out and " asendcmd " in out


def _segments(anchors: list[tuple[int, int]]) -> list[tuple[int, float]]:
    """(source_start_frame, tempo) command list: native segments run at exactly 1, neighbours at one tempo merge."""
    segs: list[tuple[int, float]] = []
    for (s0, o0), (s1, o1) in zip(anchors, anchors[1:]):
        tempo = 1.0 if is_native(s1 - s0, o1 - o0) else (s1 - s0) / (o1 - o0)
        if segs and abs(tempo - segs[-1][1]) <= MERGE_REL * segs[-1][1]:
            continue
        segs.append((s0, tempo))
    return segs


def warp_keyframes(src: np.ndarray, anchors, rate: int, profile: str = "default") -> np.ndarray:
    """Render ``src`` through a keyframe map in a single Rubber Band pass (pitch preserved).

    ``anchors``: ``(source_frame, output_frame)`` from (0, 0); the clip is ``src[:anchors[-1][0]]`` and the output is
    exactly ``anchors[-1][1]`` frames. The stretcher keeps one continuous state, its tempo changing at the anchors
    through FFmpeg ``asendcmd`` (so there are no chunk seams). Tempo changes take effect within about one
    stretcher window (tens of ms), so an onset after a tempo step lands within ~10 ms of its target (measured in
    tests/test_lean_stretch_keyframe.py); smooth ramps are much closer. An all-native map returns the source
    slice bit for bit.
    """
    a = check_anchors(anchors)
    n_src, n_out = a[-1]
    x = np.ascontiguousarray(src[:n_src], np.float32)
    if len(x) < n_src:
        x = np.concatenate((x, np.zeros((n_src - len(x), 2), np.float32)))
    if is_native(n_src, n_out) and all(is_native(s1 - s0, o1 - o0) for (s0, o0), (s1, o1) in zip(a, a[1:])):
        return _fit(x, n_out)
    if not np.any(x):
        return np.zeros((n_out, 2), np.float32)
    segs = _segments(a)
    cmds = "".join(f"{s / rate + CMD_DELAY_S:.6f} rubberband tempo {t:.9f};\n" for s, t in segs[1:])
    cmd_path = None
    try:
        af = f"rubberband=tempo={segs[0][1]:.9f}:{_opts(profile)}"
        if cmds:
            with tempfile.NamedTemporaryFile("w", suffix=".cmd", delete=False) as fh:
                fh.write(cmds)
                cmd_path = fh.name
            af = f"asendcmd=f={cmd_path}," + af
        out = subprocess.run(["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(rate), "-ac", "2", "-i", "-", "-af", af,
                              "-f", "f32le", "-ar", str(rate), "-ac", "2", "-"],
                             input=x.astype("<f4").tobytes(), capture_output=True, check=True).stdout
    finally:
        if cmd_path:
            os.unlink(cmd_path)
    return _fit(np.frombuffer(out, "<f4").reshape(-1, 2).astype(np.float32), n_out)


def _fit(y: np.ndarray, n: int) -> np.ndarray:
    """``y`` trimmed or zero-padded to exactly ``n`` frames (a copy)."""
    if len(y) >= n:
        return np.array(y[:n], np.float32)
    return np.concatenate((y, np.zeros((n - len(y), 2), np.float32))).astype(np.float32)


def warp(src: np.ndarray, src_bounds: list[int], out_lens: list[int], rate: int, keep_pitch: bool = False,
         engine: str = "chunked", profile: str = "default") -> np.ndarray:
    """Render bars [src_bounds[i], src_bounds[i+1]) to ``out_lens[i]`` frames each.
    ``keep_pitch``: Rubber Band for every stretched bar, however small the move.
    ``engine``: ``"chunked"`` (default; runs of bars stretched one chunk at a time and crossfaded) or
    ``"keyframe"`` (``warp_keyframes``, one pass). The keyframe engine always keeps pitch, so it is used only when
    some bar needs Rubber Band anyway (``keep_pitch`` or a ratio beyond ``VARISPEED_MAX``); smaller moves keep the
    resampling path. It falls back to the chunked path when FFmpeg lacks Rubber Band. ``profile`` is a ``PROFILES`` key."""
    check_warp(src_bounds, out_lens)
    if engine not in ("chunked", "keyframe"):
        raise ValueError(f"engine must be 'chunked' or 'keyframe', got {engine!r}")
    _profile(profile)
    if engine == "keyframe" and keyframe_available():
        ratios = [(b - a) / o for a, b, o in zip(src_bounds, src_bounds[1:], out_lens)]
        if keep_pitch or any(abs(r - 1) > VARISPEED_MAX and not is_native(b - a, o)
                             for r, a, b, o in zip(ratios, src_bounds, src_bounds[1:], out_lens)):
            origin = src_bounds[0]
            out_cum = np.concatenate(([0], np.cumsum(out_lens)))
            anchors = list(zip((np.asarray(src_bounds) - origin).tolist(), out_cum.tolist()))
            try:
                return warp_keyframes(src[origin:src_bounds[-1]], anchors, rate, profile)
            except subprocess.CalledProcessError:
                pass                                           # FFmpeg without usable Rubber Band: chunked fallback
    return _warp_chunked(src, src_bounds, out_lens, rate, keep_pitch, profile)


def _warp_chunked(src: np.ndarray, src_bounds: list[int], out_lens: list[int], rate: int, keep_pitch: bool,
                  profile: str) -> np.ndarray:
    total = int(sum(out_lens))
    out = np.zeros((total + XFADE, 2), np.float32)
    # group consecutive bars by "copy" vs "stretch at the same ratio"
    runs = []
    i = 0
    n = len(out_lens)
    while i < n:
        a, b = src_bounds[i], src_bounds[i + 1]
        copy = is_native(b - a, out_lens[i])
        ratio = (b - a) / out_lens[i]
        j = i + 1
        while j < n:
            a2, b2 = src_bounds[j], src_bounds[j + 1]
            c2 = is_native(b2 - a2, out_lens[j])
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
            seg = _stretch_exact(src, a, b, L, rate, keep_pitch, profile)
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
