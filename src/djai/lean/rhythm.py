"""Which rhythm a song plays and where its 1 lies, as a percussionist would say it: the low and the high strokes folded over four
beats and laid against the usual patterns at every half beat (DJAI-538).

A pop check takes the nearest deep stroke for the 1. Several Arabic rhythms put a second deep stroke inside the beat, so the
whole pattern has to be read. Sources of the patterns (facts only): docs/RHYTHM-PATTERNS.md.

Limits: an answer is "not known" unless one rhythm and place leads clearly. A pattern that repeats every beat or two cannot say
which of its repeats is beat 1. The thresholds were set on made-up loops and four songs, not by ear. A song's strokes may be a
drummer's variation of none of these.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.ndimage import uniform_filter1d
from scipy.signal import butter, find_peaks, sosfiltfilt

SLOTS = 12                      # per beat: sixteenths and triplets both fit
CYCLE = 4                       # beats folded together
BLUR = 1.0                      # slots: a stroke a little early or late (swing) is still that stroke
LOW_HZ, HIGH_HZ = (35.0, 150.0), (1500.0, 8000.0)
MIN_SCORE, MIN_MARGIN = 0.45, 0.12      # set on the made-up loops and on songs 109, 123, 144, 133


@dataclass(frozen=True)
class Pattern:
    name: str
    beats: float                # after which it repeats
    low: tuple[float, ...]      # deep strokes, in beats from its 1
    high: tuple[float, ...]     # sharp strokes


PATTERNS = (
    Pattern("khaleeji 2/4", 2, (0.0, 0.75), (1.5,)),
    Pattern("maqsum", 4, (0.0, 2.0), (0.5, 1.5, 3.0)),
    Pattern("saidi", 4, (0.0, 1.5, 2.0), (0.5, 3.0)),
    Pattern("ayyub or dembow", 2, (0.0, 1.0), (0.75, 1.5)),
    Pattern("malfuf", 2, (0.0,), (0.75, 1.5)),
    Pattern("four on the floor", 1, (0.0,), (0.5,)),
    Pattern("backbeat", 2, (0.0,), (1.0,)),
)


@dataclass(frozen=True)
class Reading:
    name: str                   # the best rhythm, whether known or not
    shift: float                # beats: its 1 lies this far after the grid's beat 1, modulo the beats it repeats after
    score: float                # 0 .. 1, how like the pattern the folded strokes are
    margin: float               # over the best answer that puts the beat or the 1 elsewhere
    known: bool
    folded: dict[str, np.ndarray]


def _strokes(x: np.ndarray, rate: int, band: tuple[float, float]) -> tuple[np.ndarray, np.ndarray]:
    """``(seconds, strength)`` of the rises in one band."""
    y = sosfiltfilt(butter(4, band, "bandpass", fs=rate, output="sos"), x)
    hop = max(int(0.005 * rate), 1)
    env = np.sqrt(np.maximum(uniform_filter1d(np.square(y), 2 * hop), 0.0))[::hop]
    rise = np.maximum(np.diff(env, prepend=env[:1]), 0.0)
    if not len(rise) or rise.max() <= 0:
        return np.zeros(0), np.zeros(0)
    peaks = find_peaks(rise, height=0.15 * np.percentile(rise[rise > 0], 99), distance=max(int(0.06 * rate / hop), 1))[0]
    return peaks * hop / rate, rise[peaks]


def fold(times: np.ndarray, weights: np.ndarray, beat0: float, beat: float) -> np.ndarray:
    """The strength of the strokes in each slot of ``CYCLE`` beats from the grid's beat 1, summing to 1 (or all 0)."""
    out = np.zeros(CYCLE * SLOTS)
    at = np.round((np.asarray(times) - beat0) / beat * SLOTS).astype(int) % len(out)
    np.add.at(out, at, weights)
    return out / out.sum() if out.sum() > 0 else out


def _blur(x: np.ndarray) -> np.ndarray:
    k = np.exp(-0.5 * (np.arange(-3, 4) / BLUR) ** 2)
    return sum(w * np.roll(x, s) for s, w in zip(range(-3, 4), k / k.sum()))


def _template(places: tuple[float, ...], every: float, shift: float) -> np.ndarray:
    out = np.zeros(CYCLE * SLOTS)
    for start in np.arange(0, CYCLE, every):
        for p in places:
            out[int(round((start + p + shift) * SLOTS)) % len(out)] = 1.0
    return _blur(out)


def _likeness(a: np.ndarray, b: np.ndarray) -> float:
    a, b = a - a.mean(), b - b.mean()
    norm = float(np.sqrt(np.dot(a, a) * np.dot(b, b)))
    return float(np.dot(a, b)) / norm if norm > 1e-12 else 0.0


def match(low: np.ndarray, high: np.ndarray) -> Reading:
    """``low`` and ``high``: folded strokes (``fold``). Every pattern at every half beat of its own length."""
    lo, hi = _blur(low), _blur(high)
    found = []
    for p in PATTERNS:
        for shift in np.arange(0, p.beats, 0.5):
            score = 0.5 * _likeness(lo, _template(p.low, p.beats, shift)) + 0.5 * _likeness(hi, _template(p.high, p.beats, shift))
            found.append((score, p, float(shift)))
    score, best, shift = max(found, key=lambda f: f[0])
    others = [s for s, p, at in found if abs((at - shift + min(p.beats, best.beats) / 2) % min(p.beats, best.beats)
                                              - min(p.beats, best.beats) / 2) > 1e-6]
    margin = score - max(others, default=0.0)
    return Reading(best.name, shift, round(score, 3), round(margin, 3), bool(score >= MIN_SCORE and margin >= MIN_MARGIN),
                   {"low": low, "high": high})


def read(drums: np.ndarray, rate: int, beat0: float, beat: float) -> Reading:
    """``drums``: the drum part (or the song where it has none), mono or stereo; ``beat0``, ``beat``: the grid in seconds."""
    x = np.asarray(drums, np.float64)
    x = x.mean(axis=1) if x.ndim == 2 else x
    low = fold(*_strokes(x, rate, LOW_HZ), beat0, beat)
    high = fold(*_strokes(x, rate, HIGH_HZ), beat0, beat)
    return match(low, high)


def beat_one_off(reading: Reading) -> float | None:
    """Beats by which the grid's beat 1 misses the rhythm's 1, the shorter way round; None when the rhythm is not known."""
    if not reading.known:
        return None
    every = next(p.beats for p in PATTERNS if p.name == reading.name)
    return float((reading.shift + every / 2) % every - every / 2)


def picture(folded: np.ndarray) -> str:
    """One group per beat: the share of the strength nearest each of its four sixteenths, in percent."""
    q = np.zeros(CYCLE * 4)
    np.add.at(q, ((np.arange(len(folded)) + 1) // (SLOTS // 4)) % len(q), folded)
    return " | ".join(" ".join(f"{100 * v:2.0f}" for v in beat) for beat in q.reshape(CYCLE, 4))
