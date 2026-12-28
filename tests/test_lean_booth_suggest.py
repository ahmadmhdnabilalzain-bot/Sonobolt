"""Ranked suggestions of the next song from facts the library holds (SONOBOLT-VS-PRO: track suggestion)."""
from __future__ import annotations

from djai.lean.booth import library


def row(no, bpm=120.0, camelot="8A", noted=None, heard=None, works_with=()):
    return {"no": no, "bpm": bpm, "camelot": camelot, "notes": noted or {}, "heard": heard or {},
            "works_with": list(works_with)}


NOW = row("01", noted={"energy": 6, "language": "ar", "year": "2004", "artist": "A", "labels": ["wedding"]},
          heard={"rhythm": ["maqsum", 0.8]}, works_with=["06"])
LIST = [NOW,
        row("02", noted={"energy": 7, "language": "ar", "year": "2006", "artist": "B", "labels": ["wedding"]},
            heard={"rhythm": ["maqsum", 0.7]}),
        row("03", noted={"energy": 7, "artist": "A"}),
        row("04", bpm=90.0, camelot="2B"),
        row("05", noted={"energy": 2}),
        row("06")]


def test_the_songs_are_ranked_by_what_is_known_of_both():
    ranked = library.suggestions(LIST, (NOW, "8A", 120.0))
    order = [no for no, _ in ranked]
    assert order[0] == "02" and order.index("06") < order.index("03")          # it has worked, the same singer twice has not
    assert "04" not in order and "01" not in order                             # nothing speaks for them
    why = dict(ranked)["02"]
    assert {"tempo goes", "key goes", "same rhythm (maqsum)", "same language (ar)", "same era (2006)",
            "labels wedding", "energy holds or lifts a little"} <= set(why)
    assert "energy drops" in dict(ranked)["05"] and "same singer again" in dict(ranked)["03"]


def test_measured_and_noted_energy_are_never_compared():
    measured = row("07", heard={"energy": {"energy": 0.9, "confidence": 0.8}})
    reasons = dict(library.suggestions([NOW, measured], (NOW, "8A", 120.0)))["07"]
    assert not any("energy" in r for r in reasons)


def test_the_list_the_dj_reads_names_them(monkeypatch):
    listed = [{**r, "title": None, "key": "A minor", "key_weak": False, "seconds": 100.0, "bars": 40, "lufs": -10.0,
               "drums": 50, "no_drum_part": False, "confidence": "ok", "points": {"in": [1], "out": [33], "why": {}},
               "over": [], "not_rated": None, "tuning": None, "played": None} for r in LIST]
    said = library.text(listed, (listed[0], "8A", 120.0))
    assert "COULD COME AFTER SONG 01" in said and "\n  02: tempo goes" in said
    assert "COULD COME AFTER" not in library.text(listed)
