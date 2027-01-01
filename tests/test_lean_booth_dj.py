"""The DJ has the whole knowledge pool, the booth's manual and every song before him, and revises until he signs (DJAI-573).

The model is a stand-in and the songs are made up: this shows what reaches him and when a mix counts as done, not that he mixes well.
"""
from __future__ import annotations

import json
import shutil
import subprocess

import pytest

pytest.importorskip("librosa")
pytest.importorskip("soundfile")

from djai.lean import knowledge  # noqa: E402
from djai.lean.booth import dj  # noqa: E402
from test_lean_booth_run import decks  # noqa: E402, F401  (fixture)

SCORE = {"bars": 8, "tempo": [[1, 120]], "plays": [{"id": "a", "song": "01", "from": 1, "at": 1, "bars": 8}]}
ENTRY = knowledge.pool()[0].id


def _said(content=True, entries=(ENTRY,), score=SCORE):
    return json.dumps({"score": score, "decisions": [{"what": "x", "because": "y", "entries": list(entries)}], "needs": [], "content": content})


@pytest.fixture
def booth(tmp_path, monkeypatch):
    """A booth that returns the statuses given, and the questions he was asked."""
    monkeypatch.setattr(dj, "songs_text", lambda folder: "THE SONGS")

    def make(answers, statuses, **kw):
        asked, left, status = [], list(answers), iter(statuses)

        def ask(before, question):
            asked.append((before, question))
            return left.pop(0)

        def play(score, songs, out):
            s = next(status)
            fault = [] if s == 0 else [{"name": "two basses", "judged": True, "passed": False, "advisory": False, "bar": 5, "why": "both play"}]
            (out / "receipt.json").write_text(json.dumps({"measured": fault}))
            return s
        return dj.make("a mix", tmp_path, tmp_path / "out", ask, play=play, **kw), asked
    return make


@pytest.mark.parametrize("competition", [False, True])
def test_every_entry_and_example_of_the_pool_is_before_him_with_the_booths_manual(competition):
    text = dj.system(competition)
    missing = [e.id for e in knowledge.dj_pool() if f"[{e.id}]" not in text or e.do not in text]
    missing += [x.id for step in knowledge.DJ_STEPS for x in knowledge.all_examples(step) if f"[{x.id}]" not in text]
    assert not missing
    assert knowledge.mentality() in text and '"spinback"' in text and '"cue_s"' in text
    assert (knowledge.FIRST_MIXES in text) is not competition


def test_every_song_is_before_him_not_only_those_he_used(decks):  # noqa: F811
    text = dj.songs_text(decks)
    assert "SONG 01" in text and "SONG 02" in text and text.startswith("ALL SONGS")


def test_a_song_prepared_without_a_sheet_gets_one(decks, tmp_path):  # noqa: F811
    shutil.copytree(decks / "01", tmp_path / "01")
    (tmp_path / "01" / "sheet.json").unlink()
    assert dj.songs_text(tmp_path) == dj.songs_text(tmp_path) and (tmp_path / "01" / "sheet.json").is_file()


def test_a_fault_goes_back_to_him_with_his_score_and_the_knowledge_again(booth):
    made, asked = booth([_said(), _said()], [2, 0])
    assert made["done"] and len(made["turns"]) == 2
    assert "two basses, bar 5: both play" in asked[1][1] and json.dumps(SCORE) in asked[1][1]
    assert asked[0][0] == asked[1][0] == dj.system()


@pytest.mark.parametrize("answer, status", [(_said(content=False), 0), (_said(), 2), (_said(entries=("made.up",)), 0)],
                         ids=["he is not content", "a check failed", "he names an entry that does not exist"])
def test_the_mix_is_not_done(booth, answer, status):
    made, _ = booth([answer] * 2, [status] * 2, rounds=2)
    assert not made["done"] and len(made["turns"]) == 2


def test_an_answer_that_cannot_be_read_is_said_back_and_he_goes_on(booth, tmp_path):
    made, asked = booth(["no json", "{}", _said()], [0])
    assert made["done"] and made["turns"][0]["no_answer"]
    assert asked[2][1].count("COULD NOT BE READ") == 1
    assert json.loads((tmp_path / "out" / "dj.json").read_text())["done"] is True


def _join(at=5):
    return {"bars": 12, "tempo": [[1, 120]], "plays": [{"id": "a", "song": "01", "from": 1, "at": 1, "bars": 8},
                                                       {"id": "b", "song": "02", "from": 1, "at": at, "bars": 8}]}


def test_he_tries_joins_before_he_writes_and_reads_what_came_of_every_one(decks, tmp_path):  # noqa: F811
    asked = []
    answers = [json.dumps({"rehearse": [{"from": 5, "to": 7, "ways": {"plain": _join()}}, {"from": 5, "to": 7, "ways": {"one": _join(), "two": _join(6)}},
                                        {"from": 1, "to": 90, "ways": {"x": _join()}}, {"ways": {}}]}),
               json.dumps({"rehearse": [{"from": 5, "to": 6, "ways": {"again": _join()}}]}), _said()]

    def ask(before, question):
        asked.append(question)
        return answers.pop(0)

    def play(score, songs, out):
        (out / "receipt.json").write_text("{}")
        return 0
    made = dj.make("a mix", decks, tmp_path, ask, play=play)
    assert made["done"] and len(made["turns"]) == 3
    assert "REHEARSAL 1 (plain)" in asked[1] and "REHEARSAL 2 (one, two)" in asked[1]
    assert "REHEARSAL 3 could not be played" in asked[1] and "REHEARSAL 4 could not be played" in asked[1]
    assert "REHEARSAL 1 (plain)" in asked[2] and "REHEARSAL 1 (again)" in asked[2] and "8 more times" in asked[2]


def test_he_cannot_rehearse_for_ever(booth, monkeypatch):
    monkeypatch.setattr(dj, "tried", lambda *a: "TRIED")
    wish = json.dumps({"rehearse": [{"from": 1, "to": 2, "ways": {"a": SCORE}}]})
    made, asked = booth([wish] * (dj.REHEARSALS + 1) + [_said()], [0])
    assert made["done"] and "no rehearsal is left" in asked[-1][1]


def test_only_the_named_model_may_answer_and_it_gets_no_tool(monkeypatch):
    calls = []

    def run(cmd, **kw):
        calls.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, json.dumps({"result": "hi", "modelUsage": {used: {}}}), "")
    monkeypatch.setattr(subprocess, "run", run)
    used = "the-one"
    assert dj.closed_book("the-one")("before", "question") == "hi"
    assert calls[0][calls[0].index("--tools") + 1] == ""
    used = "another"
    with pytest.raises(dj.NoAnswer):
        dj.closed_book("the-one")("before", "question")


def test_he_is_told_every_scratch_by_name_and_what_the_workshop_makes():
    text = dj.system()
    from djai.lean import scratch

    assert len(scratch.TECHNIQUES) == 16 and len(scratch.PHRASES) == 6
    assert all(f"{name} (" in text for name in (*scratch.TECHNIQUES, *scratch.PHRASES))
    assert all(word in text for word in ('"make"', "maqsum", "horn", '"grid"'))


def test_what_he_asks_the_workshop_for_is_made_and_listed_and_no_song_is_written_over(decks, tmp_path):  # noqa: F811
    songs = tmp_path / "songs"
    shutil.copytree(decks, songs)
    before = (songs / "01" / "song.json").read_bytes()
    wishes = [{"drums": "drm", "bpm": 112, "style": "maqsum", "bars": 4}, {"sounds": "snd"},
              {"grid": "01", "as": "01g", "shift_beats": 1}, {"grid": "01", "as": "02"}]
    seen, answers = [], [json.dumps({"make": wishes}), json.dumps({"make": [{"sounds": "../out"}]}), _said()]

    def ask(before_, question):
        seen.append(question)
        return answers.pop(0)

    def play(score, folder, out):
        (out / "receipt.json").write_text("{}")
        return 0

    assert dj.make("a mix", songs, tmp_path / "out", ask, play=play)["done"]
    assert "made drm" in seen[1] and "made snd" in seen[1] and "made 01g" in seen[1] and "02 is taken" in seen[1]
    assert "SONG drm" in seen[1] and "SONG snd" in seen[1] and "SONG 01g" in seen[1]
    assert "NOT MADE" in seen[2] and not (tmp_path / "out" / "snd").exists() and not (tmp_path / "songs" / ".." / "out" / "mix.npy").exists()
    assert (songs / "01" / "song.json").read_bytes() == before


def test_a_failed_check_comes_back_to_him_with_a_repair(decks, tmp_path, monkeypatch):  # noqa: F811
    asked = []

    def rehearse_stub(score, songs_dir, first, to, *, cache=None, repair=False):
        asked.append((first, to, repair))
        return {"text": "rehearsed", "repair": {"changes": ['nudge b: nudge_ms -30'], "left": [], "tried": 3} if repair else None}

    monkeypatch.setattr(dj.rehearse, "rehearse", rehearse_stub)
    failed = {"name": "flam", "judged": True, "passed": False, "advisory": False, "bar": 5, "why": "apart"}
    receipt = {"measured": [failed, {**failed, "name": "click", "bar": 6}, {**failed, "advisory": True, "bar": 8},
                            {**failed, "judged": False, "bar": 7}]}
    text = dj.repairs(SCORE, decks, receipt, tmp_path)
    assert asked == [(4, 8, True)] and "bars 4 to 7 (tried 3 ways): nudge b: nudge_ms -30" in text     # near ones once
    assert dj.repairs(SCORE, decks, {"measured": []}, tmp_path) == ""
    assert "rehearsed" in dj.tried([{"from": 1, "to": 3, "ways": {"a": SCORE}}], decks, tmp_path) and asked[-1] == (1, 3, True)
    seen, answers = [], [_said(), _said()]

    def play(score, songs_dir, out):
        (out / "receipt.json").write_text(json.dumps(receipt))
        return 2

    def ask(before, question):
        seen.append(question)
        return answers.pop(0)

    dj.make("a mix", decks, tmp_path / "out", ask, play=play, rounds=2)
    assert "REPAIRS THE BOOTH FOUND" in seen[1] and "nudge_ms -30" in seen[1]
