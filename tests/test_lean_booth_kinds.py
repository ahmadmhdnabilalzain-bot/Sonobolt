"""Which kinds of change two songs allow, on facts written by hand and on made-up songs (DJAI-646). No ear is claimed."""
from __future__ import annotations

import itertools
import json
import re
import shutil

import numpy as np
import pytest

pytest.importorskip("librosa")
sf = pytest.importorskip("soundfile")

from djai.lean import knowledge  # noqa: E402
from djai.lean.booth import kinds, mode, placing, song as deck_song, tuning  # noqa: E402
from djai.lean.reason.words import content_word  # noqa: E402
from test_lean_booth_run import decks  # noqa: E402, F401  (fixture)

BACKBEAT = {("kick", 0), ("kick", 8), ("snare", 4), ("snare", 12)}
ON = {"voice": np.full(64 * 8, 0), "chord": np.tile(np.eye(12, dtype=bool)[0], (256, 1)), "bass": np.zeros(256, int)}


def _song(no="01", **k):
    return {"no": no, "grid": "high", "bpm": 100.0, "metre": "4/4", "strong": BACKBEAT, "mode": {"kind": mode.MAJOR_MINOR}, "camelot": "8A",
            "key_weak": False, "tuning": 0.0, "points": {"in": [1], "out": [49]}, "phrases": [(9.0, 1)], "notes": ON, "clean": True, "build": False, "energy": 0.5,
            "language": "English", "ends": {"night": 12.5}, "starts": {"night": 17.0}, **k}


def test_two_songs_that_fit_allow_all_four_kinds():
    found = kinds.pair(_song(), _song("02"))
    assert all(not k["no"] and not k["doubt"] for k in found.values())
    assert found["blend"]["into"] == [1] and found["vocal_loop"]["place"] == [9.0, 1, 1] and found["word_change"]["places"] == [[12.5, 17.0]]


@pytest.mark.parametrize("other, why, still", [
    ({"bpm": 111.0}, "tempos too far apart", ("word_change",)),
    ({"metre": "6/8 or triplets"}, "another metre", ("word_change",)),
    ({"camelot": "5A"}, "keys rub", ("vocal_loop", "word_change")), ({"points": {"in": [], "out": [49]}}, "no bars to open with", ("word_change",))])
def test_a_blend_is_refused_for_each_thing_that_forbids_it(other, why, still):
    found = kinds.pair(_song(), _song("02", **other))
    assert why in found["blend"]["no"] and why in found["scratched_change"]["no"]
    assert {k for k, v in found.items() if not v["no"]} == set(still)
    assert "only as a clean cut, which nothing here judges" in found["word_change"]["doubt"]


def test_half_time_counts_and_a_semitone_may_bring_the_keys_together():
    half = kinds.pair(_song(), _song("02", bpm=51.0))["blend"]
    assert not half["no"] and "rhythms not compared" in half["doubt"]
    assert kinds.pair(_song(), _song("02", camelot="1A"))["blend"]["key"] == 1


@pytest.mark.parametrize("other, kind, why", [
    ({"clean": False}, "scratched_change", "no clean sound to scratch"), ({"language": "Spanish"}, "word_change", "two languages"),
    ({"language": None}, "word_change", "a language is not known"), ({"starts": {"day": 3.0}}, "word_change", "no word ends a line here and starts one there"),
    ({"notes": {**ON, "chord": np.tile(np.eye(12, dtype=bool)[1], (256, 1)), "bass": np.ones(256, int)}}, "vocal_loop", "every phrase clashes with the intro")])
def test_each_other_kind_has_its_own_refusal(other, kind, why):
    found = kinds.pair(_song(), _song("02", **other))
    assert why in found[kind]["no"] and not found["blend"]["no"]


def test_what_is_not_known_is_a_doubt_and_no_yes():
    found = kinds.pair(_song(tuning=None, metre=None, strong=set()), _song("02", key_weak=True))
    assert not found["blend"]["no"] and set(found["blend"]["doubt"]) == {"metre not known", "tuning not sure", "rhythms not compared", "a key is a weak estimate"}
    spoken = kinds.pair(_song(notes={**ON, "voice": np.full(512, -1)}), _song("02"))["vocal_loop"]
    assert not spoken["no"] and "cannot be judged" in spoken["doubt"][0]


def test_a_looped_phrase_has_air_around_it_and_fills_one_or_two_bars():
    class Song:
        bpm, beat0, rate = 120.0, 0, 100
    lines = [{"start_s": a, "end_s": b} for a, b in ((0.0, 1.5), (1.55, 3.0), (4.0, 5.5), (6.0, 9.0), (10.0, 18.0))]
    assert kinds._phrases(lines, Song) == [(3.0, 1), (4.0, 2)]


def test_small_words_link_nothing():
    assert content_word("Night,") == "night" and content_word("the") is None and content_word("esta", "Spanish") is None and content_word("oh") is None


def test_the_crate_is_read_without_titles_or_words(decks, tmp_path, capsys):  # noqa: F811
    assert kinds.main([str(decks), "--json", str(tmp_path / "out.json")]) == 0
    found = json.loads((tmp_path / "out.json").read_text())
    assert set(found["pairs"]) == {"01>02", "02>01"} and set(found["pairs"]["01>02"]) == {*kinds.KINDS, "across"}
    assert "2 songs, 2 ordered pairs" in capsys.readouterr().out
    left = kinds.crate(decks, {"02"})
    assert left["songs"] == ["01"] and left["left_out"] == {"02": "grid to repair"} and not left["pairs"]


def test_a_score_is_read_against_every_rule_and_no_word_is_shown(decks, tmp_path, monkeypatch, capsys):  # noqa: F811
    monkeypatch.setattr(tuning, "reading", lambda song: 35.0 if song.no == "02" else 0.0)
    monkeypatch.setattr(placing, "_words", lambda song: [(1.25, "secret"), (3.0, "secret")])
    score = {"bars": 8, "tempo": [[1, 120]], "plays": [{"id": "a", "song": "01", "from": 1, "at": 1, "bars": 4},
             {"id": "b", "song": "02", "from": 1.25, "at": 5, "bars": 4, "tune_off": "x", "moves": {"drums": [[5, -60]]}}]}
    sf.write(tmp_path / "mix.wav", np.zeros((8 * 2 * 8000, 2)), 8000)
    (tmp_path / "score.json").write_text(json.dumps(score))
    assert kinds.main([str(decks), "--score", str(tmp_path / "score.json"), "--mix", str(tmp_path / "mix.wav")]) == 0
    said = capsys.readouterr().out
    assert "- score: " in said and "no drums control" in said and "- pre-flight: " in said and "out of tune" in said
    assert "- words on their beat: " in said and "first word at song bar 1.25 (beat 2), lands at mix bar 5.00 (beat 1)" in said and "secret" not in said


def test_a_hair_before_the_bar_line_is_beat_one_not_beat_five():
    assert [placing._beat(b) for b in (24.9999, 25.0, 25.25, 25.9)] == ["beat 1", "beat 1", "beat 2", "beat 4.6"]


# --------------------------------------------------------------------------- a way across every gap (DJAI-656)
QUIET, PEAK = {"energy": 0.2}, {"energy": 0.8}


@pytest.mark.parametrize("one, two, gaps, ways", [
    ({}, {}, [], ["blend", "10A"]), ({}, {"bpm": 110.0}, [], ["blend", "10A"]), ({"clean": True}, {"clean": False}, [], ["blend", "1B"]), ({}, {"bpm": 128.0}, ["tempo"], ["1A", "10B"]),
    ({}, {"bpm": 128.0, "clean": False}, ["tempo"], ["1A", "2A"]), ({}, {"bpm": 145.0}, ["tempo"], ["2A", "2B"]),
    ({}, {"strong": {("kick", 3), ("snare", 11)}}, ["rhythm"], ["3A", "3B"]), ({"phrases": []}, {"strong": {("kick", 3), ("snare", 11)}}, ["rhythm"], ["3B", "2A"]),
    ({}, {"camelot": "5A"}, ["notes"], ["4A", "4B"]), ({}, {"metre": "three"}, ["metre"], ["5A", "5B"]),
    ({"points": {"in": [1], "out": []}}, {}, ["no way in or out"], ["6A", "6B"]), (PEAK, QUIET, ["energy down"], ["8A", "8B"]),
    (QUIET, {**PEAK, "bpm": 128.0}, ["tempo", "energy up"], ["8D", "1A"]), ({}, {"bpm": 128.0, "camelot": "5A"}, ["tempo", "notes"], ["9A", "9B"])])
def test_every_gap_has_two_ways_across(one, two, gaps, ways):
    got = kinds.across(_song(**one), _song("02", **two))
    assert (got["gaps"], got["ways"], got["first"]) == (gaps, ways, [])


def test_no_pair_is_left_without_a_way_and_every_way_is_written_down():
    recipes = set(re.findall(r"^### (\w+)\.", knowledge.ways(), re.M)) | {"blend"}
    seen = set()
    for bpm, camelot, metre, strong, points, energy, phrases, clean in itertools.product(
            (100.0, 112.0, 128.0, 145.0), ("8A", "5A"), ("4/4", "three", None), (BACKBEAT, {("kick", 3)}, set()),
            ({"in": [1], "out": [49]}, {"in": [], "out": []}), (None, 0.1, 0.9), ([], [(9.0, 1)]), (True, False)):
        got = kinds.across(_song(phrases=phrases), _song("02", bpm=bpm, camelot=camelot, metre=metre, strong=strong, points=points, energy=energy, clean=clean))
        assert len(set(got["ways"])) == 2
        seen |= set(got["ways"])
    assert seen <= recipes and not {"7A", "7B"} & recipes


def test_a_wrong_grid_is_repaired_first_and_not_bridged_over():
    unsure = _song("02", grid="low")
    assert kinds.across(_song(), unsure)["first"] == ["02"] and not kinds.across(_song(), unsure, {"02"})["first"]
    assert kinds.pair(_song(), unsure)["blend"] == {**kinds.pair(_song(), unsure, {"02"})["blend"], "doubt": ["grid calls itself unsure"]}
    assert "the grid is repaired first" in knowledge.ways()


def test_the_recipes_name_only_entries_that_exist():
    named = sorted(set(re.findall(r"`([a-z]+\.[a-z0-9]+(?:-[a-z0-9]+)+)`", knowledge.ways())))
    assert len(named) > 40 and not set(knowledge.entries(named, len(named))[1]) - {x.id for step in knowledge.STEPS for x in knowledge.all_examples(step)}


def test_a_song_without_an_intro_can_still_be_blended_when_it_has_clean_bars_somewhere():
    sheet = {"steps": {"drums": [6] * 32}, "sung": ["xxxx"] * 20 + ["...."] * 4 + ["xxxx"] * 8}
    assert kinds._openings(sheet, {"in": []}) == ([21], True) and kinds._openings(sheet, {"in": [1]}) == ([1], False)
    assert kinds._openings({}, {"in": []}) == ([], False)
    found = kinds.pair(_song(), _song("02", points={"in": [21], "out": [49]}, build=True))["blend"]
    assert not found["no"] and found["doubt"] == ["an intro has to be built"]


def test_the_notes_of_a_song_are_read_once(decks, monkeypatch, tmp_path):  # noqa: F811
    shutil.copytree(decks / "01", tmp_path / "01")
    song = deck_song.load(tmp_path / "01")
    first = kinds._notes_of(tmp_path / "01", song)
    monkeypatch.setattr(kinds.pairs, "notes", lambda song: pytest.fail("read again"))
    assert all(np.array_equal(first[k], v) for k, v in kinds._notes_of(tmp_path / "01", song).items())


def test_a_rhythm_reading_alone_refuses_nothing_but_the_way_across_minds_it():
    other = _song("02", strong={("kick", 3), ("kick", 6), ("snare", 11)})
    found = kinds.pair(_song(), other)["blend"]
    assert not found["no"] and found["doubt"] == [kinds.RHYTHM]
    assert kinds.across(_song(), other)["gaps"] == ["rhythm"]
