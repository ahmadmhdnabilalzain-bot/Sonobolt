"""PR-3: BPM window, octave folding, integer flag. Synthetic beat lists only: these tests prove the decision
logic, not that real songs get the right octave."""
from __future__ import annotations

import numpy as np

from djai.lean.analysis import bpm_window as BW
from djai.lean.analysis import schema

DNB = {"family": "dnb", "margin": 0.4, "rhythm": None}
DUBSTEP = {"family": "dubstep", "margin": 0.4, "rhythm": None}
TRAP = {"family": "trap", "margin": 0.4, "rhythm": None}


def _grid(bpm, dur=120.0, jitter_ms=1.0, seed=0, mode="static", bpb=4):
    rng = np.random.default_rng(seed)
    p = 60.0 / bpm
    t = np.arange(0.5, dur - 0.5, p) + rng.normal(0, jitter_ms / 1000, len(np.arange(0.5, dur - 0.5, p)))
    idx = list(range(0, len(t), bpb))
    return {"mode": mode, "beats": t.tolist(), "downbeats": [float(t[i]) for i in idx],
            "downbeat_beat_index": idx, "beats_per_bar": bpb,
            "tempo_map": [{"start_s": 0.0, "end_s": dur, "bpm": bpm, "start_beat": 0}]}


def test_dnb_87_folds_to_174():
    b = BW.from_grid(_grid(87.0), DNB)
    assert round(b["value"], 1) == 174.0 and b["window"]["folded"] and b["window"]["chosen_by"] == "genre_prior"
    assert b["correction"]["factor"] == 2.0 and b["correction"]["from_value"] == 87.0
    assert b["alternate"]["value"] == 87.0 and not b["octave_ambiguous"]


def test_dubstep_70_folds_to_140_and_keeps_the_half_time_view():
    b = BW.from_grid(_grid(70.0), DUBSTEP)
    assert round(b["value"], 1) == 140.0 and b["correction"]["factor"] == 2.0
    assert b["alternate"]["value"] == 70.0


def test_trap_keeps_both_views():
    for det in (70.0, 140.0):
        b = BW.from_grid(_grid(det), TRAP)
        assert b["value"] == 140.0 and b["alternate"]["value"] == 70.0
        assert 130 <= b["value"] <= 170 and b["window"]["chosen_by"] == "genre_prior"


def test_unknown_genre_leaves_tempo_alone():
    for det in (87.0, 174.0):
        b = BW.from_grid(_grid(det), None)
        assert b["value"] == det and b["correction"] is None and not b["window"]["folded"]
        assert b["window"]["chosen_by"] == "default" and (b["window"]["min"], b["window"]["max"]) == (70, 180)
        assert b["octave_ambiguous"] is True and b["alternate"]["value"] in (87.0, 174.0) != b["value"]
    assert BW.from_grid(_grid(128.0), None)["octave_ambiguous"] is False   # /2 = 64 and x2 = 256 both fall outside


def test_genre_gate_needs_margin_and_fit():
    weak = BW.window_for("dnb", 0.05, 87.0)
    assert weak["chosen_by"] == "default" and weak["hint"]["family"] == "dnb"
    far = BW.window_for("dnb", 0.4, 120.0)                 # no octave of 120 lies in 160-180
    assert far["chosen_by"] == "default"
    assert BW.window_for("dnb", 0.4, 87.0)["chosen_by"] == "genre_prior"
    assert BW.window_for("house", 0.4, 128.0) ["min"] == 118   # other families come from genre_rules.json


def test_weak_genre_is_only_a_hint():
    # margin below the floor: default window, but the dnb hint breaks the 87/174 tie toward 174
    b = BW.from_grid(_grid(87.0), {"family": "dnb", "margin": 0.05, "rhythm": None})
    assert b["value"] == 174.0 and b["window"]["chosen_by"] == "default" and not b["octave_ambiguous"]


def test_half_time_template_counts_without_genre():
    b = BW.from_grid(_grid(140.0), {"family": None, "margin": None, "rhythm": "half_time_trap"})
    assert b["value"] == 70.0 and b["correction"]["factor"] == 0.5


def test_value_already_in_window_unchanged_and_excluded_is_flagged():
    b = BW.from_grid(_grid(172.0), DNB)
    assert b["value"] == 172.0 and b["correction"] is None
    c = BW.choose(40.0)                                    # 40, 80, 20: 80 is inside 70-180 -> fold; 300 BPM too fast
    assert c["factor"] == 2.0
    d = BW.choose(400.0)                                   # 400, 800, 200: none inside
    assert d["window_excluded"] and d["value"] == 400.0 and d["factor"] == 1.0


def test_prior_decides_when_gap_is_decisive():
    assert BW.choose(100.0)["factor"] == 1.0               # only 100 is inside 70-180 (200 out, 50 out)
    c = BW.choose(75.0)                                    # 75 and 150 both inside, prior gap below decisive
    assert c["octave_ambiguous"] and c["value"] == 75.0
    # a gap above the decisive one decides: 72 vs 144 vs 36 -> 36 out; 72 (0.45 oct below 120... close) still tied
    lp = BW.prior_logp(180.0) - BW.prior_logp(90.0)
    assert abs(lp) < BW.priors()["prior"]["decisive_log_gap"]


def test_bars_stay_intact_on_a_fold():
    g = _grid(87.0, jitter_ms=0.0)
    up = BW.fold_grid(g["beats"], g["downbeat_beat_index"], 4, 2.0)
    assert up["downbeats"] == g["downbeats"] and up["beats_per_bar"] == 8
    assert len(up["beats"]) == 2 * len(g["beats"]) - 1
    for i, t in zip(up["downbeat_beat_index"], up["downbeats"]):
        assert up["beats"][i] == t
    assert np.allclose(np.diff(up["beats"]), 60.0 / 174.0, atol=1e-6)
    down = BW.fold_grid(up["beats"], up["downbeat_beat_index"], 8, 0.5)
    assert down["downbeats"] == g["downbeats"] and down["beats_per_bar"] == 4
    assert np.allclose(down["beats"], g["beats"])
    # folded block: downbeat times identical to the unfolded grid
    blk = BW.from_grid(g, DNB)
    assert blk["folded_grid"]["downbeats"] == g["downbeats"] and blk["folded_grid"]["beats_per_bar"] == 8
    h = BW.fold_grid(g["beats"], g["downbeat_beat_index"], 4, 0.5)
    assert h["beats_per_bar"] == 2 and all(h["beats"][i] == t for i, t in zip(h["downbeat_beat_index"], h["downbeats"]))


def test_dynamic_grid_midpoints_follow_the_beats():
    t = np.cumsum(np.linspace(0.8, 0.6, 40))              # ramp
    up = BW.fold_grid(t, [0, 4], 4, 2.0)
    assert np.allclose(up["beats"][1::2], (t[:-1] + t[1:]) / 2)


def test_ambiguous_case_is_flagged_and_candidates_listed():
    b = BW.from_grid(_grid(87.0), None)
    assert b["octave_ambiguous"] and "no decisive evidence" in b["octave_reason"]
    kinds = {c["factor"]: c["kind"] for c in b["candidates"]}
    assert kinds[1.0] == kinds[2.0] == kinds[0.5] == "octave" and kinds[3.0] == "harmonic"
    coh = {c["factor"]: c["coherence"] for c in b["candidates"]}
    assert coh[1.0] > 0.95 and coh[2.0] > 0.95 and coh[0.5] < 0.2


def test_integer_flag_on_constant_but_not_on_drift():
    steady = _grid(128.02, jitter_ms=1.0)
    f = BW.integer_flag(steady["beats"])
    assert f and f["value"] == 128.0 and f["coherence_gain"] > 0
    live = np.cumsum(np.full(200, 60 / 127.6)) + np.random.default_rng(1).normal(0, 0.012, 200)
    live = live + 0.0004 * np.arange(200) ** 1.5 * 0.01
    assert BW.integer_flag(live) is None
    # the flag never rewrites the fitted tempo
    blk = BW.from_grid(steady, None)
    assert blk["integer_flag"]["value"] == 128.0
    assert abs(blk["value"] - 128.02) < 0.05 and blk["value"] != 128.0


def test_integer_flag_skipped_for_dynamic_grids():
    assert BW.from_grid(_grid(128.0, mode="dynamic"), None)["integer_flag"] is None


def test_block_validates_in_a_record_and_degrades_without_a_grid(tmp_path):
    from djai.lean.analysis import record
    assert BW.build(None)["status"] == "not_run"
    ctx = record.TrackContext(track_dir=tmp_path, track_id="t", caches={})
    assert schema.is_status_block(BW.build(ctx))
    root = schema.SCHEMA
    for g, gen in ((_grid(87.0), DNB), (_grid(128.02), None), (_grid(87.0), None)):
        blk = BW.from_grid(g, gen)
        errs: list[str] = []
        schema._check(blk, root["properties"]["bpm"], root, "bpm", errs)
        assert not errs, errs
        assert not schema.leaks({"bpm": blk})


def test_absent_genre_is_unknown():
    from djai.lean.analysis import record
    ctx = record.TrackContext(track_dir=None, track_id="t", caches={"profile": {"genre": {"status": "not_run"}}})
    assert BW._genre_of(ctx) == {"family": None, "margin": None, "rhythm": None}
    ctx.caches = {"profile": {"genre": {"family": "dnb", "ranked": [{"family": "dnb", "score": 0.7},
                                                                    {"family": "pop", "score": 0.4}]}}}
    g = BW._genre_of(ctx)
    assert g["family"] == "dnb" and abs(g["margin"] - 0.3) < 1e-9


# ======================================================================================== package B (items 9-14)
from djai.lean.analysis import coherence as COH


def _env(bpm, dur=120.0, jitter_ms=1.5, seed=0):
    t = np.arange(0.5, dur, 60.0 / bpm)
    t = t + np.random.default_rng(seed).normal(0, jitter_ms / 1000, len(t))
    return COH.envelope_from_times(t)


def _half_time_env(bpm=174.0, dur=120.0):
    """Kicks on every beat of 87 BPM, hats on every beat of 174: both octaves present, 87 stronger."""
    t87 = np.arange(0.5, dur, 60.0 / 87.0)
    t174 = np.arange(0.5, dur, 60.0 / 174.0)
    return COH.envelope_from_times(np.concatenate([t87, t174]), np.concatenate([np.full(len(t87), 1.0),
                                                                               np.full(len(t174), 0.4)]))


def test_fold_to_window_one_candidate_and_excluded_cases():
    assert BW.fold_to_window(87.0, 160, 185)[:2] == (174.0, 2.0)          # only 174 is inside: window decides
    assert BW.fold_to_window(87.0, 70, 90)[1] == 1.0                      # only 87 inside
    v, f, why = BW.fold_to_window(400.0, 70, 180)
    assert (v, f) == (400.0, 1.0) and "inside" in why                    # excluded: detected value kept, reason given


def test_soft_score_breaks_a_tie_only_when_support_is_decisive():
    # default window: 87 and 174 both inside and the plain prior cannot separate them
    assert BW.fold_to_window(87.0, 70, 180)[1] == 1.0
    strong_double = {1.0: {"acf": 0.2, "fourier": 0.2}, 2.0: {"acf": 0.8, "fourier": 0.9}}
    v, f, why = BW.fold_to_window(87.0, 70, 180, support=strong_double)
    assert f == 2.0 and v == 174.0 and "soft score" in why
    strong_single = {1.0: {"acf": 0.8, "fourier": 0.9}, 2.0: {"acf": 0.2, "fourier": 0.2}}
    assert BW.fold_to_window(87.0, 70, 180, support=strong_single)[1] == 1.0
    similar = {1.0: {"acf": 0.5, "fourier": 0.5}, 2.0: {"acf": 0.55, "fourier": 0.5}}
    v, f, why = BW.fold_to_window(87.0, 70, 180, support=similar)
    assert f == 1.0 and "no decisive evidence" in why                    # a small gap leaves the detected value


def test_soft_score_never_overrides_the_hard_rules():
    # one candidate in window: support is ignored
    against = {1.0: {"acf": 1.0, "fourier": 1.0}, 2.0: {"acf": 0.01, "fourier": 0.01}}
    assert BW.fold_to_window(87.0, 160, 185, support=against)[1] == 2.0
    # half-time template outranks the soft score
    assert BW.fold_to_window(140.0, 70, 180, support={1.0: {"acf": 0.1, "fourier": 0.1},
                                                      0.5: {"acf": 0.9, "fourier": 0.9}},
                             rhythm="half_time_trap")[1] == 0.5


def test_window_prior_peaks_in_the_middle_of_the_window():
    assert BW.window_prior_logp(172.0, 160, 185) > BW.window_prior_logp(160.0, 160, 185)
    assert abs(BW.window_prior_logp(float(np.sqrt(160 * 185)), 160, 185)) < 1e-9


def test_from_grid_uses_onset_support_and_records_it():
    g = _grid(87.0)
    env = _half_time_env()
    b = BW.from_grid(g, None, onset=(env, COH.HOP_S))
    assert set(b["tempo_support"]) == {"1.0", "2.0", "0.5"}
    s = b["tempo_support"]
    assert s["2.0"]["fourier"] >= s["1.0"]["fourier"] * 0.9               # the evidence is stored whatever it decides
    plain = BW.from_grid(g, None)
    assert "tempo_support" not in plain and plain["octave_ambiguous"]


def test_integer_snap_accepts_a_clean_128_and_refuses_173_97():
    ok = BW.integer_snap(_grid(128.0, dur=300.0, jitter_ms=1.0)["beats"], 128.0)
    assert ok["accepted"] and ok["candidate"] == 128.0 and ok["support_ratio"] >= 0.85 and ok["hits_from"] == "beats"
    bad = BW.integer_snap(_grid(173.97, dur=300.0, jitter_ms=1.0)["beats"], 173.97)
    assert bad["candidate"] == 174.0 and not bad["accepted"] and bad["drift_if_snapped_ms"] > 50
    assert bad["support_ratio"] < 0.85


def test_integer_snap_uses_drum_hits_when_given_and_refuses_a_far_candidate():
    g = _grid(128.0, dur=120.0, jitter_ms=0.5)
    hits = np.asarray(g["beats"]) + 0.003
    heights = np.where(np.arange(len(hits)) % 4 == 0, 2.0, 1.0)
    r = BW.integer_snap(g["beats"], 128.0, hits=hits, heights=heights)
    assert r["hits_from"] == "onsets" and r["accepted"]
    far = BW.integer_snap(_grid(127.5, jitter_ms=0.5)["beats"], 127.5)               # half a BPM off: reported, refused
    assert far is not None and not far["accepted"] and far["support_ratio"] < 0.3
    assert BW.integer_snap([0.5, 1.0, 1.5], 120.0) is None                           # too few beats


def test_integer_snap_never_changes_the_fitted_value():
    g = _grid(173.97, dur=300.0, jitter_ms=1.0)
    b = BW.from_grid(g, None)
    assert b["value"] == b["detected"] and abs(b["value"] - 173.97) < 0.02
    assert b["integer_snap"]["accepted"] is False
    s = BW.from_grid(_grid(128.0, jitter_ms=0.5), None)
    assert s["integer_snap"]["accepted"] and s["value"] != 128.0 or abs(s["value"] - 128.0) < 0.01


def test_block_carries_the_new_fields_and_still_validates():
    root = schema.SCHEMA
    g = _grid(128.0, jitter_ms=1.0)
    b = BW.from_grid(g, None, second_estimate=64.0)
    assert {"checks", "tempo_map_bounded", "headline", "integer_snap", "second_estimate"} <= set(b)
    assert b["headline"]["average"] == b["headline"]["min"] == b["headline"]["max"] or b["mode"] == "dynamic"
    assert b["second_estimate"]["relation"] == "octave" and b["second_estimate"]["flag"]
    assert BW.from_grid(g, None)["second_estimate"]["status"] == "not_run"
    assert b["checks"]["basis"] == "beat_times" and b["checks"]["fit"]["r_fit"] > 0.95
    assert b["checks"]["tempo_change"]["flag"] == "none" and not b["checks"]["phase_jump_suspect"]
    assert b["tempo_map_bounded"]["max_err_ms"] <= b["tempo_map_bounded"]["eps_ms"]
    for blk in (b, BW.from_grid(_grid(87.0), DNB), BW.from_grid(_grid(128.0, mode="dynamic"), None)):
        errs: list[str] = []
        schema._check(blk, root["properties"]["bpm"], root, "bpm", errs)
        assert not errs, errs
        assert not schema.leaks({"bpm": blk})


def test_headline_follows_the_fold():
    b = BW.from_grid(_grid(87.0), DNB)
    assert b["value"] == 174.0 and b["headline"]["average"] == 174.0 and b["headline"]["octave_factor"] == 2.0


def test_block_flags_a_phase_jump_and_a_tempo_change_without_touching_value():
    p = 60 / 128.0
    t = np.concatenate([0.5 + np.arange(120) * p, 0.5 + p * 120.5 + np.arange(120) * p])
    jump = {"mode": "dynamic", "beats": t.tolist(), "downbeats": [], "downbeat_beat_index": [], "beats_per_bar": 4,
            "tempo_map": [{"start_s": 0.0, "end_s": float(t[-1]), "bpm": 128.0, "start_beat": 0}]}
    b = BW.from_grid(jump, None)
    assert b["checks"]["phase_jump_suspect"] and b["checks"]["tempo_change"]["flag"] == "phase_jump"
    assert b["checks"]["mirror"]["lobes"] and abs(b["value"] - 128.0) < 0.01
    steady = BW.from_grid(_grid(128.0, jitter_ms=1.0), None)
    assert not steady["checks"]["mirror"]["lobes"]
