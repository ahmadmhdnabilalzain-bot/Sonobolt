"""The DJ's own looks, and what his word on beat 1 must rest on (DJAI-677)."""
from __future__ import annotations

from dataclasses import replace

import made_songs
import numpy as np
import pytest

from djai.lean import song_repair, tempo_grid
from djai.lean.groove_types import Song
from djai.lean.song_check import dj, looks, loop, sheet as sheets

RATE = made_songs.RATE
OK_LINES = [sheets.Line("every bar", n, sheets.OK, "", "x") for n in ("song_beat_one", "grid_switch", "beat_one")]
OPEN_LINES = [sheets.Line("every bar", "song_beat_one", sheets.UNSURE, "not known", "x"), *OK_LINES[1:]]


@pytest.fixture(scope="module")
def song() -> Song:
    """A made-up song with held chords that turn every two bars and a drum break before each phrase of eight; its first sample is beat 1."""
    parts, bpm = made_songs.make(made_songs.SONGS["c09"]), 122
    bar = 240 / bpm
    t = np.arange(len(parts["mix"])) / RATE
    turn = np.floor(t / (2 * bar)).astype(int) % 4
    pad = sum(0.05 * np.sin(2 * np.pi * np.array([hz * 2 ** (k / 12) for k in (0, 5, 3, 7)])[turn] * t) for hz in (220.0, 277.2, 329.6))[:, None].astype(np.float32)
    parts["other"] = parts["other"] + pad
    for k in range(7, 55, 8):
        parts["drums"][int(k * bar * RATE):int((k + 1) * bar * RATE) - 200] = 0
    mix = parts["drums"] + parts["bass"] + parts["vocals"] + parts["other"]
    return Song(mix, {k: parts[k] for k in ("drums", "bass", "vocals", "other")}, bpm, 0, 55, RATE, {})


@pytest.mark.parametrize("beats_late", [0, 2])
def test_the_looks_find_the_1_also_when_the_count_was_moved_on_purpose(song, beats_late):
    counted = song_repair.move_count(song, beats_late)
    made = [looks.Eyes(lambda a: counted).make(n, kind, None, {}, _sheet(*OPEN_LINES), []) for n, kind in enumerate(("fold", "returns"), 1)]
    told = {(x.name, w): v for x in made for w, v in x.says.items()}
    real = (-beats_late) % 4
    assert told["L1", "chords"] == real and told["L2", "drum returns"] == real and set(told.values()) <= {real, None}
    because = [["L1", "chords"], ["L2", "drum returns"]]
    if beats_late:
        word = looks.judged({"state": "wrong", "beat": real + 1, "because": because, "why": "both turn there"}, made)
        assert word["beat"] == 3 and looks.order_for(3) == (8, -8)
        assert song_repair.move_count(counted, looks.order_for(word["beat"])[1] / 4).beat0 == song.beat0
        with pytest.raises(ValueError, match="does not say that"):
            looks.judged({"state": "right", "because": because, "why": "x"}, made)
    else:
        assert looks.judged({"state": "right", "because": because, "why": "both turn there"}, made)["state"] == "right"


def _sheet(*lines, bars=60) -> sheets.Sheet:
    return sheets.Sheet("07", "/x/A title.mp3", 120.0, bars, tuple(lines))


def _look(n: int, **says) -> looks.Look:
    return looks.Look(f"L{n}", "fold", None, "numbers", {k.replace("_", " "): v for k, v in says.items()})


def _word(state="right", because=(("L1", "chords"), ("L2", "drum returns")), **more) -> dict:
    return {"state": state, "because": [list(b) for b in because], "why": "they agree", **more}


def test_his_word_needs_two_kinds_of_witness_that_were_really_there():
    made = [_look(1, chords=0, bass=0, low_drum=None), _look(2, drum_returns=0, voice_returns=2)]
    assert looks.judged(_word(), made)["because"] == [["L1", "chords"], ["L2", "drum returns"]]        # one kind against, two for it
    for word, why in ((_word(because=[("L1", "chords"), ("L1", "bass")]), "one kind"), (_word(because=[("L1", "chords"), ("L1", "low drum")]), "says nothing"),
                      (_word(because=[("L1", "chords"), ("L3", "chords")]), "as they stand under LOOKS"), (_word(because=[("L1", "chords"), ("L2", "voice returns")]), "takes our beat 3"),
                      (_word("wrong", beat=1), "2 to 4"), (_word("maybe"), "has a state"), (_word(why=" "), "why")):
        with pytest.raises(ValueError, match=why):
            looks.judged(word, made)
    split = [*made, _look(3, sung_lines=2, low_drum=2)]
    with pytest.raises(ValueError, match="2 kind.s. of witness say otherwise"):
        looks.judged(_word(), split)
    assert looks.judged(_word("open", because=()), split)["state"] == "open" and looks.judged(None, split) is None


@pytest.mark.parametrize("told, why", [([{"look": "smell"}], "every look"), ([{"look": "hits"}], "needs"), ([{"look": "hits", "bars": [3, 11]}], "8 bars"), ([{"look": "compare", "bars": [60, 61]}], "to 60"),
                                       ([{"look": "fold"}] * 5, "up to 4"), ("fold", "up to 4")])
def test_an_order_that_is_no_look_is_sent_back(told, why):
    with pytest.raises(ValueError, match=why):
        looks.asked(told, 60)


class Engine:
    def __init__(self):
        self.built = []

    def build(self, actions):
        self.built.append(list(actions))
        return {"output": {"path": "/".join(["f", *actions])}}

    def own_opening(self, actions):
        return {"output": {"path": "own"}}

    def offers(self, report, actions):
        return {} if actions else {"count_shift": "move the count"}

    def action(self, said, report):
        return f"count_shift_{said['sixteenths']}"


def _said(**k):
    return {"heard": False, "ready_to_mix": True, "approved": True, "why": "nothing is wrong", "faults": [], "repair": "none", "repair_why": "", "needs": [], "looks": [], "beat_one": None,
            "way_out": {"state": "open", "bar": None, "voice": None, "why": "not asked"}, **k}


class Eyes:
    """The 1 lies two beats beside the count of the first file, and on it once the count was moved."""
    def __init__(self, first=2):
        self.first, self.made = first, []

    def make(self, number, kind, bars, report, sheet, actions):
        self.made.append((kind, bars, tuple(actions)))
        at = 0 if actions else self.first
        return looks.Look(f"L{number}", kind, bars, "numbers", {"fold": {"chords": at}, "returns": {"drum returns": at}}.get(kind, {}))


def _round(answers, sheet=None, eyes=None, **more):
    asked, left, eyes, engine = [], list(answers), eyes or Eyes(), Engine()

    def ask(label, brief, question, check):
        asked.append(question)
        return check(left.pop(0))
    return loop.check_song("07", engine, ask, lambda r: sheet or _sheet(*OPEN_LINES), eyes=eyes, **more), asked, eyes, engine


def test_an_open_beat_1_is_settled_by_his_looks_and_the_song_is_approved():
    got, [asked], eyes, _ = _round([_said(beat_one=_word())], eyes=Eyes(0))
    assert got["outcome"] == loop.APPROVED and got["verdict"]["beat_one"] == "settled" and got["beat_one"]["state"] == "right"
    assert [k for k, *_ in eyes.made] == ["fold", "returns"] and "chords takes our beat 1 for the 1" in asked and [x["name"] for x in got["rounds"][0]["looks"]] == ["L1", "L2"]
    assert _round([_said()], eyes=Eyes(0))[0]["outcome"] != loop.APPROVED                          # without his word it stays open


def test_a_wrong_1_is_ordered_right_and_the_new_file_looked_at_again():
    wrong = _said(approved=False, ready_to_mix=False, beat_one=_word("wrong", beat=3), repair="count_shift", sixteenths=-8, repair_why="the 1 is on 3")
    got, asked, eyes, engine = _round([wrong, _said(beat_one=_word())])
    assert engine.built == [[], ["count_shift_-8"]] and got["outcome"] == loop.APPROVED and [a for *_, a in eyes.made] == [(), (), ("count_shift_-8",), ("count_shift_-8",)]
    made = [Eyes().make(1, "fold", None, {}, None, []), Eyes().make(2, "returns", None, {}, None, [])]
    with pytest.raises(ValueError, match="count_shift by 8 or -8"):
        dj.checked({**wrong, "sixteenths": 4}, _sheet(*OPEN_LINES), {"count_shift": ""}, made)


def test_he_looks_on_until_the_turns_or_the_money_are_used():
    more = _said(looks=[{"look": "hits", "bars": [20, 21]}])
    opened = _said(approved=False, beat_one=_word("open", because=()), repair_why="nothing left")
    got, asked, eyes, _ = _round([more] * looks.MOST_TURNS + [opened])
    assert got["outcome"] == loop.HELD and len(asked) == looks.MOST_TURNS + 1 and "this is your last word" in asked[-1] and "up to 4 now" in asked[0]
    assert len(got["rounds"][0]["looks"]) == 2 + looks.MOST_TURNS and got["verdict"]["beat_one"] == "not settled"
    with pytest.raises(ValueError, match="no more looks"):
        dj.checked(more, _sheet(*OPEN_LINES), {}, [], last=True)
    paid = iter([0.0, 0.0, 0.6, *[0.6] * 9])
    got, asked, *_ = _round([more, opened], spent=lambda: next(paid), cap_usd=0.5)
    assert len(asked) <= 2


def test_a_settled_sheet_costs_no_look_and_a_fault_is_not_talked_away():
    _, _, eyes, _ = _round([_said()], sheet=_sheet(*OK_LINES))
    assert eyes.made == []
    faulty = [replace(OPEN_LINES[0], state=sheets.FAULT), *OK_LINES[1:]]
    with pytest.raises(ValueError, match="not to be approved"):
        dj.checked(_said(beat_one=_word()), _sheet(*faulty), {}, [_look(1, chords=0), _look(2, drum_returns=0)])


def test_hits_and_compare_tell_the_named_bars(monkeypatch):
    grid, rate = tempo_grid.TempoGrid((tempo_grid.Anchor(0, 0.0, 120.0),)), looks.plain.RATE
    t, x = np.arange(int(0.1 * rate)) / rate, np.zeros(rate * 48, np.float32)
    for k in range(96):
        x[int((k * 0.5 + (0.03 if k == 81 else 0)) * rate):][:len(t)] += (np.sin(2 * np.pi * 60 * t) * np.exp(-t / 0.03)).astype(np.float32)
    text = looks.hits(x, grid, (20, 21))
    late = [r for r in text.splitlines() if r.startswith("bar 21")][0]
    row = [int(v.split()[1]) for v in late.split(";")[0].split("low strokes ")[1].split(", ")]
    assert len(row) == 4 and 25 <= row[1] - row[0] <= 35 and abs(row[2] - row[0]) <= 3
    assert "no bars of the recording" in looks.compare({}, x, grid, (1, 3)) or "not at hand" in looks.compare({}, x, grid, (1, 3))
    got = looks.Eyes(lambda a: None).make(3, "fold", None, {}, None, [])
    assert got.text == "the kept song is not at hand" and got.says == {} and "could not be made" in looks.Eyes(None).make(4, "hits", (1, 2), {}, None, []).text


def test_the_next_turn_is_short_and_the_brief_never_changes():
    more = _said(looks=[{"look": "hits", "bars": [20, 21]}], why="the hits first")
    lines = [*OPEN_LINES, sheets.Line("level", "loudness", sheets.OK, "a long sentence that passes", "a long method")]
    _, asked, *_ = _round([more, _said(beat_one=_word())], sheet=_sheet(*lines), eyes=Eyes(0))
    assert "a long sentence that passes" in asked[0] and "a long sentence" not in asked[1] and "loudness" in asked[1] and "the hits first" in asked[1]
    assert "not known" in asked[1] and dj.brief(True) is dj.brief(True) and len(dj.brief(True)) < 0.85 * len(dj.brief())
    assert "[intros." in dj.brief(True) and "[effects." not in dj.brief(True)
