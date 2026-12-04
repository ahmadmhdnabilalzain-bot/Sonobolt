"""PR-6b: section ids, content bounds, fill detection, phrase mood. Synthetic audio made here, never committed."""
from __future__ import annotations

import json

import numpy as np
import pytest

from djai.lean import phrases, waveform
from djai.lean.analysis import record, sections
from test_analysis_sections import BAR, BEAT, SR, Mix, _bars, _words, edm, make_track, pop


def _wf(x):
    return json.loads(json.dumps(waveform.to_json(waveform.compute_waveform(x, SR))))


# ------------------------------------------------------------------ ids
def test_section_ids_are_s0_s1_in_time_order_and_stable(tmp_path):
    x, _ = edm()
    rec1 = record.assemble(make_track(tmp_path, x, 60, name="a"))
    rec2 = record.assemble(make_track(tmp_path, x, 60, name="b"))
    ids = [s["id"] for s in rec1["sections"]]
    assert ids == [f"s{i}" for i in range(len(ids))] and len(ids) >= 7
    assert [(s["id"], s["start_bar"], s["label"]) for s in rec1["sections"]] == \
        [(s["id"], s["start_bar"], s["label"]) for s in rec2["sections"]]


# ------------------------------------------------------------------ content start / end
def test_content_start_after_digital_silence():
    m = Mix(4)
    m.noise_burst(2.0, 0.4, 1.0, 0.0)
    out = sections.content_bounds(_wf(m.x[:int(5 * SR)]), floor_db=-48)
    assert out["content_start_s"] == pytest.approx(2.0, abs=0.05)
    assert out["content_end_s"] == pytest.approx(3.0, abs=0.1) and out["floor_db"] == -48


def test_content_end_at_the_threshold_crossing_of_an_exponential_fade():
    t = np.arange(int(9 * SR)) / SR
    env = np.where(t < 3.0, 1.0, np.exp(-(t - 3.0) / 0.5))
    x = 0.4 * env * np.sin(2 * np.pi * 440 * t)
    out = sections.content_bounds(_wf(x), floor_db=-48)
    expect = 3.0 + 0.5 * np.log(10 ** (48 / 20))                 # amplitude down 48 dB
    assert out["content_end_s"] == pytest.approx(expect, abs=0.15)
    assert out["content_start_s"] == pytest.approx(0.0, abs=0.05)
    assert sections.content_bounds(_wf(np.zeros(SR * 2))) is None


def test_content_bounds_reach_the_record(tmp_path):
    x, _ = edm()
    rec = record.assemble(make_track(tmp_path, x, 60))
    c = rec["sections_status"]["content"]
    assert c["floor_db"] == -60 and c["content_start_s"] < 1.0 and c["content_end_s"] > 100.0


# ------------------------------------------------------------------ fills
def _fill_track():
    m = Mix(16)
    for k in range(16):
        for j in range(4):
            m.kick(k * BAR + j * BEAT, 0.9)
        for j in range(8):
            m.noise_burst(k * BAR + j * BEAT / 2 + BEAT / 4, 0.04, 0.04, 90)
        m.tone(k * BAR, (k + 1) * BAR, (55, 330), 0.2)
    for j in range(4):                                        # 1/16 snare roll in the last beat of bar 7
        m.noise_burst(7 * BAR + 3 * BEAT + j * BEAT / 4, 0.6, 0.09, 45)
    return m.x


def test_a_roll_in_the_last_beat_of_bar_7_is_a_fill_with_start_within_a_beat():
    bars = np.asarray(_bars(16))
    feat = sections._waveform_features(_wf(_fill_track()), bars, 4)
    fill = sections.detect_fill(feat, bars, 8, 4)
    assert fill and fill["kind"] == "drum_fill" and fill["bar"] == 7
    assert abs(fill["start_beat"] - 3) <= 1 and fill["beats"] <= 4
    assert fill["start_s"] < bars[8] and fill["score_kind"] == "heuristic"
    assert sections.detect_fill(feat, bars, 16, 4) is None      # a steady pattern has none
    assert sections.detect_fill(feat, bars, 2, 4) is None       # too little history


def test_fill_lands_on_the_section_in_the_record(tmp_path):
    st = {"source": "asr_only", "qa": {"status": "ok"}, "sections": [
        {"label": "verse", "start_bar": 0, "end_bar": 8, "confidence": 0.6},
        {"label": "chorus", "start_bar": 8, "end_bar": 16, "confidence": 0.6}]}
    d = make_track(tmp_path, _fill_track(), 16, structure=st)
    first = record.assemble(d)["sections"][0]
    assert first["fill"]["kind"] == "drum_fill" and first["fill"]["start_s"] < first["end_s"]
    assert "fill" not in record.assemble(d)["sections"][-1]    # never at the end of the track


# ------------------------------------------------------------------ phrase mood
def test_phrase_mood_rule_is_deterministic():
    assert phrases.phrase_mood(0.0, 2, False, 0.0)[0] == "high"
    assert phrases.phrase_mood(0.7, 0, True, 0.4)[0] == "high"
    assert phrases.phrase_mood(0.6, 0, False, 0.5)[0] == "mid"
    assert phrases.phrase_mood(0.6, 0, False, 0.0)[0] == "low"
    assert phrases.phrase_mood(0.6, 0, False, 0.0) == phrases.phrase_mood(0.6, 0, False, 0.0)


def test_sung_ballad_is_not_high_and_gets_no_up_or_down(tmp_path):
    st = {"source": "asr_only", "qa": {"status": "ok"}, "sections": [
        {"label": "verse", "start_bar": 0, "end_bar": 8, "confidence": 0.7},
        {"label": "chorus", "start_bar": 8, "end_bar": 16, "confidence": 0.8},
        {"label": "verse", "start_bar": 16, "end_bar": 24, "confidence": 0.7},
        {"label": "chorus", "start_bar": 24, "end_bar": 32, "confidence": 0.8}]}
    words = _words([(b, "love is in the air") for b in range(32)])
    rec = record.assemble(make_track(tmp_path, pop(), 32, structure=st, words=words))
    status = rec["sections_status"]
    assert status["mood"] in ("mid", "low") and status["vocal_share"] >= 0.6 and "mood_reason" in status
    assert {s["qa"].get("rekordbox_label") for s in rec["sections"]} <= {"Verse", "Chorus"}
    assert {"verse", "chorus"} <= {s["label"] for s in rec["sections"]}


def test_a_high_mood_track_never_gets_verse_or_bridge(tmp_path):
    x, _ = edm()
    st = {"source": "asr_only", "qa": {"status": "ok"}, "sections": [
        {"label": "verse", "start_bar": 0, "end_bar": 8, "confidence": 0.5},
        {"label": "chorus", "start_bar": 12, "end_bar": 28, "confidence": 0.8},
        {"label": "bridge", "start_bar": 28, "end_bar": 32, "confidence": 0.4},
        {"label": "chorus", "start_bar": 36, "end_bar": 52, "confidence": 0.8}]}
    words = _words([(12, "dance with me tonight"), (14, "never stop the music"), (36, "dance with me tonight")])
    rec = record.assemble(make_track(tmp_path, x, 60, structure=st, words=words))
    assert rec["sections_status"]["mood"] == "high"
    labels = {s["label"] for s in rec["sections"]}
    assert not labels & {"verse", "bridge", "pre_chorus"}, labels
    first = rec["sections"][0]
    assert first["label"] == "breakdown" and first["qa"]["relabelled_from"] == "verse"
    assert {s["qa"].get("rekordbox_label") for s in rec["sections"]} <= \
        {"Intro", "Up", "Down", "Chorus", "Outro", None}


def test_record_source_carries_the_content_bounds(tmp_path):
    x, _ = edm()
    rec = record.assemble(make_track(tmp_path, x, 60, name="c"))
    c = rec["sections_status"]["content"]
    assert rec["source"]["content_start_s"] == c["content_start_s"] < 1.0
    assert rec["source"]["content_end_s"] == c["content_end_s"] > 100.0
    bare = record.assemble(make_track(tmp_path, x, 60, with_waveform=False, name="d"))
    assert "content_start_s" not in bare["source"]
