"""``lean/quantise.py``: a wandering player is put on the grid, single hits are left as played (DJAI-649)."""

from __future__ import annotations

import numpy as np

from djai.lean import quantise
from test_lean_one_tempo import RATE, song

BPM, BEAT = 120.0, 0.5


def played(wander_s):
    at = 1.0 + np.arange(128) * BEAT + wander_s
    return song(at)[1]["drums"]


def test_a_slow_wander_is_read_and_answered_with_its_own_size():
    slow = 0.025 * np.sin(2 * np.pi * np.arange(128) / 64)
    seen = quantise.read(played(slow), RATE, BPM, 1.0)
    assert seen.p95_ms > 15 and seen.missed_bars
    move = quantise.wander(seen.late_ms, BPM) * BEAT
    assert np.abs(move[:124] - (slow - np.median(slow))[:124]).max() < 0.008
    assert np.abs(np.diff(quantise.wander(seen.late_ms, BPM))).max() <= quantise.MAX_STRETCH + 1e-9


def test_a_song_on_the_grid_is_within_reach_and_one_odd_hit_moves_nothing():
    odd = np.zeros(128)
    odd[40] = 0.03
    seen = quantise.read(played(odd), RATE, BPM, 1.0)
    assert seen.p95_ms < 6 and seen.missed_bars == (11,)
    assert np.abs(quantise.wander(seen.late_ms, BPM)).max() * BEAT < 0.004
