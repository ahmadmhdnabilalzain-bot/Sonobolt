"""BUILD-LIST item 14: second independent tempo estimator from IOI clusters (study virtualdj F5, F6, F7, F14).
Synthetic onset lists with known truth."""
from __future__ import annotations

import numpy as np
import pytest

from djai.lean.analysis import bpm_window as BW
from djai.lean.analysis import schema
from djai.lean.analysis import xcheck_tempo as X


def _pattern(bpm, dur=60.0, hats=False, jitter_ms=3.0, swing_s=0.0, seed=0):
    rng = np.random.default_rng(seed)
    p = 60.0 / bpm
    kick = np.arange(0.5, dur, p)
    t, s = [kick], [np.full(len(kick), 1.0)]
    if hats:
        h = kick + p / 2 + swing_s
        t.append(h)
        s.append(np.full(len(h), 0.5))
    t, s = np.concatenate(t), np.concatenate(s)
    t = t + rng.normal(0, jitter_ms / 1000, len(t))
    o = np.argsort(t)
    return t[o], s[o]


def _grid(bpm, dur=60.0):
    t = np.arange(0.5, dur, 60.0 / bpm)
    return {"mode": "static", "beats": t.tolist(), "downbeats": [], "downbeat_beat_index": [], "beats_per_bar": 4,
            "tempo_map": [{"start_s": 0.0, "end_s": dur, "bpm": bpm, "start_beat": 0}]}


def test_top_cluster_of_four_on_the_floor_with_offbeat_hats():
    t, s = _pattern(128.0, hats=True)
    est = X.tempo_from_onsets(t, s)
    assert abs(est["bpm"] - 128.0) / 128.0 < 0.01
    cl = X.ioi_clusters(t, s)
    beat = min(cl, key=lambda c: abs(c["period_s"] - 60 / 128.0))
    assert abs(beat["period_s"] - 60 / 128.0) < 0.005                      # 0.469 s +- 5 ms
    assert beat["weight"] >= 0.5 * max(c["weight"] for c in cl)


@pytest.mark.parametrize("bpm", [100.0, 128.0, 174.0])
@pytest.mark.parametrize("jitter", [0.0, 5.0])
def test_tempo_is_found_with_jitter_and_swing(bpm, jitter):
    t, s = _pattern(bpm, hats=True, jitter_ms=jitter, swing_s=0.02)
    est = X.tempo_from_onsets(t, s)
    assert abs(est["bpm"] - bpm) / bpm < 0.01


@pytest.mark.parametrize("bpm", [100.0, 128.0, 174.0])
def test_heavy_jitter_degrades_to_the_right_octave_or_a_near_miss_never_to_nonsense(bpm):
    """10 ms of jitter on every onset (14 ms on an interval, 5 % of an eighth-note gap) smears the clusters: the
    answer may be the double tempo or a few percent off. It must not be unrelated to the truth."""
    t, s = _pattern(bpm, hats=True, jitter_ms=10.0, swing_s=0.02)
    got = X.tempo_from_onsets(t, s)["bpm"]
    assert any(abs(got / (bpm * f) - 1.0) < 0.04 for f in (1.0, 2.0, 0.5))


def test_three_close_clusters_merge_into_one_and_chains_merge_fully():
    # intervals 0.500, 0.510, 0.520 s (the study's bug: the element shifting into the slot was not re-tested)
    t = np.cumsum(np.tile([0.500, 0.510, 0.520], 14))
    cl = X.ioi_clusters(np.concatenate([[0.0], t]))
    near = [c for c in cl if 0.45 < c["period_s"] < 0.58]
    assert len(near) == 1 and abs(near[0]["period_s"] - 0.510) < 0.01


def test_no_two_final_clusters_are_within_one_width_of_each_other():
    """The post-condition of the merge pass (the study's version left the element that shifted into the slot
    untested): random onsets, then every neighbouring pair of clusters is further apart than the width."""
    rng = np.random.default_rng(5)
    for _ in range(5):
        t = np.sort(rng.uniform(0, 30, 120))
        cl = X.ioi_clusters(t)
        per = [c["period_s"] for c in cl]
        assert all(b - a > X.CLUSTER_FRAC * a for a, b in zip(per, per[1:]))


def test_cluster_width_is_proportional_not_fixed():
    # 25 ms apart is two clusters at a 0.3 s interval ... and one at a 2 s interval
    short = X.ioi_clusters(np.cumsum(np.tile([0.300, 0.325], 20)))
    assert len([c for c in short if 0.28 < c["period_s"] < 0.34]) == 2
    long_ = X.ioi_clusters(np.cumsum(np.tile([2.000, 2.025], 12)))
    assert len([c for c in long_ if 1.9 < c["period_s"] < 2.1]) == 1


def test_ranking_uses_boosted_scores_before_cutting():
    # a pattern whose biggest raw cluster is the bar (many 4-beat pairs would not be) must still rank by boost
    t, s = _pattern(120.0, hats=False)
    est = X.tempo_from_onsets(t, s)
    assert abs(est["bpm"] - 120.0) < 1.5 and est["top"][0]["score"] == 1.0
    assert [x["score"] for x in est["top"]] == sorted((x["score"] for x in est["top"]), reverse=True)


def test_short_and_empty_input_do_not_raise():
    for onsets in ([], [1.0], [0.1 * i for i in range(7)]):
        assert X.tempo_from_onsets(onsets)["status"] == "not_run"
        assert X.octave_evidence(onsets, None, 120.0)["status"] == "not_run"
    assert X.ioi_clusters([]) == [] and X.ioi_clusters(np.arange(8) * 5.0) == []     # no interval inside 2.5 s


def test_octave_evidence_eighth_hats_versus_quarter_only():
    t, s = _pattern(87.0, hats=True)
    both = X.octave_evidence(t, s, 87.0)
    assert both["ratio_2x"] >= 0.5 and both["octave_ambiguous"] and both["octave_ambiguity"] == 1.0
    t, s = _pattern(87.0, hats=False)
    single = X.octave_evidence(t, s, 87.0)
    assert single["ratio_2x"] == 0.0 and not single["octave_ambiguous"]
    assert single["ratio_half"] > 0.3          # a pulse always has a two-beat cluster: reported, not used


def test_agreement_classifies_and_handles_not_run():
    t, s = _pattern(128.0, hats=True)
    est = X.tempo_from_onsets(t, s)
    a = X.agreement(128.0, est)
    assert a["relation"] == "agree" and a["exact"] is False or a["exact"] is True
    assert X.agreement(64.0, est)["relation"] == "octave" and X.agreement(64.0, est)["flag"]
    assert X.agreement(128.0, {"status": "not_run", "reason": "x"})["status"] == "not_run"


def test_result_is_deterministic():
    t, s = _pattern(128.0, hats=True)
    assert X.tempo_from_onsets(t, s) == X.tempo_from_onsets(t, s)


def test_five_minute_onset_list_runs_quickly():
    import time
    t, s = _pattern(128.0, dur=300.0, hats=True)
    t0 = time.perf_counter()
    X.tempo_from_onsets(t, s)
    assert time.perf_counter() - t0 < 5.0


# ------------------------------------------------------------------ the bpm block
def test_block_gets_a_second_opinion_and_sets_ambiguity_without_touching_value():
    t, s = _pattern(87.0, hats=True)
    b = BW.from_grid(_grid(87.0), None, xcheck=(t, s))
    assert b["value"] == 87.0 and b["detected"] == 87.0
    xc = b["xcheck_tempo"]
    assert xc["octave_evidence"]["octave_ambiguous"] and b["octave_ambiguous"]
    assert b["alternate"]["value"] == 174.0 and b["alternate"]["source"] == "xcheck_tempo"
    assert "xcheck_tempo" in b["octave_reason"]
    assert b["second_estimate"]["relation"] in {"agree", "octave", "disagree", "three_halves"}
    assert xc["agreement"]["relation"] in {"agree", "octave", "three_halves", "disagree"}
    errs: list[str] = []
    schema._check(b, schema.SCHEMA["properties"]["bpm"], schema.SCHEMA, "bpm", errs)
    assert not errs, errs


def test_block_without_octave_support_is_unchanged_by_the_estimator():
    t, s = _pattern(128.0, hats=False)
    plain = BW.from_grid(_grid(128.0), None)
    with_x = BW.from_grid(_grid(128.0), None, xcheck=(t, s))
    assert with_x["octave_ambiguous"] == plain["octave_ambiguous"] and with_x["alternate"] == plain["alternate"]
    assert with_x["xcheck_tempo"]["agreement"]["relation"] == "agree"


def test_xcheck_never_clears_an_existing_ambiguity():
    t, s = _pattern(87.0, hats=False)
    b = BW.from_grid(_grid(87.0), None, xcheck=(t, s))
    assert b["octave_ambiguous"] is True                # the plain 87 / 174 tie from the window rules stays
    assert b["xcheck_tempo"]["octave_evidence"]["octave_ambiguous"] is False


def test_xcheck_with_too_few_onsets_is_not_run_and_harmless():
    b = BW.from_grid(_grid(128.0), None, xcheck=([1.0, 2.0], [1.0, 1.0]))
    assert b["xcheck_tempo"]["estimate"]["status"] == "not_run" and b["second_estimate"]["status"] == "not_run"
