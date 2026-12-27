"""The lyrics exam on a made-up song: its truth follows its editions, and the marking counts what it says."""
import numpy as np
import pytest

from tools.lyrics_exam import score, truth as T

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
