"""From Mega53's overlapping heads to three parts that add up to the song, and the one level rule.

Compared on songs with true parts (28 December 2026). On clean mixes the ``drums`` head is right (0.96 to 1.02 of the
true drums) and plain subtraction is best or near it. On the owner's loud masters it came out 1.4 to 2.5 x too quiet, so
subtraction leaves about half of each hit in the melody. All three recipes start from the same subtraction:
``subtracted`` stops there; ``clean_hits`` and ``clean_hits_floor`` then take what still sounds like a hit out of the
melody. A mask that never subtracted drums was rejected by the owner's ear (muffled melody) and removed."""
from __future__ import annotations

from collections.abc import Callable

import numpy as np
from scipy.ndimage import median_filter
from scipy.signal import butter, istft, resample_poly, sosfiltfilt, stft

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
MELODY_CAP = 2.0                                             # a hit keeps at most sqrt(cap x em / u) in the melody
CAP_PERC = 0.5                                               # "percussiveness" at the middle of the hit step
HIT_SOFT = 0.3                                               # clean_hits: width of the step from "held" to "hit"
GATE_K = (1.1, 1.4)                                          # gated: cleaning off below, full above
BEAT_WEIGHT = 4.0
HIGHPASS_HZ, HELD_MEDIAN_FRAMES, BEAT_FLOOR = 200.0, 35, 1e-3    # high_passed: the owner's formula under trial
BLOCK_S = 30.0                                               # a long song is shared one block at a time
_MARGIN = (20 + N_FFT // HOP + 4) * HOP                        # all a kept sample can see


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


def hit_gain(u: np.ndarray, em: np.ndarray, eb: np.ndarray, rate: int = RATE, floor_held: bool = False) -> np.ndarray:
    """(bins, frames) in 0..1 for what subtraction left (power ``u``): 1 except where it sounds like a hit (short and
    wide) and the beat heads hold it. There the melody keeps at most sqrt(MELODY_CAP x em / u); with ``floor_held``
    it is also never lowered below what is held in that bin (its median over time)."""
    a = np.sqrt(u)
    h = median_filter(a, size=(1, int(TIME_MEDIAN_S * rate / HOP) | 1), mode="nearest")
    p = median_filter(a, size=(max(MIN_BINS, int(FREQ_MEDIAN_HZ / (rate / N_FFT)) | 1), 1), mode="nearest")
    perc = p ** 2 / (p ** 2 + h ** 2 + 1e-20)
    hit = np.clip((perc - CAP_PERC + HIT_SOFT / 2) / HIT_SOFT, 0, 1) * np.sqrt(eb / (eb + em + 1e-20))
    keep = np.minimum(1.0, np.sqrt(MELODY_CAP * em / (u + 1e-20)))
    if floor_held:
        keep = np.maximum(keep, np.minimum(1.0, h / (a + 1e-20)))
    return (1 - hit * (1 - keep)).astype(np.float32)


def clean_hits(mix: np.ndarray, heads: dict, rate: int = RATE, block_s: float = BLOCK_S, floor_held: bool = False) -> dict:
    """``subtracted``, then what is still a hit is moved out of the melody (``hit_gain``). Heads: ``HEADS``."""
    def melody(a: int, b: int) -> np.ndarray:
        z = _spec(_left_over(mix, heads, a, b))
        u = (np.abs(z) ** 2).sum(0).astype(np.float32)
        em = _loudest(heads, PITCHED_HEADS, a, b, u.shape)
        eb = _loudest(heads, BEAT_HEADS + BASS_HEADS, a, b, u.shape)
        return _wave(z * hit_gain(u, em, eb, rate, floor_held)[None], b - a)
    return _parts(mix, heads[VOCAL_HEAD], _blockwise(len(mix), block_s, rate, melody))


def clean_hits_floor(mix: np.ndarray, heads: dict, rate: int = RATE, block_s: float = BLOCK_S) -> dict:
    """``clean_hits`` that lowers a hit only down to the held sound, never below it."""
    return clean_hits(mix, heads, rate, block_s, floor_held=True)


def drums_shortfall(mix: np.ndarray, heads: dict, block_s: float = BLOCK_S, rate: int = RATE) -> float:
    """How many times too quiet the drums are, with no true parts needed: the least-squares gain of the drums head (or
    percussion, the louder per bin) against the song less vocals and bass. About 1 when the head is right."""
    drums = _blockwise(len(mix), block_s, rate, lambda a, b: _louder(heads["drums"][a:b], heads["percussion"][a:b]))
    rest = mix - heads[VOCAL_HEAD] - heads["bass"]
    power = float(np.vdot(drums, drums))
    return float(np.vdot(drums, rest)) / power if power > 0 else 1.0


def clean_hits_gated(mix: np.ndarray, heads: dict, rate: int = RATE, block_s: float = BLOCK_S) -> dict:
    """``subtracted`` when the drums head is about right (so short melody notes are not touched); ``clean_hits_floor``
    when it is clearly too quiet; a blend in between."""
    low, high = GATE_K
    weight = float(np.clip((drums_shortfall(mix, heads, block_s, rate) - low) / (high - low), 0, 1))
    plain = subtracted(mix, heads, rate, block_s)
    if weight == 0:
        return plain
    cleaned = clean_hits_floor(mix, heads, rate, block_s)
    melody = (1 - weight) * plain["melody"] + weight * cleaned["melody"]
    return _parts(mix, heads[VOCAL_HEAD], melody.astype(np.float32))


def high_passed(mix: np.ndarray, heads: dict, rate: int = RATE, block_s: float = BLOCK_S) -> dict:
    """The formula the owner is trying by ear (28 December 2026), not final: the subtraction, high-passed at 200 Hz
    (2nd order, forward and back), hits lowered where any beat head holds them, never below the held sound or the
    pitched heads. So everything under about 200 Hz goes to beat_bass."""
    sos = butter(2, HIGHPASS_HZ, "highpass", fs=rate, output="sos")

    def melody(a: int, b: int) -> np.ndarray:
        left = sosfiltfilt(sos, _left_over(mix, heads, a, b), axis=0).astype(np.float32)
        z = _spec(left)
        r = (np.abs(z) ** 2).sum(0).astype(np.float32)
        em = _loudest(heads, PITCHED_HEADS, a, b, r.shape)
        beat = BEAT_WEIGHT * _loudest(heads, BEAT_HEADS, a, b, r.shape)
        share = np.where(beat <= BEAT_FLOOR * r, 0.0, beat / (beat + em + 1e-20))
        amp = np.sqrt(r)
        held = median_filter(amp, size=(1, HELD_MEDIAN_FRAMES), mode="nearest")
        floor = np.minimum(1.0, np.maximum(held / (amp + 1e-20), np.sqrt(MELODY_CAP * em / (r + 1e-20))))
        return _wave(z * (1 - share * (1 - floor)).astype(np.float32)[None], b - a)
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
