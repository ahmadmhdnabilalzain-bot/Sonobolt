"""The checks for steps 15, 16, 18, 31, 32, 33, 43 and 44 of the owner's fifty (``producer.checks_steps``): each passes a made good case and catches a made fault.

Same made-up song and renderer as ``test_lean_producer_checks``: they prove a line reacts to the fault it names, not how often it is right on real music.
"""
from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest
from scipy.signal import butter, sosfilt

from djai.lean.producer import checks, checks_steps
from test_lean_producer_checks import LEVELS, MATERIAL, RATE, _bar_s, _named, _score, _stereo, lines, render

LEVELS.update({"chop": 0.25})


@pytest.fixture(autouse=True)
def _each_line_at_its_own_grade(request, monkeypatch):
    """In a remix a limit of our own only warns (``checks.SOURCES``). A test of a line reads the grade under that rule, so it takes every
    line as the owner's; the tests of the rule itself end in ``as_delivered``."""
    if not request.node.originalname.endswith("as_delivered"):
        monkeypatch.setattr(checks, "SOURCES", {name: (checks.OWNER, what) for name, (_, what) in checks.SOURCES.items()})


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
    assert set(checks_steps.LINES) == {"source", "stems", "chops", "dubs", "vocal_space", "motif", "pads", "mangled", "glue", "throws", "versions"}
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


def test_a_verse_in_which_the_singer_has_no_room_is_a_fault_even_when_the_drop_has_some():
    score = _score()
    _named(score, "voice")["moves"] = {"echo": [[1, -60], [32, -60], [33, -14, "hold"], [48, -14]]}          # dry in the verse (bars 9 to 16)
    verse = one(score, "vocal_space")
    assert verse.state == "fault" and verse.bar == 9 and "verse" in verse.text, verse
    _named(score, "voice")["moves"] = {"echo": [[1, -18], [48, -18]]}
    ok(one(score, "vocal_space"))
    _named(score, "voice")["moves"] = {"echo": [[1, -60], [48, -60]]}
    _named(score, "voice")["fx"] = [{"kind": "reverb.plate", "at": 12, "beats": 8}]
    ok(one(score, "vocal_space"))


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
    assert some.state == "fault" and some.bar == 21, some                  # one drop left without is a step left out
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


# ---------------------------------------------------------------- 4 and 5: what the remix is made from

def _material(**change):
    return SimpleNamespace(**{**vars(MATERIAL), **change})


def _read(name: str, material) -> checks.Line:
    score = _score()
    return checks.check(render(score), score, material, only=(name,))[0]


def _through(fn):
    """The stand-in song's parts, each passed through ``fn(part, audio)``."""
    return _material(take=lambda part, a, b, bpm, stretch=1, pitch=0: fn(part, MATERIAL.take(part, a, b, bpm, stretch, pitch)))


def test_a_whole_source_passes_and_a_cut_off_or_clipped_one_is_told():
    ok(_read("source", MATERIAL))
    low = butter(8, 3000, "lowpass", fs=RATE, output="sos")
    cut = _read("source", _through(lambda part, x: sosfilt(low, x, axis=0).astype(np.float32)))
    assert cut.state == "unsure" and "kHz" in cut.text and "WAV" in cut.text, cut
    clipped = _read("source", _through(lambda part, x: np.clip(x * 12, -1, 1)))
    assert clipped.state == "unsure" and "clip" in clipped.text, clipped


def test_the_four_stems_pass_one_missing_is_a_fault_and_a_silent_one_is_told():
    ok(_read("stems", MATERIAL))
    short = _read("stems", _material(parts=["voice", "drums", "music"]))
    assert short.state == "fault" and "bass" in short.text, short
    silent = _read("stems", _through(lambda part, x: x * 0 if part == "bass" else x))
    assert silent.state == "unsure" and "bass" in silent.text, silent


# ---------------------------------------------------------------- 49: the versions

def _versions(**change) -> dict:
    n = int(_bar_s(49) * RATE)
    tone = _stereo(0.2 * np.sin(2 * np.pi * 220 * np.arange(n) / RATE))
    return {"extended": tone, "radio": tone[: n // 2], "instrumental": tone, "a_cappella": tone, **change}


def _told(versions) -> checks.Line:
    score = _score()
    rendered = render(score)
    rendered.versions = versions
    return checks.check(rendered, score, MATERIAL, only=("versions",))[0]


def test_all_four_versions_pass_and_a_missing_silent_or_long_one_is_a_fault():
    ok(_told(_versions()))
    assert _told(None).state == "not measured"
    for broken, word in ((_versions(a_cappella=None), "a_cappella"), (_versions(instrumental=_versions()["instrumental"] * 0), "silent"),
                         (_versions(radio=_versions()["extended"]), "radio")):
        got = _told({k: v for k, v in broken.items() if v is not None})
        assert got.state == "fault" and word in got.text, got


# ------------------------------------------------------------------ corrected on real renders (song 99 club and future rave, song 66 future rave and club v12)

def test_short_cuts_of_the_voice_played_again_are_chops():
    """A stutter is written as takes of a beat or less, not as a "chop." sound, and is a chop all the same."""
    score = _score()
    _named(score, "voice")["play"] += [{"take": [9.25, 9.5], "at": at} for at in (23, 23.25, 23.5, 23.75)]
    ok(one(score, "chops"))


def _melody() -> SimpleNamespace:
    return _material(parts=["voice", "drums", "bass", "music", "melody"],
                                                              take=lambda part, a, b, bpm, stretch=1, pitch=0: MATERIAL.take("music" if part == "melody" else part, a, b, bpm, stretch, pitch))


def test_the_songs_own_recorded_hook_in_a_drop_is_its_motif():
    score = _score()
    score["tracks"].remove(_named(score, "hook"))
    score["tracks"].append({"name": "drop hook", "part": "melody", "play": [{"take": [1, 9], "at": 21}, {"take": [1, 9], "at": 33}]})
    got = checks.check(render(score, material=_melody()), score, _melody(), only=("motif",))[0]
    assert got.state != "fault", got


def test_a_drop_that_goes_on_from_a_drop_needs_no_new_lead_in():
    score = _led_in()
    sections = [s for s in score["sections"] if s["name"] != "drop 1"]
    score["sections"] = sorted([*sections, {"name": "drop 1a", "kind": "drop", "from": 21, "to": 25, "energy": 1.0},
                                {"name": "drop 1b", "kind": "drop", "from": 25, "to": 29, "energy": 1.0}], key=lambda s: s["from"])
    ok(one(score, "dubs"))


def _tone_track(hz: float, under_db: float):
    """The pad replaced by a plain tone ``under_db`` under the whole mix."""
    def edit(tracks):
        x = tracks["chords"]
        n = len(x)
        tone = np.sin(2 * np.pi * hz * np.arange(n) / RATE).astype(np.float32)
        mix = sum(v for k, v in tracks.items() if k != "chords")
        gain = np.sqrt(np.mean(mix ** 2)) * 10 ** (-under_db / 20) * np.sqrt(2)
        on = np.abs(x).max(axis=1) > 0
        tracks["chords"] = _stereo(tone * gain * on)
    return edit


def _under_a_drone(edit, hz: float):
    """A loud steady tone in the bass's track at the same pitch, and the pad 24 dB under it."""
    def both(tracks):
        edit(tracks)
        n = len(tracks["bass"])
        drone = _stereo((0.3 * np.sin(2 * np.pi * hz * np.arange(n) / RATE)).astype(np.float32))
        on = np.abs(tracks["chords"]).max(axis=1, keepdims=True) > 0
        tracks["chords"] = drone * on * 10 ** (-24 / 20)
        tracks["bass"] = tracks["bass"] + drone
    return both


def test_a_quiet_pad_alone_in_its_range_is_heard_and_one_under_what_plays_there_is_not():
    """The whole level is ruled by the loudest range: a sound is heard where it comes near the rest in a third octave of its own."""
    high = one(_score(), "pads", edit=_tone_track(3300, 24))
    assert high.state != "fault", high
    buried = one(_score(), "pads", edit=_under_a_drone(_tone_track(250, 24), 250))
    assert buried.state == "fault", buried


def test_a_clipped_drum_bus_holds_together_as_a_glued_one():
    score = _score()
    score["buses"] = {"drums": {"tracks": ["kick", "snare", "hats"], "strip": [{"kind": "eq", "highpass": 30}, {"kind": "clip", "ceiling_db": -12}]}}
    ok(one(score, "glue"))


def test_every_pad_that_is_lost_and_every_wash_is_named_not_only_the_first(monkeypatch):
    monkeypatch.setitem(LEVELS, "pad2", LEVELS["chords"])
    score = _score()
    score["tracks"].append({**_named(score, "chords"), "name": "pad2", "play": [{**p} for p in _named(score, "chords")["play"]]})
    got = one(score, "pads", edit=lambda t: t.update(chords=t["chords"] * 0.001, pad2=t["pad2"] * 0.001))
    assert got.state == "fault" and "'chords'" in got.text and "'pad2'" in got.text, got
    got = one(score, "pads", edit=lambda t: t.update(chords=t["chords"] * 0.001))             # one lost, the other never changes
    assert got.state == "fault" and "Others: 'pad2' never changes (bar 9)." in got.text, got

    score = _score()
    for name in ("chords", "hook"):
        _named(score, name)["sends"] = {"hall": -6}
    got = one(score, "throws")
    assert got.state == "fault" and "'chords'" in got.text and "'hook'" in got.text, got
