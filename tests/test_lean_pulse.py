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


def test_a_tracker_under_two_percent_off_does_not_count_as_agreeing():
    assert not pulse.same_tempo(159.0, 80.9) and pulse.same_tempo(161.5, 80.9) and pulse.same_tempo(80.9, 80.9)
    _, stems = made(82.0)
    near = 1.0 + np.arange(176) * 60.0 / (82.0 * 2 * 0.983)
    assert bar_mend.steadied(stems, RATE, near, near[::4])[2]["used"]


def test_a_tracker_that_agrees_is_left_alone():
    at, stems = made(100.0)
    beats, _, told = bar_mend.steadied(stems, RATE, at, at[::4])
    assert not told["used"] and np.array_equal(beats, at)


@pytest.mark.parametrize("line, followed, wins", [
    ((0, 1, 8.0), (0, 2, 32.0), True),        # far steadier on a plain grid, one bar more unconfirmed
    ((0, 1, 8.0), (0, 0, 32.0), True),
    ((2, 0, 6.0), (0, 0, 30.0), True),        # a bar or two off, mended afterwards or named
    ((9, 0, 6.0), (0, 0, 30.0), False),       # the line has lost the place
    ((0, 0, 30.0), (0, 0, 6.0), False),
    ((0, 3, 9.0), (0, 1, 8.0), False),        # alike in drift: the readings decide
])
def test_on_a_steady_song_the_smaller_drift_decides_first(monkeypatch, line, followed, wins):
    class Built:
        def __init__(self, off, unsure, drift):
            self.drift = drift
            self.report = {"max_speed_change_pct": 1.0, "bar_check": {"off": [0] * off, "disputed": [0] * unsure, "not_judged": []}}

    monkeypatch.setattr(bar_mend, "_drift", lambda built: built.drift)
    assert bar_mend._plainer(Built(*line), Built(*followed)) is wins


def test_a_bar_that_runs_far_beside_the_usual_beat_is_named():
    source = np.arange(64) * 0.5
    source[21:] += 0.1                  # one beat 20 % long, in bar 6
    assert bar_mend.fast_bars(source.tolist()) == [6]
    assert bar_mend.fast_bars((np.arange(64) * 0.5).tolist()) == []


def test_a_grid_starts_its_bars_on_the_beat_the_tracker_calls_one():
    beats = np.arange(0.2, 60.0, 0.5)
    drums = np.zeros((60 * RATE, 2), np.float32)
    for t in beats[::4]:                       # the low hits alone would say: the first grid beat
        at = int(t * RATE)
        drums[at : at + 400] = np.sin(2 * np.pi * 60 * np.arange(400) / RATE)[:, None]
    assert pulse.named_one(beats, beats[2::4] + 0.03) == 2
    _, downs = pulse.grid(drums, RATE, 120.0, downbeats_s=beats[2::4])
    assert round((downs[0] - beats[0]) / 0.5) % 4 == 2
    assert pulse.named_one(beats, beats[2::4][:3]) is None             # too few to say
    assert pulse.named_one(beats, beats[2::4] + 0.25) is None          # half a beat off every grid beat
    assert pulse.named_one(beats, None) is None
