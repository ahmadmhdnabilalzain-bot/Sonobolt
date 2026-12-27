"""Pulse-level choice on synthetic beats and onset envelopes."""
import numpy as np
import pytest

from djai.lean.analysis import tempo_level as T
from djai.lean.grid import build_grid

STEP = 0.001


def song(beat_s, accents, bar, n=240, keep=None, drift=0.0):
    """Tracked beats ``beat_s`` apart, an onset on each with the strengths of ``accents`` repeated, and a downbeat
    every ``bar`` beats. ``keep``: indices of the beats the tracker reports."""
    times = 0.5 + np.concatenate(([0.0], np.cumsum(beat_s * np.linspace(1, 1 + drift, n - 1))))
    env = np.zeros(int((times[-1] + 1) / STEP))
    for i, t in enumerate(times):
        env[int(round(t / STEP))] = accents[i % len(accents)]
    tracked = times if keep is None else times[keep]
    return tracked, times[::bar], env, 0.0, STEP


SIX_EIGHT = (6, 1, 1, 4, 1, 1)     # eighths: kick, two hats, snare, two hats
WALTZ_EIGHTHS = (6, 1, 3, 1, 3, 1)  # eighths of a 3/4 bar: accents every two


def test_six_eight_counted_in_eighths_becomes_the_dotted_beat():
    level = T.choose(*song(60 / 216, SIX_EIGHT, 6))
    assert level.certainty == "evidence"
    assert level.bpm == pytest.approx(72, abs=0.1)
    assert level.factor == pytest.approx(1 / 3)
    assert level.levels == pytest.approx((72, 216), abs=0.1)
    assert np.median(np.diff(level.beats)) == pytest.approx(60 / 72, abs=0.002)
    grid = build_grid(level.beats, level.downbeats, level.beats[-1] + 1, min_bar_s=level.min_bar_s)
    assert grid.bpm == pytest.approx(72, abs=0.1)


def test_skipped_beats_and_drift_are_followed():
    keep = np.setdiff1d(np.arange(240), np.arange(1, 240, 7))
    level = T.choose(*song(60 / 240, SIX_EIGHT, 6, keep=keep, drift=0.02))
    assert level.certainty == "evidence"
    steps = np.diff(level.beats)
    assert steps.min() > 0.7 and steps.max() < 0.8


def test_a_fast_waltz_counted_in_eighths_is_not_compound():
    level = T.choose(*song(60 / 252, WALTZ_EIGHTHS, 6))
    assert level.factor == 1.0
    assert level.certainty == "unsure"


def test_a_three_beat_bar_under_160_is_not_halved():
    beats, downbeats, env, t0, step = song(60 / 138, (3, 1, 1), 3)
    level = T.choose(beats, downbeats, env, t0, step)
    assert level.factor == 1.0 and level.certainty == "tracked"
    assert build_grid(beats, downbeats, beats[-1] + 1).bpm == pytest.approx(69, abs=0.1)     # the default rule
    assert build_grid(beats, downbeats, beats[-1] + 1, min_bar_s=level.min_bar_s).bpm == pytest.approx(138, abs=0.1)


@pytest.mark.parametrize("bpm,bar", [(160, 4), (170, 4), (180, 4), (174, 3)])
def test_160_to_180_is_left_open_with_both_counts(bpm, bar):
    level = T.choose(*song(60 / bpm, (4, 1, 3, 1), bar))
    assert level.certainty == "open" and level.factor == 1.0
    assert level.levels == pytest.approx((bpm, bpm / 2), abs=0.1)
    assert level.min_bar_s == (1.5 if bar == 4 else pytest.approx(1.125))


@pytest.mark.parametrize("bpm,certainty,other", [(70, "unsure", 140), (120, "tracked", None), (200, "unsure", 100)])
def test_a_tempo_at_the_ends_of_the_range_is_marked(bpm, certainty, other):
    level = T.choose(*song(60 / bpm, (4, 1, 3, 1), 4))
    assert level.certainty == certainty and level.factor == 1.0
    assert len(level.levels) == (1 if other is None else 2)


def test_too_few_beats():
    level = T.choose(np.arange(8) * 0.5, [], np.zeros(10), 0.0, 0.01)
    assert level.certainty == "unsure" and level.levels == ()
