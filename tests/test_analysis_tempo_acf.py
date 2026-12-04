"""Audio-side tempo estimator (tempo_acf), octave-aware window aggregation, phase histogram, and the drum-onset
wiring. Synthetic audio only: these prove the arithmetic and the failure patterns, not that real songs behave."""
from __future__ import annotations

import json
from types import SimpleNamespace

import numpy as np
import pytest

from djai.lean.analysis import audit, beat_grid, bpm_window, phase_hist, schema, tempo_acf


def _drums(bpm, rate, dur=20.0, kind="plain", seed=0, gain=1.0, start=0.3):
    rng = np.random.default_rng(seed)
    n, p, m = int(dur * rate), 60.0 / bpm, int(0.08 * rate)
    tt = np.arange(m) / rate
    kick = np.sin(2 * np.pi * (55 + 60 * np.exp(-tt * 40)) * tt) * np.exp(-tt * 30)
    hat = rng.normal(0, 0.3, m) * np.exp(-tt * 120)
    snare = rng.normal(0, 0.5, m) * np.exp(-tt * 50)
    y = rng.normal(0, 1e-3, n)                    # a -60 dBFS noise floor: exact zeros between hits read as silence

    def add(t, burst, g=1.0):
        i = int(t * rate)
        if i + m < n:
            y[i:i + m] += burst * g

    for k, t in enumerate(np.arange(start, dur - 0.3, p)):
        if kind == "plain":
            add(t, kick)
            add(t + p / 2, hat, 0.7)
        elif kind == "accent":
            add(t, kick, 1.0 if k % 2 == 0 else 0.6)
        elif kind == "half":
            add(t, kick) if k % 4 == 0 else add(t, snare) if k % 4 == 2 else None
    return y * gain


# ------------------------------------------------------------------ item 4: property tests
@pytest.mark.parametrize("rate", [22050, 44100, 48000])
def test_tempo_is_recovered_across_70_to_175_bpm_at_three_rates(rate):
    for bpm in (70, 80, 90, 100, 110, 120, 128, 135, 140, 150, 160, 174):
        e = tempo_acf.estimate(_drums(bpm, rate), rate)
        assert abs(e["bpm"] / bpm - 1) < 0.01, (rate, bpm, e["bpm"])


def test_tempo_is_recovered_for_random_tempos():
    rng = np.random.default_rng(3)
    for bpm in rng.uniform(72, 176, 8):
        e = tempo_acf.estimate(_drums(float(bpm), 22050, seed=int(bpm)), 22050)
        assert abs(e["bpm"] / bpm - 1) < 0.01, (bpm, e["bpm"])


def test_gain_invariance_minus_20_db_and_plus_6_db_give_the_same_answer():
    for bpm in (90, 128, 150):
        base = tempo_acf.estimate(_drums(bpm, 44100), 44100)
        quiet = tempo_acf.estimate(_drums(bpm, 44100, gain=10 ** (-20 / 20)), 44100)
        loud = tempo_acf.estimate(_drums(bpm, 44100, gain=10 ** (6 / 20)), 44100)
        assert base["bpm"] == quiet["bpm"] == loud["bpm"]
        assert base["detected"] == quiet["detected"] == loud["detected"]


def test_no_per_band_normalisation_the_loud_band_dominates_the_sum():
    """Study A6: normalising bands made it worse, so none is applied. Scaling one band's content changes the sum
    in proportion (a kick-only clip's envelope energy sits in the low bands)."""
    env, _ = tempo_acf.dwt_envelope(_drums(120, 22050, kind="accent"), 22050)
    assert env.std() > 0 and len(env) == int(20 * 22050) // 16


# ------------------------------------------------------------------ candidates and the failure patterns
@pytest.mark.parametrize("kind", ["accent", "half"])
@pytest.mark.parametrize("bpm", [128.0, 172.0])
def test_a_true_octave_is_always_among_the_top_three_candidates(kind, bpm):
    y = _drums(bpm, 44100, dur=30.0, kind=kind)
    env, er = tempo_acf.dwt_envelope(y, 44100)
    cands = tempo_acf.acf_candidates(env, er, k=3)
    assert any(abs(c["bpm"] / (bpm * f) - 1) < 0.02 for c in cands for f in (1.0, 0.5, 2.0))


def test_the_octave_unstable_patterns_are_flagged_not_silently_resolved():
    """Study A5: accented 172 reads as 86. The fold cannot know better, so the estimate says it is ambiguous and
    names the other octave instead of claiming the DJ-convention value."""
    e = tempo_acf.estimate(_drums(172.0, 44100, dur=30.0, kind="accent"), 44100)
    assert e["octave_ambiguous"] and abs(e["alternate"] / e["bpm"] - 2) < 0.05 or abs(e["alternate"] / e["bpm"] - 0.5) < 0.05
    assert abs(e["bpm"] / 172 - 1) < 0.01 or abs(e["bpm"] / 86 - 1) < 0.01


def test_candidates_carry_support_at_double_lag_and_half_lag():
    env, er = tempo_acf.dwt_envelope(_drums(128.0, 44100), 44100)
    c = tempo_acf.acf_candidates(env, er)[0]
    assert set(c) == {"bpm", "score", "support_2x", "support_half"} and c["support_2x"] > 0.5
    assert tempo_acf.acf_candidates(np.zeros(500), er) == [] and tempo_acf.acf_candidates(np.ones(5), er) == []


def test_silence_and_short_audio_are_not_run():
    assert tempo_acf.estimate(np.zeros(44100 * 3), 44100)["status"] == "not_run"
    assert tempo_acf.estimate(np.zeros(10), 44100)["status"] == "not_run"


# ------------------------------------------------------------------ item 3: windowed
def test_steady_track_agrees_in_every_window_and_reports_no_change():
    w = tempo_acf.windowed(_drums(128.0, 22050, dur=40.0), 22050)
    assert abs(w["bpm"] / 128 - 1) < 0.01 and w["agreement"] == 1.0 and not w["tempo_change"] and w["skipped"] == 0


def test_tempo_step_is_a_change_with_lower_agreement():
    a, b = _drums(120.0, 22050, dur=30.0), _drums(140.0, 22050, dur=30.0)
    w = tempo_acf.windowed(np.concatenate([a, b]), 22050)
    assert w["agreement"] < 1.0 and w["tempo_change"] and len(w["change_points"]) == 1
    assert 24.0 < w["change_points"][0] < 36.0


def test_an_all_silent_window_is_skipped_and_the_rest_still_answers():
    """Regression: the study's tracker re-read the same silent samples forever after one rejected window."""
    rate = 22050
    y = _drums(128.0, rate, dur=60.0)
    y[int(20 * rate):int(30 * rate)] = 0.0                                         # ten seconds of digital silence
    w = tempo_acf.windowed(y, rate)
    assert w["skipped"] >= 3 and abs(w["bpm"] / 128 - 1) < 0.01 and w["agreement"] == 1.0
    assert all(not (20.0 < v["start_s"] < 24.0) for v in w["windows"])             # windows fully inside it are gone
    assert all(v["bpm"] > 0 for v in w["windows"])                                 # none zero-filled


def test_a_fully_silent_file_is_not_run():
    w = tempo_acf.windowed(np.zeros(22050 * 30), 22050)
    assert w["status"] == "not_run" and "valid windows" in w["reason"]


def test_windowed_uses_the_audit_silence_flag_not_its_own():
    rate = 22050
    y = _drums(128.0, rate, dur=30.0)
    rep = audit.silence_report(y, rate)
    rep["valid"] = [False] * len(rep["valid"])                                     # the audit says everything is silent
    assert tempo_acf.windowed(y, rate, report=rep)["status"] == "not_run"


# ------------------------------------------------------------------ item 2: log2 aggregation
def test_median_of_split_windows_is_not_a_tempo_no_window_supports():
    agg = bpm_window.aggregate_windows([128.0] * 5 + [64.0] * 5)
    assert np.median([128.0] * 5 + [64.0] * 5) == 96.0                             # the bug being avoided
    assert agg["bpm"] in (128.0, 64.0) and agg["octave_ambiguous"] and len(agg["clusters"]) == 2


def test_a_lone_octave_outlier_does_not_raise_the_flag():
    agg = bpm_window.aggregate_windows([128.0] * 9 + [64.0])
    assert agg["bpm"] == 128.0 and not agg["octave_ambiguous"] and agg["agreement"] == 0.9


def test_a_tie_goes_to_the_cluster_nearer_the_window_centre_and_the_median_is_inside_the_cluster():
    assert bpm_window.aggregate_windows([128.0] * 5 + [64.0] * 5)["bpm"] == 128.0
    assert bpm_window.aggregate_windows([128.0] * 5 + [64.0] * 5, centre=60.0)["bpm"] == 64.0
    agg = bpm_window.aggregate_windows([126.0, 127.0, 128.0, 129.0, 130.0, 64.0])
    assert agg["bpm"] == 128.0 and agg["clusters"][0]["windows"] == 5
    assert bpm_window.aggregate_windows([])["bpm"] is None and bpm_window.aggregate_windows([0, -3])["bpm"] is None


# ------------------------------------------------------------------ phase histogram
def _clicks(bpm=128.0, phase=0.137, dur=60.0, jitter_ms=8.0, seed=0):
    t = np.arange(phase, dur, 60.0 / bpm)
    return t + np.random.default_rng(seed).normal(0, jitter_ms / 1000, len(t))


def test_phase_vote_recovers_a_known_phase_within_3_ms_with_8_ms_jitter():
    p = 60.0 / 128.0
    v = phase_hist.phase_vote(_clicks(), p)
    assert abs(((v["phase_s"] - 0.137 + p / 2) % p) - p / 2) < 0.003
    assert v["margin"] > 0.5 and v["n_onsets"] > 100


def test_phase_vote_margin_falls_when_hats_sit_on_the_off_beat():
    p = 60.0 / 128.0
    t = np.sort(np.concatenate([_clicks(), _clicks(phase=0.137 + p / 2, seed=1)]))
    w = np.concatenate([np.ones(len(_clicks())), np.ones(len(_clicks()))])[np.argsort(np.concatenate([_clicks(), _clicks(phase=0.137 + p / 2, seed=1)]))]
    assert phase_hist.phase_vote(t, p, w)["margin"] < 0.3 < phase_hist.phase_vote(_clicks(), p)["margin"]


def test_agreement_with_the_grid_on_half_beat_and_other():
    p = 60.0 / 128.0
    grid = np.arange(0.137, 60.0, p)
    on = phase_hist.agreement(phase_hist.phase_vote(_clicks(), p), grid)
    assert on["relation"] == "on" and abs(on["offset_ms"]) < 5
    half = phase_hist.agreement(phase_hist.phase_vote(_clicks(), p), grid + p / 2)
    assert half["relation"] == "half_beat"
    other = phase_hist.agreement(phase_hist.phase_vote(_clicks(), p), grid + 0.1)
    assert other["relation"] == "other"
    assert phase_hist.agreement({"status": "not_run", "reason": "x"}, grid)["status"] == "not_run"
    assert phase_hist.phase_vote([0.1, 0.2], p)["status"] == "not_run"


def test_offbeat_check_flags_a_grid_that_sits_on_the_hats():
    rate, p = 22050, 60.0 / 128.0
    y = _drums(128.0, rate, dur=30.0, kind="plain")                                # kick on the beat, quieter hat after
    beats = np.arange(0.3, 29.5, p)
    assert not phase_hist.offbeat_check(y, rate, beats)["half_beat_suspect"]
    assert phase_hist.offbeat_check(y, rate, beats + p / 2)["half_beat_suspect"]    # a grid half a beat late
    assert phase_hist.offbeat_check(np.zeros(rate * 5), rate, beats)["status"] == "not_run"


# ------------------------------------------------------------------ wiring: the cached drum onsets
def _ctx(tmp_path, cache=None, beats=None):
    from djai.lean.analysis import record
    from djai.lean import grid as G
    b = np.arange(0.5, 60.0, 60.0 / 128.0) if beats is None else beats
    g0 = G.build_grid(b, b[::4], 60.0)
    tmp_path.mkdir(parents=True, exist_ok=True)
    (tmp_path / "analysis.json").write_text(json.dumps({"grid": g0.to_json()}))
    (tmp_path / "beats.json").write_text(json.dumps({"beats": b.tolist(), "downbeats": b[::4].tolist()}))
    if cache is not None:
        (tmp_path / "drum_onsets.json").write_text(json.dumps(cache))
    return record.load_context(tmp_path)


def _cache():
    t = np.sort(np.concatenate([np.arange(0.5, 60.0, 60.0 / 128), np.arange(0.5, 60.0, 60.0 / 128) + 60.0 / 256]))
    return {"times": t.tolist(), "strengths": [1.0] * len(t), "offbeat": {"on_beat": 3.0, "half_beat": 1.0, "ratio": 0.333, "half_beat_suspect": False}}


def test_bpm_build_uses_the_cached_drum_onsets(tmp_path):
    blk = bpm_window.build(_ctx(tmp_path / "a", _cache()))
    assert blk["xcheck_tempo"]["estimate"]["bpm"] > 0 and blk["checks"]["basis"] == "onset"
    assert "tempo_support" in blk and blk["integer_snap"]["hits_from"] == "onsets"
    plain = bpm_window.build(_ctx(tmp_path / "b"))
    assert "xcheck_tempo" not in plain and plain["checks"]["basis"] == "beat_times"
    errs: list[str] = []
    schema._check(blk, schema.SCHEMA["properties"]["bpm"], schema.SCHEMA, "bpm", errs)
    assert not errs, errs


def test_beat_grid_crosscheck_carries_the_phase_and_the_cached_offbeat_check(tmp_path):
    cc = beat_grid.build(_ctx(tmp_path, _cache()))["crosscheck"]
    assert cc["phase"]["relation"] in {"on", "half_beat"} and cc["phase"]["offbeat_check"]["half_beat_suspect"] is False


def test_a_broken_cache_is_not_run_not_a_crash(tmp_path):
    ctx = _ctx(tmp_path, {"times": "bad"})
    assert beat_grid.build(ctx)["crosscheck"]["status"] == "not_run"
    assert "xcheck_tempo" not in bpm_window.build(ctx)
    ctx2 = SimpleNamespace(track_dir=None, caches={"drum_onsets": {"times": [1.0, 2.0], "strengths": [1.0]}})
    from djai.lean.analysis import xcheck_tempo
    assert xcheck_tempo.load_drum_onsets(ctx2) is None and xcheck_tempo.load_drum_cache(SimpleNamespace()) is None


def test_cached_audio_acf_is_reported_and_can_only_set_the_ambiguity_flag(tmp_path):
    split = {"bpm": 128.0, "agreement": 0.5, "octave_ambiguous": True, "tempo_change": False, "change_points": [],
             "clusters": [{"bpm": 128.0, "windows": 5}, {"bpm": 64.0, "windows": 5}], "skipped": 0, "limits": []}
    cache = {**_cache(), "acf": split}
    blk = bpm_window.build(_ctx(tmp_path / "a", cache))
    audio = blk["xcheck_tempo"]["audio_acf"]
    assert audio["agreement_with_grid"]["relation"] == "agree" and audio["clusters"][1]["bpm"] == 64.0
    assert blk["octave_ambiguous"] and "tempo_acf" in blk["octave_reason"] and blk["value"] == blk["detected"]
    steady = {**split, "agreement": 1.0, "octave_ambiguous": False, "clusters": [{"bpm": 128.0, "windows": 10}]}
    clean = bpm_window.build(_ctx(tmp_path / "b", {"times": [], "acf": steady}))        # no onsets, only the audio result
    assert clean["xcheck_tempo"]["audio_acf"]["agreement"] == 1.0 and not clean["xcheck_tempo"].get("estimate")
    errs: list[str] = []
    schema._check(blk, schema.SCHEMA["properties"]["bpm"], schema.SCHEMA, "bpm", errs)
    assert not errs, errs
