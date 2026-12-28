"""From Mega53's overlapping heads to three parts that add up to the song, and the one level rule.

Three ways, compared on songs with true parts (28 December 2026). On clean mixes the ``drums`` head is right (0.96 to
1.02 of the true drums) and plain subtraction is best or near it. On the owner's loud masters it came out 1.4 to 2.5 x
too quiet, so subtraction leaves about half of each hit in the melody. ``subtracted`` is the plain way;
``clean_hits`` subtracts and then takes what still sounds like a hit out of the melody; ``masked`` never subtracts
drums (it cut the leak most but took real melody away too, so it is an option only)."""
from __future__ import annotations

from collections.abc import Callable

import numpy as np
from scipy.ndimage import median_filter
from scipy.signal import istft, resample_poly, stft

RATE = 44100
CEILING_DBTP = -1.0

BEAT_HEADS = ("drums", "percussion", "kick", "snare", "hh", "toms", "congas", "tambourine", "triangle", "timpani",
              "wind-chimes")
BASS_HEADS = ("bass", "double-bass")
VOCAL_HEAD = "vocal"                                   # ``lead-vocal`` comes out about 2 x too loud: not used
VOICE_HEADS = (VOCAL_HEAD, "lead-vocal", "back-vocal")       # never counted as pitched instruments
PITCHED_HEADS = (                                            # every other head of the 53
    "accordion", "acoustic-guitar", "banjo", "bassoon", "bells", "bowed_strings", "brass", "cello", "clarinet",
    "digital-piano", "dobro", "electric-guitar", "flute", "french-horn", "glockenspiel", "guitar", "harmonica", "harp",
    "harpsichord", "keys", "mandolin", "marimba", "oboe", "organ", "piano", "saxophone", "sitar", "strings", "synth",
    "trombone", "trumpet", "tuba", "ukulele", "viola", "violin", "wind", "woodwind")
HEADS = (VOCAL_HEAD, *BEAT_HEADS, *BASS_HEADS, *PITCHED_HEADS)

N_FFT, HOP = 2048, 512
TIME_MEDIAN_S, FREQ_MEDIAN_HZ, MIN_BINS = 0.2, 500.0, 5     # harmonic / percussive split of what is left
BEAT_WEIGHT = 4.0                                            # beat heads count this much against pitched heads
MELODY_CAP = 2.0                                             # hits and lows: melody at most sqrt(cap x em / R)
CAP_PERC, CAP_BELOW_HZ = 0.5, 120.0
TOP_RAMP_HZ = (3000.0, 5000.0)                               # above, melody only as far as a pitched head holds it
HIT_SOFT = 0.3                                               # clean_hits: width of the step from "held" to "hit"
HELD_FRAMES, PEAK_BINS, HELD_WEIGHT, HELD_FROM_HZ = 41, 13, 2.0, 150.0      # held narrow tones stay in the melody
BLOCK_S = 30.0                                               # a long song is shared one block at a time
_MARGIN = (HELD_FRAMES // 2 + N_FFT // HOP + 4) * HOP         # all a kept sample can see


def _spec(x: np.ndarray) -> np.ndarray:
    """(n, 2) -> (2, bins, frames) complex."""
    return np.stack([stft(x[:, c], nperseg=N_FFT, noverlap=N_FFT - HOP, boundary="zeros")[2] for c in range(2)])


def _wave(z: np.ndarray, n: int) -> np.ndarray:
    y = np.stack([istft(z[c], nperseg=N_FFT, noverlap=N_FFT - HOP, boundary=True)[1] for c in range(2)], 1)
    return np.pad(y, ((0, max(0, n - len(y))), (0, 0)))[:n].astype(np.float32)


def _power(x: np.ndarray) -> np.ndarray:
    """(bins, frames): both channels together."""
    return (np.abs(_spec(x)) ** 2).sum(0).astype(np.float32)


def _loudest(heads: dict, names: tuple, a: int, b: int, shape) -> np.ndarray:
    """Per bin the power of the loudest head of a group. Heads overlap, so they are never added."""
    best = np.zeros(shape, np.float32)
    for name in names:
        np.maximum(best, _power(heads[name][a:b]), out=best)
    return best


def melody_share(r: np.ndarray, em: np.ndarray, eb: np.ndarray, rate: int = RATE) -> np.ndarray:
    """(bins, frames) in 0..1: how much of what is left after the vocals is melody. ``r`` is its power, ``em`` the
    loudest pitched head's, ``eb`` the loudest beat or bass head's."""
    a = np.sqrt(r)
    f = np.fft.rfftfreq(N_FFT, 1 / rate)[:, None]
    frames = int(TIME_MEDIAN_S * rate / HOP) | 1
    bins = max(MIN_BINS, int(FREQ_MEDIAN_HZ / (rate / N_FFT)) | 1)
    h = median_filter(a, size=(1, frames), mode="nearest")
    p = median_filter(a, size=(bins, 1), mode="nearest")
    perc = p ** 2 / (p ** 2 + h ** 2 + 1e-20)
    tot = em + BEAT_WEIGHT * eb
    explained = np.minimum(1.0, tot / (r + 1e-20))
    by_head = em / (tot + 1e-20)
    g = explained * by_head + (1 - explained) * (1 - perc)             # unexplained: held goes to melody, hits to beat
    cap = np.sqrt(np.minimum(1.0, MELODY_CAP * em / (r + 1e-20)))
    g = np.where((perc > CAP_PERC) | (f < CAP_BELOW_HZ), np.minimum(g, cap), g)
    ramp = np.clip((f - TOP_RAMP_HZ[0]) / (TOP_RAMP_HZ[1] - TOP_RAMP_HZ[0]), 0, 1)
    g = (1 - ramp) * g + ramp * np.minimum(g, by_head)
    held = median_filter(a, size=(1, HELD_FRAMES), mode="nearest")
    peak = median_filter(a, size=(PEAK_BINS, 1), mode="nearest")
    tone = held ** 4 / (held ** 4 + (HELD_WEIGHT * peak) ** 4 + 1e-20) * (1 - np.minimum(1.0, eb / (r + 1e-20)))
    tone = np.where(f < HELD_FROM_HZ, 0.0, tone)
    return np.clip(np.maximum(g, tone), 0, 1).astype(np.float32)


def _blockwise(n: int, block_s: float, rate: int, part: Callable) -> np.ndarray:
    """(n, 2) built a block at a time: ``part(a, b)`` gives samples a..b. Blocks start on the STFT grid and overlap by
    all a kept sample can see, so the result equals the whole song done at once."""
    out = np.empty((n, 2), np.float32)
    step = max(1, int(block_s * rate) // HOP) * HOP
    for i in range(0, n, step):
        a, b = max(0, i - _MARGIN), min(n, i + step + _MARGIN)
        out[i:i + step] = part(a, b)[i - a:i - a + step]
    return out


def _louder(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Per bin the one of two overlapping heads with more power, never their sum."""
    zx, zy = _spec(x), _spec(y)
    return _wave(np.where((np.abs(zx) ** 2).sum(0) >= (np.abs(zy) ** 2).sum(0), zx, zy), len(x))


def _parts(mix: np.ndarray, vocals: np.ndarray, melody: np.ndarray) -> dict:
    return {"beat_bass": mix - vocals - melody, "melody": melody, "vocals": vocals}


def _left_over(mix: np.ndarray, heads: dict, a: int, b: int) -> np.ndarray:
    """The song less the vocals, the drums (or percussion, whichever is louder per bin) and the bass."""
    return mix[a:b] - heads[VOCAL_HEAD][a:b] - _louder(heads["drums"][a:b], heads["percussion"][a:b]) - heads["bass"][a:b]


def subtracted(mix: np.ndarray, heads: dict, rate: int = RATE, block_s: float = BLOCK_S) -> dict:
    """Melody = the song less vocals, drums/percussion and bass."""
    melody = _blockwise(len(mix), block_s, rate, lambda a, b: _left_over(mix, heads, a, b))
    return _parts(mix, heads[VOCAL_HEAD], melody)


def hit_gain(u: np.ndarray, em: np.ndarray, eb: np.ndarray, rate: int = RATE) -> np.ndarray:
    """(bins, frames) in 0..1 for what subtraction left (power ``u``): 1 except where it sounds like a hit (short and
    wide) and the beat heads hold it; there the melody keeps at most sqrt(MELODY_CAP x em / u)."""
    a = np.sqrt(u)
    h = median_filter(a, size=(1, int(TIME_MEDIAN_S * rate / HOP) | 1), mode="nearest")
    p = median_filter(a, size=(max(MIN_BINS, int(FREQ_MEDIAN_HZ / (rate / N_FFT)) | 1), 1), mode="nearest")
    perc = p ** 2 / (p ** 2 + h ** 2 + 1e-20)
    hit = np.clip((perc - CAP_PERC + HIT_SOFT / 2) / HIT_SOFT, 0, 1) * np.sqrt(eb / (eb + em + 1e-20))
    return (1 - hit * (1 - np.sqrt(np.minimum(1.0, MELODY_CAP * em / (u + 1e-20))))).astype(np.float32)


def clean_hits(mix: np.ndarray, heads: dict, rate: int = RATE, block_s: float = BLOCK_S) -> dict:
    """``subtracted``, then what is still a hit is moved out of the melody. Heads: ``HEADS``."""
    def melody(a: int, b: int) -> np.ndarray:
        z = _spec(_left_over(mix, heads, a, b))
        u = (np.abs(z) ** 2).sum(0).astype(np.float32)
        em = _loudest(heads, PITCHED_HEADS, a, b, u.shape)
        eb = _loudest(heads, BEAT_HEADS + BASS_HEADS, a, b, u.shape)
        return _wave(z * hit_gain(u, em, eb, rate)[None], b - a)
    return _parts(mix, heads[VOCAL_HEAD], _blockwise(len(mix), block_s, rate, melody))


def masked(mix: np.ndarray, heads: dict, rate: int = RATE, block_s: float = BLOCK_S) -> dict:
    """What is left after the vocals is shared, bin by bin, by ``melody_share``; drums are never subtracted."""
    rest = mix - heads[VOCAL_HEAD]

    def melody(a: int, b: int) -> np.ndarray:
        z = _spec(rest[a:b])
        r = (np.abs(z) ** 2).sum(0).astype(np.float32)
        em = _loudest(heads, PITCHED_HEADS, a, b, r.shape)
        eb = _loudest(heads, BEAT_HEADS + BASS_HEADS, a, b, r.shape)
        return _wave(z * melody_share(r, em, eb, rate)[None], b - a)
    return _parts(mix, heads[VOCAL_HEAD], _blockwise(len(mix), block_s, rate, melody))


def true_peak(x: np.ndarray, step: int = 1 << 20) -> float:
    """Largest absolute sample after 4x oversampling (linear, 1.0 = full scale)."""
    best = 0.0
    for i in range(0, len(x), step):
        block = x[max(0, i - 64):i + step + 64]
        best = max(best, float(np.abs(resample_poly(block, 4, 1, axis=0)).max()), float(np.abs(block).max()))
    return best


def common_gain(stems: dict, ceiling_dbtp: float = CEILING_DBTP) -> tuple[dict, float, float]:
    """(parts, gain in dB <= 0, loudest part's true peak in dBTP before it). One gain for ALL parts, so they still add
    up to the song at that gain; nothing is ever clipped."""
    peak = max(true_peak(v) for v in stems.values())
    ceiling = 10 ** (ceiling_dbtp / 20)
    gain = min(1.0, ceiling / peak) if peak > 0 else 1.0
    out = {k: (v * gain).astype(np.float32) for k, v in stems.items()} if gain < 1 else stems
    return out, float(20 * np.log10(gain)), float(20 * np.log10(max(peak, 1e-12)))
