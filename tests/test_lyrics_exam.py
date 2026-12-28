"""The lyrics exam on a made-up song: its truth follows its editions, and the marking counts what it says."""
import json

import numpy as np
import pytest
import soundfile as sf

from tools.lyrics_exam import private, score, truth as T

TIMES = [(10.0 + i, 10.5 + i) for i in range(8)] + [(30.0 + i, 30.5 + i) for i in range(4)]
LYRICS = "aa bb\ncc dd\nee ff\ngg hh\n\nla le\nli lo"
BARS = np.arange(0, 60, 2.0)


def song():
    return T.song(T.stanzas(LYRICS, TIMES), BARS, 60.0)


def test_sections_come_from_stanzas_and_silences():
    got = song()
    assert [s[2] for s in got["sections"]] == ["intro", "verse", "break", "other", "outro"]
    assert got["sections"][1][:2] == [10.0, 18.0] and len(got["words"]) == 12


def test_a_repeated_stanza_is_a_chorus():
    parts = T.stanzas("la le\n\naa bb\n\nla le", [(i, i + 0.5) for i in range(6)])
    assert T.names(parts) == ["chorus", "other", "chorus"]


def test_an_edition_carries_its_truth_with_it():
    got = T.edit(song(), [(0.0, 30.0), (10.0, 60.0)])
    assert len(got["words"]) == 20 and got["words"][8][0] == pytest.approx(30.0)
    assert T.faster(song(), 2.0)["words"][0][0] == pytest.approx(5.0)


def perfect(row):
    return {"match": True, "sections": [{"label": n, "start_s": a, "end_s": b, "sure": True} for a, b, n in row["sections"]],
            "words": [{"start_s": w[0], "text": w[3], "sure": True} for w in row["words"]]}


def test_a_perfect_answer_and_a_late_one():
    row = {"id": "F001", "edition": "original", "wrong": False, "seconds": 60.0, "bar_s": 2.0, "beat_s": 0.5, **song()}
    wrong = row | {"id": "F002", "wrong": True}
    got = score.total([row, wrong], {"F001": perfect(row), "F002": {"match": True}})
    assert got["all"]["label_share"] == 1.0 and got["all"]["words_in_100ms"] == 1.0
    assert got["all"]["borders_in_beat"] == 1.0 and got["all"]["sure_words_wrong"] == 0.0
    assert got["wrong_lyrics"]["accepted"] == 1
    late = perfect(row)
    for w in late["words"]:
        w["start_s"] += 0.15
    got = score.total([row], {"F001": late})["all"]
    assert got["words_in_100ms"] == 0.0 and got["words_in_200ms"] == 1.0
    assert score.total([row], {})["all"]["words_in_200ms"] == 0.0


def test_arabic_words_without_times_count_as_found_and_are_never_averaged_with_others():
    row = {"id": "A001", "edition": "original", "wrong": False, "seconds": 10.0, "bar_s": 2.0, "beat_s": 0.5,
           "dialect": "iraqi", "sections": [[0.0, 10.0, "verse"]],
           "words": [[1.0, 3.0, T.token("شلون"), "شلون", 0], [None, 3.0, T.token("الحالة"), "الحالة", 0]]}
    said = {"match": True, "sections": [], "words": [{"start_s": 1.05, "text": "شلون"}, {"start_s": 2.0, "text": "الحاله"}]}
    got = score.total([row], {"A001": said})
    assert got["all"]["words_found"] == 1.0 and got["all"]["words_in_100ms"] == 1.0
    assert got["by_dialect"]["iraqi"]["files"] == 1
    with pytest.raises(ValueError, match="never marked together"):
        score.total([row, {"id": "F001"}], {})


def test_private_songs_keep_only_line_starts_and_print_no_text(tmp_path):
    rows = private.synced("[00:10.00]aa bb\n[00:13.00]cc dd\n[00:16.00]\n[00:30.00]ee ff")
    parts = private.blocks(rows, None)
    assert [len(p) for p in parts] == [2, 1]
    assert [len(p) for p in private.blocks(rows, "aa bb\n\ncc dd\nee ff")] == [1, 2]

    sf.write(tmp_path / "x.wav", np.zeros((44100 * 40, 2), np.float32), 44100)
    (tmp_path / "x.lrc").write_text("[00:10.00]aa bb\n[00:13.00]cc dd\n[00:16.00]\n[00:30.00]ee ff")
    (tmp_path / "x.json").write_text(json.dumps({"duration": 41, "title": "secret title", "artist": "someone"}))
    got, left = private.build(tmp_path, 1, tmp_path / "out", lambda p: np.arange(0, 40, 2.0), None)
    assert not left and {r["edition"] for r in got} >= {"original", "faster"}
    one = next(r for r in got if r["edition"] == "original")
    assert [w[0] for w in one["words"]] == [10.0, None, 13.0, None, 30.0, None]
    record = json.loads((tmp_path / "out" / "refs" / f"{one['id']}.json").read_text())
    assert not record["synced"] and "[" not in record["plainLyrics"] and "syncedLyrics" not in record
    marked = score.total(got, {})
    assert "secret" not in json.dumps(marked) and marked["all"]["words_found"] == 0.0

    (tmp_path / "x.json").write_text(json.dumps({"duration": 60}))
    got, left = private.build(tmp_path, 1, tmp_path / "out2", lambda p: np.arange(0, 40, 2.0), None)
    assert not got and left == ["S01: the entry is for another length"]


def test_a_whole_record_early_is_reported_apart():
    row = {"id": "F001", "edition": "original", "wrong": False, "seconds": 60.0, "bar_s": 2.0, "beat_s": 0.5, **song()}
    early = perfect(row)
    for w in early["words"]:
        w["start_s"] -= 0.6
    got = score.total([row], {"F001": early})["all"]
    assert got["words_in_300ms"] == 0.0 and got["offset_removed"]["in_300ms"] == 1.0
    assert got["median_file_offset_s"] == pytest.approx(0.6)


def test_structure_adapter_converts_to_the_exam_form():
    from tools.lyrics_exam.structure_adapter import convert, grid_of

    line = {"certainty": "likely", "words": [{"w": "a", "start_s": 4.5}]}
    got = convert({"song": {}, "sections": [
        {"label": "instrumental", "start_s": 2.0, "end_s": 4.0, "certainty": "sure", "lines": []},
        {"label": "bridge", "start_s": 4.0, "end_s": 8.0, "certainty": "likely", "lines": [line]}]})
    assert [s["label"] for s in got["sections"]] == ["intro", "break", "other"]
    assert [s["sure"] for s in got["sections"]] == [False, True, False]
    assert got["match"] and got["words"] == [{"start_s": 4.5, "text": "a", "sure": False}]
    beats = 0.5 + np.arange(64) * 0.5
    bpm, first, bars, stray = grid_of(beats, beats[::4], 33.0)
    assert round(bpm) == 120 and first == pytest.approx(0.5) and bars == 16 and stray < 1e-6
    gappy = np.delete(beats, [9, 10, 11])
    assert round(grid_of(gappy, beats[::4], 33.0)[0]) == 120 and grid_of(gappy, beats[::4], 33.0)[3] < 1e-6


def test_public_sections_keep_borders_and_map_names():
    from tools.lyrics_exam.public_sections import pick, sections_of

    marks = [{"start": s, "label": n} for s, n in
             ((0.0, "intro"), (4.0, "inst"), (8.0, "pre-chorus"), (12.0, "chorus"), (16.0, "chorus"), (20.0, "end"))]
    assert sections_of(marks, 20.0) == [[0.0, 4.0, "intro"], [4.0, 8.0, "break"], [8.0, 12.0, "other"],
                                        [12.0, 16.0, "chorus"], [16.0, 20.0, "chorus"]]
    rows = [{"id": str(i), "subset": "HarmonixSet" if i < 8 else "CN"} for i in range(10)]
    assert pick(rows, 1, 3) == pick(list(reversed(rows)), 1, 3) and all(r["subset"] == "HarmonixSet" for r in pick(rows, 1, 8))
