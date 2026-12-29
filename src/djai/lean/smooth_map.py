"""A smooth map for a drifting song: the player's slow course, read from the drum hits themselves (DJAI-538, 662).

A straight line cannot hold a player who drifts, and a map that follows every beat bends so sharply that hits are
doubled or thinned. This reads, a few bars at a time, how far the hits of the straight-line build sit from its grid, and
bends the line by that, no faster than ``MAX_STRETCH`` of a beat per beat. All hits count, so a busy low drum does not
decide it, and no tracker or other map is asked. Pure: no audio is read here.
"""
from __future__ import annotations

import numpy as np

STRETCH_BEATS, STEP_S = 32, 0.010   # a stretch holds 8 bars at least; a step smaller than this is not one
BEATS = 4
WINDOW_BEATS = 8           # a reading this long is short enough for the hits in it to still lie together
STEP_BEATS = 2
SMOOTH_WINDOWS = 9         # the median and then the mean of this many readings: shorter bends are not the player's drift
FOLLOW_BEATS = 0.08        # the course moves no further than this from one window to the next
MAX_STRETCH = 0.02         # of a beat: the most a map's correction changes from one beat to the next
SLOW_STRETCH = 0.01        # the smooth map's own limit: no beat runs more than 1 % fast or slow


def limited(move: np.ndarray, step: float = MAX_STRETCH) -> np.ndarray:
    """``move`` changing by no more than ``step`` from one beat to the next."""
    out = np.array(move, float)
    for i in range(1, len(out)):
        out[i] = np.clip(out[i], out[i - 1] - step, out[i - 1] + step)
    for i in range(len(out) - 2, -1, -1):
        out[i] = np.clip(out[i], out[i + 1] - step, out[i + 1] + step)
    return out


def _by_neighbours(values: np.ndarray, middle) -> np.ndarray:
    """``middle`` of each value and its neighbours, up to ``SMOOTH_WINDOWS`` of them, as many on each side: fewer towards
    an end, so that the curve's ends are tied to the first and last hits instead of running free."""
    n, half = len(values), SMOOTH_WINDOWS // 2
    out = np.empty(n)
    for i in range(n):
        reach = min(half, max(i, 1), max(n - 1 - i, 1))
        out[i] = middle(values[max(i - reach, 0) : i + reach + 1])
    return out


def eased(move: np.ndarray, step: float = SLOW_STRETCH) -> np.ndarray:
    """``move`` kept in full where it is asked for, and reached and left by ramps of ``step`` a beat on both sides."""
    move = np.asarray(move, float)
    far = np.abs(np.subtract.outer(np.arange(len(move)), np.arange(len(move)))) * step
    later = np.max(np.maximum(move, 0) - far, axis=1, initial=0.0)
    earlier = np.max(np.maximum(-move, 0) - far, axis=1, initial=0.0)
    return later - earlier


def stretches(onsets: np.ndarray, frame_hz: float, beat1_s: float, bpm: float, beats: int) -> np.ndarray:
    """Beats late per beat where the song is one straight line per stretch: each stretch holds the hits' usual place, a new
    one starts only where ``STRETCH_BEATS`` of them on each side stand more than ``STEP_S`` apart, and the step between
    is taken at ``SLOW_STRETCH`` a beat. All zeros where the song is one stretch."""
    if beats < 2 * STRETCH_BEATS:
        return np.zeros(max(beats, 0))
    period = 60.0 / bpm * frame_hz
    at = np.arange(len(onsets), dtype=float)
    shifts = np.arange(-0.25, 0.25, 0.005)
    found = np.full(beats // WINDOW_BEATS, np.nan)                 # per window: the shift that holds the most
    for n in range(len(found)):
        places = beat1_s * frame_hz + (np.arange(n * WINDOW_BEATS, (n + 1) * WINDOW_BEATS)[None, :] + shifts[:, None]) * period
        held = np.interp(places, at, onsets, left=0.0, right=0.0).sum(axis=1)
        if held.max() > 0:
            found[n] = float(shifts[held >= held.max() * (1 - 1e-9)].mean())
    side = STRETCH_BEATS // WINDOW_BEATS

    def usual(a: int, b: int) -> float:
        part = found[a:b][~np.isnan(found[a:b])]
        return float(np.median(part)) if len(part) else 0.0

    cuts = [0]
    n = side
    while n + side <= len(found):
        apart = [(abs(usual(k, k + side) - usual(k - side, k)), k) for k in range(n, min(n + side, len(found) - side + 1))]
        step, k = max(apart)
        if step * 60.0 / bpm > STEP_S:
            cuts.append(k)
            n = k + side
        else:
            n += side
    if len(cuts) == 1:
        return np.zeros(beats)
    late = np.zeros(len(found))
    for a, b in zip(cuts, [*cuts[1:], len(found)]):
        late[a:b] = usual(a, b)
    late = late - usual(0, len(found))
    return limited(np.interp(np.arange(beats), (np.arange(len(found)) + 0.5) * WINDOW_BEATS, late), SLOW_STRETCH)


def trim(bars: list[int], late_ms: list[float], window_bars: int, bpm: float, beats: int) -> np.ndarray:
    """Beats late per beat from the offsets a finished build reads over stretches of ``window_bars`` starting on ``bars``
    (from 1): each held at its stretch's middle, straight between, taken no faster than ``SLOW_STRETCH`` a beat; the
    usual offset is left where it is. All zeros with fewer than two readings."""
    if len(bars) < 2:
        return np.zeros(beats)
    middle = (np.asarray(bars, float) - 1 + window_bars / 2) * BEATS
    late = (np.asarray(late_ms, float) - float(np.median(late_ms))) * bpm / 60000.0
    return limited(np.interp(np.arange(beats), middle, late), SLOW_STRETCH)


def course(onsets: np.ndarray, frame_hz: float, beat1_s: float, bpm: float, beats: int) -> np.ndarray:
    """Beats the hits come late at every beat from bar 1, less the song's usual lateness (the line's own offset and bar
    starts stay). ``onsets``: a rise-of-energy curve of the drums at ``frame_hz``."""
    if beats < WINDOW_BEATS + STEP_BEATS * SMOOTH_WINDOWS:
        return np.zeros(max(beats, 0))
    period = 60.0 / bpm * frame_hz
    at = np.arange(len(onsets), dtype=float)

    def held(first: int, shift: float) -> float:
        places = beat1_s * frame_hz + (np.arange(first, first + WINDOW_BEATS) + shift) * period
        return float(np.interp(places, at, onsets, left=0.0, right=0.0).sum())

    centres, late, last = [], [], 0.0
    fine = 2.0 / period                          # two frames' worth of a beat
    for first in range(0, beats - WINDOW_BEATS + 1, STEP_BEATS):
        reach = 0.25 if not late else FOLLOW_BEATS
        shifts = last + np.arange(-reach, reach + fine / 4, fine / 4)
        found = np.array([held(first, s) for s in shifts])
        if found.max() > 0:                      # a silent window says nothing: the course is held
            # the middle of the places that hold the most, so a flat top does not pull it to one side
            last = float(shifts[found >= found.max() * (1 - 1e-9)].mean())
            centres.append(first + WINDOW_BEATS / 2)
            late.append(last)
    if not late:
        return np.zeros(beats)
    steadied = _by_neighbours(np.asarray(late), np.median)
    late_at = _by_neighbours(steadied, np.mean)
    late_at = late_at - float(np.median(late_at))
    return limited(np.interp(np.arange(beats), centres, late_at), SLOW_STRETCH)
