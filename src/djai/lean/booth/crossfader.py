"""One crossfader between two plays (DJ wish list 17): written as one line, played as the two plays' ``level`` moves.

    "crossfader": [{"a": "one", "b": "two", "points": [[5, 0], [5.125, 1], [5.25, 0]], "curve": "cut"}]

``a`` and ``b`` are play ids. ``points``: ``[mix bar, side]``, side 0 = only ``a`` is heard, 1 = only ``b``. ``curve``:

* ``cut`` (default, the scratch crossfader): a point holds until the next one; anything between 0 and 1 is both, in full.
* ``blend``: the side moves in a straight line between points, at equal power.

Before the first point the first side counts, after the last the last one: the two plays stay on the crossfader for as long
as they play, and take no ``level`` moves of their own (their parts and EQ still move). ``expand`` turns the line into
``level`` moves before anything reads the score, so the renderer and every check see the same thing.
"""
from __future__ import annotations

import math

CURVES = ("cut", "blend")
SILENT = -60.0              # the booth's "off"
STEPS = 16                  # points a blend is drawn with between two written ones


def _entries(score: dict) -> list:
    got = score.get("crossfader") or []
    return got if isinstance(got, list) else [got]


def _number(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def problems(score: dict) -> list[str]:
    """Why the crossfader lines of ``score`` cannot be played; empty when they can."""
    plays = {p.get("id"): p for p in score.get("plays") or [] if isinstance(p, dict)}
    bad, taken = [], set()
    for k, line in enumerate(_entries(score), 1):
        name = f"crossfader {k}"
        if not isinstance(line, dict) or set(line) - {"a", "b", "points", "curve", "why"}:
            bad.append(f"{name}: takes a, b, points and curve")
            continue
        a, b, points = line.get("a"), line.get("b"), line.get("points")
        if a == b or a not in plays or b not in plays:
            bad.append(f"{name}: a and b are the ids of two different plays")
        for play in (a, b):
            if play in taken:
                bad.append(f"{name}: play {play} is on another crossfader line already")
            elif play in plays and "level" in (plays[play].get("moves") or {}):
                bad.append(f"{name}: play {play} has level moves of its own; the crossfader is its level")
        taken |= {a, b}
        if line.get("curve", "cut") not in CURVES:
            bad.append(f"{name}: curve is {' or '.join(CURVES)}")
        if (not isinstance(points, list) or not points
                or not all(isinstance(p, (list, tuple)) and len(p) == 2 and all(map(_number, p)) for p in points)
                or not all(0 <= side <= 1 for _, side in points)
                or not all(x[0] < y[0] for x, y in zip(points, points[1:]))):
            bad.append(f"{name}: points are [[bar, side 0 to 1], ...] with rising bars")
    return bad


def _db(gain: float) -> float:
    return round(20 * math.log10(gain), 3) if gain > 10 ** (SILENT / 20) else SILENT


def _gains(side: float, curve: str) -> tuple[float, float]:
    if curve == "cut":
        return _db(0.0 if side >= 1 else 1.0), _db(0.0 if side <= 0 else 1.0)
    return _db(math.cos(side * math.pi / 2)), _db(math.sin(side * math.pi / 2))


def _moves(points: list, curve: str) -> tuple[list, list]:
    """The level moves of ``a`` and of ``b``."""
    lines: tuple[list, list] = ([], [])
    for k, (bar, side) in enumerate(points):
        now = _gains(side, curve)
        for i, line in enumerate(lines):
            if curve == "cut" and line and line[-1][1] != now[i]:
                line.append([bar, line[-1][1]])                 # held up to here, then the flip
            if not line or curve == "blend" or line[-1][1] != now[i]:
                line.append([bar, now[i]])
        if curve == "blend" and k + 1 < len(points):
            to_bar, to_side = points[k + 1]
            for n in range(1, STEPS):
                between = _gains(side + (to_side - side) * n / STEPS, curve)
                for i, line in enumerate(lines):
                    line.append([bar + (to_bar - bar) * n / STEPS, between[i]])
    return lines


def expand(score: dict) -> dict:
    """``score`` with its crossfader lines written into the plays' level moves; the same score when it has none.
    ``ValueError`` with every problem when a line cannot be played."""
    if not score.get("crossfader"):
        return score
    bad = problems(score)
    if bad:
        raise ValueError("; ".join(bad))
    levels = {}
    for line in _entries(score):
        for play, moves in zip((line["a"], line["b"]), _moves(line["points"], line.get("curve", "cut"))):
            levels[play] = moves
    plays = [{**p, "moves": {**(p.get("moves") or {}), "level": levels[p["id"]]}} if p.get("id") in levels else p
             for p in score["plays"]]
    return {**{k: v for k, v in score.items() if k != "crossfader"}, "plays": plays}
