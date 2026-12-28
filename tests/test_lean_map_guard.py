"""``lean/map_guard.py``: a later step of the build may not lay bars beside what is played (DJAI-538)."""

from __future__ import annotations

import numpy as np
import pytest

from djai.lean import map_guard
from test_lean_one_tempo import RATE, song

BEAT = 0.5
DRUMS = 1.0 + np.arange(128) * BEAT       # drums on an exact 120 BPM grid from 1 s
BEATS = 1.0 + np.arange(-8, 136) * BEAT   # the followed map: right, and like a real one it runs past both ends


def guard(followed, moved):
    _, stems = song(DRUMS)
    return map_guard.keep_where_played(stems, RATE, DRUMS, followed, moved, BEAT)


def as_a_slide_would():
    """Bars 9-12 laid a quarter beat late, as following a slide that was not there."""
    moved = BEATS.copy()
    moved[40:56] += 0.25 * BEAT
    return moved


def as_a_straight_line_would():
    """An intro laid off by a lead that runs out over its first eight bars."""
    moved = BEATS.copy()
    moved[:40] += 0.3 * BEAT
    return moved


@pytest.mark.parametrize("step, bars", [(as_a_slide_would, range(10, 14)), (as_a_straight_line_would, range(2, 10))])
def test_the_followed_map_is_kept_where_a_step_leaves_what_is_played(step, bars):
    kept_map, kept = guard(BEATS, step())
    assert kept and kept[0] == 4 * bars[0]
    for bar in bars:
        assert np.abs(kept_map[4 * bar : 4 * bar + 4] - BEATS[4 * bar : 4 * bar + 4]).max() < 0.005
    assert np.all(np.diff(kept_map) > 0)


def test_a_step_that_puts_bars_right_is_left_alone():
    wrong = as_a_slide_would()
    kept_map, kept = guard(wrong, BEATS)
    assert kept == [] and np.array_equal(kept_map, BEATS)
