"""Measurements of a finished mix against the songs it was made from (``BOOTH-CHECKS.md``). No model, no network.

``voice_match``  is the voice in the file the song's own voice, moved by the score's tempo and key?
``beat_margin``  does another order of a bar's beats fit the file better than the written one?

Limits: both compare with a reference built by another stretcher run than the booth's, so clean values are under 1;
thresholds come from development mixes and hold for this renderer and separator only.
"""
from __future__ import annotations

from itertools import permutations

import numpy as np
from scipy.ndimage import uniform_filter1d
from scipy.signal import stft

RATE = 44100
NFFT, HOP = 4096, 1024
VOICE_HZ = (150.0, 3000.0)
ENVELOPE_BINS = 31          # about 330 Hz: what is wider is the sound's colour, what is narrower is its pitch
MIN_FRAMES = 43             # one second
TELLABLE = 0.02             # in likeness: what another order must lose for a bar to show its order
ORDERS = list(permutations(range(4)))       # the written order first


def _mono(x: np.ndarray) -> np.ndarray:
    return x.mean(1) if x.ndim == 2 else x


def _spectrum(x: np.ndarray) -> np.ndarray:
    f, _, z = stft(_mono(x), RATE, nperseg=NFFT, noverlap=NFFT - HOP)
    return np.abs(z[(f >= VOICE_HZ[0]) & (f <= VOICE_HZ[1])])


def voiced_frames(voice: np.ndarray, mix: np.ndarray, loud: float) -> np.ndarray:
    """Frames where the reference voice sings: within 20 dB of ``loud`` and at most 15 dB under the reference mix."""
    v, m = (_spectrum(voice) ** 2).sum(0), (_spectrum(mix) ** 2).sum(0)
    return (v > loud * 10 ** -2.0) & (v > m * 10 ** -1.5)


def loudest(voice: np.ndarray) -> float:
    return float(np.percentile((_spectrum(voice) ** 2).sum(0), 95))


def voice_match(heard: np.ndarray, voice: np.ndarray, frames: np.ndarray) -> float | None:
    """Mean likeness (-1 to 1) of the two voices' fine spectrum over ``frames``; None when the voice sings too little."""
    if frames.sum() < MIN_FRAMES:
        return None
    fine = []
    for x in (heard, voice):
        s = np.log(_spectrum(x) + 1e-5)
        s -= uniform_filter1d(s, ENVELOPE_BINS, axis=0)
        fine.append(s[:, frames])
    a, b = fine
    cos = (a * b).sum(0) / (np.linalg.norm(a, axis=0) * np.linalg.norm(b, axis=0) + 1e-12)
    weight = (_spectrum(voice) ** 2).sum(0)[frames] ** 0.5
    return float((cos * weight).sum() / weight.sum())


def _bank(bands: int = 64, n: int = 2048) -> np.ndarray:
    edges = np.geomspace(40.0, 16000.0, bands + 2)
    f = np.arange(n // 2 + 1) * RATE / n
    return np.stack([np.clip(np.minimum((f - lo) / (mid - lo), (hi - f) / (hi - mid)), 0, None)
                     for lo, mid, hi in zip(edges, edges[1:], edges[2:])])


BANK = _bank()


def beats_of(bar: np.ndarray) -> np.ndarray:
    """``(4, bands, frames)``: the log spectrum of each beat, each band's mean over the bar taken out (an EQ move)."""
    x = _mono(bar)
    n = len(x) // 4
    beats = np.stack([np.log(BANK @ (np.abs(stft(x[k * n:(k + 1) * n], RATE, nperseg=2048, noverlap=1792)[2]) ** 2) + 1e-7)
                      for k in range(4)])
    return beats - beats.mean(axis=(0, 2), keepdims=True)


def likeness(heard: np.ndarray, written: np.ndarray) -> np.ndarray:
    """4x4: beat ``i`` of the file against beat ``j`` of the reference."""
    n = min(heard.shape[2], written.shape[2])
    a, b = (x[:, :, :n].reshape(4, -1) for x in (heard, written))
    unit = [v / (np.linalg.norm(v, axis=1, keepdims=True) + 1e-12) for v in (a, b)]
    return unit[0] @ unit[1].T


def beat_margin(s: np.ndarray) -> float:
    """How much better the best other order fits than the written one (negative: the written order is best)."""
    fits = [np.mean([s[i, order[i]] for i in range(4)]) for order in ORDERS]
    return float(max(fits[1:]) - fits[0])


def order_shows(written: np.ndarray) -> bool:
    """From the songs alone: do at least half of the other orders sound different enough to be told from the written one?"""
    s = likeness(written, written)
    fits = [np.mean([s[i, order[i]] for i in range(4)]) for order in ORDERS]
    return bool(np.median(fits[0] - np.array(fits[1:])) > TELLABLE)


def threshold(lower: list[float], higher: list[float]) -> float:
    """Halfway between the facing edges of two groups."""
    return float((np.percentile(lower, 95) + np.percentile(higher, 5)) / 2)
