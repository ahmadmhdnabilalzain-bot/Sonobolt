"""What of the song's old drums is left in a take, read as the check reads it, and where a clean repeat of it stands.

The reading is ``checks._leak`` and the grading is the check's own ``old_drums`` and ``old_drums_quiet`` rows, so that what
is offered here is not refused there. One difference: the check reads the take as it was rendered into the remix, with its
strip and under the other parts; here the take stands alone, at the song's own tempo."""
from __future__ import annotations

import math
from types import SimpleNamespace

import numpy as np

from . import checks

READ_BARS = 4                    # a shorter take is laid end to end up to this, so the check's reading has its 8 hits
NOT_READ = "not read"


def _graded(found: tuple | None, quiet: bool) -> str | None:
    """The check's own verdict on one reading."""
    if found is None:
        return None
    share, under, late, hits = found
    one = SimpleNamespace(_takes={("left", quiet): [(share, under, 1, {"name": "take"}, {}, late, hits)]}, takes=[], score={},
                          tracks=lambda wanted: [], material=None)
    return (checks._old_drums_quiet if quiet else checks._old_drums)(one).state


def measure(take: np.ndarray, drums: np.ndarray, rate: int, bpm: float) -> dict:
    """``{"state": "ok" | "unsure" | "fault" | "not read", "share", "quiet_share", "under_db", "hits_per_bar"}`` of a mono
    take against the song's drum part at the same place. ``hits_per_bar``: old hits that stand in it, 0 where it is "ok"."""
    full, quiet = (checks._leak(take, drums, take, rate, only) for only in (False, True))
    states = [s for s in (_graded(full, False), _graded(quiet, True)) if s]
    if states:
        state = next((s for s in (checks.FAULT, checks.UNSURE) if s in states), checks.OK)
    else:
        state = NOT_READ if len(checks._strikes(drums, rate)) else checks.OK          # no strike there: nothing to be left
    found = full or quiet
    bars = len(take) / rate * bpm / 240.0
    return {"state": state, "share": None if full is None else round(full[0], 4),
            "quiet_share": None if quiet is None else round(quiet[0], 4), "under_db": None if found is None else round(found[1], 1),
            "hits_per_bar": 0 if state == checks.OK else None if found is None else round(len(found[3]) / bars, 1)}


def take_drums(material, part: str, a: float, b: float) -> dict:
    """``measure`` of song bars ``a`` to ``b`` of a part."""
    if "drums" not in material.parts:
        return {"state": NOT_READ, "share": None, "quiet_share": None, "under_db": None, "hits_per_bar": None}
    x, d = (material.take(p, a, b, material.bpm).mean(axis=1) for p in (part, "drums"))
    times = max(1, math.ceil(READ_BARS / (b - a) - 1e-9))
    return measure(np.tile(x, times), np.tile(d, times), material.rate, material.bpm)


def repeats(material, a: float, b: float) -> list[tuple[float, float]]:
    """Other places of the song that hold what bars ``a`` to ``b`` hold: the same sung line, the same pass of the hook's
    figure, or bars that sound alike."""
    starts: list[float] = []
    for line in material.lyrics["lines"]:
        mine = next((x for x, y in line["places"] if x - 0.5 <= a < y), None)
        if mine is not None:
            starts += [x + a - mine for x, _ in line["places"]]
    figure = material.figure or {}
    mine = next((w for w in figure.get("where", []) if w <= a < w + figure["bars"]), None)
    if mine is not None:
        starts += [w + a - mine for w in figure["where"]]
    group = dict(material.bar_groups)
    bars = range(math.floor(a), math.ceil(b - 1e-9))
    for k in group:
        away = k - bars.start
        if all(j in group and group.get(j + away) == group[j] for j in bars):
            starts.append(a + away)
    size, found = b - a, []
    for x in sorted({round(x, 3) for x in starts}):
        if abs(x - a) > 0.25 and x >= 1 and x + size <= material.bars + 1 + 1e-9:
            found.append((x, round(x + size, 3)))
    return found


def clean_take(material, part: str, a: float, b: float) -> tuple[float, float] | None:
    """``(a, b)`` itself where its old drums are under the check's limit, else the cleanest repeat of it that is, else None:
    then no recording of it is to be offered."""
    if take_drums(material, part, a, b)["state"] == checks.OK:
        return a, b
    clean = [(got["share"] or 0.0, span) for span in repeats(material, a, b)
             if (got := take_drums(material, part, *span))["state"] == checks.OK]
    return min(clean)[1] if clean else None
