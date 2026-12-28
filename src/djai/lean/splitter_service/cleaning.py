"""From Mega53's overlapping heads to three parts that add up to the song, and the one level rule.

Why a mask and not a subtraction: Mega53's ``drums`` head is far too quiet (least squares against the song, 28 December
2026: 1.4 x too low on one song, 2 to 2.5 x between 160 and 3000 Hz), while its ``vocal`` head is right. "Melody = the
song less drums and vocals" therefore leaves about half of every hit in the melody. So drums are never subtracted:
what is left after the vocals is shared, bin by bin, between beat-and-bass and melody by ``melody_share``."""
from __future__ import annotations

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


def three_parts(mix: np.ndarray, heads: dict, rate: int = RATE, block_s: float = BLOCK_S) -> dict:
    """``beat_bass``, ``melody``, ``vocals``: (n, 2) each, adding up to ``mix``. ``heads`` holds ``HEADS``.
    Blocks start on the STFT grid and overlap by all a kept sample can see, so they equal the whole song at once."""
    vocals = heads[VOCAL_HEAD]
    rest = mix - vocals
    melody = np.empty_like(rest, dtype=np.float32)
    step = max(1, int(block_s * rate) // HOP) * HOP
    for i in range(0, len(mix), step):
        a, b = max(0, i - _MARGIN), min(len(mix), i + step + _MARGIN)
        z = _spec(rest[a:b])
        r = (np.abs(z) ** 2).sum(0).astype(np.float32)
        em = _loudest(heads, PITCHED_HEADS, a, b, r.shape)
        eb = _loudest(heads, BEAT_HEADS + BASS_HEADS, a, b, r.shape)
        kept = _wave(z * melody_share(r, em, eb, rate)[None], b - a)
        melody[i:i + step] = kept[i - a:i - a + step]
    return {"beat_bass": rest - melody, "melody": melody, "vocals": vocals}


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
