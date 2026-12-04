"""analysis/key_notation.py: parse and emit Camelot, Open Key and traditional names, round trips over all 24 keys."""
from __future__ import annotations

import pytest

from djai.lean.analysis import key, key_notation as kn

ALL = [(pc, mode) for mode in ("major", "minor") for pc in range(12)]


@pytest.mark.parametrize("pc,mode", ALL)
def test_round_trip_every_notation(pc, mode):
    n = kn.notations(pc, mode)
    for field in ("camelot", "open_key", "traditional", "traditional_flat", "traditional_sharp", "short"):
        assert kn.parse_key(n[field]) == (pc, mode), (field, n)
    assert n["camelot"] == key.camelot_from_key(pc, mode)            # agrees with the PR-4 table
    assert n["traditional"] == key.traditional_name(pc, mode)        # and its spelling rule


def test_the_24_keys_are_distinct_in_every_notation():
    rows = [kn.notations(*k) for k in ALL]
    for field in ("camelot", "open_key", "traditional", "short"):
        assert len({r[field] for r in rows}) == 24
    assert sorted(r["seq"] for r in rows) == list(range(24))


def test_known_pairs_and_wheel_order():
    assert kn.to_camelot(9, "minor") == "8A" and kn.to_open_key(9, "minor") == "1m"
    assert kn.to_camelot(0, "major") == "8B" and kn.to_open_key(0, "major") == "1d"
    assert kn.to_open_key(7, "major") == "2d" and kn.to_camelot(7, "major") == "9B"
    assert kn.to_open_key(2, "minor") == "12m"          # D minor = Camelot 7A = Open Key 12m
    assert kn.to_camelot(2, "minor") == "7A"
    assert kn.wheel_seq(*kn.parse_key("1A")) == 0 and kn.wheel_seq(*kn.parse_key("1B")) == 1
    assert kn.wheel_seq(*kn.parse_key("12B")) == 23
    assert kn.to_traditional(1, "major", "sharp") == "C# major" and kn.to_traditional(1, "major", "flat") == "Db major"
    assert kn.to_short(6, "minor", "flat") == "Gbm"


@pytest.mark.parametrize("text,expected", [
    ("Am", (9, "minor")), ("A min", (9, "minor")), ("a minor", (9, "minor")), ("A-minor", (9, "minor")),
    ("Amin", (9, "minor")), ("A minor key", (9, "minor")), ("8A", (9, "minor")), ("08a", (9, "minor")),
    ("1m", (9, "minor")), ("1M", (9, "minor")), ("1d", (0, "major")), ("12d", (5, "major")),
    ("C", (0, "major")), ("c", (0, "major")), ("C major", (0, "major")), ("Cmaj", (0, "major")), ("AM", (9, "major")),
    ("F#m", (6, "minor")), ("F♯ minor", (6, "minor")), ("Gb major", (6, "major")), ("G♭", (6, "major")),
    ("Bb", (10, "major")), ("bb", (10, "major")), ("Bbm", (10, "minor")), ("bm", (11, "minor")),
    ("Ebmin", (3, "minor")), ("D#m", (3, "minor")), ("A♭m", (8, "minor")), ("  8B ", (0, "major")),
    ("Cb", (11, "major")), ("B#", (0, "major")), ("E#m", (5, "minor")), ("Fb", (4, "major")),
])
def test_tag_spellings(text, expected):
    assert kn.parse_key(text) == expected


@pytest.mark.parametrize("text", ["", "   ", "13A", "0A", "8C", "H", "Am7", "A dorian", "Ebb", "key", "1", "A#b", None, 8])
def test_unreadable_is_rejected_not_guessed(text):
    with pytest.raises(ValueError):
        kn.parse_key(text)
    assert kn.try_parse_key(text) is None
    assert kn.normalise(text) is None


def test_enharmonics_name_the_same_key():
    for a, b in (("C#", "Db"), ("D#m", "Ebm"), ("F#", "Gb"), ("G#m", "Abm"), ("A#", "Bb"), ("Cb", "B"), ("E#", "F")):
        assert kn.parse_key(a) == kn.parse_key(b)


def test_normalise_gives_every_notation():
    n = kn.normalise("Db major")
    assert n["camelot"] == "3B" and n["open_key"] == "8d" and n["traditional_sharp"] == "C# major"
    assert n["short"] == "Db" and n["tonic_pc"] == 1


def test_invalid_mode_in_emit():
    with pytest.raises(ValueError):
        kn.to_camelot(0, "dorian")
    with pytest.raises(ValueError):
        kn.to_traditional(0, "major", "bogus")
