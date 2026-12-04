"""Reference-lyric evidence (refevidence.section_evidence) in the structure record and the sections block.

Synthetic word times only (the song of test_lean_structure); evidence holds hashes and times, never lyric text."""
from __future__ import annotations

import json

from djai.lean import structure as S
from djai.lean.analysis import record, schema, sections
from test_lean_structure import CHORUS, VERSE1, _record, _ref, _song, _words

BAR = 2.0


def _track(tmp_path, structure, analysis=None, name="01"):
    d = tmp_path / name
    d.mkdir()
    a = analysis or _record()
    a["source"]["sha256"] = "ab" * 32
    a["source"]["sample_rate"] = 44100
    a["source"].pop("path", None)
    (d / "analysis.json").write_text(json.dumps(a))
    (d / "structure.json").write_text(json.dumps(structure))
    return d


def _structure_with_evidence(kinds_by_range, sections_):
    lines = [{"index": i, "ref_index": i, "start_s": a * BAR, "end_s": (a + 1.5) * BAR, "kind": kind,
              "repeat_id": f"h{i:08d}", "repeats": 1}
             for i, (a, kind) in enumerate(kinds_by_range)]
    return {"source": "lrclib+asr", "qa": {"status": "ok"}, "sections": sections_,
            "evidence": {"method": "m", "n_lines": len(lines), "chorus_found": True, "lines": lines, "blocks": []}}


def _chorus_only(label="chorus"):
    return [{"label": label, "start_bar": 16, "end_bar": 24, "confidence": 0.6}]


def _lines(kind, bars=range(16, 24, 2)):
    return [(b, kind) for b in bars]


def test_structure_stores_evidence_without_text_and_only_with_a_reference():
    ref = _song()
    st = S.build_structure(_record(), _words(ref), _ref(ref))
    ev = st["evidence"]
    assert ev["n_lines"] >= 4 and ev["chorus_found"] and ev["lines"] and ev["blocks"]
    text = json.dumps(st["evidence"])
    for line in CHORUS + VERSE1:
        assert line not in text and line.split()[0] + " " + line.split()[1] not in text
    assert {b["kind"] for b in ev["blocks"]} >= {"chorus_candidate", "verse_candidate"}
    assert "evidence" not in S.build_structure(_record(), _words(ref), None)


def test_evidence_reaches_the_record_and_agreement_raises_the_score(tmp_path):
    ref = _song()
    st = json.loads(json.dumps(S.build_structure(_record(), _words(ref), _ref(ref)), default=str))
    rec = record.assemble(_track(tmp_path, st))
    status = rec["sections_status"]
    assert status["lyric_evidence"]["lines"] and status["lyric_evidence"]["blocks"]
    assert "fire in the rain" not in json.dumps(rec) and schema.validate(rec) == []
    ch = [s for s in rec["sections"] if s["label"] == "chorus"]
    assert ch and all(s["qa"]["lyric_evidence"] == "agrees" for s in ch)
    bare = {k: v for k, v in st.items() if k != "evidence"}
    base = record.assemble(_track(tmp_path, bare, name="02"))
    assert "lyric_evidence" not in base["sections_status"]
    assert [s["label"] for s in base["sections"]] == [s["label"] for s in rec["sections"]]
    assert all(a["score"] >= b["score"] for a, b in zip(rec["sections"], base["sections"]))


def test_strong_audio_repetition_beats_a_verse_vote_from_the_reference(tmp_path):
    st = _structure_with_evidence(_lines("verse_candidate"), _chorus_only())
    a = _record(chorus=[{"start_bar": 16, "end_bar": 24}])
    rec = record.assemble(_track(tmp_path, st, a))
    s = next(x for x in rec["sections"] if x["start_bar"] == 16)
    assert s["label"] == "chorus" and s["qa"]["lyric_evidence"] == "kept_by_audio"
    assert rec["sections_status"]["lyric_evidence_judged"][0]["result"] == "kept_by_audio"


def test_evidence_decides_when_the_audio_has_no_opinion(tmp_path):
    st = _structure_with_evidence(_lines("verse_candidate"), _chorus_only())
    a = _record()
    a["chorus"] = {"occurrences": []}
    rec = record.assemble(_track(tmp_path, st, a))
    s = next(x for x in rec["sections"] if x["start_bar"] == 16)
    assert s["label"] == "verse" and s["qa"]["relabelled_from"] == "chorus"


def test_evidence_alone_cannot_make_a_chorus_against_audio(tmp_path):
    st = _structure_with_evidence(_lines("chorus_candidate"), _chorus_only("verse"))
    a = _record(chorus=[{"start_bar": 40, "end_bar": 48}])         # audio repeats elsewhere, not here
    rec = record.assemble(_track(tmp_path, st, a))
    s = next(x for x in rec["sections"] if x["start_bar"] == 16)
    assert s["label"] == "verse" and s["qa"]["lyric_evidence"] == "kept_by_audio"


def test_one_odd_line_does_not_flip_a_chorus(tmp_path):
    kinds = [(16, "chorus_candidate"), (18, "verse_candidate"), (20, "chorus_candidate"), (22, "chorus_candidate")]
    st = _structure_with_evidence(kinds, _chorus_only())
    rec = record.assemble(_track(tmp_path, st))
    s = next(x for x in rec["sections"] if x["start_bar"] == 16)
    assert s["label"] == "chorus" and s["qa"]["lyric_evidence"] == "agrees"


def test_bar_kinds_follow_the_line_sung_longest():
    ev = {"lines": [{"start_s": 0.0, "end_s": 3.0, "kind": "verse_candidate"},
                    {"start_s": 4.0, "end_s": 7.5, "kind": "chorus_candidate"}]}
    assert sections.evidence_bar_kinds(ev, [0.0, 2.0, 4.0, 6.0, 8.0]) == \
        ["verse_candidate", "verse_candidate", "chorus_candidate", "chorus_candidate"]
    assert sections.evidence_bar_kinds(None, [0.0, 2.0, 4.0]) == [None, None]
