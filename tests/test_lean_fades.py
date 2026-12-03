"""Package D (fades): correlation-aware crossfade, clip-edge declick, curve family, PCHIP at control rate.

Synthetic signals with known truth; tolerances are asserted, nothing was listened to."""
from __future__ import annotations

import numpy as np
import pytest

from djai.lean import fades
from djai.lean.daw.automation import Lane
from djai.lean.fades import (CURVE_FAMILIES, block_update, correlation, crossfade, crossfade_gains, curve, declick,
                             equal_power_c, pchip_values)

RATE = 44100


def _db(x):
    return 20 * np.log10(x)


def _block_rms_db(x, block):
    n = len(x) // block
    return _db(np.sqrt(np.mean(x[:n * block].reshape(n, block) ** 2, axis=1)))


# ---- crossfade law --------------------------------------------------------------------------------------------

def test_gains_have_the_right_ends_and_the_stated_laws():
    n = 1001
    for rho in (0.0, 0.5, 1.0):
        go, gi = crossfade_gains(n, rho)
        assert go[0] == pytest.approx(1) and gi[0] == pytest.approx(0)
        assert go[-1] == pytest.approx(0) and gi[-1] == pytest.approx(1)
        assert np.all(np.diff(go) <= 1e-12) and np.all(np.diff(gi) >= -1e-12)
    go, gi = crossfade_gains(n, 0.0)
    assert np.allclose(go ** 2 + gi ** 2, 1.0, atol=1e-12)               # equal power
    go, gi = crossfade_gains(n, 1.0)
    assert np.allclose(go + gi, 1.0, atol=1e-12)                         # equal gain
    go, gi = crossfade_gains(n, 0.5)
    assert np.allclose(go ** 2 + gi ** 2 + 2 * 0.5 * go * gi, 1.0, atol=1e-12)


def test_uncorrelated_noise_keeps_its_level_within_0p3_db_across_the_fade():
    rng = np.random.default_rng(0)
    n = 4 * RATE
    a, b = rng.standard_normal(n), rng.standard_normal(n)
    y = crossfade(a, b)                                                  # rho measured: ~0 -> equal power
    assert correlation(a, b) < 0.02
    lvl = _block_rms_db(y, RATE // 4)
    assert np.max(np.abs(lvl)) <= 0.3, lvl
    # the same fade with a +3 dB bump law would fail: plain linear dips ~3 dB in the middle for these signals
    lin = (a * np.linspace(1, 0, n) + b * np.linspace(0, 1, n))
    assert np.min(_block_rms_db(lin, RATE // 4)) < -2.0


def test_identical_signals_sum_flat_within_0p05_db():
    rng = np.random.default_rng(1)
    a = rng.standard_normal(2 * RATE)
    y = crossfade(a, a.copy())                                           # measured rho = 1
    assert correlation(a, a) == pytest.approx(1.0)
    assert np.max(np.abs(_db(np.abs(y[1000:-1000]) / np.abs(a[1000:-1000])))) <= 0.05
    # equal power on identical material would bump +3 dB
    go, gi = crossfade_gains(len(a), 0.0)
    assert np.max(_db((go + gi)[1:-1])) > 2.9


def test_partly_correlated_noise_holds_its_level_within_0p3_db():
    rng = np.random.default_rng(2)
    n = 4 * RATE
    a = rng.standard_normal(n)
    b = 0.5 * a + np.sqrt(0.75) * rng.standard_normal(n)
    assert correlation(a, b) == pytest.approx(0.5, abs=0.02)
    lvl = _block_rms_db(crossfade(a, b), RATE // 4)
    assert np.max(np.abs(lvl)) <= 0.3, lvl


def test_crossfade_stereo_and_edge_cases():
    a = np.ones((100, 2), np.float32)
    y = crossfade(a, a, rho=1.0)
    assert y.shape == (100, 2) and y.dtype == np.float32 and np.allclose(y, 1.0, atol=1e-6)
    assert correlation(np.zeros(10), np.ones(10)) == 0.0                 # silence
    assert correlation(np.ones(10), -np.ones(10)) == 0.0                 # anti-correlated -> treat as uncorrelated
    with pytest.raises(ValueError):
        crossfade(np.zeros(4), np.zeros(5))
    with pytest.raises(ValueError):
        crossfade_gains(0)


# ---- declick -----------------------------------------------------------------------------------------------------

def test_declick_removes_the_edge_step_of_a_full_scale_sine_cut_anywhere():
    rng = np.random.default_rng(3)
    t = np.arange(RATE) / RATE
    sine = np.sin(2 * np.pi * 1000 * t)
    worst_raw = worst_fixed = 0.0
    for _ in range(40):
        a = int(rng.integers(100, 5000))
        clip = sine[a:a + int(rng.integers(3000, 20000))]
        fixed = declick(clip, RATE)
        # first-difference at the edges: the jump from silence to the first sample, and from the last sample to silence
        raw_edge = max(abs(clip[0]), abs(clip[-1]))
        fix_edge = max(abs(fixed[0]), abs(fixed[-1]))
        if abs(clip[0]) > 1e-4:                       # an edge already at a zero crossing is left alone, with the sine's own slope
            fix_edge = max(fix_edge, abs(fixed[1] - fixed[0]))
        if abs(clip[-1]) > 1e-4:
            fix_edge = max(fix_edge, abs(fixed[-1] - fixed[-2]))
        worst_raw, worst_fixed = max(worst_raw, raw_edge), max(worst_fixed, fix_edge)
        assert abs(fixed[0]) < 1e-3 and abs(fixed[-1]) < 1e-3
    assert worst_fixed < 0.02 and worst_raw > 0.3, (worst_raw, worst_fixed)


def test_declick_leaves_a_clip_that_already_sits_at_zero_alone_and_ramps_five_ms():
    x = np.sin(2 * np.pi * np.arange(8000) / 8000).astype(np.float32) * 0.5      # 0 at both ends
    x[0] = x[-1] = 0.0
    assert np.array_equal(declick(x, RATE), x)
    ones = np.ones((2000, 2), np.float32)
    y = declick(ones, RATE)
    k = round(0.005 * RATE)
    assert y[0, 0] == 0 and y[k, 0] == pytest.approx(1.0) and np.all(y[k:-k] == 1.0)
    assert np.all(np.diff(y[:k, 0]) > 0) and np.all(np.diff(y[-k:, 0]) < 0)
    assert declick(np.ones(3), RATE).shape == (3,)                                # tiny clip: no crash


def test_declick_one_edge_only_when_only_one_edge_is_off_zero():
    x = np.ones(1000)
    x[-1] = 0.0
    y = declick(x, RATE)
    assert y[0] == 0.0 and y[-1] == 0.0 and y[-2] == 1.0


# ---- curve family -------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("family", CURVE_FAMILIES)
@pytest.mark.parametrize("c", [0.0, 0.25, 0.6, 1.0, -0.5, -1.0])
def test_every_family_runs_0_to_1_monotone_inside_the_unit_interval(family, c):
    x = np.linspace(0, 1, 2001)
    y = curve(x, family, c)
    assert y[0] == pytest.approx(0, abs=1e-12) and y[-1] == pytest.approx(1, abs=1e-12)
    assert np.all(np.diff(y) >= -1e-12) and y.min() >= -1e-12 and y.max() <= 1 + 1e-12


@pytest.mark.parametrize("family", ("exponent", "superellipse", "vital"))
def test_zero_curviness_is_the_straight_line_and_sign_flips_the_bow(family):
    x = np.linspace(0, 1, 101)
    assert np.array_equal(curve(x, family, 0.0), x)
    assert np.all(curve(x[1:-1], family, 0.5) > x[1:-1])                     # fast start
    assert np.all(curve(x[1:-1], family, -0.5) < x[1:-1])                    # slow start
    assert np.allclose(curve(x, family, -0.5), 1 - curve(1 - x, family, 0.5))


def test_exponent_family_is_exactly_equal_power_at_the_square_root_curve():
    c = 0.5 / 0.95
    x = np.linspace(0, 1, 1001)
    assert np.allclose(curve(x, "exponent", c), np.sqrt(x), atol=1e-12)
    p = curve(x, "exponent", c) ** 2 + curve(1 - x, "exponent", c) ** 2
    assert np.allclose(p, 1.0, atol=1e-12)
    found, dev = equal_power_c("exponent")
    assert found == pytest.approx(c, abs=0.01) and dev < 0.05


def test_other_families_report_their_best_equal_power_curviness_without_asserting_it():
    # measured, recorded in the PR: exponent c~0.525 (0.008 dB), superellipse c~0.315 (0.02 dB), vital c~0.185 (0.15 dB)
    for fam in ("superellipse", "vital"):
        c, dev = equal_power_c(fam)
        assert 0 < c < 1 and dev < 0.5, (fam, c, dev)


def test_unknown_family_is_an_error():
    with pytest.raises(ValueError):
        curve(0.5, "wobble", 0.2)


# ---- PCHIP at control rate --------------------------------------------------------------------------------------

def test_pchip_hits_every_breakpoint_and_never_overshoots():
    t = [0, 1000, 1100, 5000, 9000]
    v = [0.0, 0.0, 1.0, 1.0, 0.2]                         # a plateau after a sharp rise: a cubic spline overshoots here
    y = pchip_values(t, v, 0, 9001)
    assert len(y) == 9001
    for ti, vi in zip(t, v):
        assert y[ti] == pytest.approx(vi, abs=1e-12)
    assert y.min() >= -1e-12 and y.max() <= 1.0 + 1e-12
    assert np.all(np.diff(y[:1000]) == 0) and np.all(np.diff(y[1100:5000]) == 0)    # flat stays flat


def test_pchip_is_evaluated_on_a_64_frame_grid_so_between_grid_points_it_is_a_straight_line():
    t = [0, 6400]
    v = [0.0, 1.0]
    y = pchip_values(t, v, 0, 6401)
    d2 = np.abs(np.diff(y, 2))
    # two points -> PCHIP is linear; check also a curved lane is piecewise linear inside each 64-frame block
    assert d2.max() < 1e-12
    y2 = pchip_values([0, 3200, 6400], [0.0, 0.2, 1.0], 0, 6401)
    inner = y2[640:704]                                    # one grid block away from the breakpoints
    assert np.abs(np.diff(inner, 2)).max() < 1e-12


def test_pchip_window_matches_the_full_render_and_holds_outside_the_points():
    t = [100, 700, 1500]
    v = [-3.0, 2.0, 0.5]
    full = pchip_values(t, v, 0, 2000)
    assert np.all(full[:100] == -3.0) and np.all(full[1500:] == 0.5)
    part = pchip_values(t, v, 640, 1344)
    assert np.allclose(part, full[640:1344], atol=1e-12)
    assert np.array_equal(pchip_values([5], [2.0], 0, 4), np.full(4, 2.0))
    assert len(pchip_values(t, v, 10, 10)) == 0


def test_pchip_jump_at_one_frame_becomes_a_short_ramp_and_keeps_the_last_value():
    y = pchip_values([0, 500, 500, 1000], [0.0, 0.0, 1.0, 1.0], 0, 1001)
    assert y[500] == 1.0 and y[0] == 0.0 and y[1000] == 1.0


def test_block_update_turns_a_step_into_a_ramp_no_longer_than_64_frames():
    x = np.zeros(1000)
    x[500:] = 1.0
    y = block_update(x)
    assert np.abs(np.diff(y)).max() <= 1 / 64 + 1e-12
    assert y[0] == 0.0 and y[-1] == 1.0
    assert np.all(np.diff(y) >= -1e-12)
    # a stepped lane without it jumps by 1.0 in one frame
    assert np.abs(np.diff(x)).max() == 1.0


def test_lane_values_pchip_uses_the_lane_breakpoints():
    lane = Lane([(0, 0.0), (1000, 1.0), (2000, 0.0)])
    y = lane.values_pchip(0, 2001)
    assert y[1000] == pytest.approx(1.0) and y.max() <= 1.0 + 1e-12 and y[0] == 0.0 and y[2000] == 0.0
    assert np.array_equal(Lane.const(0.7).values_pchip(0, 5), np.full(5, 0.7))
