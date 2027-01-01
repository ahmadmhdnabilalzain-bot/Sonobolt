"""The smooth map: the player's slow course, read from the hits of the straight-line build (DJAI-538, 662)."""
from __future__ import annotations

import numpy as np

from djai.lean import smooth_map

HZ, BPM, BEATS = 200.0, 120.0, 400


def hits(late_beats):
    """An onset curve with a hit on every beat, ``late_beats`` off the grid, and a weaker one between."""
    k = np.arange(BEATS)
    curve = np.zeros(int((BEATS + 4) * 0.5 * HZ))
    for place, strength in ((k + late_beats(k), 1.0), (k + 0.5 + late_beats(k), 0.4)):
        at = np.round((1.0 + 0.5 * place) * HZ).astype(int)
        for d, w in ((-1, 0.5), (0, 1.0), (1, 0.5)):
            curve[at + d] += strength * w
    return curve


def test_a_slow_drift_is_read():
    drift = lambda k: 0.1 * np.sin(2 * np.pi * k / 400)                       # 50 ms each way, over the song
    late = smooth_map.course(hits(drift), HZ, 1.0, BPM, BEATS)
    want = drift(np.arange(BEATS))
    off = late - (want - np.median(want))
    assert np.abs(off - np.median(off))[32:-32].max() * 500 < 10
    assert np.abs(np.diff(late)).max() <= smooth_map.SLOW_STRETCH + 1e-9


def test_a_steady_song_is_left_on_the_line_and_a_short_bend_is_not_followed():
    assert np.abs(smooth_map.course(hits(lambda k: 0.0 * k), HZ, 1.0, BPM, BEATS)).max() * 500 < 4
    bend = smooth_map.course(hits(lambda k: np.where((k >= 200) & (k < 203), 0.2, 0.0)), HZ, 1.0, BPM, BEATS)
    assert np.abs(bend).max() * 500 < 10
    assert not smooth_map.course(np.zeros(1000), HZ, 1.0, BPM, 40).any()


def test_one_bar_is_mended_by_ramps_no_steeper_than_the_curve():
    move = np.zeros(64)
    move[20:24], move[40] = 0.06, -0.03
    out = smooth_map.eased(move)
    assert np.allclose(out[20:24], 0.06) and np.isclose(out[40], -0.03)
    assert np.abs(np.diff(out)).max() <= smooth_map.SLOW_STRETCH + 1e-9 and out[0] == 0 and out[-1] == 0


def test_a_step_that_stays_gives_two_straight_stretches_and_a_short_bend_gives_one():
    step = smooth_map.stretches(hits(lambda k: np.where(k >= 200, 0.08, 0.0)), HZ, 1.0, BPM, BEATS)
    assert np.abs(np.diff(step)).max() <= smooth_map.SLOW_STRETCH + 1e-9
    assert np.abs(step[:176] - step[0]).max() < 0.01 and np.abs(step[232:] - step[-1]).max() < 0.01
    assert abs((step[-1] - step[0]) - 0.08) < 0.01
    assert not smooth_map.stretches(hits(lambda k: np.where((k >= 200) & (k < 208), 0.08, 0.0)), HZ, 1.0, BPM, BEATS).any()
    assert not smooth_map.stretches(hits(lambda k: 0.0 * k), HZ, 1.0, BPM, BEATS).any()


def test_the_offsets_of_stretches_are_taken_out_slowly_and_the_usual_one_stays():
    late = smooth_map.trim([1, 9, 17, 25, 33], [2.0, 2.0, 10.0, 2.0, 2.0], 16, 120.0, 4 * 48)
    assert np.isclose(late.max(), 8 * 120 / 60000) and late[0] == 0 and late[-1] == 0
    assert np.abs(np.diff(late)).max() <= smooth_map.SLOW_STRETCH + 1e-9
    assert not smooth_map.trim([1], [9.0], 16, 120.0, 64).any()
