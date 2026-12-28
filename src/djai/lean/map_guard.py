"""A step of the one-tempo build may move the time map only where what is played bears it out (DJAI-538).

The build first follows the tracker and the drums, then may lay a straight line, follow a slide or take out drift. Each of
those reads the drums' pattern alone and can lay whole bars beside what was followed well. Here the source's own attacks
and tracked beats are carried through both maps and read per four beats as ``bar_check`` reads a finished file: where the
later map puts them off and the first had them in place, the first map is kept. Nothing is rendered for this.
"""
from __future__ import annotations

import numpy as np

from .bar_check import BEATS, bar_lags, tracked_lags, verdict, witnesses

EASE_BEATS = 2          # beats either side over which the kept map is eased back into the later one
SAME_BEATS = 0.05       # the two maps lie this close beside a kept stretch: the difference is carried into it


def _states(heard: dict, tracked: np.ndarray, beat_t: np.ndarray, phase: int, beat_s: float) -> list[str]:
    """``bar_check`` states of every four beats from beat ``phase`` of the map."""
    index = np.arange(len(beat_t), dtype=float) - phase
    bars = (len(beat_t) - phase) // BEATS
    lags = {name: bar_lags(np.interp(t, beat_t, index) * beat_s, s, 0.0, beat_s, bars) for name, (t, s) in heard.items()}
    lags["tracker"] = tracked_lags(np.interp(tracked, beat_t, index) * beat_s, 0.0, beat_s, bars)
    return [verdict({n: v[i] for n, v in lags.items() if v[i] is not None})["state"] for i in range(bars)]


def keep_where_played(parts: dict[str, np.ndarray], rate: int, tracked: np.ndarray, followed: np.ndarray,
                      moved: np.ndarray, beat_s: float) -> tuple[np.ndarray, list[int]]:
    """``(the map to render, the beats at which a kept stretch starts)``. ``followed``: source time of every output beat
    after tracker and drums were followed; ``moved``: the same after the later steps; ``beat_s``: the output's beat."""
    heard = witnesses(parts, rate)
    before = _states(heard, tracked, followed, 0, beat_s)
    after = _states(heard, tracked, moved, 0, beat_s)
    kept = np.zeros(len(moved), bool)
    for bar, (was, is_) in enumerate(zip(before, after)):
        if was == "ok" and is_ == "off":
            kept[BEATS * bar : BEATS * (bar + 1)] = True
    if not kept.any():
        return moved, []
    edges = np.flatnonzero(np.diff(np.r_[False, kept, False].astype(int)))
    base = followed.copy()
    weight = kept.astype(float)
    ramp = np.linspace(1.0, 0.0, EASE_BEATS + 2)[1:-1]
    for a, b in zip(edges[::2], edges[1::2]):
        beside = [i for i in (a - 1, b) if 0 <= i < len(moved)]
        apart = [moved[i] - followed[i] for i in beside
                 if abs(moved[i] - followed[i]) < SAME_BEATS * beat_s]
        if apart:
            base[max(a - EASE_BEATS, 0) : b + EASE_BEATS] = followed[max(a - EASE_BEATS, 0) : b + EASE_BEATS] + np.mean(apart)
        for k, w in enumerate(ramp):
            for i in (a - 1 - k, b + k):
                if 0 <= i < len(weight):
                    weight[i] = max(weight[i], w)
    out = weight * base + (1 - weight) * moved
    return np.maximum.accumulate(out + np.arange(len(out)) * 1e-9), [int(a) for a in edges[::2]]
