"""Before a song change is played: eight answers in writing beside what was measured (DJAI-644, 645). The songs are made up; the
tuning is set by hand here (how well it is read is measured in docs/analysis/measurements/mode.md)."""
from __future__ import annotations

import pytest

pytest.importorskip("librosa")
pytest.importorskip("soundfile")

from djai.lean.booth import dj, notes, preflight, song as deck_song, tuning  # noqa: E402
from djai.lean.reason.words import language_of  # noqa: E402
from test_lean_booth_run import decks  # noqa: E402, F401  (fixture)

FINE = {q: "yes, checked" for q in preflight.QUESTIONS}
SCORE = {"bars": 12, "tempo": [[1, 120], [9, 120], [9, 126]],
         "plays": [{"id": "a", "song": "01", "from": 1, "at": 1, "bars": 8}, {"id": "b", "song": "02", "from": 1, "at": 9, "bars": 4}]}


def _fact(**k):
    return {"into": "b", "out_of": "a", "at": 9, "songs": ["01", "02"], "tuning": 0.0, "key_now": 0.0, "tune_off": [], "keys": ["5A", "5B"], "wheel": 1, "notes": None,
            "bpm": [120, 120], "mix_bpm": 120, "speed": [0, 0], "rhythm": ["not known"] * 2, "metre": ["4/4"] * 2, "phrase": ["phrases not known"] * 2, "beat_after": 0.0, "first_word": None,
            "language": [("English", "noted"), ("English", "noted")], **k}


def test_the_wheel_says_yes_and_the_tuning_says_no():
    wrong = preflight.problems([{"into": "b", **FINE}], [_fact(tuning=35.0)])
    assert len(wrong) == 1 and "35 cents above" in wrong[0] and "cannot see tuning" in wrong[0] and '"key": -0.35 on b' in wrong[0]
    assert not preflight.problems([{"into": "b", **FINE}], [_fact(tuning=10.0)])
    assert 'Take "tune_off" away' in preflight.problems([{"into": "b", **FINE}], [_fact(tuning=35.0, tune_off=["I like it"])])[0]


@pytest.mark.parametrize("languages, said", [((("Spanish", "noted"), ("English", "noted")), "A translation is not the same word"),
                                             ((("English", "noted"), (None, "not known")), "not known for song 02")])
def test_a_word_link_stays_in_one_language(languages, said):
    fact = _fact(language=languages)
    assert said in preflight.problems([{"into": "b", **FINE}], [fact], word_link=True)[0]
    assert not preflight.problems([{"into": "b", **FINE}], [fact])                    # songs of two languages may still follow each other


@pytest.mark.parametrize("answers, said", [(None, "not answered: tuning, key"), ([{"into": "b", **FINE, "groove": " "}], "not answered: groove"),
                                           ([{"into": "x", **FINE}], "not answered"), (["b"], "not answered"),
                                           ([{"into": "b", **FINE, "bare": "No, the scratch hides it"}], "take another way across, or another place")])
def test_every_question_is_answered_and_the_bare_change_must_work(answers, said):
    assert said in preflight.problems(answers, [_fact()])[0]


@pytest.fixture
def apart(decks, monkeypatch):  # noqa: F811
    """Two songs of which the second is tuned 35 cents above the first."""
    monkeypatch.setattr(tuning, "reading", lambda song: 35.0 if song.no == "02" else 0.0)
    return decks


def _second(**k):
    return {**SCORE, "plays": [SCORE["plays"][0], {**SCORE["plays"][1], **k}]}


def test_the_facts_of_a_real_change(apart):
    [fact] = preflight.changes(SCORE, apart)
    assert (fact["out_of"], fact["into"]) == ("a", "b") and fact["speed"] == pytest.approx([0, 5])
    assert not preflight.changes(SCORE, apart, 1, 9) and not preflight.changes({**SCORE, "plays": SCORE["plays"][:1]}, apart)
    assert "STOP: a into b at bar 9" in preflight.text([fact], preflight.problems([], [fact]))


@pytest.mark.parametrize("play, stopped", [({}, False), ({"tune_off": "why not", "key": 1}, True), ({"key": -0.35}, True), ({"key": 2}, False)],
                         ids=["the booth tunes it", "left out of tune", "corrected a second time by hand", "whole semitones"])
def test_the_tuning_is_judged_as_the_booth_plays_it(apart, play, stopped):
    facts = preflight.changes(_second(**play), apart)
    assert any("out of tune" in w for w in preflight.problems([{"into": "b", **FINE}], facts)) is stopped


def test_a_tuning_that_is_not_sure_stops_nothing_and_is_said(decks, monkeypatch):  # noqa: F811
    monkeypatch.setattr(tuning, "reading", lambda song: None)
    facts = preflight.changes(SCORE, decks)
    assert not preflight.problems([{"into": "b", **FINE}], facts) and "tuning not sure" in preflight.text(facts, [])


def test_the_language_is_the_noted_one_or_read_from_enough_small_words(tmp_path):
    english = "the night is here and you are with me so come to the light of my heart".split()
    assert language_of(english) == "English" and language_of(["la", "el", "ya", "la"] * 20) is None and language_of([]) is None
    assert language_of(["يا", "ليل", "قلبي"]) == "Arabic"
    assert preflight.language(tmp_path) == (None, "not known")
    notes.set_fields(tmp_path, language="Turkish")
    assert preflight.language(tmp_path) == ("Turkish", "noted")


def test_he_is_told_the_questions_before_he_writes():
    text = dj.system(True)
    assert "THE PRE-FLIGHT, for EVERY change of song" in text and all(f'"{q}"' in text for q in preflight.QUESTIONS)


@pytest.mark.parametrize("start, said", [(9, "bar 9, on a phrase line"), (10, "bar 10, 1 bars after the nearest phrase line"), (8.5, "bar 8.5, 0.5 bars before")])
def test_he_is_told_whether_each_side_stands_on_a_phrase(decks, start, said):  # noqa: F811
    song, folder = deck_song.load(decks / "01"), decks / "01"
    assert said in preflight._phrase(folder, song, {"from": start, "at": 5, "bars": 4}, 5)
    assert preflight._phrase(folder, song, {"from": 1, "at": 1, "bars": 8}, 9) == "bar 9, on a phrase line"


@pytest.mark.parametrize("moves, after", [({}, 0), ({"beat": [[5, -60], [7, -60], [7, 0]]}, 2), ({"drums": [[5, -60], [7.25, -60], [7.25, 0]]}, 2.25),
                                          ({"beat": [[5, -60]]}, 4), ({"beat": [[5, 0], [8, -60]]}, 0)])
def test_how_long_a_songs_own_beat_stays_away(moves, after):
    assert preflight._beat_after({"at": 5, "bars": 4, "moves": moves}) == pytest.approx(after, abs=0.13)


@pytest.mark.parametrize("word, after, stopped", [(4.31, 2.25, True), (4.31, 0.5, False), (1.04, 2.25, False), (4.9, 2.25, False), (None, 2.25, False)])
def test_a_linked_pickup_with_no_one_to_land_on_is_heard_as_too_early(word, after, stopped):
    fact = _fact(first_word=word, beat_after=after)
    assert any("comes too early" in w for w in preflight.problems([{"into": "b", **FINE}], [fact], word_link=True)) is stopped
    assert not preflight.problems([{"into": "b", **FINE}], [fact])
    assert f"comes {after:g} bars after it" in preflight.text([fact], [])


def test_a_deck_at_its_own_tempo_is_not_said_to_be_pulled(apart):
    [fact] = preflight.changes(_second(bpm=120), apart)
    assert fact["speed"] == pytest.approx([0, 0])
