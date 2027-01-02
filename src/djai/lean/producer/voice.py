"""The song's own sound inside a remix (DJAI-683), above all the singer.

``take``     a span of one part at the remix's tempo, exactly as long as asked; ``remarks`` says what is wrong with that span
``chop``     a short cut of the song as a ``sound_registry.Sound``: a drum, or an instrument over pitches
``clean``    what a separated voice needs before it stands in a dense mix
``stutter``, ``throw``, ``double``, ``octave_layer``, ``lead_in``, ``pad``: a remixer's tricks, audio in and audio out

``song``: the booth's song folder as ``booth.song.load`` reads it (one exact tempo, parts as arrays). Places are song bars
from 1, audio is ``(frames, 2)`` float32 at 44.1 kHz. The same input gives the same samples.

**Time.** A voice whose speed would change by at most ``WHOLE`` (15 %; from 10 % ``remarks`` warns) is stretched as a
whole. Past that it keeps nearly its own speed: every phrase starts at the same place of its bar as before, the gaps take up the difference, and the syllables inside
it are moved towards the remix's sixteenths (``_plan``). A phrase over 1.25 bars is split first, where the voice dips,
else between words, else before a syllable (``units``). Where a phrase would not fit before the next it is sped up as far
as it must be, never further than the whole span. Every other part is stretched as a whole.

Limits: words come from the folder's ``words.json`` when it is there (a transcription, its times rough), else the voice's
own phrases stand for them; syllables are found where the sound's spectrum rises, so a soft legato one is missed. What was
measured: docs/handover/20270101-producer-voice.md. Nobody has listened yet.
"""
from __future__ import annotations

from collections import OrderedDict

import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import fft
from scipy.ndimage import maximum_filter1d, median_filter, uniform_filter1d
from scipy.signal import butter, sosfiltfilt

from ..booth.sections import words_of
from . import score
from .sound_registry import Param, Sound

RATE = 44100
PITCH = 5.0             # semitones either way
VOICES = ("voice", "lead", "backing")
WHOLE = 0.15            # a voice this much off its own speed is still stretched as a whole, every syllable on its beat
NEAR = 0.10             # past that its phrases run at most this much off their own speed (more only where they must fit)
PAD_S = 0.25            # heard beyond both ends, so that the stretcher has something to lean on
EDGE_S = 0.005          # a take never starts or stops with a step
FADE_IN_S, FADE_OUT_S = 0.012, 0.045     # of a take of a voice: in just before its consonant, out over the word's end
TIGHT_S, LEAD_S = 0.003, 0.015           # the fade in where sound is there from the start; how far before it ``laid`` reads
FALL_DB, FALL_S = 6.0, 0.02              # a vowel has fallen this far under its own peak; the fade a short take gets there
SOFT_S = 0.06                            # a syllable this soon after a cut made in sound: the fade in runs up to it
MOST_CUT_S = 0.45       # no end of a take ever silences more of the voice than this
FITS = ("auto", "whole", "phrases", "lines")
PAUSE_DB = 24.0         # a pause to cut in: this far under the loud level, where a breath still lies
PROCESSES = 4           # runs of the stretcher at once; the samples do not depend on it


TAKE_BYTES = 400_000_000          # of takes kept with a song


def frames_of(a: float, b: float, bpm: float, stretch: float = 1.0, rate: int = RATE) -> int:
    """The length of a take: song bars ``a`` to ``b``, ``stretch`` remix bars per song bar, at ``bpm``."""
    return int(round((b - a) * stretch * 4 * 60.0 * rate / bpm))


def _s(seconds: float) -> int:
    return int(round(seconds * RATE))


def _slice(x: np.ndarray, a: int, b: int) -> np.ndarray:
    """``x[a:b]`` with silence outside ``x``."""
    out = np.zeros((b - a, 2), np.float32)
    lo, hi = max(a, 0), min(b, len(x))
    if hi > lo:
        out[lo - a:hi - a] = x[lo:hi]
    return out


def read_part(song, part: str, a: int, b: int) -> np.ndarray:
    """Frames [a, b) of one part of the song, as it came out of the splitter."""
    played = all(name in song.audio for name in ("mix", "instrumental", "beat_bass"))
    name = {"voice": "voice" if played else "vocals", "music": "music" if played else "other", "melody": "other"}.get(part, part)
    if name not in ("voice", "music") and name not in song.audio:
        raise ValueError(f"song {song.no} has no part {part!r}")
    return np.asarray(song.read(name, a, b), np.float32)


def fade_edges(x: np.ndarray, into: int, out_of: int) -> np.ndarray:
    """``x`` with a raised-cosine fade of ``into`` frames at the start and ``out_of`` at the end, in place."""
    for n, view in ((min(into, len(x)), x), (min(out_of, len(x)), x[::-1])):
        if n > 0:
            view[:n] *= (0.5 - 0.5 * np.cos(np.pi * (np.arange(n) + 0.5) / n)).astype(np.float32)[:, None]
    return x


def warp(x: np.ndarray, n_out: int, pitch: float = 0.0, keys: list[tuple[int, int]] | None = None, formant: bool = True) -> np.ndarray:
    """``x`` made ``n_out`` frames long by Rubber Band's finer engine, moved ``pitch`` semitones with the formants kept.
    ``keys``: ``(source frame, target frame)`` pins in between. One pass.

    A pin at frame 0 is left out: the command line tool (3.3) then puts the whole piece 35 to 70 ms off (measured)."""
    out = np.zeros((max(n_out, 0), 2), np.float32)
    peak = float(np.abs(x).max(initial=0.0))
    if peak <= 1e-6 or n_out <= 0:
        return out
    keys = [(a, b) for a, b in keys or [] if 0 < a < len(x) and 0 < b < n_out]
    if len(x) == n_out and not pitch and not keys:
        return x.astype(np.float32, copy=True)
    gain = np.float32(0.9 / peak)        # the engine loses the pitch of a quiet input (``stretch.rubberband_r3``)
    with tempfile.TemporaryDirectory() as folder:
        source, made = f"{folder}/in.wav", f"{folder}/out.wav"
        sf.write(source, x * gain, RATE, subtype="FLOAT")
        command = ["rubberband", "-3", "-q", "--ignore-clipping", "--centre-focus", "-t", f"{n_out / len(x):.12f}", "-p", f"{pitch:.4f}"]
        if formant and pitch:
            command.append("-F")
        if keys:
            with open(f"{folder}/map.txt", "w", encoding="ascii") as f:
                f.writelines(f"{s} {t}\n" for s, t in keys)
            command += ["-M", f"{folder}/map.txt"]
        subprocess.run([*command, source, made], capture_output=True, check=True)
        y = sf.read(made, dtype="float32", always_2d=True)[0]
    out[:min(n_out, len(y))] = y[:n_out] / gain
    return out


# ---------------------------------------------------------------- what is sung where
def _blocks(x: np.ndarray, size: int) -> np.ndarray:
    """The rms of every ``size`` frames of a mono signal."""
    n = len(x) // size
    return np.sqrt(np.mean(np.square(x[:n * size].reshape(n, size), dtype=np.float64), axis=1))


def _runs(mask: np.ndarray) -> list[tuple[int, int]]:
    edges = np.flatnonzero(np.diff(np.concatenate(([0], mask.view(np.int8), [0]))))
    return list(zip(edges[::2].tolist(), edges[1::2].tolist()))


def phrases(x: np.ndarray, gap_s: float = 0.25) -> list[tuple[int, int]]:
    """``(first frame, frame after)`` of every stretch of singing: 30 dB under the voice's loud level opens one, it lasts
    down to 40 dB under, and pauses shorter than ``gap_s`` do not end it."""
    mono = sosfiltfilt(butter(2, 120, "highpass", fs=RATE, output="sos"), _mono(x))
    hop = _s(0.01)
    db = 20 * np.log10(_blocks(mono, hop) + 1e-9)
    if not len(db) or db.max() < -70:
        return []
    loud = np.percentile(db[db > -80], 95)
    out: list[list[int]] = []
    for a, b in _runs(db > max(loud - 40, -66)):
        if db[a:b].max() <= max(loud - 30, -60):
            continue
        if out and (a - out[-1][1]) * hop < _s(gap_s):
            out[-1][1] = b
        else:
            out.append([a, b])
    return [(a * hop, b * hop) for a, b in out if (b - a) * hop >= _s(0.08) or db[a:b].max() > loud - 15]


def syllables(x: np.ndarray) -> np.ndarray:
    """The frames where a syllable begins: where the spectrum between 120 Hz and 6 kHz, in 32 bands, rises."""
    hop, size = 256, 1024
    mono = np.concatenate((np.zeros(size // 2, np.float32), _mono(x), np.zeros(size, np.float32)))
    n = (len(mono) - size) // hop
    peak = float(np.abs(mono).max())
    if n < 8 or peak <= 1e-5:
        return np.zeros(0, int)
    window = np.hanning(size).astype(np.float32)
    edges = np.unique(np.round(np.geomspace(120, 6000, 33) * size / RATE).astype(int))
    bands, level = np.zeros((n, len(edges) - 1), np.float32), np.zeros(n)
    for first in range(0, n, 2048):
        frames = np.lib.stride_tricks.sliding_window_view(mono, size)[first * hop:min(n, first + 2048) * hop:hop]
        power = np.square(np.abs(np.fft.rfft(frames * window, axis=1)))[:, :edges[-1]]
        bands[first:first + len(frames)] = np.add.reduceat(power, edges[:-1], axis=1)
        level[first:first + len(frames)] = np.sqrt(np.mean(np.square(frames), axis=1))
    db = 10 * np.log10(bands + 1e-4 * np.percentile(bands.max(axis=1), 98) + 1e-12)     # 40 dB of range
    flux = np.maximum(db - np.concatenate((db[:1], db[:1], db[:-2])), 0).mean(axis=1)
    wide = int(0.15 * RATE / hop)
    rise = flux - median_filter(flux, 2 * wide + 1)
    top = rise == maximum_filter1d(rise, int(0.1 * RATE / hop) | 1)
    sung = maximum_filter1d(level, 9) > 0.03 * np.percentile(level[level > 1e-5], 95) if (level > 1e-5).any() else level > 1
    found = np.flatnonzero(top & sung & (rise > max(0.25 * float(np.percentile(rise, 99)), 1.0)))
    return found * hop - hop // 2        # the rise shows once the window's middle is half a step past the onset


def words(song) -> list[tuple[int, int]]:
    """The words of the folder as frames of the song; [] where it has none. The file is read again only when it changed."""
    told = Path(song.folder) / "words.json" if song.folder else None
    stamp = (told.stat().st_mtime_ns, told.stat().st_size) if told and told.is_file() else None
    if song.__dict__.get("_producer_words", (0,))[0] != stamp:
        found = words_of(song.folder) if stamp else None
        song.__dict__["_producer_words"] = stamp, [(_s(w["start"]), _s(w["end"])) for w in found or [] if w.get("end", 0) > w.get("start", 0)]
    return list(song.__dict__["_producer_words"][1])


def units(x: np.ndarray, sung: list[tuple[int, int]], said: list[tuple[int, int]], longest: int,
          onsets: np.ndarray = (), lines: bool = False) -> list[tuple[int, int]]:
    """``sung`` with every phrase longer than ``longest`` frames split, so that each part can be put back on its own place of
    the bar: where the voice dips 8 dB under the phrase's usual level outside every word; where there is no such dip, between
    two words; where the words give nothing either (legato, or no transcription), just before a syllable. ``lines``: at a
    dip only."""
    hop = _s(0.01)
    db = 20 * np.log10(_blocks(x.mean(axis=1), hop) + 1e-9)
    db = np.convolve(db, np.ones(5) / 5, "same") if len(db) >= 5 else db
    free = np.ones(len(db), bool)
    for a, b in said:
        free[a // hop + 2:max(b // hop - 2, 0)] = False
    out, todo = [], list(sung)
    while todo:
        a, b = todo.pop()
        i, j = (a + _s(0.4)) // hop, min((b - _s(0.4)) // hop, len(db))
        if b - a <= longest or j <= i:
            out.append((a, b))
            continue
        middle = np.abs(np.arange(i, j) - (a + b) / 2 / hop) / ((b - a) / hop)
        score_ = db[i:j] + 24 * middle                                          # deep, and near the middle
        dip = free[i:j] & (db[i:j] < np.percentile(db[a // hop:b // hop], 60) - 8)
        before = np.zeros(j - i, bool)
        before[[k for k in (np.asarray(onsets, int) - _s(0.02)) // hop - i if 0 <= k < j - i]] = True
        for where in (dip,) if lines else (dip, free[i:j] if said else dip, before):
            if where.any():
                cut = (i + int(np.argmin(np.where(where, score_, np.inf)))) * hop
                todo += [(a, cut), (cut, b)]
                break
        else:
            out.append((a, b))
    return sorted(out)


def _mono(x: np.ndarray) -> np.ndarray:
    """``x.mean(axis=1)``, the same bits: numpy's way along the channels is seven times slower on a whole song."""
    return (x[:, 0] + x[:, 1]) * np.float32(0.5) if x.shape[1] == 2 and x.dtype == np.float32 else x.mean(axis=1)


def hush(x: np.ndarray, under_db: float = 30.0) -> np.ndarray:
    """One mark per 10 ms: nothing is heard there (``under_db`` under the voice's loud level, or less)."""
    level = _blocks(_mono(x), _s(0.01))
    if not (level > 1e-4).any():
        return np.ones(len(level), bool)
    return level <= 10 ** (-under_db / 20) * np.percentile(level[level > 1e-4], 95)


# ---------------------------------------------------------------- breaths and pops
def breaths(x: np.ndarray) -> list[tuple[int, int]]:
    """``(first frame, frame after)`` of every breath heard: 0.08 to 0.8 s of noise without a pitch, 8 to 45 dB under the
    loud level, not mostly hiss (that is an s), with a dip before it and singing within 0.4 s after it."""
    hop, size = _s(0.01), 2048
    mono = _mono(x)
    n = len(mono) // hop
    if n < 20 or not np.abs(mono).max() > 1e-4:
        return []
    level = 20 * np.log10(_blocks(mono, hop) + 1e-9)
    loud = np.percentile(level[level > -80], 95)
    wide = np.concatenate((np.zeros(size // 2, np.float32), mono, np.zeros(size, np.float32)))
    voiced, hissy = np.zeros(n, bool), np.zeros(n, bool)
    low, high = RATE // 900, RATE // 70
    hz = np.fft.rfftfreq(2 * size, 1 / RATE)
    heard = np.flatnonzero(level[:n] > loud - 45)     # a frame further under is no breath and no singing: not transformed
    for first in range(0, len(heard), 1024):
        k = heard[first:first + 1024]
        frames = wide[(k * hop + hop // 2)[:, None] + np.arange(size)[None, :]]
        power = np.abs(fft.rfft(frames - frames.mean(axis=1, keepdims=True), 2 * size, axis=1, workers=-1)) ** 2
        ac = fft.irfft(power, axis=1, workers=-1)[:, :high] * (size / (size - np.arange(high)))
        voiced[k] = ac[:, low:].max(axis=1) > 0.55 * np.maximum(ac[:, 0], 1e-12)
        hissy[k] = power[:, hz > 5000].sum(axis=1) > 0.5 * np.maximum(power.sum(axis=1), 1e-12)
    out = []
    for a, b in _runs(~voiced & (level > loud - 45) & (level < loud - 8)):
        if not 8 <= b - a <= 80 or hissy[a:b].mean() > 0.4:
            continue
        before = level[max(a - 12, 0):a + 2]
        if (a == 0 or before.min() < level[a:b].max() - 8) and (voiced[b:b + 40] & (level[b:b + 40] > loud - 25)).any():
            out.append((a * hop, b * hop))
    return out


def soften(x: np.ndarray, found: list[tuple[int, int]], under_db: float = 24.0, most_db: float = 9.0) -> np.ndarray:
    """The loud breaths of ``found`` turned down towards ``under_db`` under the voice's loud level, by ``most_db`` at most:
    quieter, never gone."""
    level = _blocks(_mono(x), _s(0.01))
    if not found or not (level > 1e-4).any():
        return x
    loud = np.percentile(level[level > 1e-4], 95)
    gain = np.ones(len(x), np.float32)
    for a, b in found:
        over = 20 * np.log10(np.percentile(level[a // _s(0.01):b // _s(0.01)], 80) / loud + 1e-9) + under_db
        if over <= 0:
            continue
        ramp = min(_s(0.015), (b - a) // 3)
        shape = fade_edges(np.ones((b - a, 2), np.float32), ramp, ramp)[:, 0]
        gain[a:b] = 1 - shape * (1 - 10 ** (-min(over, most_db) / 20))
    return x * gain[:, None]


def depop(x: np.ndarray) -> np.ndarray:
    """Pops (a p or b blown into the microphone) tamed: where what lies under 180 Hz bursts 9 dB over what it usually is
    while singing and outweighs the rest, that low part comes down to the usual. Nothing above 180 Hz is touched."""
    low = sosfiltfilt(butter(4, 180, "lowpass", fs=RATE, output="sos"), x, axis=0)
    hop = _s(0.01)
    bottom, whole = _blocks(low.mean(axis=1), hop), _blocks(x.mean(axis=1), hop)
    sung = whole > 0.1 * np.percentile(whole, 95) if len(whole) else whole > 0
    if not sung.any():
        return x
    usual = max(float(np.percentile(bottom[sung], 90)), 1e-6)
    gain = np.ones(len(bottom))
    for a, b in _runs((bottom > usual * 10 ** (9 / 20)) & (bottom > 0.7 * whole)):
        if b - a <= 12:                                      # a pop is short; a low note is not
            gain[max(a - 1, 0):b + 1] = usual / bottom[max(a - 1, 0):b + 1].max()
    if np.all(gain == 1):
        return x
    gain = np.interp(np.arange(len(x)), (np.arange(len(gain)) + 0.5) * hop, np.minimum(gain, 1))
    return (x - low * (1 - gain)[:, None]).astype(np.float32)


# ---------------------------------------------------------------- cleaning
def gate(n: int, sung: list[tuple[int, int]], said: list[tuple[int, int]] = (), floor_db: float = -45.0) -> np.ndarray:
    """The gain over ``n`` frames that leaves the singing and turns the rest down by ``floor_db``: open 0.06 s before a
    phrase (faded in over 0.12 s before that, where a breath lies) to 0.15 s after it (faded out over 0.25 s), and over
    every word with the same margins, so that no word ending is lost where the phrase finder was too early."""
    open_ = np.zeros(n, np.float32)
    into, out_of = _s(0.12), _s(0.25)
    up = (0.5 - 0.5 * np.cos(np.pi * np.arange(into) / into)).astype(np.float32)
    down = (0.5 + 0.5 * np.cos(np.pi * np.arange(out_of) / out_of)).astype(np.float32)
    for a, b in [*sung, *said]:
        a, b = a - _s(0.06), b + _s(0.15)
        for first, ramp in ((a - into, up), (b, down)):
            lo, hi = max(first, 0), min(first + len(ramp), n)
            if hi > lo:
                np.maximum(open_[lo:hi], ramp[lo - first:hi - first], out=open_[lo:hi])
        open_[max(a, 0):max(min(b, n), 0)] = 1
    floor = 10 ** (floor_db / 20)
    return floor + (1 - floor) * open_


def declick(x: np.ndarray, times: float = 10.0, floor: float = 0.04) -> np.ndarray:
    """Lone clicks of a separated voice filled in from what is around them. A click, as the remix's own check takes it
    (``checks``): the wave's second difference over ``times`` its rms of the 23 ms around and over ``floor`` of the voice's
    loudest sample, with at most 10 samples of that size within 5 ms (a consonant or a rim shot has many). 2 ms round it are
    predicted anew from 10 ms on each side."""
    if len(x) < 2048:
        return x
    jump = np.abs(np.diff(x.astype(np.float64), 2, axis=0, prepend=x[:1], append=x[-1:])).max(axis=1)
    around = np.sqrt(np.maximum(uniform_filter1d(jump ** 2, int(0.023 * RATE)), 0))
    found = np.flatnonzero((jump > floor * float(np.abs(x).max())) & (jump > times * around))
    reach, side, order = _s(0.005), _s(0.01), 32
    half = _s(0.001)
    out, done = x, -RATE
    for p in found:
        a, b = p - half, p + half
        if p - done < reach or a - side < 0 or b + side > len(x) or (jump[p - reach:p + reach] > 0.3 * jump[p]).sum() > 10:
            continue
        if out is x:
            out = x.copy()
        done = p
        span = out[a - side:b + side].astype(np.float64)
        unknown = np.zeros(len(span), bool)
        unknown[side:side + b - a] = True
        for c in range(2):
            y = span[:, c].copy()
            past = np.concatenate([np.lib.stride_tricks.sliding_window_view(part, order + 1) for part in (y[:side], y[side + b - a:])])
            ar = np.linalg.lstsq(past[:, :order], past[:, order], rcond=1e-9)[0]      # each sample from the ones before it
            error = np.zeros((len(y) - order, len(y)))
            for k, weight in enumerate(np.append(-ar, 1.0)):
                error[np.arange(len(error)), np.arange(len(error)) + k] = weight
            y[unknown] = np.linalg.lstsq(error[:, unknown], -error[:, ~unknown] @ y[~unknown], rcond=None)[0]
            out[a:b, c] = y[unknown]
    return out


def de_ess(x: np.ndarray, sung: list[tuple[int, int]], most_db: float = 8.0) -> np.ndarray:
    """Sharp s-sounds turned down: above 5 kHz, whatever is louder than that band usually is while singing (its 85th
    percentile) comes down 3 to 1, by ``most_db`` at most. Below 5 kHz nothing is touched."""
    high = sosfiltfilt(butter(4, 5000, "highpass", fs=RATE, output="sos"), x, axis=0)
    hop = _s(0.005)
    level = _blocks(high.mean(axis=1), hop)
    inside = np.zeros(len(level), bool)
    for a, b in sung:
        inside[a // hop:b // hop] = True
    if not inside.any():
        return x
    limit = max(float(np.percentile(level[inside], 85)), 1e-6)
    gain = np.clip((limit / np.maximum(level, limit)) ** (2 / 3), 10 ** (-most_db / 20), 1)
    gain = np.convolve(np.pad(gain, 1, "edge"), np.ones(3) / 3, "valid")
    gain = np.interp(np.arange(len(x)), (np.arange(len(gain)) + 0.5) * hop, gain)
    return (x - high * (1 - gain)[:, None]).astype(np.float32)


def evenness(x: np.ndarray, sung: list[tuple[int, int]], share: float = 0.6, most_db: float = 5.0) -> np.ndarray:
    """The gain that brings every phrase ``share`` of the way to the usual phrase, by ``most_db`` at most; it moves
    between phrases, not inside them."""
    mono = x.mean(axis=1)
    level = np.array([10 * np.log10(np.mean(np.square(mono[a:b], dtype=np.float64)) + 1e-12) for a, b in sung])
    if len(level) < 2:
        return np.ones(len(x), np.float32)
    usual = float(np.median(np.repeat(level, [max((b - a) // _s(0.1), 1) for a, b in sung])))
    db = np.clip((usual - level) * share, -most_db, most_db)
    at = np.array([p for a, b in sung for p in (a, b)])
    return (10 ** (np.interp(np.arange(len(x)), at, np.repeat(db, 2)) / 20)).astype(np.float32)


def centre(x: np.ndarray, sung: list[tuple[int, int]], most_db: float = -6.0) -> np.ndarray:
    """The voice drawn to the middle: under 2 kHz and over it, sides that are louder than ``most_db`` against the middle
    while singing are turned down to that (a remixer's voice measured about -6 dB in both bands, its original -4 and 0).
    A voice that is narrower already is left alone."""
    mid, side = x.mean(axis=1, dtype=np.float64), (x[:, 0] - x[:, 1]) * 0.5
    inside = np.zeros(len(x), bool)
    for a, b in sung:
        inside[a:b] = True
    if not inside.any() or not np.any(side):
        return x
    low = butter(2, 2000, "lowpass", fs=RATE, output="sos")
    mid_low, side_low = sosfiltfilt(low, mid), sosfiltfilt(low, side.astype(np.float64))
    new = np.zeros(len(x))
    for m, s_ in ((mid_low, side_low), (mid - mid_low, side - side_low)):
        wide = np.sum(np.square(s_[inside])) / (np.sum(np.square(m[inside])) + 1e-20)
        new += s_ * min(1.0, float(np.sqrt(10 ** (most_db / 10) / (wide + 1e-20))))
    return np.stack((mid + new, mid - new), axis=1).astype(np.float32)


def clean(x: np.ndarray, said: list[tuple[int, int]] = ()) -> np.ndarray:
    """A separated voice made ready for a dense mix: lone clicks filled in, rumble under 75 Hz out, pops tamed, what is
    left of drums and music between the phrases gated, s-sounds tamed, phrases evened, loud breaths turned down (never
    out), wide sides capped (``centre``) so that the singer stands in the middle, dry. ``said``: the words as frames, which
    the gate never closes on."""
    x = depop(sosfiltfilt(butter(4, 75, "highpass", fs=RATE, output="sos"), declick(x), axis=0).astype(np.float32))
    sung, taken = phrases(x), breaths(x)
    x = x * gate(len(x), sung, [*said, *taken])[:, None]
    x = de_ess(x, sung)
    x = soften((x * evenness(x, sung)[:, None]).astype(np.float32), taken)
    return centre(x, sung)


def _kept(song, part: str) -> tuple[np.ndarray, list, np.ndarray]:
    """One voice of the song cleaned, with its phrases and syllables: made once, then the same for every take."""
    cache = song.__dict__.setdefault("_producer_voice", {})
    if part not in cache:
        x = clean(read_part(song, part, 0, len(song.audio["mix"])), words(song))
        cache[part] = x, phrases(x), syllables(x)
    return cache[part]


# ---------------------------------------------------------------- the edges of a take
def quiet_of(song, part: str) -> np.ndarray:
    """``hush`` at ``PAUSE_DB`` of the cleaned voice, read once: a fifth of a second a reading, and every take edge asks."""
    kept = song.__dict__.setdefault("_producer_quiet", {})
    if part not in kept:
        kept[part] = hush(_kept(song, part)[0], PAUSE_DB)
    return kept[part]


def _lost(song, part: str, lo: int, hi: int, silent: list[tuple[int, int]]) -> bool:
    """Would the cleaned take of frames [lo, hi), cut as ``silent`` says, lose the singer: 20 dB or more under the stem it
    is cut from, where that stem holds something (above 35 dB under the voice's loud level)?"""
    x = _kept(song, part)[0]
    if "_producer_loud" not in song.__dict__:
        level = _blocks(x.mean(axis=1), _s(0.01))
        song.__dict__["_producer_loud"] = float(np.percentile(level[level > 1e-4], 95)) if (level > 1e-4).any() else 1.0
    source = read_part(song, part, lo, hi)
    if not np.any(source):
        return False
    loudest = float(np.percentile(_blocks(source.mean(axis=1), min(_s(0.01), len(source))), 95))
    stem = float(np.sqrt(np.mean(np.square(source, dtype=np.float64))))
    cut = _slice(x, lo, hi)
    for s, e in silent:
        cut[max(s - lo, 0):max(e - lo, 0)] = 0
    return loudest > song.__dict__["_producer_loud"] * 10 ** (-35 / 20) and float(np.sqrt(np.mean(np.square(cut, dtype=np.float64)))) < stem / 10


def _edges(song, part: str, lo: int, hi: int) -> tuple[list[tuple[int, int]], list[str], bool]:
    """``(what to silence at the ends of frames [lo, hi) so that no word is left in half, what the producer should know,
    whether the span must play as the splitter gave it because cleaning or cutting would lose the singer)``."""
    x, sung, onsets = _kept(song, part)
    said = words(song)
    silent, notes = [], []
    bar = 4 * 60.0 * RATE / song.bpm

    def place(frame: float) -> float:
        return round((frame - song.beat0) / bar + 1, 2)

    hop, quiet = _s(0.01), quiet_of(song, part)

    def silent_at(frame: int) -> bool:
        """Is nothing heard 30 ms either side of here? The sound decides: a word's timing often stretches over a pause."""
        return bool(quiet[max(frame - _s(0.03), 0) // hop:(frame + _s(0.03)) // hop + 1].all())

    def free(frame: int) -> float | None:
        """The nearest other place where nothing is heard, however far."""
        gaps = [(a * hop, b * hop) for a, b in _runs(quiet) if (b - a) * hop >= _s(0.08)] + [(len(x), len(x) + 2 * int(bar))]
        near = [min(max(frame, a + _s(0.04)), b - _s(0.04)) for a, b in gaps]
        near = [g for g in near if place(g) != place(frame)]
        return place(min(near, key=lambda g: abs(g - frame))) if near else None

    def piece(edge: int, side: str, a: int, b: int) -> tuple[int, int] | None:
        """Without a word at this edge: the bit of a syllable the take would begin or end on, in the phrase [a, b)."""
        if side == "starts":
            if b - edge < _s(0.35):
                return edge, b
            after = onsets[(onsets > edge + _s(0.06)) & (onsets < edge + _s(0.35))]
            return (edge, int(after[0]) - _s(0.02)) if len(after) and not np.any(np.abs(onsets - edge) <= _s(0.06)) else None
        if edge - a < _s(0.35):
            return a, edge
        before = onsets[(onsets > edge - _s(0.3)) & (onsets < edge)]
        return (int(before[-1]) - _s(0.02), edge) if len(before) else None

    for edge, side in ((lo, "starts"), (hi, "ends")):
        word = next(((a, b) for a, b in said if a + _s(0.04) < edge < b - _s(0.04)), None)
        phrase = next(((a, b) for a, b in sung if a + _s(0.08) < edge < b - _s(0.08)), None)
        if word is None and phrase is None or silent_at(edge):
            continue
        other = free(edge)
        where = f"; the nearest pause is at bar {other}" if other is not None else ""
        if word is not None:
            a, b = word
            inside = b - edge if side == "starts" else edge - a
            cut = ((edge, b) if side == "starts" else (a, edge)) if inside < min(max(0.4 * (b - a), _s(0.12)), _s(MOST_CUT_S)) else None
            name = "a word"
        else:               # no words there: the folder has none, or the transcription missed this singing
            missed = not any(a - _s(0.5) < edge < b + _s(0.5) for a, b in said)
            cut = piece(edge, side, *phrase) if missed else None
            name = "a phrase"
        if cut is not None:
            silent.append(cut)
            notes.append(f"the take {side} at bar {place(edge)} inside {name}: {(cut[1] - cut[0]) / RATE:.2f} s of it is silenced{where}")
        else:
            if not np.any(np.abs(onsets - edge) < _s(0.08)):
                name = "a held note"
            notes.append(f"the take {side} at bar {place(edge)} inside {name}{where}")
    if as_split := _lost(song, part, lo, hi, silent):           # a silent singer is worse than a cut word
        silent = []
        notes.append("cleaned and cut, this span would be nearly silent: it plays as the splitter gave it")
    return silent, notes, as_split


def _breaths(song, part: str) -> list[tuple[int, int, int, int]]:
    """``(inner start, inner end, start, end)`` frames of every breath, read once; the inner ones 20 ms inside."""
    taken = song.__dict__.setdefault("_producer_breaths", {})
    if part not in taken:
        taken[part] = [(s + _s(0.02), e - _s(0.02), s, e) for s, e in breaths(_kept(song, part)[0])]
    return taken[part]


def breath_free(song, bar: float, part: str = "voice") -> float:
    """Song bar ``bar``; where it falls inside a breath, the bar where that breath starts, so that it stays whole and goes
    with what it leads into."""
    at = song.at(bar)
    row = next((row for row in _breaths(song, part) if row[0] < at < row[1]), None)
    return bar if row is None else (row[2] - song.beat0) / (4 * 60.0 * RATE / song.bpm) + 1


def cut_points(song, part: str = "voice", least: float = 0.5) -> list[float]:
    """The song bars where the singer breathes and a take can begin or end: at least ``least`` beats (an eighth) with
    nothing sung (``PAUSE_DB`` under the loud level: a breath lies under that), each at the bar line, beat, eighth or
    sixteenth inside it that lies nearest its middle, else at its middle; never inside a breath, which stays whole."""
    kept = song.__dict__.setdefault("_producer_cuts", {})
    if (part, least) not in kept:
        kept[part, least] = _cut_points(song, part, least)
    return list(kept[part, least])


def _cut_points(song, part: str, least: float) -> list[float]:
    taken = _breaths(song, part)
    in_breath = lambda at: next((row for row in taken if row[0] < at < row[1]), None)
    hop, beat = _s(0.01), 60.0 * RATE / song.bpm
    out = []
    for a, b in _runs(quiet_of(song, part)):
        a, b = a * hop, b * hop
        if b - a < least * beat:
            continue
        first, last, middle = a + _s(0.03), b - _s(0.03), (a + b) / 2
        at = middle
        for step in (4 * beat, beat, beat / 2, beat / 4):
            k = np.arange(np.ceil((first - song.beat0) / step), np.floor((last - song.beat0) / step) + 1)
            if len(k):
                spots = song.beat0 + k * step
                spots = spots[[in_breath(spot) is None for spot in spots]]
                if len(spots):
                    at = float(spots[np.argmin(np.abs(spots - middle))])
                    break
        if row := in_breath(at):                              # before it, so that it goes with what it leads into
            at = row[2] if row[2] >= first else min(row[3], last)
        out.append(round((at - song.beat0) / (4 * beat) + 1, 3))
    return out


BREATH_BEATS = (0.35, 0.25)                  # in a stretch too long for a line, with no usual pause, a shorter breath will do


def breaks(song, longest: float) -> list[float]:
    """``cut_points``, and inside any stretch between two of them with more than ``longest`` bars of singing, its shorter
    breaths too (``BREATH_BEATS``), none of them inside a timed word: for a singer who hardly stops."""
    bar = 4 * 60.0 * RATE / song.bpm
    at = lambda frame: (frame - song.beat0) / bar + 1
    sung = [(at(a), at(b)) for a, b in _kept(song, "voice")[1]]
    said = [(at(a), at(b)) for a, b in words(song)]
    out = cut_points(song)
    for least in BREATH_BEATS:
        marks = [min([1.0, *(a for a, _ in sung[:1])]), *out, max([float(song.bars + 1), *(b for _, b in sung[-1:])])]
        long = [(a, b) for a, b in zip(marks, marks[1:]) if sum(max(min(y, b) - max(x, a), 0) for x, y in sung) > longest]
        if not long:
            break
        out = sorted({*out, *(m for m in cut_points(song, least=least) if any(a + 0.5 < m < b - 0.5 for a, b in long)
                              and not any(x + 0.02 < m < y - 0.02 for x, y in said))})
    return out


def snap(song, a: float, b: float, part: str = "voice", reach: float = 1.0) -> tuple[float, float]:
    """``(a, b)`` with every end that falls in singing moved to the nearest cut point within ``reach`` bars, so that no
    word is cut. ``ValueError`` when the singing runs through that far: the take is then refused, not bent."""
    quiet, hop, places = quiet_of(song, part), _s(0.01), cut_points(song, part)
    out = []
    for bar in (a, b):
        frame = int(round(song.at(bar)))
        if quiet[max(frame - _s(0.03), 0) // hop:(frame + _s(0.03)) // hop + 1].all():
            out.append(bar)
            continue
        near = [p for p in places if abs(p - bar) <= reach]
        if not near:
            raise ValueError(f"bar {bar:g} lies in singing and nobody breathes within {reach:g} bars of it")
        out.append(min(near, key=lambda p: abs(p - bar)))
    if not out[1] > out[0]:
        raise ValueError(f"bars {a:g} to {b:g} hold no pause to cut at on both sides")
    return out[0], out[1]


def _how(song, part: str, a: float, b: float, bpm: float, stretch: float, fit: str = "auto") -> tuple[int, float, bool]:
    """The length of the take, its speed against the song (2 is twice as fast) and whether phrases are re-placed."""
    if fit not in FITS:
        raise ValueError(f"fit is one of {', '.join(FITS)}, not {fit!r}")
    n = frames_of(a, b, bpm, stretch)
    speed = (song.at(b) - song.at(a)) / max(n, 1)
    return n, speed, part in VOICES and (fit in ("phrases", "lines") or fit == "auto" and abs(speed - 1) > WHOLE + 1e-6)


def remarks(song, part: str, a: float, b: float, bpm: float, stretch: float = 1.0, pitch: float = 0.0, *, fit: str = "auto") -> list[str]:
    """What the producer should know about ``take`` with the same arguments, in plain words; [] when nothing."""
    _, speed, placed = _how(song, part, a, b, bpm, stretch, fit)
    out = []
    if part in VOICES:
        if placed:
            best = min((0.5, 1, 2), key=lambda s: abs(np.log(bpm / song.bpm / s)))
            other = f"; stretch {best} would need {abs(bpm / song.bpm / best - 1):.0%}" if best != stretch else ""
            out.append(f"the words would be {abs(speed - 1):.0%} {'faster' if speed > 1 else 'slower'}: phrases are re-placed at nearly "
                       f"their own speed instead, and a phrase that does not fit is sped up{other}")
        elif abs(speed - 1) > NEAR + 0.005:
            out.append(f"the voice is stretched by {abs(speed - 1):.0%}: at the edge of what stays natural")
        out += _edges(song, part, int(round(song.at(a))), int(round(song.at(b))))[1]
    if abs(pitch) > 3:
        out.append(f"{pitch:+g} semitones is far: measured damage grows with every step, use it for a short effect or try less")
    return out


def shift(source: np.ndarray, played: np.ndarray, at: float, factor: float, reach_s: float = 0.1) -> float | None:
    """Frames by which ``played`` is late around the syllable at frame ``at`` of ``source``, whose time runs ``factor``
    times as long in ``played``: the best match of the two loudness shapes (1 ms steps); None where either is silent."""
    step = _s(0.001)
    a, b = max(int(at) - _s(0.1), 0), min(int(at) + _s(0.7), len(source))
    if b - a < 10 * step:
        return None
    want = _blocks(np.abs(source[a:b].mean(axis=1)), step)
    n = int(round(len(want) * factor))
    want = np.interp(np.arange(n) / factor, np.arange(len(want)), want)
    first, reach = int(round(a * factor / step)), int(reach_s / 0.001)
    got = _blocks(np.abs(played.mean(axis=1)), step)
    got = np.pad(got, (reach, reach + n))[first:first + n + 2 * reach]
    want = want - want.mean()
    scores = [float(want @ (part - part.mean())) / (np.linalg.norm(part - part.mean()) + 1e-12)
              for part in (got[k:k + n] for k in range(2 * reach + 1))]
    return float((int(np.argmax(scores)) - reach) * step) if max(scores) > 0 else None


# ---------------------------------------------------------------- take
def _plan(sung: list, onsets: np.ndarray, lo: float, n: int, speed: float, bpm: float) -> list[tuple]:
    """Where each phrase of the song from frame ``lo`` goes in ``n`` frames of remix (``speed``: song frames per remix
    frame): ``(first source frame, last, output frame of first, output length, [(source, output) pins])``."""
    hi, sixteenth = lo + n * speed, 15.0 * RATE / bpm
    starts = [(max(a, int(round(lo))), min(b, int(round(hi)))) for a, b in sung if b > lo + _s(0.05) and a < hi - _s(0.05)]
    out = []
    for k, (s, e) in enumerate(starts):
        here = (s - lo) / speed
        after = (starts[k + 1][0] - lo) / speed if k + 1 < len(starts) else n
        own = float(np.clip(speed, 1 - NEAR, 1 + NEAR))
        own = min(max(own, (e - s) / max(after - here - _s(0.03), 1)), max(speed, own))       # faster only to fit
        first = max((starts[k - 1][1] + s) // 2, s - _s(0.3)) if k else s - _s(0.3)
        last = min((e + starts[k + 1][0]) // 2, e + _s(0.6)) if k + 1 < len(starts) else min(e + _s(0.6), int(round(hi)))
        at = here - (s - first) / own
        pins = [(float(s), here)]
        for o in onsets[(onsets > s + _s(0.08)) & (onsets < e - _s(0.06))]:
            gone = o - pins[-1][0]
            if gone < _s(0.09):
                continue
            wanted = round((here + (o - s) / own) / sixteenth) * sixteenth
            to = float(np.clip(wanted, pins[-1][1] + gone / (own * 1.15), pins[-1][1] + gone / (own * 0.87)))
            if to + (e - o) / own <= max(after, here + (e - s) / own):      # never into the next phrase
                pins.append((float(o), to))
        length = int(round(pins[-1][1] - at + max(last - pins[-1][0], 0) / own))
        out.append((first, last, int(round(at)), length, pins))
    return out


def _place(x: np.ndarray, plan: list[tuple], n: int, pitch: float) -> np.ndarray:
    """The phrases of the voice ``x`` put where ``_plan`` says."""
    def made(job):
        first, last, at, length, pins = job
        return warp(_slice(x, first, last), length, pitch, [(int(o - first), int(round(t - at))) for o, t in pins])

    with ThreadPoolExecutor(PROCESSES) as pool:
        pieces = list(pool.map(made, plan))
    out = np.zeros((n, 2), np.float32)
    for k, ((_, _, at, length, _), y) in enumerate(zip(plan, pieces)):
        if k + 1 < len(plan):                                   # a tail gives way to the next phrase's first word
            length = min(length, int(plan[k + 1][4][0][1]) - at)
        y = fade_edges(y[:max(length, 0)], _s(0.02), _s(0.03))
        a, b = max(at, 0), min(at + len(y), n)
        if b > a:
            out[a:b] += y[a - at:b - at]
    return out


def take(song, part: str, a: float, b: float, bpm: float, stretch: float = 1.0, pitch: float = 0.0, *, fit: str = "auto",
         fade: tuple = (0.0, 0.0), raw: bool = False, tune: bool = False, margins: tuple = (0, 0)) -> np.ndarray:
    """``_take``, kept with the song: a draft asks for the same stretch many times, and stretching is slow. The latest
    asked are kept, ``TAKE_BYTES`` of them; each caller gets its own copy."""
    kept = song.__dict__.setdefault("_producer_takes", OrderedDict())
    key = (part, a, b, bpm, stretch, pitch, fit, tuple(fade), raw, tune, tuple(margins))
    if key in kept:
        kept.move_to_end(key)
        return kept[key].copy()
    x = _take(song, part, a, b, bpm, stretch, pitch, fit=fit, fade=fade, raw=raw, tune=tune, margins=margins)
    kept[key] = x
    held = sum(v.nbytes for v in kept.values())
    while held > TAKE_BYTES and kept:
        held -= kept.popitem(last=False)[1].nbytes
    return x.copy()


def _take(song, part: str, a: float, b: float, bpm: float, stretch: float, pitch: float, *, fit: str, fade: tuple, raw: bool,
          tune: bool, margins: tuple) -> np.ndarray:
    """Song bars ``a`` to ``b`` of one part at the remix's tempo: exactly ``frames_of(a, b, bpm, stretch)`` frames.
    A voice comes cleaned and with no word left in half at the ends (``remarks`` says where an end falls badly).
    ``fit``: "whole" stretches it as one, "phrases" puts phrase by phrase back on the grid, "lines" does the same but splits
    only where there is a breath or dip (a line stays whole and may wander further), "auto" takes "whole" within ``WHOLE``
    of the voice's own speed and "phrases" past it. ``fade``: beats of the remix to come in and to go out over, as the
    score gives them. ``raw``: as the splitter gave it, stretched whole. ``tune``: notes clearly out are corrected
    (``voice_tune``; left alone when unsure). Where a voice is stretched whole and the engine moves the first syllable by
    6 ms or more (60 at most), the take is cut that much over, so that the syllable lands on its place. ``margins``:
    frames of the remix to give as well before ``a`` and after ``b``, cut from the same stretched audio (``laid``), so
    that what lies between is the same to the sample; not given where phrases are re-placed."""
    if not b > a or not bpm > 0 or stretch not in (0.5, 1, 2):
        raise ValueError(f"take needs a < b, a tempo and a stretch of 0.5, 1 or 2, not {a}, {b}, {bpm}, {stretch}")
    if not -PITCH <= pitch <= PITCH:
        raise ValueError(f"pitch is -{PITCH:g} to {PITCH:g} semitones, not {pitch}")
    n, speed, placed = _how(song, part, a, b, bpm, stretch, fit)
    before, after = (0, 0) if placed else margins
    lo, hi = song.at(a), song.at(b)
    pad = int(_s(PAD_S) * speed)
    first, last = int(round(lo)) - pad, int(round(hi)) + pad
    voiced = part in VOICES and not raw
    if voiced:
        read_part(song, part, 0, 0)                       # say at once that there is no such part
        x, sung, onsets = _kept(song, part)
        if tune:
            from . import voice_tune

            x = voice_tune.retune(x, voice_tune._found(song, part))
        silent, _, as_split = _edges(song, part, int(round(lo)), int(round(hi)))
        if as_split:                  # stretched whole: phrase by phrase would drop what no phrase finder counts
            placed = False
            x = x.copy()
            a_, b_ = max(first, 0), min(last, len(x))
            x[a_:b_] = read_part(song, part, a_, b_)
        if silent:
            x = x.copy()
            for s, e in silent:                          # nothing from s to e; the ways down and up lie outside
                ramp = np.linspace(1, 0, _s(0.01), dtype=np.float32)
                for at, way in ((s - len(ramp), ramp), (e, ramp[::-1])):
                    lo_, hi_ = max(at, 0), min(at + len(way), len(x))
                    if hi_ > lo_:
                        x[lo_:hi_] *= way[lo_ - at:hi_ - at, None]
                x[max(s, 0):max(min(e, len(x)), 0)] = 0
    if voiced and placed:
        sung = [(s, e) for s, e in sung if not any(c <= s + _s(0.02) and e - _s(0.02) <= d for c, d in silent)]
        sung = units(x, sung, words(song), int(1.25 * 4 * 60.0 * RATE / song.bpm), onsets, lines=fit == "lines")
        out = _place(x, _plan(sung, onsets, lo, n, speed, bpm), n, pitch)
    else:
        source = _slice(x, first, last) if voiced else read_part(song, part, first, last)
        whole = int(round(len(source) / speed))
        made = warp(source, whole, pitch, formant=part in VOICES)
        start = int(round((lo - first) / speed))
        if voiced and abs(speed - 1) > 1e-3:              # the engine may move a syllable: put the first one back on its place
            onset = next((o for o in onsets if lo <= o < hi), None)
            if onset is not None:
                moved = shift(x[int(round(lo)):int(round(hi))], _slice(made, start, start + n), onset - lo, 1 / speed)
                if moved is not None and _s(0.006) <= abs(moved) <= min(_s(0.06), start):
                    start += int(moved)
        out = _slice(made, start - before, start + n + after)
    least = (EDGE_S, EDGE_S) if not voiced else (FADE_IN_S if before >= _s(FADE_IN_S) or _quiet(song, lo, lo + _s(FADE_IN_S)) else TIGHT_S,
                                                 FADE_OUT_S)
    if voiced and not placed and least[0] == TIGHT_S:          # begun in the vowel before: come in up to the own syllable
        first = next((o for o in onsets if lo + _s(TIGHT_S) < o <= lo + _s(SOFT_S)), None)
        if first is not None:
            least = (float(first - lo) / speed / RATE, least[1])
    end = int(round(hi))                 # a short piece that ends where a vowel dies away is not faded far into it
    if voiced and part == "voice" and b - a <= 1 and not _quiet(song, end - _s(0.03), end) and _falls(song, end):
        least = (least[0], FALL_S)
    return fade_edges(out, *(max(_s(own), int(round(beats * 60.0 * RATE / bpm))) for own, beats in zip(least, fade)))


def hard_edges(singer: np.ndarray) -> list[int]:
    """Frames where the voice begins or ends from or to silence within 5 ms."""
    step = _s(0.005)
    level = _blocks(singer.mean(axis=1), step)
    if not (level > 1e-5).any():
        return []
    loud = float(np.percentile(level[level > 1e-5], 95))
    on, off = level > loud * 10 ** (-24 / 20), level < loud * 10 ** (-50 / 20)
    return [int(k * step) for k in range(1, len(level)) if (on[k] and off[k - 1]) or (off[k] and on[k - 1])]


def through_singing(quiet: np.ndarray, at: int) -> bool:
    """Does a cut at frame ``at`` of the song go through singing: sound both just before it and just after it? A take may
    begin on a word's first sound or end where one stops. ``quiet``: ``voice.hush`` of the song's voice."""
    sides = (quiet[max(at + a, 0) // _s(0.01):max(at + b, 0) // _s(0.01) + 1] for a, b in ((-_s(0.05), -_s(0.015)),
                                                                                 (_s(0.015), _s(0.05))))
    return all(len(side) and not side.any() for side in sides)


def _quiet(song, a: float, b: float) -> bool:
    """Is nothing of the voice heard from frame ``a`` to frame ``b`` of the song (``PAUSE_DB`` under its loud level; a
    breath lies under that)?"""
    level = song.__dict__.get("_producer_fine")
    if level is None:
        level = song.__dict__["_producer_fine"] = _blocks(_kept(song, "voice")[0].mean(axis=1), _s(0.005))
    loud = float(np.percentile(level[level > 1e-5], 95)) if (level > 1e-5).any() else 1.0
    step = _s(0.005)
    return bool((level[max(int(a), 0) // step:max(int(b), 0) // step] < loud * 10 ** (-PAUSE_DB / 20)).all())


def laid(song, part: str, a: float, b: float, bpm: float, stretch: float = 1.0, pitch: float = 0.0, play=None, **how) -> tuple[np.ndarray, int]:
    """A take as the desk lays it: ``(audio, frames it begins before its place)``. Where nothing else sounds there, it is
    given ``LEAD_S`` before ``a`` and ``FADE_OUT_S`` past ``b``, so that the fades lie outside the words. The stretch, and
    where it puts the words, is decided by ``a`` and ``b`` alone: between them it is ``take`` to the sample. ``play``:
    what reads a take (``material.take``). Where it is not this module's reading of this song (a stand-in), or the song
    cannot be read so, its plain take comes back with nothing before it."""
    plain = None if play is None else play(part, a, b, bpm, stretch=stretch, pitch=pitch, **how)
    try:
        n, speed, placed = _how(song, part, a, b, bpm, stretch, how.get("fit", "auto"))
        lo, hi = song.at(a), song.at(b)
        bar = 4 * 60.0 * RATE / song.bpm
        before = int(round(LEAD_S * RATE / speed)) if part in VOICES and not placed and a - LEAD_S * RATE / bar >= 1 \
            and _quiet(song, lo - _s(LEAD_S), lo) else 0
        after = int(round(FADE_OUT_S * RATE / speed)) if part in VOICES and not placed and b + FADE_OUT_S * RATE / bar <= song.bars + 1 \
            and _quiet(song, hi, hi + _s(FADE_OUT_S)) else 0
        if not before and not after and plain is not None:
            return plain, 0
        wide = take(song, part, a, b, bpm, stretch, pitch, margins=(before, after), **how)
    except (AttributeError, KeyError, TypeError):                       # a song that is only a stand-in
        if plain is None:
            raise
        return plain, 0
    if plain is not None:
        inside = slice(_s(FADE_IN_S), max(len(plain) - _s(FADE_OUT_S), _s(FADE_IN_S)))
        if len(wide) != len(plain) + before + after or not np.allclose(wide[before:before + len(plain)][inside], plain[inside], atol=1e-4):
            return plain, 0                                             # what reads the take is something else
    return wide, before


def sibilance(singer: np.ndarray, loud: float | None = None) -> float | None:
    """dB of the s sounds (5 to 9 kHz, where that outweighs the voice's body) over the vowels (300 Hz to 3 kHz); None
    where there is too little of either. ``loud``: the loud level of a longer signal this is cut from."""
    level = _blocks(singer.mean(axis=1), _s(0.01))
    if loud is None:
        loud = float(np.percentile(level[level > 1e-5], 95)) if (level > 1e-5).any() else 1.0
    there = level > loud * 10 ** (-30 / 20)
    if there.sum() < 10:
        return None
    high, body = (_blocks(sosfiltfilt(butter(4, band, "bandpass", fs=RATE, output="sos"), singer.mean(axis=1)), _s(0.01))[:len(there)] ** 2
                  for band in ([5000, 9000], [300, 3000]))
    hiss, vowel = there & (high > body), there & (body > 4 * high)
    if hiss.sum() < 3 or vowel.sum() < 10:
        return None
    return float(10 * np.log10(np.percentile(high[hiss], 90) / (np.percentile(body[vowel], 50) + 1e-12) + 1e-12))


def _falls(song, at: int) -> bool:
    """Is frame ``at`` of the song in a vowel's fall: the voice ``FALL_DB`` under its peak of the last quarter second and
    not rising again, still a pitched sound, and no new syllable beginning there?"""
    x, _, onsets = _kept(song, "voice")
    if at < _s(0.25) or at + _s(0.04) > len(x) or ((onsets > at - _s(0.04)) & (onsets < at + _s(0.02))).any():
        return False
    level = _blocks(x[at - _s(0.25):at + _s(0.04)].mean(axis=1), _s(0.005))
    near = float(level[44:50].mean())                                             # its last 30 ms
    return bool(near > 1e-5 and near <= level[:50].max() * 10 ** (-FALL_DB / 20) and level[50:].max() <= near * 10 ** (2 / 20)
                and note_of(x[at - 4096:at]) > 0)


def cut_clean(song, a: float, b: float, fall: bool = False) -> bool:
    """Can song bars ``a`` to ``b`` of the voice be played alone: quiet from 10 ms before their start to 5 ms after it, so
    that the first consonant comes after it, and quiet for their last 30 ms, so that no word is cut off? ``fall``: the end
    may also lie in a vowel's fall (short chops; ``take`` then fades out over ``FALL_S``). A consonant closing that word
    is lost then."""
    lo, hi = int(round(song.at(a))), int(round(song.at(b)))
    return _quiet(song, lo - _s(0.01), lo + _s(0.005)) and (_quiet(song, hi - _s(0.03), hi) or fall and _falls(song, hi))


def piece_end(song, a: float, long: float, least: float = 0.5) -> float | None:
    """The song bar where a short piece begun at ``a``, at most ``long`` bars, can stop: the latest place from ``least`` of
    that length on that ``cut_clean(..., fall=True)`` passes (looked for every 10 ms); None where there is none, or where
    the start itself is not clean. Take ``a`` to there and leave the rest of the piece silent."""
    step = _s(0.01) * song.bpm / (4 * 60.0 * RATE)
    for k in range(int(long * (1 - least) / step) + 1):
        b = a + long - k * step
        if b <= song.bars + 1 and cut_clean(song, a, b, fall=True):
            return b
    return None


# ---------------------------------------------------------------- the cut that plays
def note_of(x: np.ndarray) -> float:
    """The MIDI number (fractions kept) the cut is sung on, by the autocorrelation of its loud windows; 0 when it has none."""
    mono, size = x.mean(axis=1).astype(np.float64), 2048
    found = []
    for a in range(0, max(len(mono) - size, 1), size // 4):
        w = mono[a:a + size]
        if len(w) < size or np.sqrt(np.mean(w * w)) < 0.25 * np.sqrt(np.mean(mono * mono)):
            continue
        spec = np.fft.rfft(w - w.mean(), 2 * size)
        ac = np.fft.irfft(spec * np.conj(spec))[:size]
        ac /= ac[0] + 1e-12
        ac *= size / (size - np.arange(size))
        low, high = RATE // 900, RATE // 70
        peaks = [i for i in range(low, min(high, size - 1)) if ac[i] >= ac[i - 1] and ac[i] >= ac[i + 1] and ac[i] > 0.5]
        if peaks:
            i = next(p for p in peaks if ac[p] > 0.9 * max(ac[q] for q in peaks))
            shift = 0.5 * (ac[i - 1] - ac[i + 1]) / (ac[i - 1] - 2 * ac[i] + ac[i + 1] - 1e-12)
            found.append(69 + 12 * np.log2(RATE / (i + shift) / 440))
    return float(np.median(found)) if found else 0.0


def chop(song, chop: dict, name: str = "cut", bpm: float | None = None) -> Sound:
    """The score's chop ``{"part", "from" (song bar), "beats", "root"}`` as a sound. A pattern (pitch 0) plays it as it
    is; a note plays it moved from ``root`` to the note's pitch (read off the cut when no root is given), for as long as
    the key is held. ``bpm``: the remix's tempo; the cut's ``beats`` then are that tempo's, so a loop of it stays on the
    grid (left out, it plays at the song's own speed)."""
    part, beats = chop["part"], float(chop["beats"])
    x = _kept(song, part)[0] if part in VOICES else None
    start = int(round(song.at(float(chop["from"]))))
    if x is not None:
        near = _kept(song, part)[2]
        near = near[np.abs(near - start) <= _s(0.06)]
        if len(near):        # from where the syllable begins
            start = int(near[np.argmin(np.abs(near - start))]) - _s(0.005)
    length = int(round(beats * 60.0 * RATE / song.bpm))
    cut = _slice(x, start, start + length) if x is not None else read_part(song, part, start, start + length)
    if bpm:
        cut = warp(cut, int(round(beats * 60.0 * RATE / bpm)))
    cut = fade_edges(cut, _s(0.003), _s(0.015))
    root = score.midi(chop["root"]) if chop.get("root") is not None else note_of(cut) or 60.0
    moved: dict[tuple, np.ndarray] = {}

    def make(events, rate, values):
        if rate != RATE:
            raise ValueError("a chop plays at 44.1 kHz")
        formant, back = values.get("formant", 1) >= 0.5, values.get("reverse", 0) >= 0.5
        notes = []
        for e in events:
            step = round(e.pitch - root, 2) if e.pitch > 0 else 0.0
            if (step, formant) not in moved:
                moved[step, formant] = warp(cut, len(cut), step, formant=formant) if step else cut
            y = moved[step, formant][::-1] if back else moved[step, formant]
            if e.pitch > 0:
                y = y[:max(int(e.length * rate), _s(0.03))]
            y = fade_edges(y.copy(), _s(values.get("attack", 0.002)), _s(values.get("release", 0.02)))
            differ = np.random.default_rng(e.nth).uniform(-0.6, 0.0)
            notes.append((int(round(e.start * rate)), y * np.float32(e.velocity * 10 ** (differ / 20))))
        out = np.zeros((max((at + len(y) for at, y in notes), default=0), 2), np.float32)
        for at, y in notes:
            out[at:at + len(y)] += y
        return out

    return Sound(f"chop.{name}", "notes", "lead", f"a cut of the song's {part}, {beats:g} beats, sung on MIDI {root:.1f}", make, "the song's own sound",
                 low=root - 12, high=root + 12,
                 params={"formant": Param(0, 1, 1, "0: like a sampler's keys, the throat moves too"), "reverse": Param(0, 1, 0),
                         "attack": Param(0.001, 0.5, 0.002, "seconds"), "release": Param(0.005, 1.0, 0.02, "seconds")})


# ---------------------------------------------------------------- tricks
def _beat(bpm: float) -> float:
    return 60.0 * RATE / bpm


def _onset_near(x: np.ndarray, frame: int, reach: int) -> int:
    found = syllables(x)
    found = found[np.abs(found - frame) <= reach]
    return int(max(found[np.argmin(np.abs(found - frame))], 0)) if len(found) else frame


def stutter(x: np.ndarray, bpm: float, at: float, every: float = 0.25, times: int = 4) -> np.ndarray:
    """``x`` with the syllable at beat ``at`` said ``times`` times, once every ``every`` beats, louder each time."""
    out, step = x.astype(np.float32, copy=True), every * _beat(bpm)
    first = int(round(at * _beat(bpm)))
    begin = _onset_near(x, first, int(step / 2))
    source = _slice(x, begin, begin + int(round(step)))
    source = fade_edges(source, _s(0.002), _s(0.008))
    for k in range(times):
        a, b = first + int(round(k * step)), first + int(round((k + 1) * step))
        if a < len(out):
            out[a:b] = 0
            n = min(b, len(out)) - a
            out[a:a + n] = _slice(source, 0, n) * np.float32(10 ** (-6 * (1 - (k + 1) / times) / 20))
    return out


def throw(x: np.ndarray, bpm: float, every: float = 0.75, repeats: int = 4, fall_db: float = 5.0, beats: float = 1.0) -> np.ndarray:
    """The last word of ``x`` thrown on: ``x`` followed by room for ``repeats`` echoes of it, one every ``every`` beats, each
    ``fall_db`` quieter and thinner. The word is the last syllable, ``beats`` long at most. Longer than ``x``."""
    gap, sung = every * _beat(bpm), phrases(x)
    out = _slice(x, 0, len(x) + int(round(gap * repeats)))
    if not sung:
        return out
    end = min(sung[-1][1] + _s(0.05), len(x))
    found = syllables(x)
    found = found[(found < end - _s(0.15)) & (found >= end - int(beats * _beat(bpm)))]
    start = int(found[-1]) if len(found) else max(end - int(beats * _beat(bpm)), sung[-1][0])
    word = fade_edges(_slice(x, start, end), _s(0.005), _s(0.03))
    word = sosfiltfilt(butter(2, [350, 4500], "bandpass", fs=RATE, output="sos"), word, axis=0).astype(np.float32)
    for k in range(1, repeats + 1):
        at = start + int(round(k * gap))
        n = min(len(word), len(out) - at)
        if n > 0:
            out[at:at + n] += word[:n] * np.float32(10 ** (-fall_db * k / 20))
    return out


def double(x: np.ndarray, semitones: float = -12.0, formant: bool = True) -> np.ndarray:
    """The same words moved ``semitones``, as long as ``x`` and in step with it, to lay under or over it."""
    return warp(x, len(x), semitones, formant=formant)


def octave_layer(x: np.ndarray, up: bool = True) -> np.ndarray:
    """An octave over (thin, above 300 Hz) or under (warm, under 3 kHz) the singer, spread wide: a layer, not a second voice."""
    y = double(x, 12.0 if up else -12.0)
    y = sosfiltfilt(butter(2, 300 if up else 3000, "highpass" if up else "lowpass", fs=RATE, output="sos"), y, axis=0).astype(np.float32)
    late = _s(0.012)
    y[:, 1] = np.concatenate((np.zeros(late, np.float32), y[:-late, 1]))[:len(y)]
    return y


def lead_in(x: np.ndarray, bpm: float, beats: float = 2.0) -> np.ndarray:
    """The first word of ``x`` backwards with a tail, ``beats`` long, to end where that word begins: ``(lead, frames)``."""
    n, sung = int(round(beats * _beat(bpm))), phrases(x)
    if not sung:
        return np.zeros((n, 2), np.float32)
    word = fade_edges(_slice(x, sung[0][0], min(sung[0][0] + int(_beat(bpm)), sung[0][1])), _s(0.005), _s(0.05))
    wet = _slice(word, 0, n)
    for k, gap in enumerate((0.031, 0.047, 0.071, 0.113, 0.173, 0.263, 0.389, 0.557, 0.787)):
        at = _s(gap)
        if at < n:
            wet[at:] += 0.8 ** (k + 1) * _slice(word, 0, n - at)[:, ::(-1) ** k]
    wet *= np.linspace(1, 0.05, n, dtype=np.float32)[:, None]
    wet *= min(1.0, float(np.abs(word).max()) / (float(np.abs(wet).max()) + 1e-9))
    return fade_edges(wet[::-1].copy(), _s(0.05), _s(0.005))


def pad(x: np.ndarray, bpm: float, beats: float = 8.0, seed: int = 0) -> np.ndarray:
    """A held vowel of ``x`` drawn out into a pad ``beats`` long: overlapping grains of the steadiest 0.35 s of its longest
    phrase."""
    n, win, hop = int(round(beats * _beat(bpm))), _s(0.35), _s(0.01)
    mono = x.mean(axis=1)
    level, found = _blocks(mono, hop), syllables(x)
    span = win // hop
    if len(level) <= span or not level.max() > 0:
        return np.zeros((n, 2), np.float32)
    window = np.lib.stride_tricks.sliding_window_view(level, span)
    steady = window.mean(axis=1) / (1 + 3 * window.std(axis=1) / (window.mean(axis=1) + 1e-9))
    for o in found:                                   # a syllable that begins inside is no held vowel
        steady[max(o // hop - span + 5, 0):max(o // hop - 5, 0)] *= 0.3
    sung = phrases(x)
    if sung:
        a, b = max(sung, key=lambda p: p[1] - p[0])
        inside = np.full_like(steady, 0.0)
        inside[a // hop:max(b // hop - span + 1, a // hop + 1)] = 1
        steady = steady * inside
    start = int(np.argmax(steady)) * hop
    grain = _s(0.18)
    shape = np.hanning(grain).astype(np.float32)[:, None]
    out, total = np.zeros((n + grain, 2), np.float32), np.zeros((n + grain, 1), np.float32)
    rng = np.random.default_rng(seed)
    usual = float(np.sqrt(np.mean(np.square(_slice(x, start, start + win)))))
    note = note_of(_slice(x, start, start + win))
    period = int(round(RATE / (440 * 2 ** ((note - 69) / 12)))) if note else 1
    for at in range(0, n, grain // 4):
        where = int(rng.integers(0, max(win - grain, 1)))
        where = start + where // period * period + at % period          # grains stay in step with the note, so it does not flutter
        piece = _slice(x, where, where + grain)
        piece *= np.float32(np.clip(usual / (np.sqrt(np.mean(np.square(piece))) + 1e-9), 0.5, 2.0))     # the grains evened
        out[at:at + grain] += piece * shape
        total[at:at + grain] += shape
    out = out[:n] / np.maximum(total[:n], 0.5)
    return fade_edges(out.astype(np.float32), min(_s(0.4), n // 3), min(_s(0.6), n // 3))
