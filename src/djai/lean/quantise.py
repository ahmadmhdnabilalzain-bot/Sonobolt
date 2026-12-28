"""Puts a player's kicks on the grid: the song's slow wander is taken out, the feel inside each beat stays (DJAI-649).

Each kick on a beat is read against its grid line, less the song's median reading (the detector reads a kick a few
milliseconds late, by the same amount everywhere). The reading is smoothed over a few beats, so a single hit played early
or late stays as played, and the time map is moved by it, no faster than ``MAX_STRETCH`` per beat. The result says how
close the kicks then are, and which bars still miss.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.signal import butter, sosfiltfilt

from .one_tempo import attacks

NEAR_BEATS = 0.08          # a low hit this close to a grid line is that beat's kick
SMOOTH_BEATS = 5           # the wander is what holds over this many beats
MAX_STRETCH = 0.02         # of a beat: the most the map changes from one beat to the next
WITHIN_MS, SHARE = 10.0, 95


@dataclass(frozen=True)
class Kicks:
    late_ms: np.ndarray            # per beat from bar 1, nan where no kick sits on it
    p95_ms: float
    missed_bars: tuple[int, ...]   # bars with a kick further than WITHIN_MS from its line


def read(drums: np.ndarray, rate: int, bpm: float, beat1_s: float) -> Kicks:
    mono = drums.mean(axis=1) if drums.ndim == 2 else drums
    low = sosfiltfilt(butter(4, 150.0, "lowpass", fs=rate, output="sos"), mono).astype(np.float32)
    times, strengths = attacks(np.stack([low, low], 1), rate)
    beats = max(0, int((len(mono) / rate - beat1_s) * bpm / 60.0))
    late = np.full(beats, np.nan)
    if not len(times) or not beats:
        return Kicks(late, 0.0, ())
    strong = strengths > np.median(strengths)
    u = (times - beat1_s) * bpm / 60.0
    best = np.zeros(beats)
    for at, place, strength in zip(np.round(u[strong]).astype(int), u[strong], strengths[strong]):
        if 0 <= at < beats and abs(place - at) <= NEAR_BEATS and strength > best[at]:
            best[at], late[at] = strength, (place - at) * 60000.0 / bpm
    seen = late[~np.isnan(late)]
    if not len(seen):
        return Kicks(late, 0.0, ())
    late = late - float(np.median(seen))
    off = np.abs(late[~np.isnan(late)])
    missed = sorted({int(i) // 4 + 1 for i in np.flatnonzero(np.abs(np.nan_to_num(late)) > WITHIN_MS)})
    return Kicks(late, round(float(np.percentile(off, SHARE)), 1), tuple(missed))


def wander(late_ms: np.ndarray, bpm: float) -> np.ndarray:
    """Beats the map is to move at each beat: the running median of the kicks' lateness, held where none is heard and
    changing no faster than ``MAX_STRETCH`` of a beat per beat."""
    known = np.flatnonzero(~np.isnan(late_ms))
    if not len(known):
        return np.zeros(len(late_ms))
    half = SMOOTH_BEATS // 2
    smooth = np.array([float(np.median(late_ms[known[max(i - half, 0) : i + half + 1]])) for i in range(len(known))])
    out = np.interp(np.arange(len(late_ms)), known, smooth) * bpm / 60000.0
    for i in range(1, len(out)):
        out[i] = np.clip(out[i], out[i - 1] - MAX_STRETCH, out[i - 1] + MAX_STRETCH)
    for i in range(len(out) - 2, -1, -1):
        out[i] = np.clip(out[i], out[i + 1] - MAX_STRETCH, out[i + 1] + MAX_STRETCH)
    return out
