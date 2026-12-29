"""Where in the beat the music turns, and the count moved there (DJAI-660, 662)."""
from __future__ import annotations

import made_songs
import numpy as np
import pytest

from djai.lean import count_place, groove_build, song_repair
from djai.lean.groove_types import Song
from djai.lean.song_check import dj, engine, sheet

RATE = made_songs.RATE


def _part(n: int, *share: float, beats=(0, 0, 0, 0), place: int = 0, blocks=()) -> count_place.Part:
    rows = tuple(tuple(beats) if p == place else (0, 0, 0, 0) for p in range(4))
    return count_place.Part(n, share, rows, blocks)


def _blocks(n: int, *rows) -> tuple:
    return tuple((1 + 16 * k, n, tuple(x / 100 for x in row), (0, 0, 0, 0)) for k, row in enumerate(rows))


# Six real songs as the screen and splitter sessions folded them (29 December 2026): on the beat / a sixteenth after / half / a sixteenth before
REAL = {
    57: ({"bass": _part(332, .05, .12, .37, .47, blocks=_blocks(60, (0, 13, 35, 52), (8, 14, 37, 41), (6, 6, 40, 48), (4, 10, 35, 52), (0, 20, 40, 40))),
          "chords": _part(39, .08, .05, .31, .56, beats=(2, 8, 0, 12), place=3, blocks=_blocks(8, (0, 11, 44, 44), (0, 0, 43, 57), (21, 0, 29, 50), (0, 12, 12, 75))),
          "chords without bass": _part(33, .12, .03, .27, .58, beats=(1, 9, 0, 9), place=3),
          "lines": _part(12, .08, .17, .42, .33), "melody": _part(607, .15, .27, .27, .31), "low drum": _part(670, .38, .16, .14, .32)}, "off", -1, True),
    78: ({"bass": _part(883, .44, .01, .52, .03), "chords": _part(130, .02, .05, .86, .06, beats=(79, 0, 27, 6), place=2), "chords without bass": _part(133, .16, .13, .54, .17, beats=(45, 0, 20, 7), place=2),
          "lines": _part(28, .21, .32, .25, .21), "melody": _part(1430, .44, .04, .51, .01), "low drum": _part(468, .52, .03, .45, .01)}, "split", 0, False),
    109: ({"bass": _part(306, .32, .14, .22, .31), "chords": _part(45, .78, .07, .09, .07, beats=(8, 12, 5, 10)), "chords without bass": _part(40, .60, .18, .12, .10, beats=(9, 2, 5, 8)),
           "lines": _part(16, .75, 0, .12, .12), "melody": _part(1148, .30, .20, .30, .20), "low drum": _part(719, .31, .26, .22, .22)}, "on", 0, False),
    123: ({"bass": _part(277, .47, .05, .27, .21), "chords": _part(51, .16, .18, .35, .31, beats=(4, 14, 0, 0), place=2), "chords without bass": _part(45, .24, 0, .31, .44, beats=(8, 5, 0, 7), place=3),
           "lines": _part(21, 0, .76, .05, .19), "melody": _part(736, .43, .04, .29, .24), "low drum": _part(267, .36, .14, .22, .28)}, "on", 0, False),
    111: ({"bass": _part(561, .25, .17, .20, .38), "chords": _part(41, .49, .24, .02, .24), "chords without bass": _part(41, .49, .24, .02, .24), "lines": _part(32, .03, .84, .12, 0),
           "melody": _part(1392, .26, .14, .34, .26), "low drum": _part(1118, .22, .28, .27, .24)}, "on", 0, False),
    69: ({"bass": _part(300, .39, .01, .29, .31), "chords": _part(26, .92, .03, .03, .02, beats=(19, 1, 3, 1)), "chords without bass": _part(26, .92, .03, .03, .02, beats=(19, 1, 3, 1))}, "on", 0, False)}
EARLY = REAL[57][0]


@pytest.mark.parametrize("number", REAL)
def test_six_real_songs_by_their_folded_numbers(number):
    parts, state, move, chooses = REAL[number]                                            # 111's and 69's chords without the bass were not told: taken as with it
    found = count_place.judge(parts)
    assert (found.state, found.sixteenths, found.chooses) == (state, move, chooses), found.why


def test_no_move_without_a_beat_1_that_carries_or_against_the_low_drum():
    lost = count_place.judge({**EARLY, "chords": _part(39, .08, .05, .31, .56, beats=(16, 1, 4, 1), place=3)})       # moved, most chords would fall on beat 2
    assert lost.state == "off" and not lost.chooses and "beat 1 would not carry" in lost.why
    held = count_place.judge({**EARLY, "low drum": _part(400, .9, 0, .1, 0)})
    assert held.state == "off" and not held.chooses and "low drum holds our beat" in held.why


@pytest.mark.parametrize("more", [{"chords without bass": _part(40, 1.0, 0, 0, 0)}, {"melody": _part(175, 1.0, 0, 0, 0)},
                                  {"bass": _part(200, .05, .11, .37, .47, blocks=_blocks(100, (5, 11, 37, 47), (50, 10, 20, 20)))}])
def test_a_witness_that_does_not_agree_moves_nothing(more):
    found = count_place.judge({**EARLY, **more})
    assert found.state == "split" and not found.chooses and found.sixteenths == 0


def _turning(*beats: int, block=None) -> dict:
    row = _part(60, .84, .06, .05, .05, beats=beats, blocks=tuple((1 + 16 * k, 15, (.84, .06, .05, .05), b) for k, b in enumerate(block or [tuple(x // 4 for x in beats)] * 4)))
    return {"bass": _part(300, .5, .1, .3, .1), "chords": row, "chords without bass": row}


def test_chords_that_turn_on_another_beat_move_the_count_by_whole_beats():
    parts, both = _turning(12, 4, 32, 4), {"known": False, "shift_beats": 0, "first_choices": {"harmony": 2, "bass": 2, "voice": 1, "tracker": 0}}
    found = count_place.judge(parts, both)
    assert (found.state, found.sixteenths, found.chooses) == ("off", 8, True) and "beat 3" in found.why
    for one in (None, {**both, "first_choices": {"harmony": 2, "bass": 0}}, {**both, "known": True}):
        found = count_place.judge(parts, one)
        assert found.state == "off" and not found.chooses
    assert count_place.judge(_turning(24, 4, 28, 4), both).state == "on"                  # beat 1 carries nearly as many
    assert count_place.judge(_turning(12, 4, 32, 4, block=[(1, 1, 12, 1), (9, 1, 5, 1)]), both).state == "on"      # not in every block


def _song(name: str, late_sixteenths: int) -> tuple[Song, float]:
    parts, bpm = made_songs.make(made_songs.SONGS[name]), made_songs.SONGS[name].bpm
    t = np.arange(len(parts["mix"])) / RATE                                              # chords that hold two bars, as a pad plays them: the melody alone has none
    turn = np.floor(t / (480 / bpm)).astype(int) % 4
    pad = sum(0.05 * np.sin(2 * np.pi * np.array([hz * 2 ** (k / 12) for k in (0, 5, 3, 7)])[turn] * t) for hz in (220.0, 277.2, 329.6))[:, None].astype(np.float32)
    parts["other"], parts["mix"] = parts["other"] + pad, parts["mix"] + pad
    beat0 = int(round(late_sixteenths % 16 * 240 / bpm / 16 * RATE))
    return Song(parts.pop("mix"), parts, bpm, beat0, 55, RATE, {"reasons": []}), 240 / bpm


@pytest.mark.parametrize("beside", [0, 1, -1, 2])
def test_a_made_song_counted_beside_its_beat_is_counted_right_by_the_build(beside):
    song, bar = _song("w07", beside)
    made = groove_build._count_chosen(song)
    assert made.beat0 / RATE % bar == pytest.approx(0, abs=0.002) or made.beat0 / RATE % bar == pytest.approx(bar, abs=0.002)
    assert made.mix is song.mix and made.report["count_place"]["state"] == "on"
    assert ("count_chosen" in made.report) == (beside != 0) and made.report.get("count_chosen", {"sixteenths": 0})["sixteenths"] == -beside
    line = sheet._place_of_count({"one_tempo": made.report})
    assert line.state == sheet.OK and ("undoes it" in line.says) == (beside != 0)


def test_the_order_goes_either_way_and_stays_inside_the_file():
    song = Song(np.zeros((RATE * 30, 2), np.float32), {}, 120.0, 0, 15, RATE, {})
    early = song_repair.move_count(song, song_repair.count_beats("count_shift_-1"))
    assert early.beat0 == int(round(1.875 * RATE)) and early.bars == 14
    assert song_repair.move_count(song, song_repair.count_beats("count_shift_2")).beat0 == RATE // 4
    assert song_repair.of_the_song("count_shift_-3") and song_repair.count_beats("lay_bars_3-4") is None and song_repair.count_beats("new_phase_4") is None


def test_the_dj_may_order_it_once_and_undo_what_the_build_chose():
    sure = {"checks": [{"name": "beat_one", "judged": True, "passed": True}], "one_tempo": {"beat_one": {"known": True, "shift_beats": 0}, "count_place": {"state": "on"}}}
    assert engine._counts(sure, []) == []
    for more in ({"count_place": {"state": "off"}}, {"count_place": {"state": "split"}}, {"count_chosen": {"sixteenths": -1}}):
        report = {**sure, "one_tempo": {**sure["one_tempo"], **more}}
        assert song_repair.SHIFT in engine._counts(report, []) and engine._counts(report, ["count_shift_-1"]) == []
    assert engine.Builder.action(None, {"repair": song_repair.SHIFT, "sixteenths": -1}, {}) == "count_shift_-1"


@pytest.mark.parametrize("told, good", [(-1, True), (8, True), (0, False), (9, False), (None, False), (1.5, False)])
def test_his_answer_names_the_sixteenths(told, good):
    paper = sheet.Sheet("1", "", 120.0, 60, ())
    answer = {"heard": False, "ready_to_mix": False, "approved": False, "why": "the count", "faults": [], "needs": [], "repair": song_repair.SHIFT, "repair_why": "bass and chords", "sixteenths": told,
              "way_out": {"state": "open", "bar": None, "voice": None, "why": "later"}}
    if good:
        assert dj.checked(answer, paper, [song_repair.SHIFT]).sixteenths == told
    else:
        with pytest.raises(ValueError, match="sixteenths"):
            dj.checked(answer, paper, [song_repair.SHIFT])


def test_after_a_count_move_the_lines_are_set_on_the_hits_again(monkeypatch):
    from dataclasses import dataclass

    @dataclass
    class Built:
        report: dict
        stems: dict
        rate: int = 100
        bpm: float = 120.0
        beat0: int = 0

    place = lambda chooses, state: {"chooses": chooses, "state": state, "sixteenths": -1 if chooses else 0, "why": "w",  # noqa: E731
                                    "parts": {}}
    moved: list[float] = []
    monkeypatch.setattr(groove_build, "_count_read", lambda s: Built({**s.report, "count_place": place(True, "off")}, s.stems))

    def counted(song, beats):
        moved.append(beats)
        return Built({**song.report, "count_place": place(False, "on")}, song.stems)

    monkeypatch.setattr(groove_build, "_counted_anew", counted)
    reads = iter([0.024, 0.002])                       # the offset before the second move, and after it
    monkeypatch.setattr(groove_build, "_offset_s", lambda song: next(reads))
    groove_build._count_chosen(Built({}, {"drums": None}))
    assert moved == [-0.25, pytest.approx(0.048)]
    moved.clear()
    worse = iter([0.024, -0.026])                      # a move that lands further off is not kept
    monkeypatch.setattr(groove_build, "_offset_s", lambda song: next(worse))
    kept = groove_build._count_chosen(Built({}, {"drums": None}))
    assert moved == [-0.25, pytest.approx(0.048)] and kept.report["count_place"]["state"] == "on"
