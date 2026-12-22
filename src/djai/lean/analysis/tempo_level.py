"""Which of the tracker's pulse levels is the beat (6/8 counted at 1.5 or 3 times its tempo; the 160-180 band).

``choose(beats, downbeats, env, env_t0, env_step)`` is pure: tracker times in seconds and an onset envelope of the
song (value ``i`` at ``env_t0 + i * env_step`` seconds) go in, a :class:`Level` comes out. Nothing is read or written.

Compound meter (6/8, 12/8): the beat is the dotted quarter, three eighths, and a tracker may count the eighths (a
72 BPM song at 216, which ``grid.build_grid`` then halves to 108). This is recognised only when the tracked tempo is
165 or more, its downbeats are 3 or 6 of its beats apart, and the onsets, folded on six of its beats, are accented
every three and much less every two. The beats are then taken every three eighths, counted through the tracked
beats, so a tracker that skips beats or drifts is followed. A tracker that counts the quarters of a 6/8 (1.5 times
the tempo from the start) is left as it is: no such tracking was at hand to tune a rule on, and real 3/4 guitar
playing came close to passing the same accent test at that level.

160 to 180 BPM: whether the full or the half count is shown is an open product decision. Nothing is changed there;
both are returned and the certainty is ``"open"``.

Not done: a tracker that counts half or double of the tempo in 4/4 or 3/4. The onsets measured so far do not tell
that apart from a slow song with busy off-beats, so such a tempo is only marked ``"unsure"`` at the ends of the range.

The certainty is a label for which rule answered, not a probability.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

EIGHTHS_FROM = 165.0        # a tracked tempo from here up may be the eighths of a compound meter
UNIT_WINDOW_S = 0.035       # an onset this close to an eighth belongs to it
COMPOUND_ACCENT = 0.30      # accent every 3 eighths, above the rest, as a share of the mean onset strength
COMPOUND_OVER_SIMPLE = 1.5  # ... and this many times the accent every 2 eighths
DOTTED_RANGE = (45.0, 130.0)
OPEN_BAND = (155.0, 185.0)  # 160-180 BPM, with room for a tracker's frame-quantised median
USUAL_RANGE = (80.0, 150.0)
FULL_COUNT_MAX = 160.0      # up to here a short bar is no reason to count every other beat


@dataclass(frozen=True)
class Level:
    factor: float                 # chosen tempo / tracked tempo (1 or 1/3)
    bpm: float
    beats: np.ndarray             # the tracker's own when factor is 1
    downbeats: np.ndarray
    min_bar_s: float              # for ``grid.build_grid``: its default 1.5 s halves 3/4 from 120 BPM
    certainty: str                # "evidence" | "open" | "unsure" | "tracked"
    levels: tuple[float, ...]     # tempi a person may choose between, the chosen one first
    evidence: dict = field(default_factory=dict)


def _bar_length(beats: np.ndarray, downbeats: np.ndarray) -> int:
    """The most common number of tracked beats from one downbeat to the next (2 to 7), 0 if none."""
    if len(downbeats) < 2:
        return 0
    at = np.searchsorted((beats[1:] + beats[:-1]) / 2, downbeats)
    spacing = np.diff(at)
    spacing = spacing[(spacing >= 2) & (spacing <= 7)]
    return int(np.bincount(spacing).argmax()) if len(spacing) else 0


def _count(beats: np.ndarray, unit: float) -> tuple[np.ndarray, np.ndarray]:
    """``(numbers, times)`` of every ``unit`` through the tracked beats."""
    steps = np.maximum(np.round(np.diff(beats) / unit), 1).astype(int)
    at = np.concatenate(([0], np.cumsum(steps)))
    n = np.arange(at[-1] + 1)
    return n, np.interp(n, at, beats)


def _strength(env: np.ndarray, t0: float, step: float, times: np.ndarray, window: float) -> np.ndarray:
    lo = np.clip(np.round((times - window - t0) / step).astype(int), 0, len(env) - 1)
    hi = np.clip(np.round((times + window - t0) / step).astype(int) + 1, 1, len(env))
    return np.array([env[a:max(b, a + 1)].max() for a, b in zip(lo, hi)])


def _accents(strength: np.ndarray) -> tuple[float, float, int]:
    """``(every three, every two, phase of the three)`` over a cycle of six: how far the accented positions lie
    above the others, as a share of the mean."""
    fold = np.array([np.median(strength[i::6]) for i in range(6)])
    mean = float(fold.mean())
    if mean <= 0:
        return 0.0, 0.0, 0
    fold = fold / mean
    three = [fold[i::3].mean() - (6 - fold[i::3].sum()) / 4 for i in range(3)]
    two = [abs(fold[0::2].mean() - fold[1::2].mean())]
    phase = int(np.argmax(three))
    return float(three[phase]), float(max(two)), phase


def _compound(beats, downbeats, env, t0, step, tracked) -> tuple[np.ndarray, np.ndarray, dict] | None:
    """``(beats, downbeats, facts)`` when the tracker counted the eighths of a compound meter, else None."""
    if tracked < EIGHTHS_FROM or not DOTTED_RANGE[0] <= tracked / 3 <= DOTTED_RANGE[1]:
        return None
    unit = float(np.median(np.diff(beats)))
    _, times = _count(beats, unit)
    bar = _bar_length(times, downbeats)  # in eighths, so beats the tracker skipped do not shorten it
    if len(times) < 48 or bar not in (3, 6):
        return None
    three, two, phase = _accents(_strength(env, t0, step, times, min(UNIT_WINDOW_S, 0.3 * unit)))
    if three < COMPOUND_ACCENT or three < COMPOUND_OVER_SIMPLE * two:
        return None
    new = times[phase::3]
    down = np.zeros(0)
    if len(downbeats) and len(new) > 1:
        i = np.argmin(np.abs(new[None, :] - downbeats[:, None]), axis=1)
        i = i[np.abs(new[i] - downbeats) < 0.6 * unit]
        if len(i):  # a bar is two dotted beats: keep the downbeats of the parity most of them have
            down = new[np.unique(i[i % 2 == np.bincount(i % 2, minlength=2).argmax()])]
    facts = {"tracked_bpm": round(tracked, 2), "tracked_beats_per_bar": bar, "accent_every_3": round(three, 3),
             "accent_every_2": round(two, 3)}
    return new, down, facts


def min_bar_s(beats_per_bar: int) -> float:
    """``build_grid``'s shortest bar, so that it halves by tempo and not by the length of a three-beat bar."""
    return 3 * 60.0 / FULL_COUNT_MAX if beats_per_bar == 3 else 1.5


def choose(beats, downbeats, env, env_t0: float, env_step: float) -> Level:
    """The pulse level of one song. See the module docstring."""
    beats = np.asarray(beats, float)
    downbeats = np.asarray(downbeats, float)
    env = np.asarray(env, float)
    if len(beats) < 16:
        return Level(1.0, 0.0, beats, downbeats, 1.5, "unsure", (), {"reason": "too few beats"})
    tracked = 60.0 / float(np.median(np.diff(beats)))
    bar = _bar_length(beats, downbeats)
    if len(env) > 1:
        found = _compound(beats, downbeats, env, env_t0, env_step, tracked)
        if found:
            new, down, facts = found
            return Level(1 / 3, tracked / 3, new, down, 1.5, "evidence", (tracked / 3, tracked), facts)
    facts = {"tracked_bpm": round(tracked, 2), "tracked_beats_per_bar": bar}
    if OPEN_BAND[0] <= tracked <= OPEN_BAND[1]:
        certainty, levels = "open", (tracked, tracked / 2)
    elif tracked < USUAL_RANGE[0]:
        certainty, levels = "unsure", (tracked, 2 * tracked)
    elif tracked > USUAL_RANGE[1]:
        certainty, levels = "unsure", (tracked, tracked / 2)
    else:
        certainty, levels = "tracked", (tracked,)
    return Level(1.0, tracked, beats, downbeats, min_bar_s(bar), certainty, levels, facts)
