"""The song's structure file and what the DJ reads from it (DJAI-565). Every word here is made up."""
import json

import numpy as np
import pytest

from djai.lean.booth import sections
from djai.lean.booth.run import hand_over

RATE = 44100


def _word(t, w):
    return {"start": t, "end": t + 0.3, "word": w, "p": 0.9}


def _folder(tmp_path, bpm=120.0, bars=16):
    folder = tmp_path / "07"
    folder.mkdir()
    audio = np.zeros((int(bars * 4 * 60 / bpm * RATE), 2), np.int16)
    for name in ("mix", "drums", "bass", "vocals", "other"):
        np.save(folder / f"{name}.npy", audio)
    (folder / "song.json").write_text(json.dumps({"no": "07", "bpm": bpm, "beat0": 0, "bars": bars, "scale": 1.0,
                                                  "sections": []}))
    steps = {p: [2] * 4 + [8] * 12 for p in ("drums", "bass", "voice", "melody")}
    (folder / "sheet.json").write_text(json.dumps({"no": "07", "bpm": bpm, "bars": bars, "key": {}, "steps": steps,
                                                   "sung": ["...."] * bars, "chords": ["C"] * bars, "loud_db": [-10.0] * bars}))
    return folder


def _map(first_word=7.0):
    section = {"confidence": 0.8, "level": "high", "evidence": {"doubts": []}}
    return {"source": "words only", "warnings": ["a warning"], "timed_lines": [], "sections": [
        {**section, "label": "intro", "index": 1, "start_bar": 0, "end_bar": 3, "first_word_s": None},
        {**section, "label": "verse", "index": 1, "start_bar": 3, "end_bar": 8, "first_word_s": first_word},
        {**section, "label": "inst", "index": 1, "start_bar": 8, "end_bar": 9, "first_word_s": None},
        {**section, "label": "verse", "index": 1, "start_bar": 9, "end_bar": 12, "first_word_s": 18.0},
        {**section, "label": "chorus", "index": 1, "start_bar": 12, "end_bar": 16, "first_word_s": 24.0, "level": "low",
         "evidence": {"doubts": ["chorus sung only once"]}}]}


WORDS = [_word(7.0, "blue"), _word(7.4, "lantern"), _word(9.0, "paper"), _word(18.0, "river"), _word(24.0, "نجمة")]


def test_a_pickup_word_gets_both_its_place_and_the_phrase_bar_and_a_short_gap_stays_in_the_verse(tmp_path):
    folder = _folder(tmp_path)
    sections.build(folder, result=_map(), words=WORDS)
    text = sections.text(folder)
    # the word falls on the third beat of bar 4, drums and bass change at bar 5: the phrase starts there
    assert "verse 1: bars 5-12, sure" in text and "first word 4.3" in text and "gap bars 9-9" in text
    assert "intro 1: bars 1-4" in text
    assert "chorus 1: bars 13-16, unsure (chorus sung only once)" in text
    assert "4.3 | heard: blue lantern (?)" in text and "13.1 | heard: نجمة (?)" in text
    assert "a warning" in text
    assert [s["label"] for s in sections.listed(folder)] == ["intro", "verse", "chorus"]
    kept = json.loads((folder / sections.NAME).read_text(encoding="utf-8"))
    assert [s["label"] for s in kept["sections"]] == ["intro", "verse", "instrumental", "verse", "chorus"]


def test_matched_lyric_lines_cut_the_heard_words(tmp_path):
    folder = _folder(tmp_path)
    result = {**_map(), "timed_lines": [{"s": 7.0, "heard": True}, {"s": 9.0, "heard": False}, {"s": 18.0, "heard": True}]}
    sections.build(folder, result=result, words=WORDS)
    lines = [line for s in json.loads((folder / sections.NAME).read_text(encoding="utf-8"))["sections"] for line in s["lines"]]
    assert [(x["text"], x["certainty"]) for x in lines] == [("blue lantern", "likely"), ("paper", "unsure"),
                                                            ("river نجمة", "likely")]


def test_a_grid_put_right_moves_the_bars_without_a_new_file(tmp_path):
    folder = _folder(tmp_path)
    sections.build(folder, result=_map(first_word=6.0), words=WORDS)
    record = json.loads((folder / "song.json").read_text())
    (folder / "song.json").write_text(json.dumps({**record, "beat0": 2 * RATE}))     # bar 1 one bar later
    assert sections.listed(folder)[-1] == {"label": "chorus", "start_bar": 11, "end_bar": 15, "certainty": "unsure"}


def test_no_words_no_file_and_no_text(tmp_path):
    folder = _folder(tmp_path)
    assert sections.text(folder) == "" and sections.listed(folder) == []
    with pytest.raises(ValueError, match="no words"):
        sections.build(folder)


def test_the_djs_next_question_carries_the_sections_and_words(tmp_path):
    folder = _folder(tmp_path)
    score = {"plays": [{"id": "a", "song": "07"}]}
    assert "sections: not known" in hand_over(score, tmp_path, {})
    sections.build(folder, result=_map(), words=WORDS)
    said = hand_over(score, tmp_path, {})
    assert "sections: intro (sure) 1-4, verse (sure) 5-12, chorus? (unsure) 13-16" in said and "heard: blue lantern" in said


def test_a_sung_section_without_lines_says_so_and_is_never_sure(tmp_path):
    folder = _folder(tmp_path)
    sections.build(folder, result=_map(), words=WORDS)
    kept = json.loads((folder / sections.NAME).read_text(encoding="utf-8"))
    for s in kept["sections"]:
        s["lines"], s["certainty"] = [], "sure"
    (folder / sections.NAME).write_text(json.dumps(kept))
    sheet = json.loads((folder / "sheet.json").read_text())
    (folder / "sheet.json").write_text(json.dumps({**sheet, "sung": ["xxxx"] * 4 + ["...."] * 12}))
    found = sections.read(folder)["sections"]
    assert [(s["label"], s.get("unmatched", False), s["certainty"]) for s in found] == [
        ("intro", True, "unsure"), ("verse", False, "sure"), ("chorus", False, "sure")]      # one word each: not sung
    assert "intro 1: bars 1-4, unsure; sung, words not matched" in sections.text(folder)


def test_words_no_matched_line_covers_are_still_listed(tmp_path):
    folder = _folder(tmp_path)
    sections.build(folder, result={**_map(), "timed_lines": [{"s": 18.0, "heard": True}]}, words=WORDS)
    lines = [line for s in json.loads((folder / sections.NAME).read_text(encoding="utf-8"))["sections"] for line in s["lines"]]
    assert [(x["text"], x["certainty"]) for x in lines] == [("blue lantern", "unsure"), ("paper", "unsure"),
                                                            ("river نجمة", "likely")]
