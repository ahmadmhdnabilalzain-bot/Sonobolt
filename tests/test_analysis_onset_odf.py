"""Onset functions, onset agreement (``grid_qa.onset_agreement``) and beat support (``beat_grid.stability``)
on synthetic click tracks with known truth. Added to package A at the coordinator's request."""
from __future__ import annotations

import numpy as np
import pytest
from timing_synth import SR, groove, kick, kick_train, noise_burst, place

from djai.lean.analysis import beat_grid as BG
from djai.lean.analysis import gridaudit as GA
from djai.lean.analysis import onset_odf as O


def _clicks(times, dur=40.0, gain=0.5):
    x = np.zeros(int(dur * SR))
    for t in times:
        place(x, noise_burst(gain=gain, decay_s=0.004, n_s=0.02, seed=int(t * 10) % 7), t)
    return x


ON = np.arange(0.3, 38.0, 0.5)               # 120 BPM clicks


def test_every_function_fires_on_every_click_within_10_ms():
    x = _clicks(ON)
    for kind in O.KINDS:
        fn, fps = O.odf(x, SR, kind)
        idx, _ = O.peaks(fn, fps, kind)
        t = O.peak_times(idx, fps, kind)
        err = np.array([np.abs(t - o).min() for o in ON[2:-2]])
        assert err.max() < 0.010, (kind, err.max())


def test_click_track_agreement_is_at_least_095_and_half_beat_shift_is_under_02():
    x = _clicks(ON)
    on = O.onset_agreement(x, SR, ON)
    assert all(on[k] >= 0.95 for k in ("flux", "complex", "hfc")), on
    off = O.onset_agreement(x, SR, ON + 0.25)
    assert all(off[k] < 0.2 for k in ("flux", "complex", "hfc")), off
    assert on["kind"] == "heuristic" and on["tol_ms"] == 30.0 and on["n_beats"] == len(ON)
    kt, ons = kick_train(dur=30)
    k_on, k_off = O.onset_agreement(kt, SR, ons), O.onset_agreement(kt, SR, ons + 0.25)
    assert min(k_on["flux"], k_on["complex"], k_on["hfc"]) >= 0.95 and max(k_off["flux"], k_off["complex"], k_off["hfc"]) < 0.2


def test_hfc_sees_hats_not_kicks():
    n = int(10 * SR)
    hats, kicks = np.zeros(n), np.zeros(n)
    h = noise_burst(rate=SR, n_s=0.03, decay_s=0.01, gain=1.0, band=(5000, 9500))
    h = h / np.abs(h).max()
    k = kick(SR, n_s=0.3)                                    # same peak level as the hat burst
    for t in np.arange(0.5, 9.0, 0.5):
        place(hats, h, t)
        place(kicks, k, t)
    ph = O.odf(hats, SR, "hfc")[0].max() - np.median(O.odf(hats, SR, "hfc")[0])
    pk = O.odf(kicks, SR, "hfc")[0].max() - np.median(O.odf(kicks, SR, "hfc")[0])
    assert ph > 6 * pk


def test_complex_domain_responds_to_a_pitch_step_at_constant_level_more_than_flux():
    t = np.arange(SR * 4) / SR
    f = np.where(t < 2.0, 440.0, 466.16)
    x = 0.3 * np.sin(2 * np.pi * np.cumsum(f) / SR)
    ratio = {}
    for kind in ("flux", "complex"):
        fn, fps = O.odf(x, SR, kind)
        i = int(2.0 * fps)
        ratio[kind] = fn[i - 6:i + 8].max() / (np.median(fn[int(0.3 * fps):]) + 1e-12)
    assert ratio["complex"] > ratio["flux"] > 1


def test_odf_validation_and_short_input():
    with pytest.raises(ValueError):
        O.odf(np.zeros(SR), SR, "nope")
    fn, _ = O.odf(np.zeros(100), SR, "flux")
    assert fn.shape == (1,) or fn.max() == 0
    assert O.onset_agreement(np.zeros(SR * 5), SR, ON[:8])["flux"] == 0.0
    assert O.onset_agreement(np.zeros(SR), SR, np.array([]))["flux"] is None


# ------------------------------------------------------------------------------------ beat support
def test_click_track_has_support_near_one_and_no_unsupported_run():
    s = O.beat_support(_clicks(ON), SR, ON)
    assert s["support"] >= 0.95 and s["unsupported_run_max"] == 0 and s["beats_supported_share"] >= 0.98
    assert s["flags"] == [] and s["kind"] == "heuristic"


def test_shifted_and_half_tempo_grids_have_low_support_and_are_flagged():
    x = _clicks(ON)
    shifted = O.beat_support(x, SR, ON + 0.25)
    assert shifted["support"] < 0.1 and "low_support" in shifted["flags"]
    half = O.beat_support(x, SR, ON[::2])                    # beats every 1.0 s: every second click uncovered
    assert half["support"] == pytest.approx(0.5, abs=0.08) and "low_support" in half["flags"]
    double = O.beat_support(x, SR, np.sort(np.concatenate([ON, ON + 0.25])))
    assert double["beats_supported_share"] == pytest.approx(0.5, abs=0.03)    # the limit the docstring states


def test_a_four_bar_break_shows_as_a_long_unsupported_run_not_a_failure():
    times = np.array([t for t in ON if not (10.3 <= t < 18.3)])           # 16 beats (4 bars) of silence
    s = O.beat_support(_clicks(times), SR, ON)
    assert s["unsupported_run_max"] == 16 and "long_unsupported_run" in s["flags"]
    assert 0.6 < s["support"] <= 1.0                                       # the beats around it are still covered
    assert O.beat_support(np.zeros(SR * 10), SR, np.arange(1, 10) * 0.5)["support"] == 0.0
    assert O.beat_support(_clicks(ON), SR, ON[:1])["flags"] == ["too_few_beats"]


# ------------------------------------------------------------------------------------ in the audit and stability
def test_audit_block_carries_both_figures():
    x, beats = groove(dur=40.0)
    qa = GA.audit(x, SR, beats)
    assert set(qa["onset_agreement"]) >= {"flux", "complex", "hfc", "tol_ms", "kind"}
    assert qa["onset_agreement"]["flux"] >= 0.95
    assert qa["beat_support"]["support"] is not None and "unsupported_run_max" in qa["beat_support"]


def test_with_beat_support_adds_the_figure_and_leaves_the_gate_alone():
    st = {"static_ok": True, "failed": [], "max_abs_residual_ms": 3.0}
    sup = O.beat_support(_clicks(ON), SR, ON)
    out = BG.with_beat_support(st, sup)
    assert out["beat_support"] is sup and out["static_ok"] is True and out["failed"] == [] and "beat_support" not in st
