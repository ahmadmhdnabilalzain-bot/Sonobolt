"""Mastering (3 Dec 2026): -6 dBTP hard ceiling, PLR band by genre family, ears no longer flag a correct master."""
import numpy as np
import pytest

from djai.lean import levels, mastering as M
from djai.lean.ears import loudness as ears_loudness

R = 44100


def pseudo_track(secs=40, seed=0, peak_db=-3.1, kick_amp=0.9):
    """Kick, snare and hats over a pad; the second half is louder. Crest factor like a punchy track (PLR ~12 dB)."""
    rng = np.random.default_rng(seed)
    n = R * secs
    t = np.arange(n) / R
    kick = np.sin(2 * np.pi * 55 * t) * np.exp(-((t * 2) % 1.0) * 12) * kick_amp
    snare = rng.standard_normal(n) * 0.25 * np.exp(-(((t * 2) + 0.5) % 1.0) * 25)
    hat = rng.standard_normal(n) * 0.05 * np.exp(-((t * 4) % 1) * 30)
    pad = 0.25 * np.sin(2 * np.pi * 220 * t) + 0.2 * np.sin(2 * np.pi * 330 * t)
    x = (kick + snare + hat + pad) * np.where(t > secs / 2, 1.0, 0.6)
    x = np.stack([x, 0.97 * x], 1).astype(np.float32)
    return x / np.abs(x).max() * np.float32(10 ** (peak_db / 20))


def dense_track(secs=30, seed=2, peak_db=-3.1):
    """Forty partials plus a light kick: an already dense mix (PLR ~10 dB) that the gentle chain can bring to 6-8."""
    rng = np.random.default_rng(seed)
    n = R * secs
    t = np.arange(n) / R
    x = np.zeros(n)
    for f in rng.uniform(150, 3000, 40):
        x += np.sin(2 * np.pi * f * t + rng.uniform(0, 6.28)) / 40
    x = (x * 3 + np.sin(2 * np.pi * 55 * t) * np.exp(-((t * 2) % 1.0) * 12) * 0.35) * np.where(t > secs / 2, 1.0, 0.7)
    x = np.stack([x, 0.97 * x], 1).astype(np.float32)
    return x / np.abs(x).max() * np.float32(10 ** (peak_db / 20))


def tone(db, secs=8.0):
    t = np.arange(int(R * secs)) / R
    x = (10 ** (db / 20) * np.sin(2 * np.pi * 997 * t)).astype(np.float32)
    return np.stack([x, x], 1)


def burst_noise(secs=20, seed=1):
    rng = np.random.default_rng(seed)
    x = (rng.standard_normal((R * secs, 2)) * 0.03).astype(np.float32)
    for k in range(0, R * secs, R // 2):               # a loud noise burst twice a second
        x[k:k + 3000] *= 12.0
    return x / np.abs(x).max() * np.float32(10 ** (-1.0 / 20))


def clipped_input():
    x = np.clip(pseudo_track(secs=10) * 4.0, -1.0, 1.0)      # a hard-clipped source: samples sit at full scale
    assert (np.abs(x) >= 0.9999).sum() > 100
    return x.astype(np.float32)


@pytest.mark.parametrize("make", [lambda: tone(-20.0), lambda: tone(-0.5), burst_noise, pseudo_track, dense_track,
                                  clipped_input])
@pytest.mark.parametrize("family", [None, "house", "rock"])
def test_never_over_the_ceiling_and_never_clips(make, family):
    x = make()
    rep = M.master_buffer(x, R, family)
    assert levels.true_peak_db(x) <= -6.0
    assert rep["true_peak_dbtp"] <= -6.0 and rep["ceiling_met"]
    assert rep["clip_count"] == 0 and (np.abs(x) >= 0.9999).sum() == 0


def test_organic_band_is_reached_by_gain_and_a_mild_limiter():
    for fam, lo, hi in (("rock", 8.0, 12.0), ("jazz", 8.0, 12.0)):
        x = pseudo_track()
        rep = M.master_buffer(x, R, fam)
        assert rep["plr_met"] and lo <= rep["plr_db"] <= hi, rep
        assert rep["max_gain_reduction_db"] <= M.LIMITER_CAP_DB + 0.05


@pytest.mark.parametrize("family", ["house", "techno"])
def test_edm_band_is_reached_when_the_mix_is_dense_enough(family):
    x = dense_track()
    rep = M.master_buffer(x, R, family)
    assert rep["plr_met"] and 6.0 <= rep["plr_db"] <= 8.0, rep
    assert rep["limiter"]["max_gain_reduction_db"] <= M.LIMITER_CAP_DB + 0.05
    assert rep["compressor"]["max_gain_reduction_db"] <= M.COMP_MAX_GR_DB + 1e-6
    # the report matches an independent BS.1770 measurement
    import pyloudnorm
    ref = pyloudnorm.Meter(R).integrated_loudness(x.astype(np.float64))
    assert abs(ref - rep["integrated_lufs"]) < 0.3
    assert rep["max_short_term_lufs"] >= rep["integrated_lufs"] - 0.5


def test_edm_target_not_met_is_reported_not_forced():
    """A punchy mix (PLR ~12) cannot reach 6-8 inside a 3 dB limiter cap: transients win, the report says not met."""
    x = pseudo_track()
    rep = M.master_buffer(x, R, "house")
    assert not rep["plr_met"] and rep["plr_db"] > 8.0
    assert any("target not met" in r for r in rep["reasons"])
    assert rep["limiter"]["max_gain_reduction_db"] <= M.LIMITER_CAP_DB + 0.05
    assert rep["limiter"]["mean_gain_reduction_db"] < 1.0
    assert rep["ceiling_met"] and rep["clip_count"] == 0


def test_transients_are_preserved_on_drum_hits():
    for fam in ("house", "rock"):
        x = pseudo_track()
        rep = M.master_buffer(x, R, fam)
        t = rep["transients"]
        assert t["checked"] and t["hits"] >= 20
        assert t["ok"] and t["median_crest_change_db"] >= M.TRANSIENT_MEDIAN_MIN_DB, t
        assert t["p10_crest_change_db"] >= M.TRANSIENT_P10_MIN_DB, t


def test_transient_check_catches_a_flattened_master():
    """The metric itself: hard-clipping the hits drops the attack-to-body ratio and fails the heuristic."""
    x = pseudo_track()
    env_b = M._env_1ms(x, R)
    on = M.find_onsets(env_b)
    before = M.attack_crest_db(env_b, on)
    flat = np.clip(x, -0.15, 0.15)
    row = M.transient_row(before, on, M._env_1ms(flat, R))
    assert row["checked"] and not row["ok"] and row["median_crest_change_db"] < -1.0


def test_unknown_genre_aims_at_eight():
    rep = M.master_buffer(dense_track(), R, None)
    assert rep["target"]["group"] == "shared" and rep["plr_met"] and 6.0 <= rep["plr_db"] <= 12.0


def test_sine_is_only_gained_not_limited():
    x = tone(-20.0)
    rep = M.master_buffer(x, R, "house")
    assert rep["mode"] == "gain" and rep["fraction_limited"] == 0.0 and rep["limiter"] is None
    assert abs(rep["true_peak_dbtp"] + 6.1) < 0.2
    # a sine's PLR is about 3 dB: under the band, so it is not expanded and the report says so
    assert not rep["plr_met"] and rep["reasons"]


def test_silence_and_short_audio_do_not_crash():
    assert M.master_buffer(np.zeros((R * 3, 2), np.float32), R, "house")["mode"] == "none"
    M.master_buffer(tone(-10.0, secs=0.2), R, "house")


def test_limiter_ramps_in_without_a_step_and_releases_slowly():
    peaks = np.full(4000, 0.1, np.float32)
    peaks[2000] = 1.0
    g = M.limiter_gains(peaks, 0.5, R)
    assert g[2000] <= 0.5 + 1e-6                                   # the peak is under the ceiling
    assert np.abs(np.diff(g[:2000])).max() < 0.1                   # attack is a ramp, not a step
    assert g[2000 + 10] < 1.0 and g[-1] > 0.99                     # released, but not in the next few blocks
    assert g[1990] < 1.0                                           # already down before the peak (look-ahead)


def test_family_mapping_and_deck_vote():
    assert M.plr_target("house")["group"] == "edm" and M.plr_target("ballad")["group"] == "organic"

    class D:
        def __init__(self, f):
            self.info = {"genre": {"family": f}} if f else {}
    assert M.family_of_decks([D("house"), D("house"), D("pop"), D(None)]) == "house"
    assert M.family_of_decks([D(None)]) is None


def test_ears_does_not_flag_a_correct_master_as_too_quiet():
    for fam in ("house", "rock"):
        x = pseudo_track()
        rep = M.master_buffer(x, R, fam)
        quiet = -6.0 - ears_loudness.QUIET_BELOW_CEILING_LU
        assert rep["integrated_lufs"] > quiet, (fam, rep["integrated_lufs"])
        assert rep["plr_db"] >= ears_loudness.PLR_FLOOR_DB


def test_automated_acceptance_passes_for_a_reachable_master_and_fails_for_a_missed_band():
    ok = M.master_buffer(dense_track(), R, "house")
    assert ok["automated_checks_passed"] and not ok["failed_checks"] and all(ok["checks"].values())
    assert ok["spectral"]["checked"] and ok["spectral"]["max_abs_drift_db"] <= M.SPECTRAL_DRIFT_MAX_DB
    ab = ok["matched_loudness_ab"]
    assert ab["checked"] and 0.0 < ab["peak_reduction_db"] <= M.AB_PEAK_REDUCTION_MAX_DB
    missed = M.master_buffer(pseudo_track(), R, "house")            # EDM band not reachable inside the caps
    assert not missed["automated_checks_passed"] and missed["failed_checks"] == ["plr_in_band"]


def test_spectral_check_catches_a_tone_change_and_ignores_a_level_change():
    x = pseudo_track(secs=10)
    b = M.band_levels_db(x, R)
    assert M.spectral_row(b, M.band_levels_db(x * np.float32(0.5), R))["ok"]            # level only
    t = np.arange(len(x)) / R
    dull = np.stack([np.convolve(x[:, 0], np.ones(8) / 8, "same"), np.convolve(x[:, 1], np.ones(8) / 8, "same")], 1)
    assert not M.spectral_row(b, M.band_levels_db(dull.astype(np.float32), R))["ok"]    # highs cut by a moving average
    assert t[-1] > 9


def test_matched_loudness_ab_shows_the_processing_not_the_level():
    x = pseudo_track(secs=25)
    same = M.ab_row(x[:R * 20], x[:R * 20] * np.float32(0.5), R)                  # pure gain: no processing change
    assert same["checked"] and abs(same["peak_reduction_db"]) < 0.2
    squashed = M.ab_row(x[:R * 20], np.clip(x[:R * 20], -0.1, 0.1) * 3, R)
    assert squashed["peak_reduction_db"] > same["peak_reduction_db"] + 1.0


def test_limiter_leaves_audio_under_the_ceiling_bit_identical():
    x = tone(-12.0, secs=2.0)
    ref = x.copy()
    g = M.limiter_gains(M._peaks(x), 10 ** (-6.1 / 20), R)
    assert (g == 1.0).all()
    M._apply(x, 1.0, g, 10 ** (-6.1 / 20))
    assert np.array_equal(x, ref)


def test_limiter_holds_the_true_peak_at_8x_and_moves_the_gain_smoothly():
    from scipy.signal import resample_poly
    x = pseudo_track(secs=6, peak_db=-1.0)
    ceil_db = -6.1
    ceil = 10 ** (ceil_db / 20)
    g = M.limiter_gains(M._peaks(x), ceil, R)
    nb = len(g)
    xs = (np.arange(len(x)) + 0.5) / M.BLOCK - 0.5
    gf = np.interp(xs, np.arange(nb), g).astype(np.float32)
    assert np.abs(np.diff(gf)).max() < 0.005                       # no gain step: it ramps over the look-ahead
    y = x * gf[:, None]
    tp8 = 20 * np.log10(np.abs(resample_poly(y, 8, 1, axis=0)).max())
    assert tp8 <= ceil_db + 0.05 + 0.1                             # ceiling and its 0.1 dB margin, measured at 8x
    assert g.min() < 0.6                                           # it did act on a 5 dB over (0.55 = -5.2 dB)


def test_guard_removes_nan_inf_and_dc_and_the_master_still_holds():
    x = pseudo_track(secs=10)
    x[1000, 0] = np.nan
    x[2000, 1] = np.inf
    x += np.float32(0.02)
    rep = M.master_buffer(x, R, "rock")
    assert rep["guard"]["non_finite_samples"] == 2 and rep["guard"]["dc_removed"]
    assert np.isfinite(x).all() and abs(float(x.mean())) < 1e-3
    assert rep["ceiling_met"] and rep["clip_count"] == 0


def test_true_peak_gate_on_known_vectors():
    # fs/4 sine at 45 degrees: sample peak 0.707, true peak 1.0 (+3.0 dB over the samples)
    n = np.arange(R * 2)
    v = np.sin(np.pi / 2 * n + np.pi / 4).astype(np.float32)
    x = np.stack([v, v], 1) * np.float32(10 ** (-0.5 / 20))
    assert abs(levels.true_peak_db(x) - (-0.5)) < 0.25 and np.abs(x).max() < 0.7
    M.master_buffer(x, R, None)
    assert levels.true_peak_db(x) <= -6.0


def test_family_table_and_gates_versus_targets():
    for f in ("house", "techno", "edm", "trance", "dnb", "dubstep", "trap", "hip_hop", "amapiano", "afrobeats"):
        assert M.plr_target(f)["plr_lo_db"] == 6.0 and M.plr_target(f)["plr_hi_db"] == 8.0
    for f in ("rock", "jazz", "soul", "acoustic", "folk", "classical", "country", "metal"):
        assert M.plr_target(f)["plr_lo_db"] == 8.0 and M.plr_target(f)["plr_hi_db"] == 12.0
    for f in ("pop", "latin", None, "no_such_family"):
        assert M.plr_target(f)["aim_db"] == 8.0
    rep = M.master_buffer(pseudo_track(), R, "house")     # band missed: a reported target, not a failed gate
    assert rep["gates_passed"] and not rep["targets_met"] and not rep["automated_checks_passed"]


def test_family_comes_from_the_record_before_detection(tmp_path):
    import json
    assert M.detect_family(tmp_path) is None                       # nothing there: unknown, no crash
    (tmp_path / "analysis.json").write_text(json.dumps({"genre": {"family": "rock"}}))
    assert M.detect_family(tmp_path)["family"] == "rock"
    (tmp_path / "profile.json").write_text(json.dumps({"genre": {"family": "techno", "margin": 0.3}}))
    assert M.detect_family(tmp_path) == {"family": "techno", "source": "profile.json"}
    (tmp_path / "profile.json").write_text(json.dumps({"genre": {"status": "unavailable", "family": "techno"}}))
    assert M.detect_family(tmp_path)["source"] == "analysis.json"
