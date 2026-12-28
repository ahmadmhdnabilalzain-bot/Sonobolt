"""A smooth map for a drifting song: the player's slow course, read from the drum hits themselves (DJAI-538, 662).

A straight line cannot hold a player who drifts, and a map that follows every beat bends so sharply that hits are
doubled or thinned. This reads, a few bars at a time, how far the hits of the straight-line build sit from its grid, and
bends the line by that, no faster than ``MAX_STRETCH`` of a beat per beat. All hits count, so a busy low drum does not
decide it, and no tracker or other map is asked. Pure: no audio is read here.
"""
from __future__ import annotations

import numpy as np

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
    half = SMOOTH_WINDOWS // 2
    padded = np.pad(late, half, mode="reflect", reflect_type="odd")          # a drift runs on at both ends
    steadied = [float(np.median(padded[i : i + SMOOTH_WINDOWS])) for i in range(len(late))]
    padded = np.pad(steadied, half, mode="reflect", reflect_type="odd")
    late_at = np.convolve(padded, np.ones(SMOOTH_WINDOWS) / SMOOTH_WINDOWS, mode="valid")
    late_at = late_at - float(np.median(late_at))
    return limited(np.interp(np.arange(beats), centres, late_at), SLOW_STRETCH)
