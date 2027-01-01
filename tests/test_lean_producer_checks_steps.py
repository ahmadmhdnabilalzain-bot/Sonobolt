"""The checks for steps 15, 16, 18, 31, 32, 33, 43 and 44 of the owner's fifty (``producer.checks_steps``): each passes a made good case and catches a made fault.

Same made-up song and renderer as ``test_lean_producer_checks``: they prove a line reacts to the fault it names, not how often it is right on real music.
"""
from __future__ import annotations

import numpy as np
from scipy.signal import butter, sosfilt

from djai.lean.producer import checks, checks_steps
from test_lean_producer_checks import LEVELS, RATE, _bar_s, _named, _score, _stereo, lines

LEVELS.update({"chop": 0.25})


def one(score: dict, name: str, edit=None) -> checks.Line:
    return lines(score, (name,), edit=edit)[name]


def ok(line: checks.Line) -> None:
    assert line.state == "ok", line


def _chopped(at: int) -> dict:
    """A cut of the hook played as short stabs, twice a bar, for four bars from ``at``."""
    score = _score()
    score["chops"] = {"ah": {"part": "voice", "from": 9, "beats": 1, "root": "A3"}}
    notes = [[1, 5, 2, "A4", 0.9], [1, 13, 2, "A4", 0.9]]
    score["tracks"].append({"name": "chop", "sound": "chop.ah", "play": [{"notes": notes, "bars": 1, "from": at, "to": at + 4}]})
    return score


def test_the_eight_are_among_the_lines_and_say_what_to_do():
    assert set(checks_steps.LINES) == {"chops", "dubs", "vocal_space", "motif", "pads", "mangled", "glue", "throws"}
    assert set(checks_steps.LINES) <= set(checks.NAMES)


# ---------------------------------------------------------------- 15: chops

def test_chops_of_the_hook_played_in_the_singers_rests_pass():
    ok(one(_chopped(23), "chops"))


def test_no_chop_a_chop_not_heard_and_a_chop_on_top_of_the_singer_are_told():
    none = one(_score(), "chops")
    assert none.state == "unsure" and "chop" in none.text.lower()
    quiet = one(_chopped(23), "chops", edit=lambda t: t.update(chop=t["chop"] * 0.001))
    assert quiet.state == "fault" and quiet.bar == 23, quiet
    over = one(_chopped(13), "chops")                                   # the singer has the hook there
    assert over.state == "unsure" and over.bar == 13, over


# ---------------------------------------------------------------- 16: a vocal layer into the drops

def _led_in() -> dict:
    score = _score()
    _named(score, "voice")["play"].append({"take": [9, 13], "at": 17})
    return score


def test_the_singer_heard_before_every_drop_passes():
    ok(one(_led_in(), "dubs"))


def test_a_drop_without_any_of_the_singer_before_it_is_told():
    half = one(_score(), "dubs")                                        # the build before the first drop has nobody
    assert half.state == "unsure" and half.bar == 17, half
    score = _score()
    _named(score, "voice")["play"] = [{"take": [5, 13], "at": 9}]
    none = one(score, "dubs")
    assert none.state == "fault" and none.bar == 17, none
    score["tracks"] = [t for t in score["tracks"] if t["name"] != "voice"]
    assert one(score, "dubs").state == "not measured"


# ---------------------------------------------------------------- 18: room for the voice

def test_a_voice_with_an_echo_or_a_hall_passes():
    score = _score()
    _named(score, "voice")["sends"] = {"echo": -16, "hall": -18}
    ok(one(score, "vocal_space"))
    score = _score()
    _named(score, "voice")["fx"] = [{"kind": "delay.dub", "at": 16, "beats": 4}]
    ok(one(score, "vocal_space"))


def test_a_dry_voice_is_a_fault_and_a_send_too_low_to_hear_is_told():
    dry = one(_score(), "vocal_space")
    assert dry.state == "fault" and "echo" in dry.text, dry
    score = _score()
    _named(score, "voice")["sends"] = {"hall": -50}
    assert one(score, "vocal_space").state == "fault"
    _named(score, "voice")["sends"] = {"hall": -38}
    assert one(score, "vocal_space").state == "unsure"


# ---------------------------------------------------------------- 31: a lead that answers

def test_a_motif_in_every_drop_that_leaves_the_singer_room_passes():
    ok(one(_score(), "motif"))


def test_drops_without_a_motif_and_a_lead_that_only_talks_over_the_singer_are_told():
    score = _score()
    score["tracks"].remove(_named(score, "hook"))
    none = one(score, "motif")
    assert none.state == "fault" and none.bar == 21, none
    score = _score()
    _named(score, "hook")["play"] = [{"tune": "hook", "octave": 1, "from": 33, "to": 41}]
    some = one(score, "motif")
    assert some.state == "unsure" and some.bar == 21, some
    score = _score()
    score["sections"] = [s for s in score["sections"] if s["name"] != "drop 1"]
    _named(score, "hook")["play"] = [{"tune": "hook", "octave": 1, "from": 33, "to": 37}]      # only while the singer sings
    over = one(score, "motif")
    assert over.state == "unsure" and over.bar == 33 and "singer" in over.text, over


# ---------------------------------------------------------------- 32: pads

def _swept(tracks: dict) -> None:
    """The pad's filter opens from bar 9 to bar 41, as a move would do it."""
    x = tracks["chords"]
    for bar in range(9, 41):
        a, b = int(_bar_s(bar) * RATE), int(_bar_s(bar + 1) * RATE)
        hz = 180 * 2 ** ((bar - 9) / 7)
        x[a:b] = sosfilt(butter(2, min(hz, 0.45 * RATE), "lowpass", fs=RATE, output="sos"), x[a:b], axis=0)


def test_a_pad_whose_sound_moves_passes():
    ok(one(_score(), "pads", edit=_swept))


def test_a_pad_that_never_changes_one_nobody_hears_and_none_at_all_are_told():
    still = one(_score(), "pads")
    assert still.state == "unsure" and still.bar == 9 and "lowpass" in still.text, still
    quiet = one(_score(), "pads", edit=lambda t: t.update(chords=t["chords"] * 0.001))
    assert quiet.state == "fault" and quiet.bar == 9, quiet
    score = _score()
    score["tracks"].remove(_named(score, "chords"))
    assert one(score, "pads").state == "unsure"


# ---------------------------------------------------------------- 33: a piece of the song made strange

def _mangling() -> dict:
    score = _score()
    _named(score, "voice")["fx"] = [{"kind": "dist.lofi", "at": 29, "beats": 16}]
    return score


def _crushed(tracks: dict) -> None:
    a, b = int(_bar_s(29) * RATE), int(_bar_s(33) * RATE)
    x = tracks["voice"][a:b]
    step = np.abs(x).max() / 6
    tracks["voice"][a:b] = _stereo(np.round(x[::4, 0] / step).repeat(4)[:len(x)] * step)


def test_a_crushed_stretch_of_the_voice_passes():
    ok(one(_mangling(), "mangled", edit=_crushed))


def test_an_effect_that_does_not_reach_the_sound_is_a_fault_and_none_is_told():
    dead = one(_mangling(), "mangled")
    assert dead.state == "fault" and dead.bar == 29, dead
    none = one(_score(), "mangled")
    assert none.state == "unsure" and "bitcrush" in none.text, none


# ---------------------------------------------------------------- 43: glue

def test_the_usual_buses_and_a_bus_of_its_own_with_light_glue_pass():
    ok(one(_score(), "glue"))
    score = _score()
    score["buses"] = {"beat": {"tracks": ["kick", "snare", "hats"], "strip": [{"kind": "glue", "ratio": 2}]}}
    ok(one(score, "glue"))


def test_drums_without_glue_squashed_drums_and_a_voice_on_the_drum_bus_are_told():
    score = _score()
    score["buses"] = {"beat": {"tracks": ["kick", "snare", "hats"], "strip": [{"kind": "eq", "highpass": 30}]}}
    bare = one(score, "glue")
    assert bare.state == "unsure" and "glue" in bare.text, bare
    score["buses"]["beat"]["strip"] = [{"kind": "compressor", "ratio": 10}]
    hard = one(score, "glue")
    assert hard.state == "unsure" and "10" in hard.text, hard
    score["buses"] = {"all": {"tracks": ["kick", "voice"], "strip": [{"kind": "glue"}]}}
    mixed = one(score, "glue")
    assert mixed.state == "fault" and "voice" in mixed.text, mixed


# ---------------------------------------------------------------- 44: throws

def test_an_echo_thrown_up_before_a_drop_passes():
    score = _score()
    _named(score, "voice")["moves"] = {"echo": [[19, -40], [21, -10, "hold"], [21.25, -40, "hold"]]}
    ok(one(score, "throws"))


def test_a_wash_that_never_moves_is_a_fault_and_sends_without_a_throw_are_told():
    score = _score()
    _named(score, "chords")["sends"] = {"hall": -6}
    wash = one(score, "throws")
    assert wash.state == "fault" and wash.bar == 9 and "chords" in wash.text, wash
    _named(score, "chords")["sends"] = {"hall": -20}
    assert one(score, "throws").state == "unsure"
    none = one(_score(), "throws")
    assert none.state == "unsure" and "throw" in none.text, none
