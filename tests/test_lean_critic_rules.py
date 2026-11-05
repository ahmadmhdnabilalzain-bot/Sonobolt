"""The DJ-set study's rules and the owner's "instrumental with instrumental" in the per-join judge.

Synthetic signals: these establish that each rule reads what it says, not that its limit is right. The study's limits come
from 5 sets and no ear; the instrumental limit from one join the owner rejected and 2 he called fine.
"""
from __future__ import annotations

import json
from types import SimpleNamespace

import numpy as np
import pytest

from djai.lean.ears import calibration as C
from djai.lean.ears import transition_judge as tj
from djai.lean.ears.common import SR
from djai.lean.ears.report import _study_section, strict_score

STD = tj.load_standards()
BAR_S = 2.0
RATE = SR                                # the fake render runs at the critic's rate, so nothing resamples


def _rows(**study) -> dict:
    return {r["id"]: r for r in tj.study_rules(study, STD)}


def _rated(**study) -> float:
    return tj.rate_join({"seconds": 20.0, "bars": 8, "study": study}, STD)["rating"]


# ---------------------------------------------------------------- the rules as data
def test_every_rule_in_the_study_is_read_and_nothing_on_its_do_not_use_list():
    set_level = {"zone_variety", "one_shape", "kick_gap_in_set"}
    assert set(STD["study_rules"]) == set(tj.JOIN_RULES) | set_level | {"scratch_shape"}
    assert not {r for r in STD["study_rules"] if any(w in r for w in ("filter", "loop", "brake", "swap", "vocal_on_vocal"))}
    assert tj.FAMILIES == ("quick_cut", "short_blend", "long_blend")      # classify's loop, brake, filter labels stay out


def test_every_row_names_its_measure_evidence_and_says_provisional():
    rows = _rows(exit_low_end_db=-4.0, entry_low_end_db=-1.0, both_bass_bars=6, tempo_gap_pct=18.0, zone_lowest_drums_db=0.0,
                 zone_bars=12, vocal_near_seam=False, tempo_drift_pct=9.0, energy_step_lu=6.0, zone_level_lu=-7.0,
                 cut_from_beat_ms=90.0, camelot_distance=6)
    assert len(rows) == 11
    for r in rows.values():
        assert r["measure"] and r["says"] and r["evidence"] and "no ear" in r["provisional"]
    assert all(r["limit"] for r in rows.values() if r["id"] != "key_soft")


@pytest.mark.parametrize("rule,study,flag", [
    ("exit_low_end", {"exit_low_end_db": -4.0}, True), ("exit_low_end", {"exit_low_end_db": -18.0}, False),
    ("double_bass_stem", {"both_bass_bars": 5}, True), ("double_bass_stem", {"both_bass_bars": 4}, False),
    ("tempo_drift", {"tempo_drift_pct": 9.8}, True), ("tempo_drift", {"tempo_drift_pct": 1.0}, False),
    ("zone_level", {"zone_level_lu": -6.0}, True), ("zone_level", {"zone_level_lu": 3.0}, True), ("zone_level", {"zone_level_lu": 0.0}, False),
    ("cut_on_beat", {"cut_from_beat_ms": 61.0}, True), ("cut_on_beat", {"cut_from_beat_ms": 10.0}, False),
])
def test_rule_flags_at_its_limit(rule, study, flag):
    assert (_rows(**study)[rule]["status"] == "flag") is flag


def test_big_gap_rules_only_apply_over_8_percent():
    small = dict(tempo_gap_pct=3.0, zone_lowest_drums_db=0.0, zone_bars=12, vocal_near_seam=False)
    assert not {k for k in _rows(**small) if k.startswith("big_gap")}
    big = _rows(**{**small, "tempo_gap_pct": 18.5})
    assert all(big[k]["status"] == "flag" for k in ("big_gap_drums", "big_gap_zone", "big_gap_vocal"))
    good = _rows(tempo_gap_pct=18.5, zone_lowest_drums_db=-30.0, zone_bars=4, vocal_near_seam=True)
    assert all(good[k]["status"] == "ok" for k in ("big_gap_drums", "big_gap_zone", "big_gap_vocal"))


# ---------------------------------------------------------------- what they may cost
def test_advisory_rules_never_lower_a_rating_alone():
    assert _rows(entry_low_end_db=0.0)["entry_low_end"]["advisory"] and _rows(energy_step_lu=9.0)["energy_step"]["advisory"]
    assert _rated(entry_low_end_db=0.0, energy_step_lu=9.0) == _rated()


def test_key_never_flags_never_costs_and_never_blocks():
    r = _rows(camelot_distance=6)["key_soft"]
    assert r["status"] == "reported" and _rated(camelot_distance=6) == _rated()
    j = {"seam": 0, "out": "a", "in": "b", "time_s": 1.0, "rating": 9.0, "study_rules": [r]}
    assert not tj.findings_of({"joins": [j]}, STD) and not tj.advisory_of({"joins": [j]})


def test_flagged_rule_costs_and_big_gap_costs_more():
    base = _rated()
    assert _rated(exit_low_end_db=-4.0) == pytest.approx(base - STD["study_rule_cost"])
    assert _rated(tempo_gap_pct=18.0, zone_bars=12) == pytest.approx(base - STD["study_rule_cost_big_gap"])


def test_no_study_finding_can_block_a_mix_alone():
    rows = tj.study_rules(dict(exit_low_end_db=-4.0, tempo_gap_pct=18.0, zone_bars=12, zone_lowest_drums_db=0.0, vocal_near_seam=False), STD)
    j = {"seam": 0, "out": "a", "in": "b", "time_s": 1.0, "rating": 9.0, "study_rules": rows}
    set_rows = tj.set_rules([{"study": {"join_bars": 8, "family": "long_blend"}}] * 9, STD)
    found = tj.findings_of({"joins": [j], "set_rules": set_rows}, STD)
    assert found and all(f.severity * f.confidence < 0.5 for f in found)
    assert {"study_big_gap_drums", "study_one_shape", "study_zone_variety"} <= {f.code for f in found}


def test_advisory_rules_go_to_the_advisory_list_only():
    rows = tj.study_rules(dict(entry_low_end_db=0.0), STD)
    j = {"seam": 0, "out": "a", "in": "b", "time_s": 1.0, "rating": 9.0, "study_rules": rows}
    assert not tj.findings_of({"joins": [j]}, STD)
    assert [f.code for f in tj.advisory_of({"joins": [j]})] == ["study_entry_low_end"]


# ---------------------------------------------------------------- whole-set rules
def _set(**over):
    return {r["id"]: r for r in tj.set_rules(over["joins"], STD)}


def test_one_shape_and_zone_variety_read_the_set():
    same = [{"study": {"join_bars": 8, "family": "long_blend", "kick_gap_bars": 0}}] * 9
    r = _set(joins=same)
    assert r["one_shape"]["status"] == "flag" and r["one_shape"]["value"] == 1.0 and "9 of 9" in r["one_shape"]["says"]
    assert r["zone_variety"]["status"] == "flag" and r["zone_variety"]["value"] == 0.0
    assert r["kick_gap_in_set"]["status"] == "flag" and r["kick_gap_in_set"]["advisory"]
    mixed = [{"study": {"join_bars": b, "family": f, "kick_gap_bars": g}} for b, f, g in
             [(0, "quick_cut", 1), (0, "quick_cut", 0), (4, "short_blend", 0), (5, "short_blend", 1), (6, "short_blend", 0),
              (8, "long_blend", 0), (12, "long_blend", 0), (16, "long_blend", 0)]]
    r = _set(joins=mixed)
    assert all(r[k]["status"] == "ok" for k in ("one_shape", "zone_variety", "kick_gap_in_set"))


def test_kick_gap_needs_8_joins():
    assert "kick_gap_in_set" not in _set(joins=[{"study": {"kick_gap_bars": 0}}] * 7)


def test_critique_says_one_shape_and_big_gap_in_plain_words():
    rows = tj.study_rules(dict(tempo_gap_pct=18.5, zone_lowest_drums_db=0.0, zone_bars=4, vocal_near_seam=True), STD)
    judged = {"joins": [{"name": "35 -> 33", "timestamp": "10:15", "study_rules": rows}],
              "set_rules": tj.set_rules([{"study": {"join_bars": 8, "family": "long_blend"}}] * 9, STD)}
    text = "\n".join(_study_section(judged))
    assert "One shape on every join: 9 of 9" in text and "no ear has checked" in text
    assert "A big tempo gap, and the drums never fall away" in text and "big_gap_zone" in text and "big_gap_vocal" in text
    quiet = "\n".join(_study_section({"joins": [], "set_rules": []}))
    assert "no join here crosses a tempo gap over 8 %" in quiet


# ---------------------------------------------------------------- a fake render from synthetic signals
def _tone(seconds: float, hz: float, db: float = -20.0) -> np.ndarray:
    n = int(seconds * SR)
    return (10 ** (db / 20) * np.sqrt(2) * np.sin(2 * np.pi * hz * np.arange(n) / SR)).astype(np.float32)


def _render(decks: dict[int, np.ndarray], vocals: dict[int, np.ndarray], mix: np.ndarray, *, tempo=None, plans=None, chorus=None, tmp=None):
    """Two decks in bars of 2 s. Deck k's prepared bar 0 starts at bar ``starts[k]``."""
    bars = len(mix) // (2 * SR)
    starts = {0: 0, 1: 24}
    d = [{"solo_s": (0.0, 48.0), "track": {"djedit": {"plan": {"segments": (plans or {}).get(0)}} if plans else {}}},
         {"solo_s": (48.0, float(bars) * BAR_S), "track": {"djedit": {"plan": {"segments": (plans or {}).get(1)}} if plans else {}}}]
    tl = SimpleNamespace(
        decks=d, bpb=4, tempo=np.asarray(tempo if tempo is not None else [120.0] * (bars + 1), float),
        bar_time=lambda g: float(g) * BAR_S, bar_at=lambda t: float(t) / BAR_S, beat_s=lambda t: 0.5,
        beats_between=lambda a, b: list(np.arange(np.ceil(a * 2) / 2, b, 0.5)),
        native_bar_at=lambda k, t: float(t) / BAR_S - starts[k])

    def signal(k, a, b, kind="deck"):
        x = (decks if kind == "deck" else vocals).get(k)
        return None if x is None else x[int(max(a, 0) * SR):int(b * SR)]
    dirs = []
    if chorus is not None:
        (tmp / "structure.json").write_text(json.dumps({"sections": [
            {"label": "chorus", "start_bar": a, "end_bar": b} for a, b in chorus]}), encoding="utf-8")
        dirs = [tmp]
    return SimpleNamespace(timeline=tl, rate=RATE, duration=len(mix) / SR, report={}, deck_signal=lambda k, a, b, kind="deck", step=1: signal(k, a, b, kind),
                           track_dirs=lambda name: dirs, seg=lambda a, b, mono=True: mix[int(max(a, 0) * SR):int(b * SR)])


SEAM = {"out": "a", "in": "b", "out_index": 0, "in_index": 1, "index": 0}
JOIN = {"a": 48.0, "b": 60.0}                        # a 6-bar join at bars 24-30


def _silent_except(total: float, spans: list[tuple[float, float]], hz=500.0) -> np.ndarray:
    x = np.zeros(int(total * SR), np.float32)
    for a, b in spans:
        t = _tone(b - a, hz)
        x[int(a * SR):int(a * SR) + len(t)] = t
    return x


def test_instrumental_counts_bars_with_no_voice_across_the_join():
    # voice stops at the join's start and comes back 9 bars later: the 35 -> 33 shape
    bed = _tone(120.0, 300.0)
    ctx = _render({0: bed, 1: bed}, {0: _silent_except(120.0, [(0.0, 48.0)]), 1: _silent_except(120.0, [(66.0, 120.0)])}, bed)
    m = tj.measure_instrumental(ctx, SEAM, JOIN)
    assert m["bars"] == 9 and m["start_s"] == 48.0 and m["end_s"] == 66.0 and m["hook_known"] is False
    j = {"seam": 0, "out": "a", "in": "b", "name": "a -> b", "instrumental": m, "rating": 9.0, "time_s": 60.0}
    f = tj.instrumental_findings({"joins": [j]}, STD)
    assert len(f) == 1 and f[0].code == "instrumental_on_instrumental" and f[0].evidence["bars"] == 9
    assert "9 bars" in f[0].title and f[0].confidence == 0.4                  # structure unknown: voice only


def test_instrumental_does_not_fire_when_a_voice_carries_the_join():
    # his fine joins read 0: the outgoing vocal runs up to the handover and the next one starts there
    bed = _tone(120.0, 300.0)
    ctx = _render({0: bed, 1: bed}, {0: _silent_except(120.0, [(0.0, 60.0)]), 1: _silent_except(120.0, [(60.0, 120.0)])}, bed)
    m = tj.measure_instrumental(ctx, SEAM, JOIN)
    assert m["bars"] == 0
    assert not tj.instrumental_findings({"joins": [{"instrumental": m}]}, STD)


def test_a_short_gap_under_the_limit_is_measured_but_not_a_finding():
    bed = _tone(120.0, 300.0)
    ctx = _render({0: bed, 1: bed}, {0: _silent_except(120.0, [(0.0, 54.0)]), 1: _silent_except(120.0, [(62.0, 120.0)])}, bed)
    m = tj.measure_instrumental(ctx, SEAM, JOIN)
    assert m["bars"] == 4 and not tj.instrumental_findings({"joins": [{"instrumental": m}]}, STD)


def test_a_chorus_with_no_singer_still_carries_the_listener(tmp_path):
    # no vocal stem at all: bars 30-60 of deck b are its chorus, so the run ends where that chorus starts
    bed = _tone(120.0, 300.0)
    none = np.zeros_like(bed)
    plans = {0: [{"kind": "body", "out_start_bar": 0, "out_end_bar": 24, "src_start_bar": 0}],
             1: [{"kind": "intro", "out_start_bar": 0, "out_end_bar": 6, "src_start_bar": None},
                 {"kind": "chorus_copy", "out_start_bar": 6, "out_end_bar": 36, "src_start_bar": 40}]}
    ctx = _render({0: bed, 1: bed}, {0: none, 1: none}, bed, plans=plans, chorus=[(40, 70)], tmp=tmp_path)
    m = tj.measure_instrumental(ctx, SEAM, JOIN)
    assert m["hook_known"] is True and m["end_s"] == 60.0
    assert m["bars"] < int((60.0 - 0.0) / BAR_S) + 1


def test_a_bed_is_not_a_hook(tmp_path):
    # the same deck b, with its first 12 bars a bed (kind intro): those bars carry nothing even though a chorus follows
    bed = _tone(120.0, 300.0)
    none = np.zeros_like(bed)
    plans = {0: [{"kind": "body", "out_start_bar": 0, "out_end_bar": 24, "src_start_bar": 0}],
             1: [{"kind": "intro", "out_start_bar": 0, "out_end_bar": 12, "src_start_bar": None},
                 {"kind": "chorus_copy", "out_start_bar": 12, "out_end_bar": 36, "src_start_bar": 40}]}
    ctx = _render({0: bed, 1: bed}, {0: none, 1: none}, bed, plans=plans, chorus=[(40, 70)], tmp=tmp_path)
    assert tj.measure_instrumental(ctx, SEAM, JOIN)["end_s"] == 72.0


def test_instrumental_lowers_sense_and_says_the_bars():
    m = {"seconds": 12.0, "bars": 6, "rhythm": {"tempo_move_pct": 0.1, "tempo_per_bar_pct": 0.1, "bpm_from": 120.0, "bpm_to": 120.0},
         "sense": {"sound_like_out": 0.9, "sound_like_in": 0.9, "groove_with": 0.98}, "harmony": {"clash": 20.0}}
    clean = tj.rate_sense({**m, "instrumental": {"bars": 0}}, STD)
    long = tj.rate_sense({**m, "instrumental": {"bars": 12}}, STD)
    assert long["rating"] < clean["rating"]
    assert any("12 bars" in w and "instrumental on instrumental" in w for w in long["reasons"])
    assert not any("instrumental" in w for w in clean["reasons"])


def _study(mix, out_deck, in_deck, vocals, *, tempo=None, row_generated=False, bars=6, join=None):
    ctx = _render({0: out_deck, 1: in_deck}, vocals, mix, tempo=tempo)
    w = join or JOIN
    return tj.measure_study(ctx, SEAM, w, {"seconds": round(w["b"] - w["a"], 2), "bars": bars, "generated": row_generated,
                                           "layers": {"per_bar": [{"bass": 2}] * 5 + [{"bass": 1}]}, "energy": {"net_step_lu": -5.0}}, None)


def _song_pair():
    """Song A then song B, distinct enough for the presence measure: 50 Hz bass on A, 70 Hz on B."""
    rng = np.random.default_rng(3)
    n = int(120.0 * SR)
    a = _tone(120.0, 50.0, -16.0) + _tone(120.0, 440.0, -24.0) + _tone(120.0, 660.0, -26.0)
    b = _tone(120.0, 70.0, -16.0) + _tone(120.0, 1320.0, -24.0) + _tone(120.0, 1980.0, -26.0)
    hits = np.zeros(n, np.float32)
    for i in range(0, n, SR // 2):
        hits[i:i + 800] = rng.standard_normal(min(800, n - i)) * 0.3
    return a, b, hits


def test_exit_low_end_reads_the_low_end_in_the_mix_and_the_deck_alone():
    a, b, hits = _song_pair()
    out_cleared, mix_cleared = a.copy(), a * 0.0
    fade = int(44.0 * SR), int(60.0 * SR)
    no_bass = _tone(120.0, 440.0, -24.0) + _tone(120.0, 660.0, -26.0)
    mix_cleared[:fade[0]] = a[:fade[0]]
    mix_cleared[fade[0]:fade[1]] = no_bass[fade[0]:fade[1]]
    mix_cleared[fade[1]:] = b[fade[1]:]
    out_cleared[fade[0]:] = no_bass[fade[0]:]
    silent = {0: np.zeros_like(a), 1: np.zeros_like(a)}
    cleared = _study(mix_cleared + hits, out_cleared, b, silent)
    held_mix = a.copy()
    held_mix[fade[1]:] = b[fade[1]:]
    held = _study(held_mix + hits, a, b, silent)
    assert held["exit_low_end_db"] > -6.0 > cleared["exit_low_end_db"]
    assert held["exit_low_end_deck_db"] > cleared["exit_low_end_deck_db"]
    assert _rows(exit_low_end_db=held["exit_low_end_db"])["exit_low_end"]["status"] == "flag"


def test_big_gap_reads_tempo_drums_and_voice_from_the_render():
    a, b, hits = _song_pair()
    mix = a.copy()
    mix[int(60.0 * SR):] = b[int(60.0 * SR):]
    tempo = [108.0] * 24 + [111.0, 117.0, 124.0, 128.0, 128.0, 128.0] + [128.0] * 40
    voice = {0: _silent_except(120.0, [(0.0, 48.0)]), 1: np.zeros_like(a)}
    kit_on = _study(mix + hits, a, b, voice, tempo=tempo, row_generated=True)
    assert kit_on["tempo_gap_pct"] == pytest.approx(18.5, abs=0.1) and kit_on["vocal_near_seam"] is True
    assert kit_on["zone_lowest_drums_db"] > -12.0
    gap_hits = hits.copy()
    gap_hits[int(48.0 * SR):int(60.0 * SR)] = 0.0
    kit_out = _study(mix + gap_hits, a, b, voice, tempo=tempo, row_generated=True)
    assert kit_out["zone_lowest_drums_db"] < -12.0
    no_voice = _study(mix + hits, a, b, {0: np.zeros_like(a), 1: np.zeros_like(a)}, tempo=tempo, row_generated=True)
    assert no_voice["vocal_near_seam"] is False
    assert _rows(tempo_gap_pct=kit_on["tempo_gap_pct"], vocal_near_seam=False)["big_gap_vocal"]["status"] == "flag"


def test_tempo_drift_reads_a_ride_before_the_seam_and_half_time_is_one_pulse():
    a, b, hits = _song_pair()
    mix = a.copy()
    mix[int(60.0 * SR):] = b[int(60.0 * SR):]
    silent = {0: np.zeros_like(a), 1: np.zeros_like(a)}
    ride = list(np.linspace(100.0, 110.0, 25)) + [110.0] * 50
    assert _study(mix + hits, a, b, silent, tempo=ride)["tempo_drift_pct"] == pytest.approx(6.45, abs=0.1)   # bar 8 to bar 24 of the ride
    half = [120.0] * 30 + [60.0] * 50
    assert _study(mix + hits, a, b, silent, tempo=half)["tempo_gap_pct"] == 0.0


def test_family_and_both_bass_bars_come_from_the_join():
    a, b, hits = _song_pair()
    mix = a.copy()
    mix[int(60.0 * SR):] = b[int(60.0 * SR):]
    silent = {0: np.zeros_like(a), 1: np.zeros_like(a)}
    st = _study(mix + hits, a, b, silent)
    assert st["family"] == "short_blend" and st["both_bass_bars"] == 5 and st["energy_step_lu"] == 5.0
    long = _study(mix + hits, a, b, silent, bars=8)
    assert long["family"] == "long_blend"
    cut = _study(mix + hits, a, b, silent, bars=0, join={"a": 60.0, "b": 60.0})
    assert cut["family"] == "quick_cut" and cut["cut_from_beat_ms"] <= 60.0 and "zone_level_lu" not in cut


def test_cut_off_the_beat_reads_as_off_the_beat():
    a, b, hits = _song_pair()
    mix = a.copy()
    t = 60.0 + 0.2                                           # 200 ms after the beat, 300 before the next
    mix[int(t * SR):] = b[int(t * SR):]
    silent = {0: np.zeros_like(a), 1: np.zeros_like(a)}
    assert _study(mix, a, b, silent, bars=0, join={"a": t, "b": t})["cut_from_beat_ms"] == pytest.approx(200.0, abs=0.5)


def test_a_tempo_cut_is_not_read_as_drift_before_the_seam():
    a, b, hits = _song_pair()
    mix = a.copy()
    mix[int(60.0 * SR):] = b[int(60.0 * SR):]
    silent = {0: np.zeros_like(a), 1: np.zeros_like(a)}
    st = _study(mix + hits, a, b, silent, tempo=[108.0] * 30 + [128.0] * 50, bars=0, join={"a": 60.0, "b": 60.0})
    assert st["tempo_gap_pct"] == pytest.approx(18.5, abs=0.1) and st["tempo_drift_pct"] == 0.0


# ---------------------------------------------------------------- the score
def test_mix_is_held_to_its_worst_join_and_capped_while_quality_is_not_judged():
    joins = [{"seam": 0, "name": "a -> b", "timestamp": "1:00", "rating": 9.8, "word": "good", "summary": "x", "not_judged": ["quality"]},
             {"seam": 1, "name": "b -> c", "timestamp": "2:00", "rating": 9.9, "word": "good", "summary": "x", "not_judged": ["quality"]}]
    s = strict_score(9.9, {"transitions": []}, {"joins": joins}, STD)
    assert s["score"] == 8.9 and "quality" in s["not_judged"]
    joins[1]["rating"] = 3.8
    s = strict_score(9.9, {"transitions": []}, {"joins": joins}, STD)
    assert s["score"] == 3.8 and s["worst_transition"]["name"] == "b -> c"
    assert tj.verdict_of(3.8) == "reject" and tj.verdict_of(4.0) == "revise" and tj.verdict_of(8.5) == "pass"


def test_calibration_requires_the_join_he_rejected_to_rate_reject():
    name = "owner_notes_20261105"
    cal = C.load()
    join = {"out": "35", "in": "33", "rating": 3.9}
    assert C.check({"findings": [], "transitions": {"joins": [join]}}, name, cal)["join_ratings"][0]["met"]
    join["rating"] = 4.0
    assert not C.check({"findings": [], "transitions": {"joins": [join]}}, name, cal)["join_ratings"][0]["met"]
    assert not C.check({"findings": []}, name, cal)["join_ratings"][0]["met"]


def test_calibration_says_instrumental_on_a_fine_join_is_a_false_alarm():
    name = "owner_notes_20261105"
    f = {"code": "instrumental_on_instrumental", "where": {"out": "31", "in": "34"}, "severity": 0.7, "confidence": 0.8, "title": "x"}
    assert "fine_2nd_to_3rd" in C.check({"findings": [f]}, name)["false_alarms"]
