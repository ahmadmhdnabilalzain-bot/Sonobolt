"""``lean/pulse.py``: the tempo read from the drums alone, and what the build does with it (DJAI-538)."""

from __future__ import annotations

import numpy as np
import pytest

from djai.lean import bar_mend, pulse
from test_lean_one_tempo import RATE, song


def made(bpm, beats=160):
    at = 1.0 + np.arange(beats) * 60.0 / bpm
    return at, song(at)[1]


@pytest.mark.parametrize("bpm", [82.0, 104.3, 125.0])
def test_a_steady_song_reads_its_own_tempo_or_its_half_or_double(bpm):
    _, stems = made(bpm)
    found = pulse.read(stems["drums"], RATE)
    assert found.clear and pulse.same_tempo(found.bpm, bpm, 0.005)
    assert pulse.score_at(stems["drums"], RATE, bpm) > 3 * pulse.score_at(stems["drums"], RATE, bpm * 1.1)


def test_a_tracker_counting_something_else_is_replaced_by_the_pulse():
    at, stems = made(82.0)
    wrong = 1.0 + np.arange(176) * 60.0 / 90.0
    beats, downs, told = bar_mend.steadied(stems, RATE, wrong, wrong[::4])
    assert told["used"] and pulse.same_tempo(60.0 / np.median(np.diff(beats)), 82.0, 0.005)
    hit = np.abs(beats[4:40, None] - at[None, :]).min(axis=1)
    assert np.median(hit) < 0.02 and len(downs) >= len(beats) // 4


def test_a_tracker_that_agrees_is_left_alone():
    at, stems = made(100.0)
    beats, _, told = bar_mend.steadied(stems, RATE, at, at[::4])
    assert not told["used"] and np.array_equal(beats, at)
