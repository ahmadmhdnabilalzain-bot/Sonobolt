"""Where a drop or a hook section has no recording of the hook: what the draft writes there. Made songs only."""
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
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
def nothing_sure_sung(monkeypatch):
    """The surely read part of the sung hook is the reading's to say; a test that has one sets it."""
    monkeypatch.setattr(tunes, "sure_line", lambda tune: None, raising=False)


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
    unsure = song(figure={**FIGURE, "state": "unsure", "agree": 0.4}, tunes={})                  # nothing surely read
    assert hook_part.write(unsure, plan(("drop", 17, 25, "none"), ("drop", 25, 33, "verses"), ("break", 33, 41, "none")), made) == []
    assert len(made["tracks"]) == 2


def test_notes_not_surely_read_give_the_drop_to_the_singers_own_hook():
    made = score()
    said = hook_part.write(song(figure={**FIGURE, "state": "unsure", "agree": 0.4}), plan(("drop", 17, 23, "none")), made)
    track = made["tracks"][-1]
    assert track["part"] == "voice" and "sound" not in track
    assert track["play"] == [{"take": [21, 23], "at": 17}, {"take": [21, 23], "at": 19}, {"take": [21, 23], "at": 21}]
    assert "not surely read" in said[0][1] and said[0][2] == [track["name"]]


def test_a_clean_return_of_the_singer_s_hook_comes_before_any_other_loop():
    sung = tunes.Tune({"bars": 2, "from": 21, "where": [13, 21, 29], "notes": [[1, 1, 4, "D4"]], "part": "voice"})
    loops = [{"bar": 40, "bars": 1, "strength": 0.9, "clean_start": True, "clean_end": True}]
    only_29 = lambda part, a, b: (a, b) if a in (29, 40) else None                # old drums under its first places
    made = score()
    said = hook_part.write(song(figure=None, tunes={"sung": sung}, loops=loops, clean_take=only_29), plan(("drop", 17, 21, "none")), made)
    assert made["tracks"][-1]["play"] == [{"take": [29, 31], "at": 17}, {"take": [29, 31], "at": 19}]
    assert "the singer's own hook" in said[0][1]


def test_the_singer_s_loop_never_sings_over_his_own_lines():
    unsure = song(figure={**FIGURE, "state": "unsure", "agree": 0.4})
    lines = take("voice in drops", "voice", "voice", 5, 13, 17)                    # eight bars of his own
    chops = take("voice", "voice", "voice", 53, 54, 27)                            # a bar of him inside the loop's drop
    made = score(lines, chops)
    said = hook_part.write(unsure, plan(("drop", 17, 25, "none"), ("drop", 25, 33, "none")), made)
    looped = next(t for t in made["tracks"] if t["name"] == hook_part.SUNG)["play"]
    assert min(q["at"] for q in looped) >= 25 and lines["play"] == [{"take": [5, 13], "at": 17}]
    assert chops["play"] == [] and [what for what, _, _ in said] == ["hook part drop 1"]


def test_the_loop_is_taken_only_from_bars_he_surely_sings_in(monkeypatch):
    sung = tunes.Tune({"bars": 2, "from": 21, "where": [21, 29], "notes": [[1, 1, 4, "D4"]], "part": "voice"})
    unsure = {**FIGURE, "state": "unsure", "agree": 0.4}
    monkeypatch.setattr(hook_part, "sung_there", lambda material, a, b: a == 29)
    made = score()
    hook_part.write(song(figure=unsure, tunes={"sung": sung}), plan(("drop", 17, 19, "none")), made)
    assert made["tracks"][-1]["play"] == [{"take": [29, 31], "at": 17}]
    monkeypatch.setattr(hook_part, "sung_there", lambda material, a, b: False)
    made = score()
    said = hook_part.write(song(figure=unsure, tunes={"sung": sung}), plan(("drop", 17, 19, "none")), made)
    assert made["tracks"] == [] and "no bar of his singing is sure enough to loop" in said[0][1]


def test_the_loop_is_not_cut_into_a_word_where_another_place_is_not(monkeypatch):
    sung = tunes.Tune({"bars": 1, "from": 21, "where": [21, 29], "notes": [[1, 1, 4, "D4"]], "part": "voice"})
    read = {21: {"start": "through", "end": "gap", "fade": [0.0, 0.0]},
            29: {"start": "faded", "end": "fall", "fade": [0.125, 0.0]}}
    monkeypatch.setattr(hook_part, "cuts", lambda material, a, b: read[a])
    unsure = {**FIGURE, "state": "unsure", "agree": 0.4}
    made = score()
    said = hook_part.write(song(figure=unsure, tunes={"sung": sung}), plan(("drop", 17, 19, "none")), made)
    assert made["tracks"][-1]["play"] == [{"take": [29, 30], "at": 17, "fade": [0.125, 0.0]},
                                          {"take": [29, 30], "at": 18, "fade": [0.125, 0.0]}]
    assert "cut into" not in said[0][1]
    read[29] = {"start": "silent", "end": "through", "fade": [0.0, 0.0]}           # no place is clean: one still leads
    made = score()
    said = hook_part.write(song(figure=unsure, tunes={"sung": sung}), plan(("drop", 17, 19, "none")), made)
    assert made["tracks"][-1]["play"] == [{"take": [21, 22], "at": 17}, {"take": [21, 22], "at": 18}]
    assert "cut into" in said[0][1]


def test_the_last_piece_of_a_loop_ends_where_no_word_is_cut(monkeypatch):
    sung = tunes.Tune({"bars": 4, "from": 33, "where": [33], "notes": [[1, 1, 4, "D4"]], "part": "voice"})
    monkeypatch.setattr(hook_part, "cuts", lambda material, a, b: {"start": "silent", "fade": [0.0, 0.0],
                                                                   "end": "gap" if b in (35, 37) else "through"})
    unsure = {**FIGURE, "state": "unsure", "agree": 0.4}
    made = score()
    hook_part.write(song(figure=unsure, tunes={"sung": sung}), plan(("drop", 17, 24.25, "none")), made)
    assert made["tracks"][-1]["play"] == [{"take": [33, 37], "at": 17}, {"take": [33, 35], "at": 21}]
    monkeypatch.setattr(hook_part, "cuts", lambda material, a, b: {"start": "silent", "fade": [0.0, 0.0],
                                                                   "end": "gap" if b == 37 else "through"})
    made = score()
    hook_part.write(song(figure=unsure, tunes={"sung": sung}), plan(("drop", 17, 24.25, "none")), made)
    assert made["tracks"][-1]["play"] == [{"take": [33, 37], "at": 17}]           # nothing clean to end on: left out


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
    every = sound_registry.sounds()                              # the recordings are not on every machine: this one has this
    monkeypatch.setitem(every, "mallet.kalimba", replace(every["mallet.kalimba"], ready=lambda: True))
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


def sure(monkeypatch):
    monkeypatch.setattr(tunes, "sure_line", lambda tune: tune, raising=False)
    monkeypatch.setattr(instrument_fit, "gaps", lambda material, how, take, at, **more: {"notes": [[1, 1, 2, "D4", 0.8]]})


def plays(made, a, b):
    """What is played or taken over remix bars a to b, as (track, the ways of its plays there)."""
    out = {}
    for t in made["tracks"]:
        for p in t["play"]:
            lo, hi = (p["at"], p["at"] + p["take"][1] - p["take"][0]) if "take" in p else (p["from"], p["to"])
            if lo < b and hi > a:
                out.setdefault(t["name"], set()).add(next(k for k in ("take", "tune", "hook") if k in p) if p.get("hook") != "gaps" else "gaps")
    return out


def two_drops():
    return plan(("drop", 17, 25, "none"), ("break", 25, 33, "none"), ("drop", 33, 41, "none"))


def test_a_sung_hook_that_is_surely_read_is_played_when_the_figure_is_not(monkeypatch):
    sure(monkeypatch)
    made = score()
    said = hook_part.write(song(figure={**FIGURE, "state": "unsure", "agree": 0.4}), plan(("drop", 17, 25, "none")), made)
    track = made["tracks"][-1]
    assert track["role"] == "lead" and track["play"] == [{"hook": "lead", "octave": 1, "from": 17, "to": 25}]
    assert "sung hook" in said[0][1] and said[0][2] == [track["name"]]


def test_the_last_drop_is_played_and_the_other_takes_the_singer_with_the_instrument_in_his_gaps(monkeypatch):
    sure(monkeypatch)
    made = score()
    hook_part.write(song(figure=None, tunes={"sung": SUNG}), two_drops(), made)
    assert plays(made, 33, 41) == {hook_part.ON_INSTRUMENT: {"hook"}}
    assert plays(made, 17, 25) == {hook_part.SUNG: {"take"}, hook_part.ANSWERS: {"gaps"}}
    answer = next(t for t in made["tracks"] if t["name"] == hook_part.ANSWERS)
    assert answer["role"] == "lead" and answer["play"][0] == {"hook": "gaps", "song": [21, 23], "from": 17, "to": 19, "octave": 1}


def test_two_drops_are_not_led_the_same_way_where_there_is_a_second_way(monkeypatch):
    sure(monkeypatch)
    made = score()
    hook_part.write(song(), two_drops(), made)                                   # the figure is sure, and the sung line
    assert plays(made, 33, 41) == {hook_part.ON_INSTRUMENT: {"tune"}}
    assert plays(made, 17, 25) == {hook_part.ON_INSTRUMENT: {"hook"}}


def test_the_biggest_drop_takes_the_played_melody_though_it_is_not_the_last(monkeypatch):
    sure(monkeypatch)
    made, both = score(), two_drops()
    both["sections"][0]["energy"], both["sections"][2]["energy"] = 1.0, 0.7
    hook_part.write(song(figure=None, tunes={"sung": SUNG}), both, made)
    assert plays(made, 17, 25) == {hook_part.ON_INSTRUMENT: {"hook"}}


def test_the_main_drop_plays_the_surely_read_hook_though_the_singer_leads_it(monkeypatch):
    sure(monkeypatch)
    made = score(take("voice", "voice", "voice", 5, 13, 17), take("voice 2", "voice", "voice", 5, 13, 33))
    said = hook_part.write(song(figure=None, tunes={"sung": SUNG}),
                           plan(("drop", 17, 25, "hook-lines"), ("break", 25, 33, "none"), ("drop", 33, 41, "hook-lines")), made)
    assert plays(made, 17, 25) == {"voice": {"take"}}
    assert plays(made, 33, 41) == {hook_part.ON_INSTRUMENT: {"hook"}}
    assert next(t for t in made["tracks"] if t["name"] == "voice 2")["play"] == []
    assert "main drop" in said[0][1] and "1 take of the singer left out" in said[0][1]


def test_a_made_synth_does_not_take_the_singer_s_place(monkeypatch):
    sure(monkeypatch)
    monkeypatch.setattr(instrument_fit, "best", lambda material, **more: [{"sound": "synth.pluck_bright", "values": {}, "octave": 0,
                                                                          "reason": "plucked"}])
    made = score(take("voice", "voice", "voice", 5, 13, 17))
    hook_part.write(song(figure=None, tunes={"sung": SUNG}), plan(("drop", 17, 25, "none")), made)
    assert made["tracks"][0]["play"] == [{"take": [5, 13], "at": 17}]


def test_in_the_main_drop_a_chop_stays_only_where_the_hook_rests():
    chops = {"name": "voice chops", "part": "voice", "role": "voice",
             "play": [{"take": [5, 5.25], "at": 33.25}, {"take": [5, 5.25], "at": 33}, {"take": [5, 5.25], "at": 34.75}]}
    made = score(chops)
    hook_part.write(song(), plan(("drop", 33, 41, "chops")), made)
    assert made["tracks"][-1]["play"] == [{"tune": "riff", "octave": 1, "from": 33, "to": 41}]
    assert [p["at"] for p in chops["play"]] == [33.25, 34.75]


def test_the_renderer_plays_the_sung_hook_s_surely_read_notes_beside_a_figure_too(monkeypatch):
    sung = tunes.Tune({"bars": 2, "from": 21, "notes": [[1, 1, 4, "D4"], [1, 9, 4, "F4"]], "part": "voice"})
    material = song(tunes={"hook": RIFF, "riff": RIFF, "sung": sung})
    assert instrument_fit.hook_of(material) == sung                            # the figure is the "hook", the sung one is here too
    monkeypatch.setattr(tunes, "sure_line", lambda tune: tunes.Tune({**tune, "notes": tune.notes[:1]}), raising=False)
    assert instrument_fit.hook_of(material).notes == [[1, 1, 4, "D4"]]
    monkeypatch.setattr(tunes, "sure_line", lambda tune: None, raising=False)
    assert instrument_fit.hook_of(material) == sung                            # a score that asks for it is still played


def test_the_singer_s_levels_are_read_once_for_a_song_however_many_bars_are_asked(monkeypatch):
    """The forms ask this of hundreds of places: reading the whole voice each time took a minute and more a song."""
    from djai.lean.producer import voice

    sung = np.ones((voice._s(8.0), 2), np.float32) * 0.1
    reads: list = []
    real = voice._blocks
    monkeypatch.setattr(voice, "_kept", lambda song_, part: (sung, [], np.zeros(0)))
    monkeypatch.setattr(voice, "quiet_of", lambda song_, part: np.zeros(800, bool))
    monkeypatch.setattr(voice, "_blocks", lambda x, hop: (reads.append(1), real(x, hop))[1])
    material = SimpleNamespace(song=SimpleNamespace(audio={}, at=lambda bar: int((bar - 1) * voice._s(1.0))))
    assert hook_part.sung_there(material, 2, 3) and hook_part.sung_there(material, 5, 6) and len(reads) == 1


def test_no_drop_is_left_without_a_lead_of_the_song():
    unsure = {**FIGURE, "state": "unsure", "agree": 0.4}
    # a sung drop whose lines were all left out (old drums): the singer's loop carries it
    made = score()
    said = hook_part.write(song(figure=unsure), plan(("drop", 17, 23, "more")), made)
    assert made["tracks"][-1]["part"] == "voice" and made["tracks"][-1]["play"][0] == {"take": [21, 23], "at": 17} and len(said) == 1
    # a sung drop that keeps four bars of his lines: the twelve bars he does not sing are filled, his lines stay
    made = score(take("voice", "voice", "voice", 5, 9, 17))
    hook_part.write(song(figure=unsure), plan(("drop", 17, 33, "more")), made)
    loop = made["tracks"][-1]["play"]
    assert made["tracks"][0]["play"] == [{"take": [5, 9], "at": 17}] and loop[0]["at"] == 21 and loop[-1]["at"] == 31
    # a short rest between his lines is his own breathing space: nothing is added
    made = score(take("voice", "voice", "voice", 5, 12, 17), take("voice 2", "voice", "voice", 13, 18, 27))
    assert hook_part.write(song(figure=unsure), plan(("drop", 17, 32, "more")), made) == []
    # no figure, no sung hook, no loop: a passage where the song's instruments stand alone
    made = score()
    bare = song(figure=None, tunes={}, hook_places=lambda use: [(41, 45, "melody")] if use == "record" else [])
    said = hook_part.write(bare, plan(("drop", 17, 25, "none")), made)
    track = made["tracks"][-1]
    assert track["part"] == "melody" and track["role"] == "lead" and "sound" not in track
    assert track["play"] == [{"take": [41, 45], "at": 17}, {"take": [41, 45], "at": 21}]
    assert "instruments alone" in said[0][1] and said[0][2] == [track["name"]]


UNSURE = {**FIGURE, "state": "unsure", "agree": 0.4}


def test_his_line_ends_where_he_stops_singing_not_where_its_take_does():
    """Song 99: a line's take ran on after his last word, and the loop came in a bar late."""
    line = take("voice", "voice", "voice", 5, 13, 17)                          # remix 17 to 25; he stops at song bar 10.9
    made = score(line)
    hook_part.write(song(figure=UNSURE, phrases=[(5.2, 8.0), (8.5, 10.9)]), plan(("drop", 17, 27, "none")), made)
    looped = next(t for t in made["tracks"] if t["name"] == hook_part.SUNG)["play"]
    assert looped[0] == {"take": [21, 23], "at": 23} and line["play"] == [{"take": [5, 13], "at": 17}]


def test_a_piece_shorter_than_a_beat_is_not_written_after_the_loop():
    made = score()
    hook_part.write(song(figure=UNSURE), plan(("drop", 17, 19.2, "none")), made)
    assert made["tracks"][-1]["play"] == [{"take": [21, 23], "at": 17}]


def test_a_clean_passage_of_the_song_s_instruments_comes_before_a_pure_voice_loop_in_the_biggest_drop():
    record = lambda use: [(41, 45, "melody")] if use == "record" else []
    clean = lambda part, a, b: {"state": "ok"}
    small = plan(("drop", 17, 21, "none"), ("break", 21, 33, "none"), ("drop", 33, 37, "none"))
    small["sections"][2]["energy"] = 1.0
    sung = tunes.Tune({"bars": 2, "from": 21, "notes": [[1, 1, 4, "D4"]], "part": "voice"})
    made = score(take("voice", "voice", "voice", 53, 54, 33))                  # a bar of him looped by the form in the biggest
    said = hook_part.write(song(figure=UNSURE, tunes={"sung": sung}, hook_places=record, take_drums=clean), small, made)
    alone = next(t for t in made["tracks"] if t["name"] == hook_part.ALONE)
    assert alone["play"] == [{"take": [41, 45], "at": 33}] and made["tracks"][0]["play"] == []
    looped = next(t for t in made["tracks"] if t["name"] == hook_part.SUNG)
    assert {q["at"] for q in looped["play"]} == {17, 19} and len(said) == 2         # the smaller drop keeps his loop
    made = score()
    said = hook_part.write(song(figure=UNSURE, tunes={"sung": sung}, hook_places=record,
                                take_drums=lambda part, a, b: {"state": "unsure"}), plan(("drop", 17, 21, "none")), made)
    assert made["tracks"][-1]["name"] == hook_part.SUNG and "no passage of the song's instruments reads clean" in said[0][1]


def test_the_reason_the_notes_are_not_sure_is_the_test_that_failed():
    figure = {**FIGURE, "state": "unsure", "agree": 0.71, "why": ["it comes back only 3 times"]}
    assert "it comes back only 3 times" in hook_part.surely(song(figure=figure)) and "71%" not in hook_part.surely(song(figure=figure))
