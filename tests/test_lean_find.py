"""The wide search, against made-up records (DJAI-571)."""
import pytest

from djai.lean.structure import find


def record(n, title, artist, words, duration=200.0):
    return {"id": n, "trackName": title, "artistName": artist, "plainLyrics": words, "duration": duration}


def test_arabic_names_are_tried_as_they_are_commonly_typed():
    got = find.spellings("أغنية جديدة")
    assert got[0] == "أغنية جديدة" and "اغنية جديدة" in got and "اغنيه جديده" in got
    assert find.spellings("Made  Up") == ["Made Up"] and find.spellings(" ") == []


def test_title_alone_and_artist_alone_are_asked():
    asked = find.queries("Made Up (Remastered)", "Nobody feat. Someone")
    assert {"q": "Made Up"} in asked and {"q": "Nobody"} in asked and len(asked) <= find.MAX_QUERIES
    assert find.queries("", "") == []


def test_names_come_from_the_file_when_there_are_no_tags(tmp_path):
    assert find.from_file_name(tmp_path / "07 - Nobody - Made Up.mp3") == ("Made Up", "Nobody")
    assert find.from_file_name(tmp_path / "12. Made_Up.mp3") == ("Made Up", "")


def test_the_heard_words_pick_whatever_the_title_says():
    records = [record(1, "Made Up", "Nobody", "entirely other words about nothing alike"),
               record(2, "Another Name", "Nobody", "the river runs under the quiet bridge tonight")]
    got = find.rank(records, "Made Up", "Nobody", 200, "river runs under quiet bridge tonight")
    assert [r["id"] for r in got] == [2]
    assert [r["id"] for r in find.rank(records, "Made Up", "Nobody", 200)] == [1]


def test_hits_are_joined_and_a_dead_service_is_said(monkeypatch):
    def get(params):
        if "artist_name" in params:
            raise OSError("down")
        return [record(1, "Made Up", "Nobody", "x"), {"id": 2, "instrumental": True}, "junk"]

    assert [r["id"] for r in find.search("Made Up", "Nobody", get=get)] == [1]
    with pytest.raises(ConnectionError):
        find.search("Made Up", "Nobody", get=lambda p: (_ for _ in ()).throw(OSError()))
    monkeypatch.setenv("DJAI_LYRICS_REF", "off")
    assert find.search("Made Up", "Nobody", get=lambda p: pytest.fail("asked")) == []
