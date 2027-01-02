"""The straight line's tempo, and the places where the recording was cut, read off the hits played (DJAI-538, 662).

Songs that "slid more than a map could follow" were machine songs: measured on the recordings, each keeps one exact
tempo, some with one place where the recording was cut and joined a few hundredths of a second apart. Two things made
them slide on our grid. ``pulse.grid`` finds the tempo from a fold of the onset curve in steps of a hundredth of a per
cent, which is 20 to 40 ms over a song where the sheet allows 4.5 (``song_drift``); and no map has a step, so a cut was
smeared over the bars around it.

This reads the single attacks instead. Each one near a line of the grid says how late the grid is there; four bars of
them make a point (their median). The tempo is the median slope between points near each other, which a cut hardly
touches; a cut is where the points step to another level and stay. Each part is read alone: the kick where it can be
read, else the part with the largest share of its readings on its own fit. The line keeps its own place under its
longest stretch.

Limits: a recording that wanders, steps by more than ``NEAR_S`` or is cut more often than every ``PIECE`` points is not
this, and nothing is said of it: not known stays not known. A step shorter than ``STEP_S`` is left. A cut is placed to
about a bar.
"""
from __future__ import annotations

import numpy as np
from scipy.signal import butter, sosfiltfilt

from .one_tempo import attacks

KICK_HZ = 150.0            # under this the drum part is its kick
NEAR_S = 0.035             # an attack this near the place the hits keep is a reading of that place
BIN_S = 0.004
BLOCK_BEATS, BLOCK_HITS = 16, 6      # a point: four bars holding this many readings at least
TIGHT_S = 0.008            # and half of them this near their median: readings that hold no one place are no point
NEAR_BEATS = (BLOCK_BEATS, 5 * BLOCK_BEATS)      # slopes are read between points this far apart
PIECE = 4                  # points on each side of a cut, at least
STEP_S = 0.006             # a smaller step is not a cut
POINTS, COVER = 8, 0.5     # fewer points, or points spanning less than this share of the song, say nothing
HELD_S, HELD_SHARE = 0.004, 0.75     # this share of the points lies this near its own stretch, else this is no machine
TIGHT_READING_S = 0.006    # a single reading this near its stretch's place holds it
LEAST, MOST = 1e-5, 5e-4   # a change of tempo under the first is the same line; over the second the fit is on something else
ROUNDS = 3

Cuts = tuple[np.ndarray, np.ndarray]      # a nudge for ``one_tempo.remake``: source times, beats late


def heard(stems: dict[str, np.ndarray], rate: int) -> list[tuple[np.ndarray, np.ndarray]]:
    """The attacks ``fitted`` reads, the kick (the drums' low end) first, then the drums, the other notes and the bass."""
    return [attacks(x, rate) for x in (kick_of(stems["drums"], rate), *(stems[name] for name in ("drums", "other", "bass") if name in stems))]


def kick_of(drums: np.ndarray, rate: int) -> np.ndarray:
    """The drum part's low end: its kick."""
    drums = np.asarray(drums, float)
    mono = drums.mean(axis=1) if drums.ndim == 2 else drums
    low = sosfiltfilt(butter(4, KICK_HZ, "lowpass", fs=rate, output="sos"), mono).astype(np.float32)
    return np.stack([low, low], 1)


def told(beats: np.ndarray, cuts: Cuts | None) -> dict:
    """What ``fitted`` found, for the report: the tempo, and where the recording is cut ``[s of the recording, ms the
    part after it lies later]``."""
    beat = float(np.mean(np.diff(beats)))
    steps = [] if cuts is None else [[round(float(cuts[0][i + 1]), 1), round(float((cuts[1][i + 1] - cuts[1][i]) * beat * 1000), 1)]
                                     for i in range(len(cuts[0]) - 1) if abs(cuts[1][i + 1] - cuts[1][i]) > 1e-9]
    return {"bpm": round(60.0 / beat, 4), "cuts": steps}


def _points(times: np.ndarray, strengths: np.ndarray, zero: float, beat: float):
    """``(x, y, at, late, weight)`` against the grid ``zero + beat * k``: the points (beat, seconds late) and the
    readings they are made of."""
    at = np.round((times - zero) / beat)
    late = times - zero - at * beat
    on = np.abs(late) < NEAR_S
    block = (at // BLOCK_BEATS).astype(int)
    points = []
    for b in np.unique(block[on]):
        here = on & (block == b)
        if here.sum() >= BLOCK_HITS and np.median(np.abs(late[here] - np.median(late[here]))) <= TIGHT_S:
            points.append((np.median(at[here]), np.median(late[here])))
    if len(points) < POINTS:
        return None
    x, y = np.array(points).T
    return x, y, at[on], late[on], strengths[on]


def _place(times: np.ndarray, strengths: np.ndarray, zero: float, beat: float) -> float:
    """``zero`` moved to where most of the attacks lie inside a beat."""
    late = (times - zero + beat / 2) % beat - beat / 2
    held, edges = np.histogram(late, bins=int(np.ceil(beat / BIN_S)), range=(-beat / 2, beat / 2), weights=strengths)
    wrapped = np.concatenate([held[-2:], held, held[:2]])
    return float(zero + edges[np.convolve(wrapped, np.ones(5), "valid").argmax()] + (edges[1] - edges[0]) / 2)


def _read(times: np.ndarray, strengths: np.ndarray, beats: np.ndarray):
    """One part read against the line, the grid turned to the part's own tempo until it stands still: ``(x, piece,
    levels, cuts, zero, beat, at, late, weight, tight)``, the last the share of readings on the fit; or None."""
    times, strengths = np.asarray(times, float), np.asarray(strengths, float)
    if len(times) < POINTS * BLOCK_HITS:
        return None
    strong = strengths >= np.median(strengths)
    times, strengths = times[strong], strengths[strong]
    zero, beat = float(beats[0]), float(np.mean(np.diff(beats)))
    zero = _place(times, strengths, zero, beat)
    for _ in range(ROUNDS):
        read = _points(times, strengths, zero, beat)
        if read is None:
            return None
        x, y = read[:2]
        slope = _slope(x, y, np.zeros(len(x), int), NEAR_BEATS[1])
        cuts = _cuts(y - slope * x)
        piece = np.searchsorted(cuts, np.arange(len(x)), side="right")
        slope = _slope(x, y, piece, np.inf)
        cuts = _cuts(y - slope * x)
        piece = np.searchsorted(cuts, np.arange(len(x)), side="right")
        main = int(np.bincount(piece).argmax())
        zero, beat = zero + float(np.median((y - slope * x)[piece == main])), beat + slope
    read = _points(times, strengths, zero, beat)
    if read is None:
        return None
    x, y, at, late, weight = read
    if x[-1] - x[0] < COVER * len(beats):
        return None
    cuts = _cuts(y)
    piece = np.searchsorted(cuts, np.arange(len(x)), side="right")
    levels = np.array([np.median(y[piece == p]) for p in range(len(cuts) + 1)])
    if (np.abs(y - levels[piece]) <= HELD_S).sum() < HELD_SHARE * len(x):
        return None
    turns = (x[:-1] + x[1:])[[c - 1 for c in cuts]] / 2 if cuts else []
    tight = float((np.abs(late - levels[np.searchsorted(turns, at)]) <= TIGHT_READING_S).mean())
    return x, piece, levels, cuts, zero, beat, at, late, weight, tight


def _slope(x: np.ndarray, y: np.ndarray, piece: np.ndarray, most: float) -> float:
    """The median slope between points of one stretch that lie between ``NEAR_BEATS[0]`` and ``most`` beats apart."""
    a, b = np.triu_indices(len(x), 1)
    use = (piece[a] == piece[b]) & (x[b] - x[a] >= NEAR_BEATS[0]) & (x[b] - x[a] <= most)
    return float(np.median((y[b] - y[a])[use] / (x[b] - x[a])[use])) if use.any() else 0.0


def _cuts(level: np.ndarray, first: int = 0) -> list[int]:
    """The points a new level starts at: the split that leaves the least around two medians, taken where it is a step and
    explains much of the spread, and again on each side."""
    n = len(level)
    if n < 2 * PIECE:
        return []

    def spread(v: np.ndarray) -> float:
        return float(np.abs(v - np.median(v)).sum())

    at = min(range(PIECE, n - PIECE + 1), key=lambda i: spread(level[:i]) + spread(level[i:]))
    step = abs(float(np.median(level[at:]) - np.median(level[:at])))
    if step < STEP_S or spread(level[:at]) + spread(level[at:]) > 0.6 * spread(level):
        return []
    return [*_cuts(level[:at], first), first + at, *_cuts(level[at:], first + at)]


def fitted(parts: list[tuple[np.ndarray, np.ndarray]], beats: np.ndarray) -> tuple[np.ndarray, Cuts | None] | None:
    """``(beats, cuts)``: ``beats`` (a straight line's beat times, s) at the tempo the attacks of ``parts``
    (``(times, strengths)`` of each, the kick first) keep, and the steps of its cuts as a nudge; None where no part says,
    or the one taken says the line is right. The kick is what a grid is laid on: where it can be read it alone is taken,
    so a layer that comes early or late over a steady kick never moves the kick."""
    beats = np.asarray(beats, float)
    if len(beats) < 2 * POINTS * BLOCK_BEATS:
        return None
    first = float(np.mean(np.diff(beats)))
    best = _read(*parts[0], beats) if parts else None
    if best is None:
        reads = [read for times, strengths in parts[1:] if (read := _read(times, strengths, beats)) is not None]
        if not reads:
            return None
        best = max(reads, key=lambda read: read[-1])     # the part whose readings hold their place best
    x, piece, levels, cuts, zero, beat, at, late, weight, _ = best
    change = abs(beat / first - 1.0)
    if change >= MOST or (change <= LEAST and not cuts):
        return None
    main = int(np.bincount(piece).argmax())              # the line keeps its place under its longest stretch
    spans = [x[piece == p] for p in range(len(cuts) + 1)]
    middle = (zero + beat * float(np.mean(spans[main])) - beats[0]) / first
    line = beats + (beat - first) * (np.arange(len(beats)) - middle)
    if not cuts:
        return line, None
    when, moved = [-1e9], [(levels[0] - levels[main]) / beat]
    for p in range(len(cuts)):
        turn = _turn(at, late, weight, spans[p][-1], spans[p + 1][0], levels[p], levels[p + 1])
        when += [zero + (turn - 1.0) * beat + levels[p], zero + turn * beat + levels[p]]
        moved += [(levels[p] - levels[main]) / beat, (levels[p + 1] - levels[main]) / beat]
    return line, (np.array([*when, 1e9]), np.array([*moved, moved[-1]]))


def _turn(at: np.ndarray, late: np.ndarray, weight: np.ndarray, last: float, first: float, before: float,
          after: float) -> float:
    """The beat from ``last`` to ``first`` at which the readings go over from one level to the other: the one that leaves
    the least of them on the wrong side."""
    use = (at >= last - BLOCK_BEATS) & (at <= first + BLOCK_BEATS)
    at, late, weight = at[use], late[use], weight[use]
    tries = np.arange(np.floor(last - BLOCK_BEATS / 2), np.ceil(first + BLOCK_BEATS / 2) + 1)
    wrong = [float((weight * np.minimum(np.abs(late - np.where(at < t, before, after)), abs(after - before))).sum())
             for t in tries]
    best = np.flatnonzero(np.asarray(wrong) <= min(wrong) + 1e-9)
    return float(tries[best[len(best) // 2]])
