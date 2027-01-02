"""repair: a style rule whose cure is one fixed step is repaired by the tool and told, never paid for with a turn (the lead,
2 January, turns 5, 6 and 9 of the first paid run). The rules are stand-ins that say what the real ones say."""
from types import SimpleNamespace

import pytest

from djai.lean.producer import repair


def score(**more):
    return {"style": "house", "bpm": 124, "bars": 16, "key": "A minor", "chords": [[1, "Am"], [9, "F"]],
            "sections": [{"name": "outro 1", "kind": "outro", "from": 1, "to": 9, "energy": 0.4},
                         {"name": "outro 2", "kind": "outro", "from": 9, "to": 17, "energy": 0.4}],
            "tracks": [{"name": "under hook", "sound": "pad.warm", "role": "lead", "level": 0, "play": []},
                       {"name": "voice", "part": "voice", "play": [{"take": [1, 9], "at": 1}]}], **more}


def rules(*checks):
    """A stand-in for the style's rules: ``(says, holds)``; the line is said while ``holds(score)`` is true."""
    return lambda s, material: [says for says, holds in checks if holds(s)]


def track(s, name):
    return next((t for t in s["tracks"] if t["name"] == name), None)


def test_the_level_a_line_names_is_written_and_said():
    say = "track 'under hook' is only 3.5 dB under the recorded hook in bars 5 to 9: ... (write \"level\": -1.5)"
    too = "track 'under hook' is only 4.5 dB under the recorded hook in bars 9 to 13: ... (write \"level\": -0.5)"
    low = lambda s: track(s, "under hook")["level"] > -1.5
    got, notes = repair.repair(score(), SimpleNamespace(), rules((say, low), (too, lambda s: track(s, "under hook")["level"] > -0.5)))
    assert track(got, "under hook")["level"] == -1.5 and notes == ["the studio wrote level -1.5 on 'under hook'"]


def test_the_take_a_line_writes_is_laid_under_the_singer():
    say = ("bars 1 to 9: the singer has none of the song's own instruments under them (...). Write: add "
           '{"name": "song under him", "part": "music", "play": [{"take": [1, 9], "at": 1}]}')
    got, notes = repair.repair(score(), SimpleNamespace(), rules((say, lambda s: track(s, "song under him") is None)))
    assert track(got, "song under him")["play"] == [{"take": [1, 9], "at": 1}] and "'song under him'" in notes[0]


def test_where_no_take_is_clean_a_pad_holds_the_chords_of_those_bars():
    say = "bars 7 to 11: the singer has none of the song's own instruments under them (...)"
    got, notes = repair.repair(score(), SimpleNamespace(), rules((say, lambda s: track(s, "pad under him") is None)))
    plays = track(got, "pad under him")["play"]
    assert [(p["from"], p["to"]) for p in plays] == [(7, 9), (9, 11)] and notes
    assert plays[0]["notes"] != plays[1]["notes"]                                     # Am, then F


def test_two_sections_that_do_the_same_job_are_made_one():
    say = "'outro 2' (bars 9 to 17) does the job of 'outro 1' again with nothing new: ... or make the two one"
    got, notes = repair.repair(score(), SimpleNamespace(), rules((say, lambda s: len(s["sections"]) > 1)))
    assert got["sections"] == [{"name": "outro 1", "kind": "outro", "from": 1, "to": 17, "energy": 0.4}]
    assert notes == ["the studio made 'outro 2' one with 'outro 1'"]


@pytest.mark.parametrize("line", ["style 'house' is not among the styles that suit this song: choose one, or say why",
                                  "'outro 2' (bars 9 to 17) does the job of 'intro' again with nothing new",
                                  "track 'no such' is only 1 dB under: (write \"level\": -8)"])
def test_what_needs_taste_or_cannot_be_done_is_left_to_him(line):
    s = score()
    got, notes = repair.repair(s, SimpleNamespace(), rules((line, lambda s: True)))
    assert got == s and notes == []


def test_a_cure_that_brings_a_new_complaint_is_not_kept():
    say = "track 'under hook' is only 3.5 dB under the recorded hook in bars 5 to 9: (write \"level\": -1.5)"
    new = "the remix is too quiet"
    got, notes = repair.repair(score(), SimpleNamespace(), rules((say, lambda s: track(s, "under hook")["level"] > -1.5),
                                                                 (new, lambda s: track(s, "under hook")["level"] < 0)))
    assert got == score() and notes == []
