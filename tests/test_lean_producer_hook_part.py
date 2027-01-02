"""Where a drop or a hook section has no recording of the hook: what the draft writes there. Made songs only."""
from types import SimpleNamespace

import pytest

from djai.lean.producer import hook_part, instrument_fit, sound_registry, tunes

FIGURE = {"state": "sure", "part": "melody", "bars": 2, "where": [9, 13], "take": [9, 11], "alike": 0.9, "agree": 0.9}
RIFF = tunes.Tune({"bars": 2, "from": 9, "notes": [[1, 1, 4, "D4"], [1, 9, 4, "F4"], [2, 1, 8, "A4"]], "part": "melody"})
SUNG = tunes.Tune({"bars": 2, "from": 21, "notes": [[1, 1, 4, "D4"]], "part": "voice"})


def song(**said):
    base = {"figure": dict(FIGURE), "tunes": {"riff": RIFF, "sung": SUNG}, "loops": [], "parts": ["voice", "melody", "drums", "bass"],
            "bpm": 120.0, "bars": 64, "key": "D minor", "maqam": None, "words": [], "clean_take": lambda part, a, b: (a, b)}
    return SimpleNamespace(**{**base, **said})


def plan(*sections):
    """``(kind, from, to, voice)`` each."""
    return {"sections": [{"name": f"{kind} 1", "kind": kind, "from": a, "to": b, "voice": voice, "takes": [], "instead": [],
                          "plays": ["kick", "lead"] if kind == "drop" else ["kick"]} for kind, a, b, voice in sections]}


def score(*tracks):
    return {"style": "club", "bpm": 120, "bars": 64, "tracks": list(tracks)}


def take(name, part, role, a, b, at):
    return {"name": name, "part": part, "role": role, "play": [{"take": [a, b], "at": at}]}


@pytest.fixture(autouse=True)
def fit(monkeypatch):
    monkeypatch.setattr(instrument_fit, "best", lambda material, **more: [{"sound": "zither.qanun", "values": {"loose": 0.0},
                                                                           "octave": 1, "reason": "plucked"}])


def test_a_drop_with_no_recording_gets_the_songs_own_notes_on_the_instrument():
    made = score(take("voice chops", "voice", "voice", 5, 6, 17))                # chops are no tune
    said = hook_part.write(song(), plan(("drop", 17, 25, "chops")), made)
    track = made["tracks"][-1]
    assert track["sound"] == "zither.qanun" and track["role"] == "lead" and track["values"] == {"loose": 0.0}
    assert track["play"] == [{"tune": "riff", "octave": 1, "from": 17, "to": 25}]
    assert len(said) == 1 and said[0][2] == [track["name"]] and "zither.qanun" in said[0][1] and "17-25" in said[0][1]


def test_only_the_bars_the_recording_does_not_reach_are_filled():
    made = score(take("hook", "melody", "lead", 9, 13, 17))
    hook_part.write(song(), plan(("drop", 17, 25, "none")), made)
    assert made["tracks"][-1]["play"] == [{"tune": "riff", "octave": 1, "from": 21, "to": 25}]


def test_nothing_is_added_where_the_recording_or_the_singer_leads_or_the_section_wants_no_lead():
    made = score(take("hook", "melody", "lead", 9, 17, 17), take("voice", "voice", "voice", 5, 13, 25))
    assert hook_part.write(song(), plan(("drop", 17, 25, "none"), ("drop", 25, 33, "verses"), ("break", 33, 41, "none")), made) == []
    assert len(made["tracks"]) == 2


def test_notes_not_surely_read_give_the_drop_to_the_singers_own_hook():
    made = score()
    said = hook_part.write(song(figure={**FIGURE, "state": "unsure", "agree": 0.4}), plan(("drop", 17, 23, "none")), made)
    track = made["tracks"][-1]
    assert track["part"] == "voice" and "sound" not in track
    assert track["play"] == [{"take": [21, 23], "at": 17}, {"take": [21, 23], "at": 19}, {"take": [21, 23], "at": 21}]
    assert "not surely read" in said[0][1] and said[0][2] == [track["name"]]


def test_without_a_sung_hook_the_best_voice_loop_stands_and_without_that_a_sentence():
    loops = [{"bar": 30.25, "bars": 1, "strength": 0.9, "clean_start": True, "clean_end": True}]
    unsure = {**FIGURE, "state": "unsure", "agree": 0.4}
    made = score()
    hook_part.write(song(figure=unsure, tunes={}, loops=loops), plan(("drop", 17, 19, "none")), made)
    assert made["tracks"][-1]["play"] == [{"take": [30.25, 31.25], "at": 17.25}, {"take": [30.25, 31.0], "at": 18.25}]
    made = score()
    said = hook_part.write(song(figure=unsure, tunes={}, loops=[]), plan(("drop", 17, 25, "none")), made)
    assert made["tracks"] == [] and said[0][2] == [] and "nothing leads" in said[0][1] and "17-25" in said[0][1]


def test_a_voice_that_holds_old_drums_is_not_offered():
    made = score()
    material = song(figure=None, tunes={"sung": SUNG}, clean_take=lambda part, a, b: None)
    said = hook_part.write(material, plan(("drop", 17, 25, "none")), made)
    assert made["tracks"] == [] and "nothing leads" in said[0][1]


def test_a_gap_of_under_a_bar_before_a_drop_is_left_as_it_is():
    made = score(take("hook", "melody", "lead", 9, 16.5, 17))                      # half a beat of air at the end
    assert hook_part.write(song(), plan(("drop", 17, 25, "none")), made) == []


def fits(monkeypatch, *rows):
    monkeypatch.setattr(instrument_fit, "best", lambda material, **more: [
        {"sound": sound, "values": {"loose": 0.1}, "octave": octave, "reason": "fits"} for sound, octave in rows])


def written(wanted):
    made = score()
    hook_part.write(song(), plan(("drop", 17, 25, "none")), made, wanted)
    track = made["tracks"][-1]
    return track["sound"], track["play"][0]["octave"], track.get("values")


def test_the_style_s_list_picks_among_what_fits_the_song(monkeypatch):
    fits(monkeypatch, ("strings.violin", 1), ("zither.qanun", 1))
    assert written({"sounds": ["zither.qanun"], "octave": [0, 1]}) == ("zither.qanun", 1, {"loose": 0.1})
    assert written(None)[0] == "strings.violin"
    assert written({"sounds": ["zither.qanun", "strings.violin"], "octave": [0, 1]})[0] == "zither.qanun"    # the list's order


def test_the_style_s_first_ready_sound_where_the_fit_names_none_of_them(monkeypatch):
    fits(monkeypatch, ("strings.violin", 1))
    for sound in sound_registry.sounds().values():
        monkeypatch.setattr(type(sound), "ready", lambda self: True, raising=False)
    assert written({"sounds": ["no.such", "mallet.kalimba"], "octave": [0, 1]}) == ("mallet.kalimba", 0, None)


def test_the_register_is_held_inside_the_style_s_range(monkeypatch):
    fits(monkeypatch, ("zither.qanun", 2))
    assert written({"sounds": ["zither.qanun"], "octave": [0, 1]})[1] == 1
    fits(monkeypatch, ("zither.qanun", -1))
    assert written({"sounds": ["zither.qanun"], "octave": [0, 1]})[1] == 0


def test_a_hole_that_begins_inside_a_bar_is_filled_from_the_next_place_on_the_grid():
    made = score(take("hook", "melody", "lead", 9, 13.24, 17))                  # the recording ends at 21.24
    hook_part.write(song(), plan(("drop", 17, 25, "none")), made)
    assert made["tracks"][-1]["play"] == [{"tune": "riff", "octave": 1, "from": 22, "to": 25}]       # the figure's bar 1 on a bar
    unsure = {**FIGURE, "state": "unsure", "agree": 0.4}
    made = score(take("hook", "melody", "lead", 9, 13.24, 17))
    hook_part.write(song(figure=unsure), plan(("drop", 17, 25, "none")), made)
    assert made["tracks"][-1]["play"] == [{"take": [21, 23], "at": 22}, {"take": [21, 22], "at": 24}]   # the song's place in the bar
