"""``beat_grid.earn_curve``: a tempo curve stays only when it beats one straight grid on held-out beats."""
from dataclasses import replace

import numpy as np

from djai.lean.analysis import beat_grid as BG
from djai.lean.grid import Grid

N = 320


def heard(true):
    """Hits and detections as measured: a few ms of scatter."""
    return true + np.random.default_rng(3).normal(0, 0.004, len(true))


def curve_grid(beats):
    return Grid(beats=beats, bar_beat_index=0, beats_per_bar=4, bpm=120.0, regular=False, drift_s=0.0,
                duration=float(beats[-1]) + 0.5, method="tempo_curve", tempo_bpm=[120.0] * len(beats))


def test_a_wobbling_curve_over_a_steady_song_becomes_straight():
    true = 0.3 + 0.5 * np.arange(N)
    wobble = true + 0.015 * np.sin(np.arange(N) / 9)
    new, info = BG.earn_curve(curve_grid(wobble), heard(true), onsets=heard(true))
    assert info["applied"] and new.method == "constant_fit"
    assert np.abs(new.beats - true[:len(new.beats)] - BG.ONSET_BIAS_S).max() < 0.003


def test_a_song_that_drifts_keeps_its_curve():
    true = 0.3 + np.cumsum(60.0 / np.linspace(117.0, 123.0, N))
    grid = curve_grid(true)
    new, info = BG.earn_curve(grid, heard(true), onsets=heard(true))
    assert not info["applied"] and new is grid


def test_without_drums_the_detections_judge():
    true = 0.3 + 0.5 * np.arange(N)
    _, info = BG.earn_curve(curve_grid(true + 0.015 * np.sin(np.arange(N) / 9)), heard(true))
    assert info["judge"] == "detections" and info["applied"]


def test_a_straight_grid_and_a_shifted_bar_are_left_alone():
    true = 0.3 + 0.5 * np.arange(N)
    for grid in (replace(curve_grid(true), method="constant_fit"), replace(curve_grid(true), downbeat_index=[0, 3])):
        assert BG.earn_curve(grid, true)[0] is grid


def test_neither_grid_predicting_the_song_is_said_so():
    said = BG.tempo_unsure({"mode_evidence": {"earn_curve": {"curve_ms": 34.4, "line_ms": 32.6, "judge": "drums"}}})
    assert said.startswith("not sure of the tempo")
    assert BG.tempo_unsure({"mode_evidence": {"earn_curve": {"curve_ms": 16.5, "line_ms": 50.0, "judge": "drums"}}}) is None
    assert BG.tempo_unsure({"mode_evidence": {}}) is None
