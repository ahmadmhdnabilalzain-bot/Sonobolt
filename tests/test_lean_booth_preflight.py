"""Before a song change is played: eight answers in writing beside what was measured (DJAI-644, 645). The songs are made up; the
tuning is set by hand here (how well it is read is measured in docs/analysis/measurements/mode.md)."""
from __future__ import annotations

import pytest

pytest.importorskip("librosa")
pytest.importorskip("soundfile")

from djai.lean.booth import dj, mode, notes, preflight, song as deck_song  # noqa: E402
from djai.lean.reason.words import language_of  # noqa: E402
from test_lean_booth_run import decks  # noqa: E402, F401  (fixture)

FINE = {q: "yes, checked" for q in preflight.QUESTIONS}
SCORE = {"bars": 12, "tempo": [[1, 120], [9, 120], [9, 126]],
         "plays": [{"id": "a", "song": "01", "from": 1, "at": 1, "bars": 8}, {"id": "b", "song": "02", "from": 1, "at": 9, "bars": 4}]}


def _fact(**k):
    return {"into": "b", "out_of": "a", "at": 9, "songs": ["01", "02"], "tuning": 0.0, "key_now": 0.0, "keys": ["5A", "5B"], "wheel": 1, "notes": None,
            "bpm": [120, 120], "mix_bpm": 120, "speed": [0, 0], "rhythm": ["not known"] * 2, "metre": ["4/4"] * 2,
            "language": [("English", "noted"), ("English", "noted")], **k}


@pytest.mark.parametrize("one, two, moves, apart", [(0, 35, (0, 0), 35), (35, 0, (0, 0), -35), (0, 35, (0, -0.35), 0), (-45, 45, (0, 0), -10),
                                                    (0, 35, (0, 2), 35), (0, 0, (0, 0.5), -50)])
def test_tuning_apart_goes_round_the_semitone_and_counts_the_key_moves(one, two, moves, apart):
    assert mode.tuning_apart({"tuning_cents": one}, {"tuning_cents": two}, *moves) == apart
    assert mode.tuning_apart({}, {"tuning_cents": two}) is None


def test_the_wheel_says_yes_and_the_tuning_says_no():
    wrong = preflight.problems([{"into": "b", **FINE}], [_fact(tuning=35.0)])
    assert len(wrong) == 1 and "35 cents above" in wrong[0] and "cannot see tuning" in wrong[0] and '"key": -0.35 on b' in wrong[0]
    assert not preflight.problems([{"into": "b", **FINE}], [_fact(tuning=20.0)])


@pytest.mark.parametrize("languages, said", [((("Spanish", "noted"), ("English", "noted")), "A translation is not the same word"),
                                             ((("English", "noted"), (None, "not known")), "not known for song 02")])
def test_a_word_link_stays_in_one_language(languages, said):
    fact = _fact(language=languages)
    assert said in preflight.problems([{"into": "b", **FINE}], [fact], word_link=True)[0]
    assert not preflight.problems([{"into": "b", **FINE}], [fact])                    # songs of two languages may still follow each other


@pytest.mark.parametrize("answers, said", [(None, "not answered: tuning, key"), ([{"into": "b", **FINE, "groove": " "}], "not answered: groove"),
                                           ([{"into": "x", **FINE}], "not answered"), (["b"], "not answered"),
                                           ([{"into": "b", **FINE, "bare": "No, the scratch hides it"}], "choose another song or another place")])
def test_every_question_is_answered_and_the_bare_change_must_work(answers, said):
    assert said in preflight.problems(answers, [_fact()])[0]


def test_the_facts_of_a_real_change(decks, monkeypatch):  # noqa: F811
    monkeypatch.setattr(deck_song.DeckSong, "mode", property(lambda s: {"kind": mode.MAJOR_MINOR, "tuning_cents": 35 if s.no == "02" else 0}), raising=False)
    [fact] = preflight.changes(SCORE, decks)
    assert (fact["out_of"], fact["into"], fact["tuning"]) == ("a", "b", 35) and fact["speed"] == pytest.approx([0, 5])
    assert not preflight.changes(SCORE, decks, 1, 9) and not preflight.changes({**SCORE, "plays": SCORE["plays"][:1]}, decks)
    told = preflight.text([fact], preflight.problems([], [fact]))
    assert "tuning +35 cents" in told and "STOP: a into b at bar 9" in told
    assert "01 +0, 02 +35" in preflight.tunings(decks, ["01", "02"]) and "02 +35" in dj.songs_text(decks)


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
