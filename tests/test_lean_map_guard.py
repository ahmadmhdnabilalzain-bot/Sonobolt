"""``lean/map_guard.py``: a later step of the build may not lay bars beside what is played (DJAI-538)."""

from __future__ import annotations

import numpy as np
import pytest
from scipy.signal import butter, sosfiltfilt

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
    assert kept and 4 * bars[0] - 3 <= kept[0] <= 4 * bars[0]          # read from every beat, not only bar lines
    for bar in bars:
        assert np.abs(kept_map[4 * bar : 4 * bar + 4] - BEATS[4 * bar : 4 * bar + 4]).max() < 0.005
    assert np.all(np.diff(kept_map) > 0)


def test_a_stretch_that_starts_between_bar_lines_is_kept_from_where_it_starts():
    moved = BEATS.copy()
    moved[41:55] += 0.25 * BEAT
    kept_map, kept = guard(BEATS, moved)
    assert kept and kept[0] <= 41
    assert np.abs(kept_map[41:55] - BEATS[41:55]).max() < 0.005


def test_a_section_the_tracker_sits_beside_is_moved_onto_the_hits():
    moved = BEATS.copy()
    moved[40:72] += 0.035          # eight bars laid 35 ms late: too little for the followed map to be kept instead
    _, stems = song(DRUMS)
    low = sosfiltfilt(butter(4, 800, "low", fs=RATE, output="sos"), stems["drums"], axis=0).astype(np.float32)
    both = {**stems, "bass": low}          # a second witness hears the same hits, without the hats
    out = map_guard.centre_sections(both, RATE, moved, BEAT)
    assert np.abs(out[44:68] - BEATS[44:68]).max() < 0.010
    assert np.abs(out[:32] - BEATS[:32]).max() < 0.005
    assert np.abs(map_guard.centre_sections(both, RATE, BEATS, BEAT) - BEATS).max() < 0.001


def test_a_half_beat_is_left_to_the_edit_step_that_comes_after_the_map():
    moved = BEATS.copy()
    moved[60:] += 0.5 * BEAT          # an extra half beat after a break: it reads off until the edit cuts it out
    kept_map, kept = guard(BEATS, moved)
    assert np.abs(kept_map[62:] - moved[62:]).max() < 0.005
    assert all(at < 60 for at in kept)


def test_a_step_that_puts_bars_right_is_left_alone():
    wrong = as_a_slide_would()
    kept_map, kept = guard(wrong, BEATS)
    assert kept == [] and np.array_equal(kept_map, BEATS)
