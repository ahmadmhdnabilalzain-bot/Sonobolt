"""The club style's rules on a score (DJAI-685; DJAI-701, 702, 706): what leads a drop, what plays under the singer, the form."""
import re
from types import SimpleNamespace

import numpy as np
import pytest

from djai.lean.producer import style_rules, styles

A, C, E, G = 33.0, 36.0, 40.0, 31.0          # the made song's bass: a bar of A, a rest in its third beat, over and over
LINE = np.array(([A] * 4 + [C] * 4 + [np.nan] * 4 + [E] * 2 + [G] * 2) * 80)
BASS = [[1, 1, 4, "A1", 0.9], [1, 5, 4, "C2", 0.9], [1, 13, 2, "E2", 0.9], [1, 15, 2, "G1", 0.9]]      # that bar, as notes


def song(hook_part="melody", share=0.8, sure=True):
    """A song as the rules read it: its instrument figure at bars 41 and 61, four bars long."""
    figure = SimpleNamespace(part=hook_part, bars=4, where=[41, 61], from_=41)
    tunes = {"riff": figure, "sung": SimpleNamespace(part="voice", bars=4, where=[9])}
    if sure:
        tunes["hook"] = figure
    return SimpleNamespace(bars=80, bpm=124.0, parts=["voice", "music", "melody", "drums", "bass"], tunes=tunes,
                           kept=lambda ranges: {"lines": share}, chords=[[1, "Am"]])


@pytest.fixture
def bare(monkeypatch, tmp_path):
    """The styles folder holding one style, "house", with its ``[rules]`` taken out."""
    text = (styles.FOLDER / "house.toml").read_text(encoding="utf-8")
    (tmp_path / "house.toml").write_text(re.sub(r"(?ms)^\[rules\]\n.*?(?=^\[|^# ----|\Z)", "", text), encoding="utf-8")
    monkeypatch.setattr(styles, "FOLDER", tmp_path)
    return tmp_path


def take(a, b, at):
    return {"take": [a, b], "at": at}


LOOP = [take(17, 18, 21), take(17, 18, 22), *[take(17, 17.5, 23 + k / 2) for k in range(4)], *[take(17, 17.25, 25 + k / 4) for k in range(8)],
        *[take(17, 17.125, 27 + k / 8) for k in range(14)]]                       # the singer cut shorter and shorter
ROLL = {"name": "roll", "sound": "snare.tight", "play": [{"pattern": "x...x...x...x...", "from": 21, "to": 25},
                                                       {"pattern": "xxxxxxxxxxxxxxxx", "from": 25, "to": 29}]}


def score_(**change) -> dict:
    """A club score that keeps every rule: intro 1-9, verse 9-21, build 21-29, drop 29-37, outro 37-45."""
    tracks = {
        "kick": {"name": "kick", "sound": "kick.punch", "play": [{"pattern": "X...X...X...X...", "from": 1, "to": 45}]},
        "voice": {"name": "voice", "part": "voice", "sends": {"hall": -18}, "play": [take(9, 21, 9), *LOOP]},
        "music": {"name": "song", "part": "music", "play": [take(9, 21, 9)]},
        "bass": {"name": "bass", "sound": "bass.festival", "play": [{"notes": BASS, "bars": 1, "from": a, "to": b} for a, b in ((9, 21), (29, 37))]},
        "recording": {"name": "recorded hook", "part": "melody", "role": "lead",
                      "strip": [{"kind": "eq", "highpass": 170}, {"kind": "compressor", "ratio": 2}], "play": [take(41, 45, 29), take(41, 45, 33)]},
        "qanun": {"name": "qanun", "sound": "zither.tranh", "level": -9, "play": [{"tune": "hook", "from": 29, "to": 37}]},
        "roll": ROLL,
    }
    tracks.update(change.pop("tracks", {}))
    sections = [{"name": k, "kind": k, "from": a, "to": b, "energy": 0.7} for k, a, b in
                (("intro", 1, 9), ("verse", 9, 21), ("build", 21, 29), ("drop", 29, 37), ("outro", 37, 45))]
    return {"style": "club", "bpm": 124, "bars": 45 - 1, "sections": sections, "tracks": [t for t in tracks.values() if t],
            "fx": [{"kind": "riser", "from": 21, "to": 29}], **change}


def faults(score, material=None) -> str:
    return "\n".join(style_rules.faults(score, material or song(), line=LINE))


def test_a_score_that_keeps_the_rules_has_no_fault():
    assert faults(score_()) == ""


def test_a_style_without_rules_asks_nothing(bare):
    assert styles.style("house").rules == {}
    assert faults({**score_(tracks={"recording": None, "qanun": None}), "style": "house"}) == ""


def test_the_club_style_carries_the_rules():
    assert styles.style("club").rules["drop_lead"] == ["recorded hook", "singer loop", "real instrument on the tune"]
    assert styles.style("club").lufs == -9.0


# ---- what leads a drop ----
SAW = {"name": "saw", "sound": "lead.supersaw", "play": [{"notes": [[1, 1, 2, "A4"]], "bars": 1, "from": 29, "to": 37}]}


def test_a_synth_lead_alone_is_refused_for_a_played_hook():
    got = faults(score_(tracks={"recording": None, "qanun": None, "saw": SAW}))
    assert "drop 'drop' (bars 29 to 37)" in got and "synth" in got


def test_a_surely_read_sung_hook_on_a_recorded_instrument_leads_a_drop():
    played = {"name": "hook on an instrument", "sound": "zither.tranh", "role": "lead", "play": [{"hook": "lead", "from": 29, "to": 37}]}
    got = faults(score_(tracks={"recording": None, "qanun": played, "voice": None}), song(hook_part="voice", sure=False))
    assert "nothing of the song leads it" not in got


def test_a_synth_over_the_recording_lies_well_under_it():
    assert "saw" not in faults(score_(tracks={"saw": {**SAW, "level": -10}}))
    assert "'saw' is only" in faults(score_(tracks={"saw": SAW}))


def test_the_recording_of_a_sure_hook_comes_first():
    only_qanun = {"recording": None, "qanun": {"name": "qanun", "sound": "zither.tranh", "play": [{"tune": "hook", "from": 29, "to": 37}]}}
    assert "the recording comes first" in faults(score_(tracks=only_qanun))
    assert faults(score_(tracks=only_qanun), song(sure=False)) == ""          # a figure that is not sure: the instrument may


def test_a_take_that_is_not_of_the_hook_s_bars_is_not_its_recording():
    other = {"name": "recorded hook", "part": "melody", "role": "lead", "strip": [], "play": [take(10, 18, 29)]}
    assert "the recording comes first" in faults(score_(tracks={"recording": other, "qanun": None}))


def test_an_instrument_over_the_recording_lies_under_it():
    loud = {"name": "qanun", "sound": "zither.tranh", "level": -2, "play": [{"tune": "hook", "from": 29, "to": 37}]}
    assert "'qanun' is only 2 dB under the recorded hook" in faults(score_(tracks={"qanun": loud}))


@pytest.mark.parametrize("change, said", [
    ({"strip": [{"kind": "saturation", "drive_db": 2}]}, "saturation"),
    ({"strip": [{"kind": "compressor", "ratio": 6}]}, "2:1"),
    ({"strip": None}, "write its strip"),
    ({"duck": {"by": "kick", "depth_db": 6, "beats": 0.5}}, "ducked 6 dB"),
])
def test_the_recording_is_treated_lightly(change, said):
    recording = {**score_()["tracks"][4], **change}
    if change.get("strip", 0) is None:
        del recording["strip"]
    assert said in faults(score_(tracks={"recording": recording}))


def test_the_recording_s_bus_may_not_saturate_it():
    buses = {"music": {"tracks": ["recorded hook"], "strip": [{"kind": "saturation", "drive_db": 3}]}}
    assert "saturation" in faults(score_(buses=buses))


def test_the_song_s_melody_under_a_singing_drop_is_backing_not_the_lead():
    """A drop with the singer: a take of the hook's bars under them (role "song") is what the singer stands on, so nothing is
    "over the recording"; the same take as "lead" is the drop's lead and keeps the rule."""
    chords = {"name": "plucked chords", "sound": "zither.qanun", "level": -6, "play": [{"notes": [[1, 3, 2, "A3"]], "bars": 1, "from": 29, "to": 37}]}
    sings = {"name": "answer", "part": "voice", "play": [take(9, 17, 29)]}
    under = {"name": "under them", "part": "melody", "level": -6, "play": [take(41, 45, 29), take(41, 45, 33)]}
    got = faults(score_(tracks={"recording": under, "qanun": chords, "answer": sings}))
    assert "over the recording" not in got and "the recording comes first" not in got, got
    assert "over the recording" in faults(score_(tracks={"recording": {**under, "role": "lead", "strip": []}, "qanun": chords, "answer": sings}))


# ---- under the singer ----
def pad(a, b, *pitches, level=0):
    notes = [[1, 1, 16, p] for p in pitches]
    return {"name": "pad", "sound": "pad.warm", "level": level, "play": [{"notes": notes, "bars": 1, "from": a, "to": b}]}


def test_new_harmony_only_in_the_drops():
    assert "new harmony only in the drops" in faults(score_(tracks={"pad": pad(9, 21, "F#3", "C#4")}))
    assert "new harmony only in the drops" in faults(score_(tracks={"pad": pad(9, 21, "A3", "E4")}))     # over the song's take: not needed
    assert faults(score_(tracks={"pad": pad(29, 37, "F#3", level=-12)})) == ""                           # a drop is free


def test_a_build_may_carry_the_chords_the_song_has_at_that_place():
    assert "harmony" not in faults(score_(tracks={"pad": pad(21, 29, "A3", "C4", "E4")}))
    assert "new harmony only in the drops" in faults(score_(tracks={"pad": pad(21, 29, "F#3", "A#3")}))


def test_a_build_holds_one_tonal_layer_of_ours_never_two():
    """The lead's reading of five released remixes (2 January 2027): their builds hold tonal music as loud as the drop's, one
    thing at a time. Chords, a pad or the riff, on the song's own chords."""
    chords, riff = ("A3", "C4", "E4"), {"name": "riff", "sound": "lead.supersaw", "play": [{"notes": [[1, 1, 4, "A4"]], "bars": 1,
                                                                                        "from": 25, "to": 29}]}
    assert styles.style("club").rules["build_tonal_layers"] == 1
    assert faults(score_(tracks={"pad": pad(21, 29, *chords, level=-6)})) == ""
    assert faults(score_(tracks={"pad": pad(21, 25, *chords, level=-6), "riff": riff})) == ""          # one after the other
    assert "one tonal layer in a build" in faults(score_(tracks={"pad": pad(21, 29, *chords, level=-6), "riff": riff}))
    assert "one tonal layer in a build" in styles.manual("club")


def test_a_chop_of_the_singer_is_not_the_singer():
    """A chop played as colour (role "texture") has nobody singing: nothing of the song has to stand under it."""
    stab = {"name": "stab", "sound": "chop.ah", "role": "texture", "play": [{"notes": [[1, 15, 2, "A3", 0.7]], "bars": 1, "from": 2, "to": 5}]}
    score = score_(tracks={"stab": stab}, chops={"ah": {"part": "voice", "from": 17.5, "beats": 1, "root": "A3"}})
    assert "under them" not in faults(score)
    sung = {**stab, "role": "voice"}                                       # two bars of the line written as the singer's
    long_ = {"ah": {"part": "voice", "from": 17, "beats": 8, "root": "A3"}}
    assert "under them" in faults(score_(tracks={"stab": sung}, chops=long_))


def test_where_no_take_of_the_song_is_clean_a_pad_on_its_chords_may_stand_under_the_singer():
    assert faults(score_(tracks={"music": None, "pad": pad(9, 21, "A3", "C4", "E4", level=-6)})) == ""
    assert "none of the song's own instruments" in faults(score_(tracks={"music": None, "pad": pad(9, 21, "F#3")}))


def test_a_pad_may_fill_the_gap_in_a_verse_where_the_song_s_take_is_left_out_but_not_lie_over_one():
    """Song 66: a take was kept for bars 9 to 15 of the verse and left out after; the pad for the gap was refused as new
    harmony, and the singer stood with nothing of the song under them for 20 stretches."""
    half = {"name": "song", "part": "music", "play": [take(9, 15, 9)]}
    chords = ("A3", "C4", "E4")
    assert faults(score_(tracks={"music": half, "pad": pad(15, 21, *chords, level=-6)})) == ""
    assert "new harmony only in the drops" in faults(score_(tracks={"music": half, "pad": pad(13, 21, *chords, level=-6)}))


def test_the_singer_has_the_song_s_own_instruments_under_them():
    assert "none of the song's own instruments" in faults(score_(tracks={"music": None}))


def test_they_lie_eight_to_ten_db_under_the_voice():
    music = {"name": "song", "part": "music", "level": 4, "play": [take(9, 21, 9)]}
    assert "'song' lies 5 dB under the singer" in faults(score_(tracks={"music": music}))
    buses = {"voice": {"tracks": ["voice"], "level": 4}}
    assert "'song' lies 13 dB under the singer" in faults(score_(buses=buses))


def test_new_bass_is_the_song_s_own_line():
    walk = {"name": "bass", "sound": "bass.festival", "play": [{"notes": [[1, 3, 2, "F#1"], [1, 7, 2, "F#1"], [1, 11, 2, "F#1"], [1, 15, 2, "F#1"]],
            "bars": 1, "from": 9, "to": 21}]}
    got = faults(score_(tracks={"bass": walk}))
    assert "track 'bass'" in got and "not the song's bass line" in got
    on_the_bass = song(hook_part="bass")
    as_tune = {"name": "bass", "sound": "bass.festival", "play": [{"tune": "hook", "from": 9, "to": 21}]}
    assert "not the song's bass line" not in faults(score_(tracks={"bass": as_tune}), on_the_bass)


def test_a_passage_of_the_song_s_bass_may_be_looped():
    line = LINE.copy()
    four = np.random.default_rng(1).integers(28, 40, 4 * 16).astype(float)      # four bars that come only once
    line[:len(four)] = four
    notes = [[bar, step, length, pitch, 0.9] for turn in range(3) for bar_, step, length, pitch, _ in style_rules.bass_clip(line, 1, 5)
             for bar in [bar_ + 4 * turn]]
    loop = {"name": "bass", "sound": "bass.festival", "play": [{"notes": notes, "bars": 12, "from": 9, "to": 21}]}
    assert "bass line" not in "\n".join(style_rules.faults(score_(tracks={"bass": loop}), song(), line=line))


def test_the_line_s_own_clip_is_the_song_s_line():
    assert style_rules.bass_clip(LINE, 9, 10) == BASS


# ---- bass with the beat ----
def test_every_section_with_a_beat_has_bass_unless_it_says_why():
    assert "has a beat and no bass" not in faults(score_())
    got = faults(score_(tracks={"bass": None}))
    assert "'verse' (bars 9 to 21) has a beat and no bass" in got and "'intro'" not in got and "'outro'" not in got      # a DJ's ends
    assert "'build'" not in got                              # a build's bass leaves early, late or stays: the producer's choice
    score = score_(tracks={"bass": None})
    score["sections"][1]["why"] = "no bass: the singer stands on the drums alone"
    assert "'verse'" not in faults(score)


def test_bass_runs_under_the_singer_too():
    got = faults(score_(tracks={"bass": None, "kick": None}))
    assert "'verse' (bars 9 to 21) has the singer and no bass" in got
    score = score_(tracks={"bass": None, "kick": None})
    score["sections"][1]["why"] = "the singer alone for a moment"                     # a reason that does not speak of the bass
    assert "'verse'" in faults(score)


def test_the_studio_s_own_bass_line_is_taken_as_the_song_s():
    written = {"name": "bass line", "sound": "bass.sub", "play": [{"notes": [[1, 3, 2, "F#1"], [1, 11, 2, "F#1"]], "bars": 1, "from": 9, "to": 21}]}
    assert "not the song's bass line" not in faults(score_(tracks={"bass": written}))
    assert "has the singer and no bass" not in faults({**score_(tracks={"bass": None}), "bass_line": True})


def test_a_style_may_take_only_some_of_the_rules(bare):
    with (bare / "house.toml").open("a", encoding="utf-8") as file:
        file.write("\n[rules]\nlines_kept = 0.7\n")
    assert styles.problems("house") == []
    score = {**score_(tracks={"recording": None, "qanun": None, "saw": SAW}), "style": "house", "why": "asked for"}
    assert faults(score, song(share=0.5)) == ("the remix keeps 50% of the song's singing (sung seconds, a line that comes back once); "
                                              "at least 70%")


# ---- the form ----
def test_a_build_is_of_eight_bars_or_more():
    sections = score_()["sections"]
    sections[1]["to"], sections[2]["from"] = 25, 25
    assert "a build is of 8 bars or more" in faults(score_(sections=sections))
    sections = score_()["sections"]
    sections[2]["kind"] = "break"
    assert "has no build" in faults(score_(sections=sections))


def test_a_build_grows_in_three_ways_at_least_and_is_not_dry():
    dry = {"name": "voice", "part": "voice", "sends": {}, "play": [take(9, 21, 9), take(21, 29, 21)]}
    got = faults(score_(tracks={"roll": None, "voice": dry}))
    assert "three things that grow" in got and "it has: riser" in got and "dry" in got
    grown = {"name": "voice", "part": "voice", "sends": {"hall": -18}, "play": [take(9, 21, 9), take(21, 29, 21)],
             "moves": {"highpass": [[21, 30], [29, 600]], "level": [[9, 0], [20.9, 0], [21, -6], [29, 0]]}}
    assert faults(score_(tracks={"roll": None, "voice": grown})) == ""


def test_a_track_that_writes_no_sends_is_as_wet_as_the_style_makes_it():
    """The desk gives a track without "sends" the style's own (club: the singer into the hall): such a build is not dry."""
    plain = {"name": "voice", "part": "voice", "play": [take(9, 21, 9), take(21, 29, 21)]}
    assert "dry" not in faults(score_(tracks={"roll": None, "voice": plain}))


def test_a_build_may_hold_the_roots_of_the_song_s_chords_low():
    """A build tool's held root is the song's harmony, not an invented bass line; off the chord it is."""
    def held(note):
        return {"name": "build low", "sound": "bass.sub", "level": -3, "play": [{"notes": [[1, 1, 128, note]], "bars": 8, "from": 21, "to": 29}]}

    assert faults(score_(tracks={"build low": held("A1")})) == ""
    assert "'build low' (bars 21 to 29) is not the song's bass line" in faults(score_(tracks={"build low": held("F#1")}))


def test_no_silence_is_asked_and_a_hole_is_a_bar_at_most():
    assert faults(score_()) == ""
    assert faults(score_(fx=[{"kind": "riser", "from": 21, "to": 28}, {"kind": "silence", "from": 28, "to": 29}])) == ""
    assert "a bar at most" in faults(score_(fx=[{"kind": "riser", "from": 21, "to": 27}, {"kind": "silence", "from": 27, "to": 29}]))


def test_the_song_keeps_its_order():
    back = {"name": "voice", "part": "voice", "sends": {"hall": -18}, "play": [take(41, 49, 9), take(9, 13, 17), *LOOP]}
    assert "keep the song's order" in faults(score_(tracks={"voice": back, "music": {"name": "song", "part": "music", "play": [take(41, 49, 9), take(9, 13, 17)]}}))


def opening(name="opening hook", sung=((41, 49, 9), (9, 13, 17))):
    """The score with its first eight sung bars taken from later in the song, then the verse from its start."""
    voice = {"name": "voice", "part": "voice", "sends": {"hall": -18}, "play": [*[take(*x) for x in sung], *LOOP]}
    sections = [{"name": n, "kind": k, "from": a, "to": b, "energy": 0.7} for n, k, a, b in
                (("intro", "intro", 1, 9), (name, "chorus", 9, 17), ("verse 1", "verse", 17, 21), ("build", "build", 21, 29),
                 ("drop", "drop", 29, 37), ("outro", "outro", 37, 45))]
    return score_(sections=sections, tracks={"voice": voice, "music": {"name": "song", "part": "music", "play": [take(*x) for x in sung]}})


def test_the_song_s_order_is_counted_from_after_the_opening_hook_the_form_names():
    """"opens on the hook" goes back to the first verse after its hook, and the check refused what the form offers."""
    assert "keep the song's order" not in faults(opening())
    assert "keep the song's order" in faults(opening(name="hook 1"))                # not named as the opening
    assert "keep the song's order" in faults(opening(sung=((41, 49, 9), (25, 29, 17), (9, 13, 37))))   # a later step back
    later = opening(sung=((41, 49, 9), (9, 13, 17)))
    later["sections"][1]["name"], later["sections"][2]["name"] = "hook 1", "opening hook"
    assert "keep the song's order" in faults(later)                                  # it counts only as the opening


def test_a_chorus_sung_again_in_a_section_the_form_calls_a_hook_may_step_back():
    material = song()
    material.sections = [{"kind": "chorus", "from": 9, "to": 17}]
    again = opening(name="verse 1", sung=((33, 41, 9), (9, 13, 17)))
    again["sections"][2]["name"] = "hook 2"
    assert "keep the song's order" not in faults(again, material)
    other = opening(name="verse 1", sung=((33, 41, 9), (3, 7, 17)))                # not the chorus
    other["sections"][2]["name"] = "hook 2"
    assert "keep the song's order" in faults(other, material)


def test_every_track_the_bass_tool_writes_is_the_song_s_line_by_making():
    """Song 66: "bass line under" was missing here, and the check faulted eight of the tool's own takes."""
    from djai.lean.producer import bass_line

    assert "bass line under" in bass_line.OWN
    for name in bass_line.OWN:
        under = {"name": name, "sound": "bass.sub", "role": "bass", "play": [{"notes": [[1, 1, 16, "F#1", 0.8]], "bars": 1, "from": 9, "to": 21}]}
        assert f"track {name!r}" not in faults(score_(tracks={"under": under}))


def test_a_style_that_was_asked_for_is_no_fault_and_says_why_it_would_not_be_picked(monkeypatch):
    monkeypatch.setattr(styles, "suits", lambda material, *a, **k: {"suits": [{"name": n} for n in ("reggaeton", "amapiano", "future_rave")]})
    assert "not among the styles" in faults(score_())                               # his own choice against his own list
    assert "not among the styles" not in faults(score_(asked="the run's --style"))
    said = style_rules.remarks(score_(asked="the owner"), song())
    assert len(said) == 1 and "asked for by the owner" in said[0] and "reggaeton, amapiano, future_rave" in said[0]
    assert style_rules.remarks(score_(), song()) == []
    from djai.lean.producer import score as remix_score

    assert not [x for x in remix_score.check(score_(asked="the owner"), None) if "asked" in x]


def test_seven_in_ten_of_the_lines_stay():
    assert "54% of the song's singing" in faults(score_(), song(share=0.54))


# ---- the style file keeps its own rules ----
def test_an_arrangement_that_breaks_a_rule_is_a_wrong_style():
    import tomllib

    data = tomllib.loads((styles.FOLDER / "club.toml").read_text(encoding="utf-8"))
    verse = next(s for s in data["arrangements"][0]["sections"] if s["kind"] == "verse")
    verse["roles"] = ["voice", "chords"]
    assert any("only in the drops" in p for p in styles.problems(data))
    build = next(s for s in data["arrangements"][0]["sections"] if s["kind"] == "build")
    build["bars"] = 4
    assert any("a build of 8 bars or more" in p for p in styles.problems(data))
    assert styles.problems(styles.FOLDER / "club.toml") == []


def test_a_doubling_lies_where_the_renderer_puts_it_under_its_take():
    """A play {"under": "melody"} is set 7.5 dB under the take by the renderer, the score's level on top: at level 0 it is
    well under the recording; raised 3 dB it is not."""
    double = {"name": "hook doubling", "sound": "zither.tranh", "play": [{"under": "melody", "song": [41, 45], "from": 29, "to": 37}]}
    assert "hook doubling" not in faults(score_(tracks={"double": double}))
    assert "'hook doubling' is only 4" in faults(score_(tracks={"double": {**double, "level": 3}}))


def test_a_short_chop_of_the_singer_is_an_instrument_not_the_drop_s_lead():
    """A chop of under two bars of her line does not lead a drop and needs nothing of the song under it; two bars of it do."""
    hit = {"name": "stab", "sound": "chop.ah", "play": [{"notes": [[1, 1, 2, "A3"]], "bars": 1, "from": 29, "to": 37}]}
    bare = {"recording": None, "qanun": None, "stab": hit}
    short = faults(score_(tracks=bare, chops={"ah": {"part": "voice", "from": 17.5, "beats": 1, "root": "A3"}}))
    assert "nothing of the song leads it" in short
    long_ = faults(score_(tracks=bare, chops={"ah": {"part": "voice", "from": 17, "beats": 8, "root": "A3"}}))
    assert "nothing of the song leads it" not in long_


def test_a_pad_on_the_song_s_chords_may_carry_what_a_high_pass_cut_from_its_take():
    """The song's take stays, cut at 180 Hz or more to clean old drums out; our soft pad on its own chords is no new harmony."""
    pad = {"name": "pad", "sound": "pad.warm", "role": "chords", "level": -6,
           "play": [{"notes": [[1, 1, 16, "A3"], [1, 1, 16, "C4"], [1, 1, 16, "E4"]], "bars": 1, "from": 9, "to": 21}]}
    cut = {"name": "music", "part": "music", "strip": [{"kind": "eq", "highpass": 250}], "play": [take(9, 21, 9)]}
    assert "new harmony" in faults(score_(tracks={"pad": pad}))
    assert "new harmony" not in faults(score_(tracks={"pad": pad, "music": cut}))
    low = {**cut, "strip": [{"kind": "eq", "highpass": 120}]}
    assert "new harmony" in faults(score_(tracks={"pad": pad, "music": low}))


def test_a_first_drop_far_later_than_any_release_s_is_a_fault():
    """The latest of seven releases waits 44 bars after its DJ intro; more than 16 bars beyond that is refused."""
    def late(bars):
        sections = [{"name": "intro", "kind": "intro", "from": 1, "to": 9, "energy": 0.7},
                    {"name": "verse", "kind": "verse", "from": 9, "to": 9 + bars - 8, "energy": 0.4},
                    {"name": "build", "kind": "build", "from": 9 + bars - 8, "to": 9 + bars, "energy": 0.7},
                    {"name": "drop", "kind": "drop", "from": 9 + bars, "to": 17 + bars, "energy": 1}]
        return {"style": "club", "bpm": 124, "bars": 16 + bars, "sections": sections, "tracks": [], "why": "measured"}

    said = lambda bars: [f for f in style_rules.faults(late(bars), song()) if "first drop" in f]
    assert said(40) == [] and said(44) == []
    assert len(said(64)) == 1 and "64 bars" in said(64)[0]


def test_an_arrangement_s_build_may_hold_one_of_chords_or_texture_and_not_both():
    data = styles.forms.parsed((styles.FOLDER / "club.toml").read_text(encoding="utf-8"))
    build = next(s for a in data["arrangements"] for s in a["sections"] if s["kind"] == "build")
    build["roles"] = [r for r in build["roles"] if r not in ("chords", "texture")] + ["chords"]
    assert not [w for w in styles.problems(data) if "build" in w]
    build["roles"].append("texture")
    assert any("one tonal layer in a build" in w for w in styles.problems(data))


def test_a_recording_where_the_songs_instruments_stand_alone_leads_a_drop():
    # song 66: the figure is read only under the singing, the drops take the passage where the instruments play alone
    material = song()
    material.hook_places = lambda use: [(45.0, 53.0, "melody")]
    recorded = {"name": "recorded hook", "part": "melody", "role": "lead", "play": [take(45, 49, 29), take(45, 49, 33)],
                "strip": [{"kind": "eq", "highpass": 170}, {"kind": "compressor", "ratio": 2}]}
    only = {"recording": recorded, "qanun": None}
    assert "nothing of the song leads it" not in faults(score_(tracks=only), material)
    assert "nothing of the song leads it" in faults(score_(tracks=only), song())                  # not such a place: as before
    dirty = {**recorded, "strip": [{"kind": "saturation"}]}
    assert "no saturation on the recording" in faults(score_(tracks={**only, "recording": dirty}), material)   # the light strip
    under = {**recorded, "role": "song"}
    assert "nothing of the song leads it" in faults(score_(tracks={**only, "recording": under, "voice": None}), material)


def test_a_singer_with_none_of_the_song_s_instruments_under_him_is_told_the_very_take_to_add():
    """The agent: a refusal costs a paid turn, so where there is one cure the line writes it in the score's own words."""
    voice = {"name": "voice", "part": "voice", "sends": {"hall": -18}, "play": [take(9, 21, 9), *LOOP, take(50, 54, 37)]}
    material = song()
    material.clean_take = lambda part, a, b, highpass=None: (a, b)
    said = faults(score_(tracks={"voice": voice}), material)
    assert 'add {"name": "song under him", "part": "music", "play": [{"take": [50, 54], "at": 37}]}' in said, said
    material.clean_take = lambda part, a, b, highpass=None: None                 # none is clean: the pad, as before
    said = faults(score_(tracks={"voice": voice}), material)
    assert "pad on the song's chords" in said and '"take": [50, 54]' not in said
