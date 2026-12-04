"""BUILD-LIST items 12, 13, 14 (hook) and 15: bounded tempo map, headline BPM, tempo-change flag, loop checks.
Synthetic beat lists with known truth."""
from __future__ import annotations

import numpy as np

from djai.lean.analysis import tempo_map as T


def _static(bpm, n=240, t0=0.5, jitter_ms=0.0, seed=0):
    rng = np.random.default_rng(seed)
    return t0 + np.arange(n) * 60.0 / bpm + rng.normal(0, jitter_ms / 1000, n)


def _ramp(a, b, n=64):
    t = [0.0]
    for i in range(n - 1):
        t.append(t[-1] + 60.0 / (a + (b - a) * i / (n - 1)))
    return np.array(t)


def _concat(b1, b2, dur=64.0):
    a = np.arange(0.5, dur, 60 / b1)
    return np.concatenate([a, a[-1] + 60 / b2 * np.arange(1, int(dur * b2 / 60))])


# ------------------------------------------------------------------ item 12: tempo map
def test_click_track_is_one_piece():
    p = T.segments(_static(120.0))
    assert len(p) == 1 and p[0]["bpm"] == 120.0 and p[0]["n_beats"] == 240 and p[0]["start_beat"] == 0


def test_jittered_static_track_is_one_piece_when_eps_exceeds_the_jitter():
    p = T.segments(_static(128.0, jitter_ms=0.5, seed=3), eps_ms=3.0)
    assert len(p) == 1 and abs(p[0]["bpm"] - 128.0) < 0.05


def test_linear_ramp_reconstructs_within_eps():
    t = _ramp(120, 126)
    for eps in (1.0, 2.0, 5.0):
        blk = T.tempo_map_block(t, eps_ms=eps)
        assert blk["max_err_ms"] <= eps                    # measured on the stored fields, rounding included
        assert sum(x["n_beats"] for x in blk["pieces"]) == len(t)
    assert len(T.segments(t, eps_ms=1.0)) > len(T.segments(t, eps_ms=5.0)) > 1


def test_step_change_gives_two_pieces_with_the_cut_at_the_step():
    t = np.concatenate([0.5 + np.arange(32) * 0.5, 16.5 + 60 / 130 * np.arange(1, 33)])
    p = T.segments(t)
    assert len(p) == 2 and abs(p[1]["start_beat"] - 32) <= 1
    assert abs(p[0]["bpm"] - 120.0) < 0.01 and abs(p[1]["bpm"] - 130.0) < 0.01


def test_stored_fields_reproduce_the_beats_within_the_bound():
    t = _ramp(100, 140, n=200)
    blk = T.tempo_map_block(t, eps_ms=2.0)
    rec = T.reconstruct_rounded(T.segments(t, eps_ms=2.0))
    assert np.abs(rec - t[:len(rec)]).max() * 1000 <= 2.0 and blk["eps_ms"] == 2.0
    assert all("_t0" not in p and "_period" not in p for p in blk["pieces"])


def test_too_few_beats():
    assert T.segments([1.0]) == [] and T.tempo_map_block([1.0])["status"] == "not_run"
    assert T.headline([1.0])["status"] == "not_run"


def test_headline_static_has_equal_average_min_max():
    h = T.headline(_static(128.0), mode="static", value=128.0)
    assert h["average"] == h["min"] == h["max"] == 128.0 and abs(h["average_time_weighted"] - 128.0) < 0.01


def test_headline_ramp_sits_inside_the_ramp():
    t = _ramp(120, 126)
    h = T.headline(t, pieces=T.segments(t))
    assert abs(h["average"] - 123.0) < 0.2 and 120 <= h["min"] < h["average"] < h["max"] <= 126.01
    # without pieces the 5-beat estimate gives the same story
    h2 = T.headline(t)
    assert abs(h2["average"] - 123.0) < 0.3 and h2["min"] >= 119.5 and h2["max"] <= 126.5


# ------------------------------------------------------------------ item 13: change flag
def test_steady_track_with_jitter_is_not_flagged():
    for seed in range(3):
        assert T.tempo_change_flags(_static(128.0, n=300, jitter_ms=5.0, seed=seed))["flag"] == "none"


def test_tempo_change_is_flagged_and_located_within_a_bar():
    f = T.tempo_change_flags(_concat(128, 174))
    assert f["flag"] == "tempo_change" and len(f["events"]) == 1
    e = f["events"][0]
    assert abs(e["before_bpm"] - 128) < 1 and abs(e["after_bpm"] - 174) < 1
    boundary = np.arange(0.5, 64.0, 60 / 128)[-1] + 60 / 174           # first beat at the new tempo
    assert abs(e["at_s"] - boundary) <= 4 * 60 / 128                    # one bar


def test_phase_jump_with_unchanged_tempo_is_a_phase_jump_not_a_tempo_change():
    p = 60 / 128.0
    t = np.concatenate([0.5 + np.arange(120) * p, 0.5 + p * 120.4 + np.arange(120) * p])
    f = T.tempo_change_flags(t)
    assert f["flag"] == "phase_jump" and len(f["events"]) == 1
    e = f["events"][0]
    assert abs(e["phase_ms"] - 0.4 * p * 1000) < 10 and abs(e["before_bpm"] - e["after_bpm"]) < 0.2
    assert abs(e["at_s"] - (0.5 + 120 * p)) <= 2 * p


def test_too_few_beats_for_the_flag():
    assert T.tempo_change_flags(_static(120.0, n=20))["flag"] == "not_enough_beats"
    assert T.tempo_change_flags([])["flag"] == "not_enough_beats"


def test_agreement_with_an_independent_change_list():
    t = _concat(128, 174)
    assert T.tempo_change_flags(t, other_points=[63.5])["agreement"] == "agree"
    assert T.tempo_change_flags(t, other_points=[])["agreement"] == "only_windows"
    assert T.tempo_change_flags(_static(128.0, n=300), other_points=[40.0])["agreement"] == "only_other"
    assert T.tempo_change_flags(_static(128.0, n=300), other_points=[])["agreement"] == "none"


# ------------------------------------------------------------------ item 15: loop length
def test_loop_candidates_contain_the_truth_for_every_bar_count_and_tempo():
    for bpm in (90, 100, 120, 128, 140, 170):
        for bars in (1, 2, 4, 8):
            secs = 60.0 * bars * 4 / bpm
            if secs > T.LOOP_MAX_S:
                continue
            cands = T.bpm_from_length(secs, bars=(1, 2, 4, 8), window=(60.0, 190.0))
            assert any(abs(c["bpm"] - bpm) < 0.01 for c in cands), (bpm, bars)


def test_loop_check_matches_flags_a_double_time_error_and_is_ambiguous_when_both_octaves_fit():
    secs = 8.0                                                  # 4 bars at 120
    ok = T.loop_check(120.5, secs)
    assert ok["applicable"] and not ok["low_confidence"] and ok["matched"]["bars"] == 4 and not ok["octave_ambiguous"]
    assert T.loop_check(240.0, secs)["low_confidence"] and T.loop_check(60.0, secs)["low_confidence"]
    both = T.loop_check(180.0, 60 * 4 * 4 / 90.0)               # 4 bars at 90 also reads as 8 bars at 180
    assert both["octave_ambiguous"]                             # length alone cannot reject a 2x error here


def test_loop_check_does_not_apply_to_songs_or_impossible_lengths():
    assert T.loop_check(120, 200.0)["applicable"] is False
    assert T.loop_check(120, 0.0)["applicable"] is False and T.loop_check(0, 8.0)["applicable"] is False
    assert T.loop_check(120, 1.0)["applicable"] is False          # no bar count lands the tempo in the window


def test_snap_to_whole_bars():
    secs = 4 * 4 * 60 / 127.0                                    # 4 bars cut at 127 BPM
    r = T.snap_to_whole_bars(126.94, secs)
    assert r["snapped"] and abs(r["bpm"] - 127.0) < 0.001 and r["bars"] == 4
    odd = T.snap_to_whole_bars(127.0, 4.37 * 4 * 60 / 127.0)     # 4.37 bars: not a loop
    assert odd["snapped"] is False and odd["bpm"] == 127.0
    assert T.snap_to_whole_bars(127.0, 0.0)["snapped"] is False


# ------------------------------------------------------------------ item 14 hook
def test_second_estimator_hook_classifies_relations_and_is_not_run_without_one():
    assert T.compare_estimates(120, None)["status"] == "not_run"
    assert T.compare_estimates(120, 120.5)["relation"] == "agree" and not T.compare_estimates(120, 120.5)["flag"]
    assert T.compare_estimates(120, 240)["relation"] == "octave" and T.compare_estimates(120, 60)["relation"] == "octave"
    assert T.compare_estimates(120, 180)["relation"] == "three_halves" and T.compare_estimates(120, 80)["relation"] == "three_halves"
    d = T.compare_estimates(120, 133)
    assert d["relation"] == "disagree" and d["flag"]
