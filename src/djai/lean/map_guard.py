"""A step of the one-tempo build may move the time map only where what is played bears it out (DJAI-538).

The build first follows the tracker and the drums, then may lay a straight line, follow a slide or take out drift. Each of
those reads the drums' pattern alone and can lay whole bars beside what was followed well. Here the source's own attacks
and tracked beats are carried through both maps and read per four beats as ``bar_check`` reads a finished file: where the
later map puts them off and the first had them in place, the first map is kept; never where the later map put right
what the first had off. Where the
song's bar 1 will lie is not yet known, so the four beats are read from each of the four places. Nothing is rendered.
"""
from __future__ import annotations

import numpy as np

from .bar_check import AGREE_S, BEATS, bar_lags, tracked_lags, verdict, witnesses

EASE_BEATS = 2          # beats either side over which the kept map is eased back into the later one
BRIDGE_BEATS = 2 * BEATS  # kept stretches this close are one, where the followed map is not off between them
BRIDGE_BEATS = 2 * BEATS  # kept stretches this close are one, where the followed map is not off between them
BETTER = 0.5              # a first map off by less than this share of the later map's distance is the better of the two
HALF_BEATS = 0.35         # maps this far apart differ by a half beat or more: the edit steps after the map decide it
SAME_BEATS = 0.05       # the two maps lie this close beside a kept stretch: the difference is carried into it


def _states(heard: dict, tracked: np.ndarray, beat_t: np.ndarray, phase: int, beat_s: float) -> list[dict]:
    """``bar_check`` verdicts of every four beats from beat ``phase`` of the map."""
    index = np.arange(len(beat_t), dtype=float) - phase
    bars = (len(beat_t) - phase) // BEATS
    lags = {name: bar_lags(np.interp(t, beat_t, index) * beat_s, s, 0.0, beat_s, bars) for name, (t, s) in heard.items()}
    lags["tracker"] = tracked_lags(np.interp(tracked, beat_t, index) * beat_s, 0.0, beat_s, bars)
    return [verdict({n: v[i] for n, v in lags.items() if v[i] is not None}) for i in range(bars)]


SECTION_BEATS = 3 * BEATS     # a lag held this long, one way, is the tracker sitting beside the hits there
SECTION_S = (0.020, 0.100)    # less is left alone; more is not a tracker's offset


def _beat_lags(heard: dict, beat_t: np.ndarray, beat_s: float) -> np.ndarray:
    """Seconds the attacks sit after each beat of the map (nan where two witnesses do not agree), read from every beat."""
    total, count = np.zeros(len(beat_t)), np.zeros(len(beat_t))
    for phase in range(BEATS):
        index = np.arange(len(beat_t), dtype=float) - phase
        bars = (len(beat_t) - phase) // BEATS
        lags = [bar_lags(np.interp(t, beat_t, index) * beat_s, s, 0.0, beat_s, bars) for t, s in heard.values()]
        for bar in range(bars):
            seen = [v[bar] for v in lags if v[bar] is not None]
            agreed = [(a + b) / 2 for k, a in enumerate(seen) for b in seen[k + 1 :] if abs(a - b) <= AGREE_S]
            if agreed:
                span = slice(phase + BEATS * bar, phase + BEATS * (bar + 1))
                total[span] += float(np.median(agreed))
                count[span] += 1
    return np.where(count > 0, total / np.maximum(count, 1), np.nan)


def centre_sections(parts: dict[str, np.ndarray], rate: int, beat_t: np.ndarray, beat_s: float,
                    heard: dict | None = None) -> np.ndarray:
    """The map with each section that sits one way beside what is played moved onto it, by the section's median.
    ``heard``: ``witnesses(parts, rate)`` where the caller has it."""
    lag = _beat_lags(witnesses(parts, rate) if heard is None else heard, beat_t, beat_s)
    side = np.where(np.abs(np.nan_to_num(lag)) >= SECTION_S[0], np.sign(np.nan_to_num(lag)), 0)
    late = np.zeros(len(beat_t))
    edges = np.flatnonzero(np.diff(np.r_[0, side, 0]) != 0)
    for a, b in zip(edges, edges[1:]):
        if side[a] and b - a >= SECTION_BEATS:
            middle = float(np.median(lag[a:b]))
            if abs(middle) <= SECTION_S[1]:
                late[a:b] = middle / beat_s
    if not late.any():
        return beat_t
    ease = np.ones(2 * EASE_BEATS + 1) / (2 * EASE_BEATS + 1)
    j = np.arange(len(beat_t))
    moved = np.interp(j + np.convolve(late, ease, mode="same"), j, beat_t)
    return np.maximum.accumulate(moved + j * 1e-9)


def _centred(parts: dict[str, np.ndarray], rate: int, beat_t: np.ndarray, beat_s: float,
             starts: list[int], heard: dict) -> tuple[np.ndarray, list[int]]:
    """``centre_sections`` on what the kept stretches left, with the beat where it first moved added to ``starts``."""
    out = centre_sections(parts, rate, beat_t, beat_s, heard)
    changed = np.flatnonzero(np.abs(out - beat_t) > 0.001)
    return out, sorted({*starts, int(changed[0])}) if len(changed) else starts


def keep_where_played(parts: dict[str, np.ndarray], rate: int, tracked: np.ndarray, followed: np.ndarray,
                      moved: np.ndarray, beat_s: float,
                      half_beats: float = HALF_BEATS) -> tuple[np.ndarray, list[int]]:
    """``(the map to render, the beats at which a kept stretch starts)``. ``followed``: source time of every output beat
    after tracker and drums were followed; ``moved``: the same after the later steps; ``beat_s``: the output's beat."""
    heard = witnesses(parts, rate)
    kept, wrong_before, righted = (np.zeros(len(moved), bool) for _ in range(3))
    for phase in range(BEATS):
        before = _states(heard, tracked, followed, phase, beat_s)
        after = _states(heard, tracked, moved, phase, beat_s)
        for bar, (was, is_) in enumerate(zip(before, after)):
            span = slice(phase + BEATS * bar, phase + BEATS * (bar + 1))
            if abs(float(np.median(moved[span] - followed[span]))) >= half_beats * beat_s:
                righted[span] = True                  # not this step's to judge: left as it is
            elif is_["state"] == "off" and (was["state"] == "ok" or
                                          was["state"] == "off" and abs(was["off_ms"]) < BETTER * abs(is_["off_ms"])):
                kept[span] = True
            elif was["state"] == "off":
                wrong_before[span] = True
                righted[span] |= is_["state"] == "ok"          # here the later step is the one that is right
    kept &= ~righted
    if not kept.any():
        return _centred(parts, rate, moved, beat_s, [], heard)
    marked = np.flatnonzero(kept)
    for a, b in zip(marked, marked[1:]):
        if 1 < b - a <= BRIDGE_BEATS + 1 and not (wrong_before | righted)[a + 1 : b].any():
            kept[a + 1 : b] = True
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
    return _centred(parts, rate, np.maximum.accumulate(out + np.arange(len(out)) * 1e-9), beat_s, [int(a) for a in edges[::2]],
                    heard)
