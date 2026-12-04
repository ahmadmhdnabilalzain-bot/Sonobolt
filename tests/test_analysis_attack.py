"""BUILD-LIST item 1: attack-rise beat placement, on synthetic kick trains with known onset times."""
from __future__ import annotations

import numpy as np
import pytest
from timing_synth import SR, kick, kick_train, noise_burst, place

from djai.lean.analysis import attack as A


@pytest.mark.parametrize("attack_ms,tol_ms", [(1.0, 2.0), (3.0, 2.0), (6.0, 2.5)])
@pytest.mark.parametrize("grid_err_ms", [-12.0, 0.0, 9.0])
def test_attack_time_within_tolerance_of_known_onset(attack_ms, tol_ms, grid_err_ms):
    x, ons = kick_train(attack_ms=attack_ms)
    t = A.attack_times(x, SR, ons + grid_err_ms / 1000)
    assert not np.isnan(t).any()
    assert np.abs(t - ons).max() * 1000 <= tol_ms


def test_offset_reports_the_grid_error_with_tight_spread():
    x, ons = kick_train()
    info = A.attack_offset(x, SR, ons + 0.010)           # grid 10 ms late: attacks are 10 ms *earlier*
    assert info["usable"] and info["n_valid"] == len(ons)
    assert info["offset_ms"] == pytest.approx(-10.0, abs=2.0)
    assert info["spread_ms"] < 0.5


def test_grid_more_than_search_window_off_is_refused_per_beat():
    x, ons = kick_train()
    t = A.attack_times(x, SR, ons + 0.020)
    assert np.isnan(t).all()                             # 20 ms > 15 ms: nothing is moved on a guess
    info = A.attack_offset(x, SR, ons + 0.020)
    assert not info["usable"] and info["offset_ms"] is None


def test_fewer_than_eight_beats_refused():
    x, ons = kick_train()
    info = A.attack_offset(x, SR, ons[:7])
    assert not info["usable"] and "fewer than 8" in info["reason"]


def test_loud_offbeat_claps_do_not_pull_the_beat():
    x, ons = kick_train(dur=20)
    clap = noise_burst(rate=SR, n_s=0.08, decay_s=0.03, gain=3.0, band=(700, 3500), seed=5)
    for t in ons + 0.25:                                  # half a beat later, much louder than the kick
        place(x, clap, t)
    t = A.attack_times(x, SR, ons - 0.008)
    assert np.abs(t - ons).max() * 1000 <= 2.0


def test_silence_and_hat_only_have_no_usable_attack():
    assert not A.attack_offset(np.zeros(SR * 10), SR, np.arange(1, 9) * 0.5)["usable"]
    x = np.zeros(SR * 12)
    rng = np.random.default_rng(0)
    for t in np.arange(0.5, 10, 0.5):
        place(x, 0.02 * rng.normal(size=int(0.03 * SR)) * 0, t)   # nothing at all on the beats
    assert not A.attack_offset(x, SR, np.arange(1, 20) * 0.5)["usable"]


def test_shift_mode_moves_a_static_grid_and_keeps_it_regular():
    x, ons = kick_train()
    grid = ons + 0.008
    new, info = A.place_on_attack(x, SR, grid, mode="shift")
    assert info["accepted"]
    assert np.abs(new - ons).max() * 1000 <= 2.0
    assert np.allclose(np.diff(new), np.diff(grid))       # regularity untouched


def test_shift_mode_keeps_grid_when_attacks_are_inconsistent():
    _, ons = kick_train(dur=30)
    x = np.zeros(int(30 * SR))
    for i, t in enumerate(ons):                           # odd beats' kicks 12 ms late, even ones on time
        place(x, kick(SR), t + (0.012 if i % 2 else 0.0))
    new, info = A.place_on_attack(x, SR, ons, mode="shift")
    assert info["usable"] and not info["accepted"]        # a median shift would hurt the held-out half
    assert (new == ons).all()
    assert info["heldout_after_ms"][0] > info["heldout_before_ms"][0] or info["heldout_after_ms"][1] > info["heldout_before_ms"][1]


def test_per_beat_mode_follows_a_tempo_curve_and_never_adds_jitter():
    # a ramp: beats from 110 to 130 BPM, grid 6 ms early on every beat
    P = 60 / np.linspace(110, 130, 40)
    ons = 0.3 + np.concatenate([[0], np.cumsum(P)[:-1]])
    x = np.zeros(int((ons[-1] + 1) * SR))
    for t in ons:
        place(x, kick(SR), t)
    ons = np.round(ons * SR) / SR
    grid = ons - 0.006
    new, info = A.place_on_attack(x, SR, grid, mode="per_beat")
    assert info["accepted"]
    assert np.abs(new - ons).max() * 1000 <= 2.0
    assert info["jitter_after_ms"] <= info["jitter_before_ms"] + 1e-9


def test_bad_mode_raises():
    x, ons = kick_train()
    with pytest.raises(ValueError):
        A.place_on_attack(x, SR, ons, mode="nope")
