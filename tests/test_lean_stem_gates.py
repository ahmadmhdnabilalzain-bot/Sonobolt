"""djai.lean.stem_gates: the B gates and C proxies on synthetic stems (docs/stems/COMMERCIAL-SEPARATORS.md section 7).
Synthetic signals only: each test builds a clean layout and a broken one and checks the number moves the right way. It
shows the maths does what it says, not what any separator scores."""
import numpy as np
import pytest

pytest.importorskip("scipy")
from scipy.signal import butter, sosfiltfilt  # noqa: E402

from djai.lean import stem_gates as G  # noqa: E402

SR, SECS = 44100, 8


def _t():
    return np.arange(SR * SECS) / SR


def _layout(seed=0):
    rng = np.random.default_rng(seed)
    t = _t()
    n = len(t)
    drums, bass, vocals = np.zeros(n), np.zeros(n), np.zeros(n)
    for k in range(SECS * 2):                       # a hit every 0.5 s: kick on the whole seconds, snare in between
        a = int(k * 0.5 * SR)
        if k % 2 == 0:
            m = int(0.12 * SR)
            tt = np.arange(m) / SR
            drums[a:a + m] += 0.6 * np.sin(2 * np.pi * 60 * tt) * np.exp(-tt * 30)
        else:
            s = int(0.15 * SR)
            noise = sosfiltfilt(butter(4, [200 / (SR / 2), 6000 / (SR / 2)], "band", output="sos"), rng.standard_normal(s))
            drums[a:a + s] += 0.25 * noise * np.exp(-np.arange(s) / SR * 25)
    for k in range(SECS - 1):                       # a 600 ms 808 note after each kick, ending before the next
        a = int((k + 0.25) * SR)
        m = int(0.6 * SR)
        tt = np.arange(m) / SR
        bass[a:a + m] += 0.4 * np.sin(2 * np.pi * 50 * tt) * np.exp(-tt * 1.0)
    syl = np.clip(np.sin(2 * np.pi * 5 * t + 1.0), 0, None) ** 0.5       # syllables at 5 Hz
    phrase = (np.sin(2 * np.pi * 0.37 * t) > -0.3).astype(float)
    vocals = 0.3 * syl * phrase * (np.sin(2 * np.pi * 500 * t) + 0.5 * np.sin(2 * np.pi * 1500 * t))
    melody = 0.15 * np.sin(2 * np.pi * 800 * t) * (1 + np.sin(2 * np.pi * 0.2 * t))
    return {"drums": drums, "bass": bass, "vocals": vocals, "melody": melody}


def test_sum_residual_passes_when_stems_sum_to_the_mix_and_fails_without_the_bass():
    est = _layout()
    mix = sum(est.values())
    ok = G.sum_residual(mix, est, SR)
    assert ok["pass"] and ok["residual_dbfs"] < -100
    lost = G.sum_residual(mix, {k: v for k, v in est.items() if k != "bass"}, SR)
    assert not lost["pass"] and lost["low_band_delta_db"] < -3


def test_vocal_in_drums_correlation_rises_with_leak():
    est = _layout()
    clean = G.vocal_drum_corr(est["vocals"], est["drums"], SR)
    leak = G.vocal_drum_corr(est["vocals"], est["drums"] + 0.8 * est["vocals"], SR)
    assert clean["corr"] is not None and clean["corr"] < 0.15 and clean["pass"]
    assert leak["corr"] > 0.5 and not leak["pass"]


def test_vocal_in_drums_limit_can_be_raised_for_a_measured_exception():
    est = _layout()
    leaky = est["drums"] + 0.3 * est["vocals"]
    base = G.vocal_drum_corr(est["vocals"], leaky, SR)
    assert not base["pass"] and base["limit"] == 0.15
    raised = G.vocal_drum_corr(est["vocals"], leaky, SR, limit=base["corr"] + 0.05)
    assert raised["pass"] and raised["limit"] > 0.15
    assert G.check_b(sum(est.values()), {**est, "drums": leaky}, SR, vocal_limit=base["corr"] + 0.05)["vocal_in_drums"]["pass"]


def test_vocal_in_drums_is_none_for_a_silent_vocal():
    est = _layout()
    r = G.vocal_drum_corr(np.zeros_like(est["vocals"]), est["drums"], SR)
    assert r["corr"] is None and r["pass"] is None


def test_kick_808_passes_when_each_sits_in_its_stem_and_fails_when_swapped():
    est = _layout()
    good = G.kick_808(est["drums"], est["bass"], SR)
    assert good["short"] >= 6 and good["long"] >= 5 and good["pass"] is True
    bad = G.kick_808(est["bass"], est["drums"], SR)
    assert bad["pass"] is False


def test_kick_808_flags_a_tail_that_flips_between_stems():
    est = _layout()
    drums, bass = est["drums"].copy(), est["bass"].copy()
    for k in range(SECS - 1):                       # the last two thirds of every 808 move to the drum stem
        a = int((k + 0.25) * SR)
        cut = a + int(0.2 * SR)
        end = a + int(0.6 * SR)
        drums[cut:end] += bass[cut:end]
        bass[cut:end] = 0
    r = G.kick_808(drums, bass, SR)
    assert r["flips"] >= 4 and r["pass"] is False


def test_drum_gap_leak_is_higher_when_the_vocal_leaks_into_the_drums():
    est = _layout()
    clean = G.drum_gap_leak(est["drums"], est["vocals"], SR)
    leaky = G.drum_gap_leak(est["drums"] + 0.5 * est["vocals"], est["vocals"], SR)
    assert clean["leak_db"] is not None and leaky["leak_db"] > clean["leak_db"] + 6


def test_vocal_hat_leak_is_higher_when_the_hits_leak_into_the_vocal():
    est = _layout()
    rng = np.random.default_rng(3)
    hats = np.zeros_like(est["vocals"])
    for k in range(SECS * 4):
        a, m = int(k * 0.25 * SR), int(0.03 * SR)
        hats[a:a + m] = 0.2 * rng.standard_normal(m) * np.exp(-np.arange(m) / m * 6)
    drums = est["drums"] + hats
    hp = sosfiltfilt(butter(4, 5000 / (SR / 2), "high", output="sos"), hats)
    clean = G.vocal_hat_leak(est["vocals"], drums, SR)
    leaky = G.vocal_hat_leak(est["vocals"] + hp, drums, SR)
    assert leaky["onset_db"] > clean["onset_db"] + 3


def test_bass_sustain_dip_is_large_for_a_dropout_inside_a_note():
    est = _layout()
    ref = est["bass"]
    gappy = ref.copy()
    for k in range(SECS - 1):
        a = int((k + 0.25) * SR) + int(0.25 * SR)
        gappy[a:a + int(0.15 * SR)] *= 0.05
    flat = G.bass_sustain(ref, ref, SR)
    dip = G.bass_sustain(gappy, ref, SR)
    assert flat["notes"] >= 5 and flat["dip_db"] < 2.0
    assert dip["dip_db"] > 6.0 and dip["low_frac"] > flat["low_frac"]


def test_melody_transient_loss_is_positive_when_attacks_are_smoothed():
    rng = np.random.default_rng(4)
    n = SR * SECS
    ref = np.zeros(n)
    for k in range(SECS * 4):                       # plucks with sharp attacks
        a, m = int(k * 0.25 * SR), int(0.2 * SR)
        tt = np.arange(m) / SR
        ref[a:a + m] += 0.3 * np.sin(2 * np.pi * 3000 * tt) * np.exp(-tt * 20) + 0.1 * rng.standard_normal(m) * np.exp(-tt * 60)
    smooth = sosfiltfilt(butter(2, 40 / (SR / 2), "low", output="sos"), np.abs(ref)) * np.sin(2 * np.pi * 3000 * _t())
    same = G.melody_transient_loss(ref, ref, SR)["loss_db"]
    lost = G.melody_transient_loss(smooth, ref, SR)["loss_db"]
    assert abs(same) < 1e-6 and lost > 1.0


def test_calibrate_lines_and_passes_c_use_the_true_stem_quantile():
    lines = G.calibrate_lines({"drum_gap": [-30.0, -28.0, -26.0, None, -20.0], "vocal_hat": [], "bass_sustain": [1.0, 2.0], "melody_transient": [0.5]})
    assert lines["vocal_hat"]["line"] is None and lines["drum_gap"]["n"] == 4
    assert -26.0 <= lines["drum_gap"]["line"] <= -20.0
    res = G.passes_c({"drum_gap": {"leak_db": -29.0}, "vocal_hat": {"onset_db": 1.0}, "bass_sustain": {"dip_db": 9.0}}, lines)
    assert res["drum_gap"] is True and res["vocal_hat"] is None and res["bass_sustain"] is False and res["melody_transient"] is None


def test_check_b_runs_on_a_full_layout():
    est = _layout()
    r = G.check_b(sum(est.values()), est, SR)
    assert r["sum"]["pass"] and r["vocal_in_drums"]["pass"] and r["kick_808"]["pass"]
