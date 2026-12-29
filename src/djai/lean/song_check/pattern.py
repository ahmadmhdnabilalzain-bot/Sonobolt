"""How long the drum pattern of a finished song is, and where in our bar its kicks and claps fall (DJAI-660).

A song counted at 75 or at 150 has the same hits on the same grid; what a DJ goes by is where kick and clap come round. ``read`` folds the song's hits
on sixteenths of our beat, low band and clap band apart, and tells

* ``repeats``: the smallest of 1, 2, 4, 8 and 16 of our beats after which both bands come round nearly as well as after any of them (``AS_WELL``);
* ``kicks`` and ``claps``: the places of our bar, in beats from 1, that are hit at least half as hard as the hardest.

It decides nothing. Limits: 4/4, one pattern for the whole song (the mean of it); the clap band also holds what a guitar or a synth strikes; a change of the
drums between verse and chorus shows only in the mean.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.signal import butter, sosfiltfilt

STEPS, BEATS = 4, 4                     # sixteenths to a beat, beats to a bar
LAGS = (1, 2, 4, 8, 16)                 # beats
AS_WELL, SOME = 0.9, 0.3                # share of the best repeat that counts as coming round; a best repeat under this is no pattern
HIT, MIN_BARS = 0.5, 8
LOW, CLAP = (30.0, 150.0), (1000.0, 4000.0)


@dataclass(frozen=True)
class Pattern:
    repeats: int                        # beats
    scores: tuple[float, ...]           # one for each of ``LAGS``: 1 is the same again
    kicks: tuple[float, ...]            # beats of our bar, from 1
    claps: tuple[float, ...]


def _struck(x: np.ndarray, rate: int, band: tuple[float, float], beat1_s: float, step_s: float, cells: int) -> np.ndarray:
    """How far the band rises at each sixteenth: its level just after against just before."""
    y = sosfiltfilt(butter(4, band, "bandpass", fs=rate, output="sos"), x) ** 2
    total = np.concatenate(([0.0], np.cumsum(y)))
    at = beat1_s + np.arange(cells) * step_s

    def level(a: np.ndarray, b: np.ndarray) -> np.ndarray:
        i, j = (np.clip(np.round(t * rate).astype(int), 0, len(y)) for t in (a, b))
        return np.sqrt((total[j] - total[i]) / np.maximum(j - i, 1))
    after, before = level(at - 0.01, at + 0.4 * step_s), level(at - 0.45 * step_s, at - 0.01)
    return np.maximum(after - before, 0.0)


def _likeness(x: np.ndarray, lag: int) -> float:
    a, b = x[:-lag] - x.mean(), x[lag:] - x.mean()
    size = float(np.sqrt((a @ a) * (b @ b)))
    return float(a @ b) / size if size > 0 else 0.0


def read(song: np.ndarray, rate: int, beat1_s: float, bpm: float) -> Pattern | None:
    """``song`` without its voice, from ``beat1_s`` (a bar line) on. None when there is too little of it or its drums do not come round."""
    x, step = (song.mean(axis=1) if song.ndim == 2 else song).astype(np.float64), 60.0 / bpm / STEPS
    bar = STEPS * BEATS
    cells = int((len(x) / rate - beat1_s) / step) // bar * bar
    if cells < MIN_BARS * bar:
        return None
    bands = [_struck(x, rate, band, beat1_s, step, cells) for band in (LOW, CLAP)]
    bands = [b / b.std() for b in bands if b.std() > 1e-5]
    if len(bands) < 2:
        return None
    scores = tuple(round(float(np.mean([_likeness(b, lag * STEPS) for b in bands])), 2) for lag in LAGS)
    if max(scores) < SOME:
        return None
    repeats = next(lag for lag, score in zip(LAGS, scores) if score >= AS_WELL * max(scores))
    folded = [b.reshape(-1, bar).mean(axis=0) for b in bands]
    return Pattern(repeats, scores, *(tuple(1 + float(i) / STEPS for i in np.flatnonzero(f >= HIT * f.max())) for f in folded))
