"""``beat_grid.round_tempo``: a round tempo is taken only when the detections cannot tell it from their fit."""
import numpy as np
import pytest

from djai.lean.analysis import beat_grid as BG
from djai.lean.grid import Grid

FRAME = 0.02


def detections(bpm, seconds=180.0, t0=0.31, jitter=0.006, seed=1, quantise=True):
    t = np.arange(t0, seconds, 60.0 / bpm)
    t = t + np.random.default_rng(seed).normal(0, jitter, len(t))
    return np.round(t / FRAME) * FRAME if quantise else t


def grid_for(bpm, seconds=180.0, t0=0.3):
    return Grid(beats=np.arange(t0, seconds, 60.0 / bpm), bar_beat_index=0, beats_per_bar=4, bpm=bpm,
                regular=True, drift_s=0.0, duration=seconds)


@pytest.mark.parametrize("true", [88.0, 118.0, 124.0, 128.0, 92.5])
def test_a_round_production_is_snapped(true):
    new, info = BG.round_tempo(grid_for(true + 0.012), detections(true))
    assert info["applied"] and new.bpm == true
    assert np.allclose(np.diff(new.beats), 60.0 / true)


@pytest.mark.parametrize("true", [127.9, 128.2, 100.3, 95.75, 119.93])
def test_a_tempo_between_round_values_is_kept(true):
    grid = grid_for(true)
    new, info = BG.round_tempo(grid, detections(true))
    assert not info["applied"] and new is grid


def test_a_drifting_song_is_left_alone():
    bpm = np.linspace(119.0, 121.0, 360)
    det = 0.3 + np.cumsum(60.0 / bpm)
    grid = grid_for(120.0)
    new, info = BG.round_tempo(grid, det)
    assert not info["applied"] and new is grid


def test_drum_hits_that_leave_the_round_grid_veto_it():
    det = detections(128.0)
    drums = np.arange(0.3, 180.0, 60.0 / 128.05)
    new, info = BG.round_tempo(grid_for(128.012), det, onsets=drums)
    assert not info["applied"]


def test_the_phase_of_the_replaced_grid_is_kept():
    grid = grid_for(128.012, t0=0.3)
    new, info = BG.round_tempo(grid, detections(128.0, t0=0.33))
    assert info["applied"]
    assert abs(float(np.median((new.beats[:200] - grid.beats[:200])))) < 0.008    # not the detections' phase (30 ms away)


def test_a_shifted_bar_is_not_lost():
    grid = grid_for(128.0)
    grid.downbeat_index = [0, 4, 9]
    assert not BG.round_tempo(grid, detections(128.0))[1]["applied"]


def _intro_error(det):
    out = det.copy()
    out[:30] -= 0.04                        # the tracker reads a quiet intro early
    return out


def test_drums_overrule_a_tracker_error_in_the_intro():
    drums = np.arange(0.31, 180.0, 60.0 / 128.0)
    new, info = BG.round_tempo(grid_for(128.012), _intro_error(detections(128.0)), onsets=drums)
    assert info["applied"] and new.bpm == 128.0


def test_without_drums_the_same_excursion_keeps_the_grid():
    assert not BG.round_tempo(grid_for(128.012), _intro_error(detections(128.0)))[1]["applied"]


def test_no_drums_around_the_excursion_keeps_the_grid():
    drums = np.arange(0.31, 180.0, 60.0 / 128.0)
    drums = drums[drums > 30.0]
    assert not BG.round_tempo(grid_for(128.012), _intro_error(detections(128.0)), onsets=drums)[1]["applied"]


def test_a_stray_first_beat_does_not_crash_the_line_fit():
    det = np.concatenate(([0.26], 4.74 + 0.5 * np.arange(200)))       # the first detection is out of phase
    period, t0 = BG.fit_line(det, 0.5)
    assert period == pytest.approx(0.5, abs=1e-4)


@pytest.mark.parametrize("true,seconds", [(120.02, 360.0), (128.03, 240.0), (128.02, 300.0)])
def test_a_long_song_a_few_hundredths_off_keeps_its_tempo(true, seconds):
    drums = np.arange(0.31, seconds, 60.0 / true)
    new, info = BG.round_tempo(grid_for(true, seconds), detections(true, seconds), onsets=drums)
    assert not info["applied"]


def test_the_same_long_song_at_a_round_tempo_is_snapped():
    drums = np.arange(0.31, 360.0, 0.5)
    new, info = BG.round_tempo(grid_for(120.012, 360.0), detections(120.0, 360.0), onsets=drums)
    assert info["applied"] and new.bpm == 120.0
