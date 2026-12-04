"""The per-join judge, strict mix scoring and the set-study tool.

The ``GRADED`` numbers were measured on one real mix a professional DJ graded by ear. They are anonymous, a regression
of behaviour on 7 joins: a sanity check, not validation of any threshold.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest

from djai.lean.ears import transition_judge as tj
from djai.lean.ears.common import SR
from djai.lean.ears.report import strict_score

STD = tj.load_standards()
TOOL = Path(__file__).parents[1] / "tools" / "qa" / "study_mixes.py"


def joined(**over) -> dict:
    """Measures of a clean eight-bar blend; ``over`` replaces whole groups."""
    m = {"seconds": 20.0, "has_overlap": True, "bars": 8,
         "energy": {"net_step_lu": 0.3, "dip_lu": 1.0, "bulge_lu": 0.2, "rise_lu": 1.0, "fall_lu": 1.0},
         "balance": {"holes_db": dict.fromkeys(("subs", "bass", "low-mids", "mids", "presence", "air"), 1.0),
                     "bulges_db": dict.fromkeys(("subs", "bass", "low-mids", "mids", "presence", "air"), 0.5)},
         "rhythm": {"tempo_move_pct": 0.2, "tempo_per_bar_pct": 0.1, "bpm_from": 98.0, "bpm_to": 98.2, "flam_ms": 4.0},
         "layers": {"elements_mean": 5.0, "vocal_bars_share": 1.0, "vocal_near": True, "two_vocal_bars": 0,
                    "two_harmony_no_vocal_share": 0.0, "two_harmony_share": 0.5, "two_drum_share": 1.0},
         "harmony": {"clash": 28.0, "clash_bars": 0, "clash_per_bar": [28.0] * 8, "notes_shared": 0.9, "chord_pairs": ["C/Am"]},
         "sense": {"sound_like_out": 0.95, "sound_like_in": 0.95, "groove_with": 0.98},
         "double_bass_bars": 0.2, "vocal_overlap_s": 0.0}
    m.update(over)
    return m


# ---------------------------------------------------------------- one join
def test_clean_blend_rates_high_and_says_why():
    j = tj.rate_join(joined(), STD)
    assert j["rating"] >= 9 and j["word"] == "good"
    assert "carry from one song to the next" in j["summary"]
    assert j["not_judged"] == ["quality"] and j["provisional"]


def test_rate_runs_from_good_to_bad_and_clips():
    spec = {"good": 2, "bad": 10}
    assert tj.rate(2, spec) == 10 and tj.rate(10, spec) == 2 and tj.rate(6, spec) == pytest.approx(6)
    assert tj.rate(-5, spec) == 10 and tj.rate(99, spec) == 1
    assert tj.rate(0.3, {"good": 0.85, "bad": 0.3}) == pytest.approx(2)     # a measure where high is good


def test_rubbing_chords_lower_harmony_and_name_the_chords():
    j = tj.rate_join(joined(harmony={"clash": 66.0, "clash_bars": 7, "clash_per_bar": [66.0] * 8, "chord_pairs": ["Bm/Dbm"]}), STD)
    h = j["dimensions"]["harmony"]
    assert h["rating"] < 4 and "Bm against Dbm" in h["reasons"][0]
    assert j["rating"] <= h["rating"] + STD["musical_margin"]              # good levels don't rescue it


def test_two_unrelated_things_break_sense_and_say_so():
    j = tj.rate_join(joined(
        has_overlap=False, generated=True, bars=6, seconds=12.0,
        layers={"elements_mean": 0.0, "vocal_bars_share": 0.0, "vocal_near": True, "two_vocal_bars": 0,
                "two_harmony_no_vocal_share": 0.0, "two_harmony_share": 0.0, "two_drum_share": 0.0},
        harmony={"harmony_gap_db": 18.0, "stacked_clash": 66.0, "notes_shared": 0.65},
        rhythm={"tempo_move_pct": 18.0, "tempo_per_bar_pct": 6.0, "bpm_from": 108.0, "bpm_to": 128.0},
        sense={"sound_like_out": 0.12, "sound_like_in": 0.54, "groove_with": 0.86},
        balance={"holes_db": {"subs": 0, "bass": 0, "low-mids": 3, "mids": 13, "presence": 4, "air": 2},
                 "bulges_db": {"subs": 3.6, "bass": 0, "low-mids": 0, "mids": 0, "presence": 0, "air": 0}}), STD)
    assert j["word"] == "bad"
    assert "not one song moving into the next" in j["summary"]
    assert "Mids fall 13 dB" in " ".join(j["dimensions"]["balance"]["reasons"])
    assert "Nobody sings for" in " ".join(j["dimensions"]["density"]["reasons"])


def test_instrumental_music_is_not_faulted_for_having_no_vocal():
    lay = {"elements_mean": 5.0, "vocal_bars_share": 0.0, "vocal_near": False, "two_vocal_bars": 0,
           "two_harmony_no_vocal_share": 0.1, "two_harmony_share": 0.1, "two_drum_share": 1.0}
    j = tj.rate_join(joined(layers=lay), STD)
    assert "voice" not in j["dimensions"]["sense"]["evidence"]["threads"]
    assert j["dimensions"]["density"]["rating"] >= 9


@pytest.mark.parametrize("over,dim", [({"layers": {}}, "density"), ({"harmony": {}}, "harmony"), ({"balance": {}}, "balance"),
                                      ({"energy": {}}, "energy")])
def test_missing_evidence_is_not_judged_never_a_number(over, dim):
    j = tj.rate_join(joined(**over), STD)
    assert j["dimensions"][dim]["status"] == "not judged" and j["dimensions"][dim]["rating"] is None
    assert dim in j["not_judged"]


def test_a_hard_cut_is_judged_on_what_it_carries():
    j = tj.rate_join(joined(has_overlap=False, seconds=0.0, bars=0, layers={}, balance={},
                            harmony={"stacked_clash": 30.0, "chord_pairs": ["C/G"]},
                            rhythm={"tempo_move_pct": 1.0, "tempo_per_bar_pct": 1.0, "bpm_from": 100.0, "bpm_to": 101.0},
                            sense={"sound_like_out": 0.9, "sound_like_in": 0.9, "groove_with": 0.97}), STD)
    assert j["word"] == "good" and j["not_judged"] == ["quality"]
    assert "A cut" in j["dimensions"]["density"]["reasons"][0]
    assert "voice" not in j["dimensions"]["sense"]["evidence"]["threads"]


def test_half_time_reads_as_one_pulse():
    assert tj._tempo_gap(70 / 140) == pytest.approx(0.0)
    assert tj._tempo_gap(70 / 128) == pytest.approx(9.375, abs=0.01)
    assert tj._tempo_gap(128 / 108) == pytest.approx(18.52, abs=0.01)


def test_phrase_findings_lower_phrase_and_are_named():
    fault = {"code": "enters_mid_section", "severity": 0.7, "confidence": 0.6, "title": "Enters mid-section"}
    assert tj.rate_phrase({"bars": 8}, [])["rating"] == 10
    assert tj.rate_phrase({"bars": 6}, [])["rating"] == 6
    d = tj.rate_phrase({"bars": 8}, [fault])
    assert d["rating"] == pytest.approx(10 - 6 * 0.42, abs=0.05) and "Enters mid-section." in d["reasons"]


def test_reference_ranges_slot_in_as_data(tmp_path):
    ref = tmp_path / "ref.json"
    ref.write_text(json.dumps({"ranges": {"clash": {"good": 40, "bad": 90}, "unknown_measure": {"good": 1, "bad": 2}}}))
    std = tj.load_standards(reference=ref)
    assert (std["measures"]["clash"]["good"], std["measures"]["clash"]["bad"]) == (40, 90)
    assert std["measures"]["clash"]["basis"] == "reference" and "unknown_measure" not in std["measures"]
    assert tj.rate(40, std["measures"]["clash"]) == 10


def test_every_threshold_says_its_basis():
    assert STD["provisional"]
    for name, spec in STD["measures"].items():
        assert spec["basis"] and spec["good"] != spec["bad"], name


# ---------------------------------------------------------------- pure measures
def test_energy_path_reads_a_sag_and_a_jump():
    t = np.arange(0, 60, 0.5)
    l = np.where((t >= 20) & (t < 40), -21.0, -15.0)
    e = tj.energy_path(t, l, 20.0, 40.0)
    assert e["dip_lu"] == pytest.approx(6.0) and e["rise_lu"] == pytest.approx(6.0) and e["fall_lu"] == pytest.approx(6.0)
    assert e["net_step_lu"] == pytest.approx(0.0) and e["bulge_lu"] == 0.0


def test_band_path_finds_the_hole():
    rng = np.random.default_rng(0)
    noise = rng.standard_normal(SR * 4).astype(np.float32) * 0.1
    from djai.lean.ears.common import band
    hollow = (band(noise, SR, None, 400) + band(noise, SR, 3000, None)).astype(np.float32)
    b = tj.band_path(noise, hollow, noise)
    assert b["holes_db"]["mids"] > 15 and b["holes_db"]["subs"] < 1.0


def test_groove_pattern_tells_four_on_the_floor_from_offbeats():
    class TL:
        def bar_at(self, t): return t / 2.0
        def bar_time(self, g): return g * 2.0
    env = np.zeros(20000)
    env[np.arange(0, 20000, 500)] = 1.0                       # every beat at 120 BPM
    off = np.zeros(20000)
    off[np.arange(250, 20000, 500)] = 1.0                     # every off-beat
    a, b = tj.groove_pattern(env, TL(), 0, 16), tj.groove_pattern(off, TL(), 0, 16)
    assert float(a @ a) == pytest.approx(1.0) and float(a @ b) < 0.1


def test_likeness_is_high_for_same_sound_low_for_other():
    rng = np.random.default_rng(1)
    from djai.lean.ears.common import band
    low = band(rng.standard_normal(SR * 4), SR, None, 400).astype(np.float32)
    high = band(rng.standard_normal(SR * 4), SR, 4000, None).astype(np.float32)
    assert tj.sound_likeness(low, low, low)["sound_like_out"] > 0.99
    assert tj.sound_likeness(low, high, low)["sound_like_in"] < 0.3


# ---------------------------------------------------------------- the mix's score
def judged_mix(*ratings, missing=("quality",)):
    return {"joins": [{"seam": i, "name": f"j{i}", "timestamp": "0:00", "rating": r, "word": tj.word(r), "summary": "s",
                       "not_judged": list(missing)} for i, r in enumerate(ratings)]}


def sub_of(*scores):
    return {"transitions": [{"seam": i, "score": s} for i, s in enumerate(scores)]}


def test_one_bad_join_limits_the_mix_whatever_the_rest():
    r = strict_score(9.4, sub_of(10, 10, 10), judged_mix(9.0, 9.2, 3.8), STD)
    assert r["score"] == 3.8 and r["worst_transition"]["name"] == "j2"
    assert "worst transition" in r["limits"][0]


def test_a_mix_cannot_reach_nine_with_a_dimension_not_judged():
    r = strict_score(9.7, sub_of(10), judged_mix(9.8), STD)
    assert r["score"] == STD["cap_when_not_judged"] < 9 and r["not_judged"] == ["quality"]
    assert "can't reach 9" in r["limits"][0]


def test_all_judged_lifts_the_cap():
    assert strict_score(9.7, sub_of(10), judged_mix(9.8, missing=()), STD)["score"] == 9.7


def test_a_joins_own_findings_also_hold_its_rating():
    j = judged_mix(9.0)
    r = strict_score(9.0, sub_of(5.0), j, STD)
    assert r["score"] == 5.0 and j["joins"][0]["judge_rating"] == 9.0 and j["joins"][0]["rating"] == 5.0
    assert j["joins"][0]["word"] == "weak" and j["joins"][0]["summary"].startswith("Weak: the findings")


def test_a_crashed_judge_judges_nothing():
    r = strict_score(9.7, {}, None, STD)
    assert r["score"] == STD["cap_when_not_judged"] and set(r["not_judged"]) == set(STD["important_dimensions"])


def test_no_joins_still_caps_and_never_invents_a_limit():
    r = strict_score(9.5, {}, judged_mix(), STD)
    assert r["score"] == STD["cap_when_not_judged"] and r["worst_transition"] is None


def test_weak_joins_become_findings_without_an_engine_fix():
    j = judged_mix(3.0, 9.0)
    j["joins"][0].update(time_s=10.0, out="a", **{"in": "b"})
    fs = tj.findings_of(j, STD)
    assert [f.code for f in fs] == ["transition_weak"] and fs[0].fix == {} and fs[0].where["seam"] == 0
    assert fs[0].severity * fs[0].confidence < 0.5                          # the rating limits the mix, not this


# ---------------------------------------------------------------- end to end on a small render
@pytest.mark.slow
def test_critique_judges_each_join_and_limits_the_score(tmp_path):
    from test_lean_ears import build
    from djai.lean.ears import critique
    out = build(tmp_path / "mix")
    rep = critique(out)
    joins = rep["transitions"]["joins"]
    assert joins and rep["score"] <= min(j["rating"] for j in joins) and rep["score"] < 9
    assert rep["score_limits"]["not_judged"] and "quality" in rep["score_limits"]["not_judged"]
    assert joins[0]["dimensions"]["harmony"]["status"] in ("judged", "not judged")
    md = (out / "critique.md").read_text()
    assert "Each transition by itself" in md and "Not judged" in md and "not a listening test" in md
    assert "Ship it" not in md and "dance floor" not in md


def test_a_crash_in_the_judge_rules_out_a_pass(tmp_path, monkeypatch):
    from test_lean_ears import build
    from djai.lean.ears import critique, report as report_mod

    def boom(*a, **k):
        raise RuntimeError("judge blew up")
    monkeypatch.setattr(report_mod.transition_judge, "judge", boom)
    rep = critique(build(tmp_path / "mix"), write=False)
    assert rep["critics_failed"] == ["transition"] and rep["verdict"] != "pass" and rep["score"] <= 8.9
    assert "quality" in rep["score_limits"]["not_judged"] and rep["transitions"] is None


def test_web_hold_still_follows_reject_with_strict_scores():
    """Web jobs read the same field names: a low score below 4 means reject, and reject means held."""
    from djai.lean.web.quality import quality_summary, review_from_critique
    rep = {"score": 3.8, "verdict": "reject", "findings": [], "errors": {}, "score_limits": {"limits": ["x"]}}
    rv = review_from_critique(rep, 0)
    assert rv["verdict"] == "reject" and rv["score_limits"] == {"limits": ["x"]}
    assert "below our usual standard" in quality_summary({**rv})["summary"]
    assert "passed" not in quality_summary({**rv, "verdict": "revise"})["summary"]


# ---------------------------------------------------------------- the study tool
@pytest.fixture(scope="module")
def study():
    spec = importlib.util.spec_from_file_location("study_mixes", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _song(seconds: int, note_hz: float, beat_s: float, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    t = np.arange(seconds * SR) / SR
    x = 0.25 * np.sin(2 * np.pi * note_hz * t) + 0.15 * np.sin(2 * np.pi * note_hz * 1.5 * t)
    hit = np.exp(-((t % beat_s)) * 30) * rng.standard_normal(len(t)) * 0.3
    return (x + hit).astype(np.float32)


@pytest.mark.slow
def test_study_finds_a_blend_and_its_length(study):
    fade = 16 * SR
    a, b = _song(200, 220.0, 0.5, 1), _song(200, 523.0, 0.5, 2)
    ramp = np.linspace(0, 1, fade)
    y = np.concatenate((a[:-fade], a[-fade:] * (1 - ramp) + b[:fade] * ramp, b[fade:]))
    r = study.study_mix(Path("x"), tracks=2, y=y)
    assert len(r["transitions"]) == 1
    t = r["transitions"][0]
    assert abs(t["boundary_s"] - 192) < 15                  # the middle of the blend; annotators differ by about 9 s
    assert 8 < t["seconds_overlap"] < 24
    assert t["bpm_before"] == pytest.approx(120, abs=3) and t["tempo_move_pct"] < 3
    assert set(t["band_envelope_2s"]) == {"subs", "bass", "low-mids", "mids", "presence", "air"}


@pytest.mark.slow
def test_study_writes_numbers_only_and_refuses_git(study, tmp_path, monkeypatch):
    assert not study.outside_git(TOOL)                      # this repository
    monkeypatch.setattr(study, "outside_git", lambda p: True)
    wav = tmp_path / "Some Song Name.wav"
    import soundfile as sf
    sf.write(wav, np.concatenate((_song(150, 220.0, 0.5, 1), _song(150, 523.0, 0.5, 2))), SR)
    (tmp_path / "list.txt").write_text("0:00 A Name\n2:30 Another Name\n")
    out = tmp_path / "study.json"
    assert study.main([str(wav), "--out", str(out), "--tracklist", str(tmp_path / "list.txt")]) == 0
    text = out.read_text()
    assert "Some Song" not in text and "Another Name" not in text
    d = json.loads(text)
    assert d["mixes"][0]["boundary_source"] == "tracklist" and abs(d["mixes"][0]["transitions"][0]["boundary_s"] - 150) < 31
    assert d["percentiles"]["seconds_overlap"]["n"] == 1


def test_parse_times(study):
    assert study.parse_times("0:00 first\n1:02:03 x\nno time\n3:04.5 y") == [3723.0, 184.5]
