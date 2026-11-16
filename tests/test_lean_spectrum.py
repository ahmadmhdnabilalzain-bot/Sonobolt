"""The analyser (DJAI-295): band groups, occupancy, the SP1-SP3 rules on synthetic signals, the K-weighting against
pyloudnorm, and the calibrated lines (DJAI-297)."""
from __future__ import annotations

import json

import numpy as np
import pytest
from scipy.signal import butter, sosfilt

from djai.lean.ears import spectrum as SP

SR = 44100


def _noise(seconds, seed=0, level=0.05):
    return np.random.default_rng(seed).standard_normal(int(seconds * SR)) * level


def _rule(findings, rid):
    return next(f for f in findings if f.rule == rid)


def test_full_band_noise_passes_and_a_lowpassed_hole_fails():
    x = _noise(20.0)
    a = SP.analyse(x)
    assert _rule(SP.rules(a, 10.0, 18.0), "SP1").status == "pass"
    y = x.copy()
    i0, i1 = int(11 * SR), int(15 * SR)
    y[i0:i1] = sosfilt(butter(6, 400.0, fs=SR, output="sos"), y[i0:i1])      # mids and highs gone for 4 s
    r = {f.rule: f for f in SP.rules(SP.analyse(y), 10.0, 18.0)}
    assert r["SP1"].status == "fail"
    groups = {h["group"] for h in r["SP1"].measured["empty"]}
    assert {"mid", "presence", "air"} <= groups
    assert r["SP2"].status == "fail" and r["SP2"].measured["share_held"] < SP.SP2_SHARE


def test_planned_moves_are_not_counted():
    x = _noise(20.0, 1)
    i0, i1 = int(11 * SR), int(15 * SR)
    x[i0:i1] = sosfilt(butter(6, 300.0, btype="high", fs=SR, output="sos"), x[i0:i1])   # the lows out (a bass swap)
    r = {f.rule: f for f in SP.rules(SP.analyse(x), 10.0, 18.0, planned=[("sub", 10.5, 15.5), ("bass", 10.5, 15.5)])}
    assert not [h for h in r["SP1"].measured["empty"] if h["group"] in ("sub", "bass")]


def test_short_term_matches_pyloudnorm_absolute():
    """The K-weighting runs along time (the first version filtered across the two channels: 3.6 LU off)."""
    import pyloudnorm
    rng = np.random.default_rng(3)
    x = np.stack([rng.standard_normal(10 * SR), rng.standard_normal(10 * SR)], axis=1) * 0.05
    x[:, 1] = sosfilt(butter(2, 2000.0, fs=SR, output="sos"), x[:, 1])          # the channels differ
    a = SP.analyse(x)
    mid = (a.t > 3) & (a.t < 7)
    ref = pyloudnorm.Meter(SR).integrated_loudness(x)
    assert float(np.median(a.short_lufs[mid])) == pytest.approx(ref, abs=0.2)


def test_band_powers_are_window_means():
    """The running-sum window means equal the 200 ms means taken directly (then smoothed over 3 windows)."""
    x = _noise(3.0, 4)
    a = SP.analyse(x)
    j = int(np.argmin(np.abs(SP.CENTRES - 1000.0)))
    c = SP.CENTRES[j]
    y = sosfilt(butter(3, [c / 2 ** (1 / 6), c * 2 ** (1 / 6)], btype="band", fs=SR, output="sos"), x)
    w, hop = int(SP.WIN_S * SR), int(SP.HOP_S * SR)
    direct = np.array([np.mean(y[i * hop:i * hop + w] ** 2) for i in range(5, 10)])
    want = 10 * np.log10(np.convolve(direct, np.ones(3) / 3, mode="valid"))
    assert np.allclose(a.bands_db[6:9, j], want, atol=0.05)


def test_momentary_dip_longer_than_the_calibrated_length_fails():
    x = _noise(24.0, 5)
    y = x.copy()
    i0 = int(14.0 * SR)
    y[i0:i0 + int(1.0 * SR)] *= 10 ** (-12 / 20)        # 1 s, 12 dB down
    r = _rule(SP.rules(SP.analyse(y), 10.0, 20.0), "SP3")
    assert r.status == "fail" and r.measured["longest_momentary_dip_s"] > SP.SP3_M_S
    z = x.copy()
    z[i0:i0 + int(0.05 * SR)] *= 10 ** (-12 / 20)       # a 50 ms trough is the groove, not a dip
    assert _rule(SP.rules(SP.analyse(z), 10.0, 20.0), "SP3").status == "pass"


def test_short_term_band_is_one_lu_and_windows_across_the_end_are_not_read():
    x = _noise(24.0, 6)
    y = x.copy()
    y[int(12 * SR):] *= 10 ** (-2.0 / 20)                # the whole bridge 2 LU down
    assert _rule(SP.rules(SP.analyse(y), 10.0, 20.0), "SP3").status == "fail"
    z = x.copy()
    z[int(20 * SR):] *= 10 ** (4.0 / 20)                 # what comes after t_end is louder (B's own first bar)
    assert _rule(SP.rules(SP.analyse(z), 10.0, 20.0), "SP3").status == "pass"


def test_the_songs_own_moves_are_its_own():
    """Where the song still plays its own bars, a dip it has itself is not the bridge's hole."""
    x = _noise(24.0, 7)
    x[int(12 * SR):int(14 * SR)] *= 10 ** (-8 / 20)      # the song itself breathes for 2 s
    a = SP.analyse(x)
    assert _rule(SP.rules(a, 10.0, 20.0), "SP3").status == "fail"
    r = SP.rules(a, 10.0, 20.0, song=a, song_spans=[(10.0, 15.0)])
    assert all(f.status == "pass" for f in r), [(f.rule, f.measured) for f in r]


def test_calibration_file_sets_the_lines():
    cal = json.loads(SP.CALIBRATION.read_text())
    assert SP.SP2_SHARE == pytest.approx(cal["sp2"]["line"])
    assert SP.SP3_M_S == pytest.approx(cal["sp3_momentary"]["max_dip_s"])
    # the lines separate: every negative (the v1 bridges the owner heard as a hole) fails, ~95 % of real windows pass
    assert all(n["share"] < SP.SP2_SHARE for n in cal["sp2"]["negatives"])
    assert cal["sp2"]["positives_failing_at_line"] <= 0.06
    assert all(n["dip_s"] > SP.SP3_M_S for n in cal["sp3_momentary"]["negatives"])
    assert SP.SP1_GROUP_DB["sub"] >= SP.SP1_DB and SP.SP1_GROUP_DB["mid"] == SP.SP1_DB


def test_sp1_drop_and_sp2_share_measure_what_the_rules_judge():
    x = _noise(20.0, 8)
    a = SP.analyse(x)
    ref = (a.t >= 2) & (a.t < 10)
    span = (a.t >= 10) & (a.t <= 18)
    assert max(SP.sp1_drop_db(a, ref, span).values()) < 2.0
    assert SP.sp2_share(a, ref, span) > 0.9
