"""Sections where the music sits half a beat or more beside the bar lines (DJAI-538).

``bar_check`` reads each bar against the song's own pattern within the beat, so a whole section moved by half a beat or
by whole beats can pass. Here every window of bars is read by the eighth of the bar against the REST of the song, by
independent readings: the low hits, the high hits (claps, snare, hand drums), both together, the changes of harmony, and
a tracker's downbeats. A slip is named only where two agree on its size, one of them not the tracker, and none clearly
reads the window in place. Two beats off looks the same as none to a pattern that repeats every two beats: then the size
is left open and nothing is named.
"""
from __future__ import annotations

import numpy as np

WINDOW, STEP = 8, 2          # bars read at once, and how far the window moves
EIGHTHS = 8                  # places in a bar of four beats
MATCH, GAIN = 0.55, 0.15     # a shifted reading must fit this well, and this much better than no shift
CLOSE = 0.05                 # shifts this close to the best cannot be told apart from it
TWO_BEATS = 4                # eighths
TWO_BEAT_READERS = ("high", "harmony")


def places(times: np.ndarray, strengths: np.ndarray, beat0: float, beat: float, bars: int) -> np.ndarray:
    """``(bars, EIGHTHS)``: the attack strength of each bar at each eighth, counted from its bar line."""
    u = (np.asarray(times, float) - beat0) / beat * 2
    at = np.floor(u + 0.5).astype(int)
    out = np.zeros((bars, EIGHTHS))
    ok = (at >= 0) & (at < bars * EIGHTHS)
    np.add.at(out, (at[ok] // EIGHTHS, at[ok] % EIGHTHS), np.asarray(strengths, float)[ok])
    return out


def _unit(x: np.ndarray) -> np.ndarray:
    x = x - x.mean()
    return x / (np.linalg.norm(x) + 1e-12)


def pattern_reading(rows: np.ndarray, first: int, last: int) -> set[int] | None:
    """The shifts, in eighths, under which bars ``first:last`` read like the rest of the song; None: cannot be told."""
    inside = rows[first:last].mean(axis=0)
    rest = np.concatenate((rows[:first], rows[last:]))
    rest = rest[rest.sum(axis=1) > 0]
    if len(rest) < WINDOW or not np.any(inside):
        return None
    usual, seen = _unit(np.median(rest, axis=0)), _unit(inside)
    score = np.array([float(np.roll(usual, k) @ seen) for k in range(EIGHTHS)])
    best = float(score.max())
    if best < MATCH:
        return None
    if score[0] >= best - GAIN:
        return {0}
    return {int(k) for k in np.flatnonzero(score >= best - CLOSE)}


def tracker_reading(downbeats: np.ndarray, beat0: float, beat: float, first: int, last: int) -> set[int] | None:
    """Where the tracker's downbeats of those bars fall, in eighths after the bar line."""
    u = (np.asarray(downbeats, float) - beat0) / beat * 2
    at = np.round(u[(u >= first * EIGHTHS - 1) & (u < last * EIGHTHS - 1)]).astype(int) % EIGHTHS
    if len(at) < (last - first) // 2:
        return None
    seen = np.bincount(at, minlength=EIGHTHS)
    return {int(np.argmax(seen))} if seen.max() >= 0.7 * len(at) else None


def agreed_shift(readings: dict[str, set[int] | None]) -> int:
    """Eighths the window is heard late, 0 when no shift is borne out."""
    judged = {name: shifts for name, shifts in readings.items() if shifts}
    if any(shifts == {0} for name, shifts in judged.items() if name != "tracker"):
        in_place = sum(shifts == {0} for name, shifts in judged.items() if name != "tracker")
    else:
        in_place = 0
    found = []
    for k in range(1, EIGHTHS):
        support = [name for name, shifts in judged.items() if k in shifts and 0 not in shifts]
        if len(support) < 2 or all(name == "tracker" for name in support) or in_place >= len(support):
            continue
        if k == TWO_BEATS and not set(support) & set(TWO_BEAT_READERS):
            continue
        found.append((len(support), -len(judged[support[0]]), k))
    if not found:
        return 0
    found.sort(reverse=True)
    if len(found) > 1 and found[0][:2] == found[1][:2]:
        return 0                                   # two sizes fit alike: not known which
    return found[0][2]


def slips(readers: dict[str, np.ndarray], downbeats: np.ndarray, beat0: float, beat: float,
          bars: int) -> list[tuple[int, int, int]]:
    """``[(first bar, last bar, eighths late)]``, bars counted from 1. ``readers``: ``places`` of each reading."""
    late = np.zeros(bars, int)
    for first in range(0, max(bars - WINDOW, 0) + 1, STEP):
        last = first + WINDOW
        seen = {name: pattern_reading(rows, first, last) for name, rows in readers.items()}
        seen["tracker"] = tracker_reading(downbeats, beat0, beat, first, last)
        k = agreed_shift(seen)
        if k:
            late[first + STEP : last - STEP] = k
    out: list[tuple[int, int, int]] = []
    for i in np.flatnonzero(late):
        if out and i == out[-1][1] and late[i] == out[-1][2]:
            out[-1] = (out[-1][0], int(i) + 1, out[-1][2])
        else:
            out.append((int(i) + 1, int(i) + 1, int(late[i])))
    return out
