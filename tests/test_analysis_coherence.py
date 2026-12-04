"""BUILD-LIST items 9 and 10: windowed-phasor tempo coherence, side-lobe mirror test, support terms.
Synthetic click trains with known truth; these prove the arithmetic, not that real songs behave."""
from __future__ import annotations

import numpy as np

from djai.lean.analysis import coherence as C

H = C.HOP_S


def _clicks(bpm, dur=120.0, jitter_ms=2.0, seed=0, t0=0.5):
    rng = np.random.default_rng(seed)
    t = np.arange(t0, dur, 60.0 / bpm)
    return t + rng.normal(0, jitter_ms / 1000, len(t))


def _R(t, bpm):
    return C.tempo_coherence(C.envelope_from_times(t), H, bpm)


def test_constant_grid_is_coherent_only_at_its_tempo():
    t = _clicks(128.0)
    assert _R(t, 128.0) >= 0.9
    assert _R(t, 128.5) <= 0.2              # a half-BPM error rotates the phase through a full turn in 120 s
    assert _R(t, 128.3) < 0.6               # 0.3 BPM: about half a turn (sinc), not "<= 0.5" as the study's number
    assert _R(t, 96.0) < 0.2                # a non-octave harmonic (3/4) is not coherent


def test_the_octave_above_is_fully_coherent_the_octave_below_is_not():
    t = _clicks(128.0)
    assert _R(t, 256.0) >= 0.9 and _R(t, 64.0) < 0.2   # why coherence checks non-octave harmonics only


def test_silence_and_short_input_give_none_not_an_exception():
    assert C.tempo_coherence(np.zeros(4000), H, 120.0) is None
    assert C.tempo_coherence(np.zeros(0), H, 120.0) is None
    assert C.tempo_coherence(C.envelope_from_times([0.1, 0.6, 1.1]), H, 120.0) is None   # shorter than one window
    assert C.tempo_coherence(np.ones(4000), H, 0.0) is None
    assert C.coherence_from_times([0.5, 1.0], 120.0) is None


def test_ramp_is_not_coherent_at_any_single_tempo():
    p = [0.5]
    while p[-1] < 120:
        p.append(p[-1] + 60.0 / (120 + 6 * p[-1] / 120))          # 120 -> 126 BPM over two minutes
    env = C.envelope_from_times(np.array(p))
    best = max(C.tempo_coherence(env, H, b) for b in np.arange(119.0, 127.01, 0.1))
    assert best < 0.6


def test_fit_check_finds_a_small_fit_error_and_does_not_flag_a_good_fit():
    env = C.envelope_from_times(_clicks(128.0))
    good = C.fit_check(env, H, 128.0)
    assert abs(good["peak_offset_bpm"]) < 0.03 and not good["fit_wrong"] and not good["fit_off"]
    off = C.fit_check(env, H, 128.05)             # the fit is 0.05 BPM out (about 6 ms over 2 min)
    assert abs(off["peak_offset_bpm"] + 0.05) < 0.02 and off["fit_off"] and not off["fit_wrong"]
    assert off["r_peak"] > off["r_fit"]


def test_fit_check_calls_a_clearly_wrong_fit_wrong():
    env = C.envelope_from_times(_clicks(128.0))
    wrong = C.fit_check(env, H, 128.4, span=0.5)
    assert wrong["fit_wrong"] and abs(wrong["peak_bpm"] - 128.0) < 0.05


def test_fit_check_on_silence_is_not_run():
    assert C.fit_check(np.zeros(8000), H, 120.0)["status"] == "not_run"


def test_phase_jump_has_a_null_at_the_true_tempo_and_mirrored_lobes():
    p = 60 / 128.0
    t = _clicks(128.0)
    t = np.where(t > 60.0, t + 0.5 * p, t)        # the grid re-enters half a beat late: an edit
    env = C.envelope_from_times(t)
    fn = lambda b: C.tempo_coherence(env, H, b)   # noqa: E731
    assert fn(128.0) < 0.2                        # null at the true tempo
    res = C.mirror_lobe_test(fn, 128.0)
    assert res["checked"] and res["lobes"] and res["mirror_ratio"] >= 0.7 and abs(res["peak"] - 128.0) >= 0.3


def test_mirror_test_leaves_a_clean_grid_and_a_wrong_tempo_alone():
    env = C.envelope_from_times(_clicks(128.0))
    fn = lambda b: C.tempo_coherence(env, H, b)   # noqa: E731
    clean = C.mirror_lobe_test(fn, 128.0)
    assert not clean["lobes"] and clean["checked"] is False        # 2*R > 1: no peak could be decisive
    # a plain tempo error: one decisive peak, nothing at its mirror image
    wrong = C.mirror_lobe_test(fn, 128.8)
    assert wrong["checked"] and not wrong["lobes"] and wrong["peak_r"] > 0.9 and wrong["mirror_ratio"] < 0.3


def test_mirror_test_with_no_data():
    assert C.mirror_lobe_test(lambda b: None, 120.0)["lobes"] is False


def test_envelope_from_times_conserves_energy_and_splits_between_frames():
    env = C.envelope_from_times([0.0125, 1.0], strengths=[2.0, 1.0])
    assert abs(env.sum() - 3.0) < 1e-9
    assert abs(env[2] - 1.0) < 1e-9 and abs(env[3] - 1.0) < 1e-9     # 0.0125 s sits half way between frames 2 and 3


def test_support_terms_separate_the_octaves_of_a_click_train():
    env = C.envelope_from_times(_clicks(128.0))
    sup = C.support_for_candidates(env, H, 128.0, factors=(1.0, 0.5))
    assert sup[1.0]["fourier"] > 0.9 and sup[0.5]["fourier"] < 0.1       # the half tempo has no energy
    assert sup[1.0]["acf"] > 0 and C.tempo_support(np.zeros(5000), H, 120.0) == {"acf": 0.0, "fourier": 0.0}
