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


def straight(beats, bpm=120.0):
    return Grid(beats=beats, bar_beat_index=0, beats_per_bar=4, bpm=bpm, regular=True, drift_s=0.0,
                duration=float(beats[-1]) + 0.5, method="constant_fit")


def test_an_intro_without_drums_takes_the_line_of_the_drums():
    true = 0.3 + 0.5 * np.arange(N)
    grid = true.copy()
    grid[:48] -= 0.03                                    # the tracker reads the drumless intro early
    new, info = BG.carry_back(curve_grid(grid), onsets=heard(true)[48:])
    assert info["applied"] and np.abs(new.beats[:48] - true[:48]).max() < 0.006


def test_nothing_is_carried_over_a_song_that_drifts_or_has_drums_throughout():
    true = 0.3 + np.cumsum(60.0 / np.linspace(117.0, 123.0, N))
    assert not BG.carry_back(curve_grid(true), onsets=true[48:])[1]["applied"]
    steady = 0.3 + 0.5 * np.arange(N)
    assert not BG.carry_back(curve_grid(steady), onsets=steady)[1]["applied"]


def test_a_round_tempo_needs_the_kicks_to_agree():
    det = np.round((0.31 + 0.5 * np.arange(360)) / 0.02) * 0.02
    kicks = 0.31 + 0.5 * np.arange(360)
    grid = straight(0.3 + np.arange(360) * 60 / 120.012, 120.012)
    assert BG.round_tempo(grid, det, onsets=kicks, kicks=kicks)[1]["applied"]
    assert not BG.round_tempo(grid, det, onsets=kicks, kicks=kicks[:5])[1]["applied"]
    late = kicks.copy()
    late[200:] += 0.012                                  # the kicks move late half way: not one round grid
    assert not BG.round_tempo(grid, det, onsets=kicks, kicks=late)[1]["applied"]


def test_the_dj_is_told_where_the_kicks_leave_the_grid():
    beats = 0.3 + 0.5 * np.arange(N)
    kicks = beats.copy()
    kicks[64:96] += 0.025
    said = BG.grid_unsure(straight(beats), kicks)
    assert len(said) == 1 and "+25 ms" in said[0]
    assert BG.grid_unsure(straight(beats), beats) == []


def test_a_curve_stays_when_the_hits_would_sit_worse_on_the_line():
    true = 0.3 + 0.5 * np.arange(N)
    wobble = 0.015 * np.sin(np.arange(N) / 9)
    hits = heard(true + wobble)                     # the drums really move with the curve
    grid = curve_grid(true + wobble)
    new, info = BG.earn_curve(grid, heard(true), onsets=heard(true), hits=(hits,))
    assert info["hits_sit_worse"] and new is grid
    assert BG.earn_curve(grid, heard(true), onsets=heard(true), hits=(heard(true),))[1]["applied"]


def test_loose_playing_keeps_its_curve():
    true = 0.3 + 0.5 * np.arange(N)
    loose = true + np.random.default_rng(5).normal(0, 0.02, N)          # a drummer, not a sequencer
    grid = curve_grid(true + 0.015 * np.sin(np.arange(N) / 9))
    new, info = BG.earn_curve(grid, loose, onsets=loose)
    assert not info["applied"] and new is grid and info["line_iqr_ms"] > 15


def test_a_straight_grid_adds_no_beat_past_the_old_end():
    true = 0.3 + 0.5 * np.arange(N)
    grid = curve_grid(true)
    grid.duration = true[-1] + 3.0                                       # a silent tail
    new, _ = BG.earn_curve(grid, heard(true), onsets=heard(true))
    assert new.beats[-1] <= true[-1] + 0.25 and len(new.tempo_bpm) == len(new.beats)


def test_the_dj_is_marked_only_where_it_changes_what_he_does():
    beats = 0.3 + 0.5 * np.arange(N)
    grid = straight(beats)
    one_window = beats.copy()
    one_window[64:96] += 0.015                              # 8 bars 15 ms off: recorded, not shown
    assert BG.dj_marks(grid, one_window) == [] and len(BG.grid_unsure(grid, one_window)) == 1
    blend_long = beats.copy()
    blend_long[64:128] += 0.015
    assert len(BG.dj_marks(grid, blend_long)) == 1
    flam = beats.copy()
    flam[64:96] -= 0.03
    assert "-30 ms" in BG.dj_marks(grid, flam)[0]
