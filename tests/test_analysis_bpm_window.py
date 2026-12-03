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
