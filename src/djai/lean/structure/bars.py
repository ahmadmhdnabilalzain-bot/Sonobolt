"""Bar arithmetic: where a time falls on the grid and which bar a first word starts."""
from __future__ import annotations

import numpy as np

PICKUP_BEATS = 0.5        # pickup window before a downbeat


def _beat(bars: np.ndarray, k: int, bpb: int) -> float:
    if 0 <= k < len(bars) - 1:
        return float(bars[k + 1] - bars[k]) / bpb
    return float(np.median(np.diff(bars))) / bpb


def bar_position(t: float, bars: np.ndarray, bpb: int) -> tuple[int, float]:
    """(bar index whose downbeat is at/before t, beats after that downbeat)."""
    k = int(np.searchsorted(bars, t, side="right")) - 1
    if k < 0:
        return -1, (t - bars[0]) / _beat(bars, 0, bpb)
    return k, (t - bars[k]) / _beat(bars, k, bpb)


def snap_start(t: float, bars: np.ndarray, bpb: int, phase: int | None = None,
               pickup_beats: float = PICKUP_BEATS) -> dict:
    """Section start bar for a first word at ``t`` (see module doc)."""
    k, beats = bar_position(t, bars, bpb)
    last = len(bars) - 2
    if k < 0:
        b0 = -beats
        return {"bar": 0, "pickup": b0 <= pickup_beats, "beat": 1 + beats, "rule": "before_grid",
                "confident": b0 <= pickup_beats}
    if beats < 1.0 or k >= last:
        return {"bar": min(k, last), "pickup": False, "beat": 1 + beats, "rule": "beat1", "confident": True}
    before = bpb - beats
    if before <= pickup_beats:
        return {"bar": k + 1, "pickup": True, "beat": 1 - before, "rule": "pickup", "confident": True}
    # beats 2..(bpb - pickup): late entry (k) or long pickup (k + 1)
    choice = k if beats < bpb / 2 else k + 1
    rule = "nearest"
    if phase is not None:
        ok = [b for b in (k, k + 1) if (b - phase) % 4 == 0]
        if len(ok) == 1:
            choice, rule = ok[0], "phrase"
    return {"bar": choice, "pickup": choice == k + 1, "beat": 1 + beats if choice == k else 1 - before,
            "rule": rule, "confident": False}


def _bar_of_end(t: float, bars: np.ndarray) -> int:
    """Index of the first bar that starts after the word ending at ``t``."""
    return int(np.searchsorted(bars, t - 1e-6, side="right"))


def _phrase_end(start: int, last_word_end: float, bars: np.ndarray, limit: int) -> int:
    need = max(1, _bar_of_end(last_word_end, bars) - start)
    for unit in (8, 4):
        e = start + unit * int(np.ceil(need / unit))
        if e <= limit and e - start - need < unit / 2 + 2:
            return e
    return min(limit, start + need)
