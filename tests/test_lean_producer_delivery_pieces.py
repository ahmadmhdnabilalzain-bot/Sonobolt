"""Which bars the owner's page plays: the places to tap in the remix, the singer's sixteen bars, and the same eight bars of the
melody before and after. Scores only, nothing rendered."""
import json
from types import SimpleNamespace

import numpy as np
import pytest

from djai.lean.producer import delivery

SOUNDS = {"kick.x": SimpleNamespace(role="kick", kind="drum"), "lead.x": SimpleNamespace(role="lead", kind="notes")}
STUDIO = SimpleNamespace(sounds=lambda: SOUNDS)


def section(kind, a, b, name=None):
    return {"name": name or kind, "kind": kind, "from": a, "to": b}


def test_the_places_to_tap_are_the_builds_the_drops_the_break_and_the_mix_out():
    score = {"bpm": 120, "sections": [section("intro", 1, 9), section("verse", 9, 25), section("build", 25, 29), section("drop", 29, 37),
                                      section("drop", 37, 45), section("break", 45, 53), section("chorus", 53, 61), section("build", 61, 65),
                                      section("drop", 65, 81), section("outro", 81, 89)]}
    assert delivery.places(score) == [("First build", 48.0), ("First drop", 56.0), ("Break", 88.0), ("Second build", 120.0),
                                      ("Second drop", 128.0), ("Mix-out", 160.0)]
    assert delivery.places({"bpm": 120, "sections": [section("intro", 1, 5), section("drop", 5, 9)]}) == [("First drop", 8.0)]


def sung(takes, drums):
    return {"bpm": 120, "bars": 64, "sections": [],
            "tracks": [{"name": "voice", "part": "voice", "play": [{"take": [a, b], "at": at} for a, b, at in takes]},
                       {"name": "kick", "sound": "kick.x", "play": [{"pattern": "X...x...x...x...", "from": a, "to": b} for a, b in drums]}]}


SONG = SimpleNamespace(sections=[{"kind": "verse", "from": 1, "to": 17}, {"kind": "chorus", "from": 17, "to": 33}])


def test_the_singer_gets_a_verse_line_and_then_the_chorus_where_the_beat_plays_under_both():
    score = sung([(1, 17, 9), (17, 33, 41)], [(9, 25), (41, 57)])
    pieces, words = delivery.singer_pieces(score, SONG, STUDIO)
    assert pieces == [(9, 17), (41, 49)] and words == "16 bars: a verse line, then the chorus."


def test_where_the_beat_never_plays_under_a_verse_sixteen_bars_of_the_chorus_are_taken():
    pieces, words = delivery.singer_pieces(sung([(1, 17, 9), (17, 33, 41)], [(41, 57)]), SONG, STUDIO)
    assert pieces == [(41, 57)] and words == "16 bars of the chorus."


def test_a_shorter_stretch_is_said_to_be_the_longest_there_is():
    pieces, words = delivery.singer_pieces(sung([(17, 33, 41)], [(45, 51)]), SONG, STUDIO)
    assert pieces == [(45, 51)] and "6 bars" in words and "longest" in words
    assert delivery.singer_pieces(sung([(17, 33, 41)], [(1, 9)]), SONG, STUDIO)[0] == []


def test_the_melody_is_eight_bars_from_the_start_of_the_phrase_in_the_first_drop():
    track = {"name": "hook", "part": "melody", "role": "lead", "play": [{"take": [9, 13], "at": 9}, {"take": [41, 45], "at": 29},
                                                                          {"take": [41, 45], "at": 33}]}
    score = {"bars": 64, "sections": [section("intro", 1, 29), section("drop", 29, 45)], "tracks": [track]}
    assert delivery.melody_window(score, track) == (29.0, 37.0)
    # before is the same music: the song's bars that sound in those eight, in that order
    assert delivery.song_spans(track, None, 29.0, 37.0) == [(41.0, 45.0), (41.0, 45.0)]


def test_a_tune_on_a_new_instrument_goes_round_to_fill_the_same_eight_bars():
    track = {"name": "lead", "sound": "lead.x", "play": [{"tune": "riff", "from": 29, "to": 45}]}
    score = {"bars": 64, "sections": [section("drop", 29, 45)], "tracks": [track]}
    assert delivery.melody_window(score, track) == (29.0, 37.0)
    tune = SimpleNamespace(from_=17, bars=4)
    assert delivery.song_spans(track, tune, 29.0, 37.0) == [(17.0, 21.0), (17.0, 21.0)]


def test_a_melody_that_plays_for_less_than_eight_bars_is_given_as_long_as_it_plays():
    track = {"name": "lead", "sound": "lead.x", "play": [{"tune": "riff", "from": 9, "to": 13}]}
    assert delivery.melody_window({"bars": 64, "sections": [], "tracks": [track]}, track) == (9.0, 13.0)


# ------------------------------------------------------------------ the finished remix handed on to the versions
def kept(run, where, mix=b"flac-one", score=None, master=None):
    folder = run / where
    folder.mkdir(parents=True)
    (folder / "mix.flac").write_bytes(mix)
    (folder / "score.json").write_text(json.dumps(score or {"bars": 8}))
    (folder / "mix.report.json").write_text(json.dumps({"master": master or {"gain_db": -3.5, "sections": [{"level_db": 0.5}]}, "where": where}))


def a_finished(tmp_path):
    (tmp_path / "remix.flac").write_bytes(b"flac-one")
    (tmp_path / "best_score.json").write_text(json.dumps({"bars": 8}))
    return tmp_path


def test_the_report_of_the_turn_that_made_the_remix_is_handed_on_the_mended_one_first(tmp_path):
    run = a_finished(tmp_path)
    assert delivery.handed_on(run) is None
    kept(run, "turns/01")
    assert delivery.handed_on(run)["where"] == "turns/01"
    kept(run, "final")
    assert delivery.handed_on(run)["where"] == "final"


@pytest.mark.parametrize("changes", [{"mix": b"flac-two"}, {"score": {"bars": 9}}, {"master": {"gain_db": "-3.5"}},
                                     {"master": {"gain_db": -3.5, "sections": [{"level_db": "0.5"}]}}])
def test_anything_that_does_not_match_byte_for_byte_or_came_back_as_text_is_rendered_again(tmp_path, changes):
    run = a_finished(tmp_path)
    kept(run, "turns/02", **changes)
    assert delivery.handed_on(run) is None


def test_an_instrument_is_named_as_he_would_name_it():
    named = {"piano.house": "a piano", "guitar.nylon": "a nylon-string guitar", "strings.section": "strings", "reed.oboe": "an oboe",
             "mallet.made_kalimba": "a kalimba", "mallet.balafon_muted": "a balafon", "wind.bamboo": "a bamboo flute",
             "organ.accordion": "an accordion", "zither.qanun": "a qanun", "epiano.rhodes": "an electric piano",
             "lead.pluck": "a new instrument", "string.unknown": "a new instrument"}
    assert {name: delivery._instrument({"sound": name}) for name in named} == named


def test_every_real_instrument_of_the_registry_has_its_own_words():
    from djai.lean.producer import sound_registry

    real = [n for n in sound_registry.sounds() if n.partition(".")[0] in delivery.REAL_FAMILIES]
    assert real and not [n for n in real if delivery._instrument({"sound": n}) == "a new instrument"]


def heard_as(*pitches):
    """A pitch reader that hears ``pitches`` (None: nothing), each for half a second."""
    midi = np.array([np.nan if p is None else p for p in pitches for _ in range(50)], float)
    return lambda audio, rate: (midi, None, 0.01)


def struck(*pitches):
    return [SimpleNamespace(start=int(k * 0.5 * 1000), length=0.4, pitch=p) for k, p in enumerate(pitches)]


def test_a_plucked_string_still_ringing_over_the_next_note_is_not_a_wrong_note():
    audio = np.zeros(3000, np.float32)                                   # rate 1000: six half-second notes
    notes = struck(57, 61, 64, 62, 60, 59)
    heard = lambda *read, **sound: delivery.notes_heard(audio, 1000, notes, 0, heard_as(*read), **sound)
    assert heard(57, 57, 64, 62, 62, 59, struck=True) == (4, 4, 6)
    assert heard(57, 57, 64, 62, 62, 59) == (4, 6, 6)                    # a held sound has no such excuse
    assert heard(57, 61, 68, 62, 60, 59, struck=True) == (5, 6, 6)        # a pitch nobody just struck is still wrong


def test_the_excuse_is_given_to_struck_and_plucked_sounds_alone():
    from djai.lean.producer import sound_registry

    sounds = sound_registry.sounds()
    assert all(sounds[n].struck for n in ("zither.qanun", "piano.house", "guitar.nylon", "mallet.marimba", "string.guitar", "synth.pluck_bright"))
    assert not any(sounds[n].struck for n in ("organ.accordion", "strings.violin", "wind.flute", "reed.oboe", "pad.warm", "lead.flute", "keys.drawbar"))


def played(sound, line, rate=44100):
    """``(audio, notes)`` of ``sound`` playing ``line`` [(pitch, seconds to the next)], each note held to the next."""
    from djai.lean.producer import sound_registry

    at, events, notes = 0.0, [], []
    for k, (pitch, long) in enumerate(line):
        events.append(sound_registry.Event(at, long * 0.9, pitch, 0.85, k))
        notes.append(SimpleNamespace(start=int(round(at * rate)), length=long * 0.9, pitch=pitch))
        at += long
    card = sound_registry.sounds()[sound]
    audio = card.make(events, rate, card.values())
    return np.asarray(audio, np.float32).reshape(len(audio), -1).mean(axis=1), notes


def passes(audio, notes, sound, rate=44100):
    from djai.lean.producer import sound_registry

    right, heard, alone = delivery.notes_heard(audio, rate, notes, 0, delivery.Studio().pitch_track,
                                               struck=sound_registry.sounds()[sound].struck)
    return delivery.notes_pass(right, heard, alone)


# a quick made-up figure in the manner of a dance riff: short notes, some struck twice, leaps back and forth
RIFF = [(62, .12), (62, .12), (69, .24), (67, .12), (65, .12), (62, .24), (57, .12), (69, .12), (57, .12), (64, .24), (65, .12),
        (62, .24), (60, .12), (67, .24), (62, .12), (58, .24), (69, .12), (65, .24), (64, .12), (62, .48)]


@pytest.mark.parametrize("sound", ["string.guitar", "synth.pluck_bright", "zither.qanun", "keys.drawbar", "lead.flute"])
def test_the_same_line_one_note_late_does_not_pass_and_the_line_itself_does(sound):
    from djai.lean.producer import sound_registry

    if not sound_registry.sounds()[sound].ready():
        pytest.skip(f"the recordings of {sound} are not on this machine")
    audio, notes = played(sound, RIFF)
    assert passes(audio, notes, sound)
    late = [SimpleNamespace(start=b.start, length=b.length, pitch=a.pitch) for a, b in zip(notes, notes[1:])]
    assert not passes(audio, late, sound)


def test_an_instrument_that_doubles_the_recording_is_heard_and_named_with_it():
    lead = {"name": "hook", "part": "melody", "play": [{"take": [3, 7], "at": 9}]}
    score = {"tracks": [lead, {"name": "double", "sound": "zither.qanun", "play": [{"under": "melody", "song": [3, 7], "from": 9, "to": 13}]},
                        {"name": "elsewhere", "sound": "wind.flute", "play": [{"under": "melody", "song": [3, 7], "from": 40, "to": 44}]},
                        {"name": "with the voice", "sound": "reed.oboe", "play": [{"under": "voice", "from": 9, "to": 13}]}]}
    doubles = delivery.doubles(score, lead, 9, 17)
    assert [t["name"] for t in doubles] == ["double"]
    assert delivery._sides(True, "melody", lead, doubles)[1] == "The same recording with a qanun playing along, as the remix plays it."
    assert delivery._sides(True, "melody", lead, [])[1] == "The same recording, as the remix plays it."


def test_the_notes_of_the_song_are_laid_on_the_same_bars_as_the_piece_he_hears():
    tune = SimpleNamespace(from_=101, bars=4)
    rows = [(1, 1, 4, 60.0, 0.8), (3, 9, 2, 64.0, 0.8)]                  # bar, step of 16, length in steps, pitch
    assert delivery.song_notes(rows, tune, [(101, 105), (101, 103)]) == [(0.0, 0.25, 60.0), (2.5, 0.125, 64.0), (4.0, 0.25, 60.0)]
    assert delivery.song_notes(rows, tune, [(103, 105)]) == [(0.5, 0.125, 64.0)]


# the song's reading: the singer's hook at song bars 91 (2 bars) and again at 99; the instrument's figure at 101 (4 bars) and 85
def listing(chop: list, instrument: list):
    """A song's reading with ``material.hook_places``, the one list of where its hook is."""
    return SimpleNamespace(tunes={"sung": SimpleNamespace(part="voice", from_=91, bars=2, where=[91, 99]),
                                  "riff": SimpleNamespace(part="melody", from_=101, bars=4, where=[85, 101])},
                           hook_places=lambda use: {"chop": chop, "instrument": instrument, "record": []}[use])


HOOKS = listing([(91, 93), (99, 101)], [(101, 105), (85, 89)])


def in_drops(*tracks, sections=((9, 25),)):
    return {"bpm": 120, "sections": [section("drop", a, b) for a, b in sections], "tracks": list(tracks)}


def voice(*plays):
    return {"name": "voice", "part": "voice", "role": "voice", "play": [{"take": [a, b], "at": at} for a, b, at in plays]}


QANUN = {"name": "hook on an instrument", "sound": "zither.qanun", "role": "lead", "play": [{"tune": "riff", "from": 9, "to": 17}]}
RECORDED = {"name": "hook", "part": "melody", "role": "lead", "play": [{"take": [101, 105], "at": 9}, {"take": [101, 105], "at": 13}]}
SUNG_LOOP = voice(*[(91, 93, at) for at in range(25, 41, 2)])                # the singer's hook, looped over a drop
OTHER_LOOP = voice(*[(34, 35, at) for at in range(9, 25)])                   # a loop of him that is not the hook


def led(score, material=HOOKS):
    return [(x["kind"], x["bars"]) for x in delivery.drop_leads(score, material)]


def test_what_the_hook_is_comes_from_the_material_s_one_list_and_not_from_the_tune_reading():
    moved = listing([(34, 36)], [(41, 45)])                  # material says the hook is elsewhere than where its tunes were read
    assert led(in_drops(OTHER_LOOP), moved) == [("singer", 16)]
    assert led(in_drops(SUNG_LOOP, sections=((25, 41),)), moved) == [(None, 0)]
    assert led(in_drops({**RECORDED, "play": [{"take": [41, 45], "at": 9}]}), moved) == [("instrument", 4)]
    assert led(in_drops(RECORDED), moved) == [(None, 0)] and led(in_drops(QANUN), moved) == [(None, 0)]
    best = delivery.strongest(delivery.drop_leads(in_drops(OTHER_LOOP), moved))
    assert delivery.hook_spans(moved, best) == [(34.0, 38.0)]               # compared with the place that is looped


def test_an_instrument_on_the_hook_and_the_singer_s_own_hook_are_the_tune_and_nothing_else():
    assert led(in_drops(QANUN)) == [("instrument", 8)]                                    # the figure's notes on an instrument
    assert led(in_drops(RECORDED)) == [("instrument", 8)]                                  # the song's own recording of the figure
    assert led(in_drops(SUNG_LOOP, sections=((25, 41),))) == [("singer", 16)]
    assert led(in_drops(OTHER_LOOP)) == [(None, 0)]                                         # a loop that is not the hook
    assert led(in_drops(voice((91, 93, 9), (91, 93, 11)))) == [(None, 0)]                   # the hook over too little of the drop
    snippet = {**RECORDED, "play": [{"take": [101, 101.75], "at": 9}]}
    assert led(in_drops(snippet)) == [(None, 0)]
    moved = {**SUNG_LOOP, "play": [{**x, "pitch": 3} for x in SUNG_LOOP["play"]]}
    assert led(in_drops(moved, sections=((25, 41),))) == [(None, 0)]                        # moved out of the key
    chops = {**in_drops({"name": "chops", "sound": "chop.h", "play": [{"pattern": "X...", "from": 9, "to": 25}]}),
             "chops": {"h": {"part": "voice", "from": 91.0, "beats": 4}}}
    assert led(chops) == [("singer", 16)]                                                   # the hook chopped


def test_each_drop_says_who_has_the_tune_and_a_remix_without_an_instrument_says_that():
    score = in_drops(QANUN, SUNG_LOOP, sections=((9, 17), (25, 41), (49, 65)))
    assert delivery.drop_melody(score, HOOKS) == ("Drop 1: a qanun plays the tune. Drop 2: the singer's own hook carries the tune. "
                                                  "No melody in drop 3.")
    assert delivery.drop_melody(in_drops(SUNG_LOOP, sections=((25, 41),)), HOOKS) == (
        "Drop 1: the singer's own hook carries the tune. No instrument plays the tune anywhere.")
    assert delivery.drop_melody({"bpm": 120, "sections": [section("verse", 1, 9)], "tracks": []}, HOOKS) == ""


def test_the_tune_must_be_there_for_eight_bars_of_the_drops():
    assert delivery.tune_bars(delivery.drop_leads(in_drops(QANUN), HOOKS)) == 8
    four = {**QANUN, "play": [{"tune": "riff", "from": 9, "to": 13}]}
    assert delivery.tune_bars(delivery.drop_leads(in_drops(four, sections=((9, 17),)), HOOKS)) == 4
    assert delivery.tune_bars(delivery.drop_leads(in_drops(OTHER_LOOP), HOOKS)) == 0


def test_the_strongest_drop_gives_the_eight_bars_and_the_hook_gives_what_they_are_compared_with():
    score = in_drops(SUNG_LOOP, QANUN, sections=((9, 17), (25, 41)))
    best = delivery.strongest(delivery.drop_leads(score, HOOKS))
    assert (best["kind"], best["from"]) == ("instrument", 9)                # an instrument before the singer, whatever the bars
    assert delivery.clip_window(best) == (9.0, 17.0)
    assert delivery.hook_spans(HOOKS, best) == [(101.0, 105.0)]             # the figure it plays, as the original has it
    singer = delivery.strongest(delivery.drop_leads(in_drops(SUNG_LOOP, sections=((25, 41),)), HOOKS))
    assert delivery.clip_window(singer) == (25.0, 33.0)
    assert delivery.hook_spans(HOOKS, singer) == [(91.0, 95.0)]             # a whole line and never under four bars


def test_a_recording_where_the_instruments_stand_alone_is_the_instrument_s_hook():
    alone = listing([(91, 93)], [(101, 105)])
    alone.hook_places = lambda use: {"chop": [(91, 93)], "instrument": [(101, 105)], "record": [(45, 53, "melody")]}[use]
    score = in_drops({**RECORDED, "play": [{"take": [45, 49], "at": 9}, {"take": [45, 49], "at": 13}]})
    got = delivery.drop_leads(score, alone)
    assert [(x["kind"], x["bars"], x["of"]) for x in got] == [("instrument", 8, "figure")]
    assert delivery.hook_spans(alone, delivery.strongest(got)) == [(45.0, 53.0)]      # "before" is those bars of the song


def test_a_loop_played_over_and_over_counts_once_in_the_beat_check(monkeypatch):
    # one bar whose drummer is late, looped through the drops, must not outvote the rest of the song: the check is of the grid
    late = {10.0: 0.017}
    material = SimpleNamespace(rate=8000, take=lambda part, a, b, bpm, stretch=1: np.array([a, b], np.float32))
    monkeypatch.setattr(delivery.kicks, "times", lambda x, rate: ((np.arange(int(x[1] - x[0]) * 4) * 0.5 + late.get(float(x[0]), 0)) * rate))
    score = {"bpm": 120, "tracks": [{"name": "voice", "part": "voice", "play": [{"take": [1, 9], "at": 1}] +
                                     [{"take": [10, 11], "at": at} for at in range(9, 41)]}]}
    off = delivery.beat_offsets(score, material)
    assert len(off) == 32 + 4 and abs(float(np.median(off))) < 0.01
