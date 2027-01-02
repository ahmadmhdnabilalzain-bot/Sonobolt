"""The club style's rules on a score (DJAI-685; DJAI-701, 702, 706): what leads a drop, what plays under the singer, the form."""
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
                           kept=lambda ranges: {"lines": share})


def take(a, b, at):
    return {"take": [a, b], "at": at}


def score_(**change) -> dict:
    """A club score that keeps every rule: intro 1-9, verse 9-25, build 25-29, drop 29-37, outro 37-45."""
    tracks = {
        "kick": {"name": "kick", "sound": "kick.punch", "play": [{"pattern": "X...X...X...X...", "from": 1, "to": 45}]},
        "voice": {"name": "voice", "part": "voice", "play": [take(9, 25, 9), take(17, 17.5, 25), take(17, 17.5, 25.5),
                  take(17, 17.5, 26), take(17, 17.25, 27), take(17, 17.25, 27.25), take(17, 17.125, 28), take(17, 17.125, 28.125)]},
        "music": {"name": "song", "part": "music", "play": [take(9, 25, 9)]},
        "bass": {"name": "bass", "sound": "bass.festival", "play": [{"notes": BASS, "bars": 1, "from": a, "to": b} for a, b in ((9, 25), (29, 37))]},
        "recording": {"name": "recorded hook", "part": "melody", "role": "lead",
                      "strip": [{"kind": "eq", "highpass": 170}, {"kind": "compressor", "ratio": 2}], "play": [take(41, 45, 29), take(41, 45, 33)]},
        "qanun": {"name": "qanun", "sound": "zither.tranh", "level": -9, "play": [{"tune": "hook", "from": 29, "to": 37}]},
    }
    tracks.update(change.pop("tracks", {}))
    sections = [{"name": k, "kind": k, "from": a, "to": b, "energy": 0.7} for k, a, b in
                (("intro", 1, 9), ("verse", 9, 25), ("build", 25, 29), ("drop", 29, 37), ("outro", 37, 45))]
    return {"style": "club", "bpm": 124, "bars": 45 - 1, "sections": sections, "tracks": [t for t in tracks.values() if t],
            "fx": [{"kind": "silence", "from": 28.75, "to": 29}], **change}


def faults(score, material=None) -> str:
    return "\n".join(style_rules.faults(score, material or song(), line=LINE))


def test_a_score_that_keeps_the_rules_has_no_fault():
    assert faults(score_()) == ""


def test_a_style_without_rules_asks_nothing():
    assert styles.style("house").rules == {}
    assert faults({**score_(tracks={"recording": None, "qanun": None}), "style": "house"}) == ""


def test_the_club_style_carries_the_rules():
    assert styles.style("club").rules["drop_lead"] == ["recorded hook", "singer loop", "real instrument on the tune"]
    assert styles.style("club").lufs == -8.5


# ---- what leads a drop ----
SAW = {"name": "saw", "sound": "lead.supersaw", "play": [{"notes": [[1, 1, 2, "A4"]], "bars": 1, "from": 29, "to": 37}]}


def test_a_synth_lead_alone_is_refused_for_a_played_hook():
    got = faults(score_(tracks={"recording": None, "qanun": None, "saw": SAW}))
    assert "drop 'drop' (bars 29 to 37)" in got and "synth" in got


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
def test_new_chords_play_only_in_the_drops():
    pad = {"name": "pad", "sound": "pad.warm", "play": [{"notes": [[1, 1, 16, "A3"]], "bars": 1, "from": 9, "to": 25}]}
    assert "only in the drops" in faults(score_(tracks={"pad": pad}))
    assert faults(score_(tracks={"pad": {**pad, "level": -12, "play": [{**pad["play"][0], "from": 29, "to": 37}]}})) == ""


def test_the_singer_has_the_song_s_own_instruments_under_them():
    assert "none of the song's own instruments" in faults(score_(tracks={"music": None}))


def test_they_lie_eight_to_ten_db_under_the_voice():
    music = {"name": "song", "part": "music", "level": 4, "play": [take(9, 25, 9)]}
    assert "'song' lies 5 dB under the singer" in faults(score_(tracks={"music": music}))
    buses = {"voice": {"tracks": ["voice"], "level": 4}}
    assert "'song' lies 13 dB under the singer" in faults(score_(buses=buses))


def test_new_bass_is_the_song_s_own_line():
    walk = {"name": "bass", "sound": "bass.festival", "play": [{"notes": [[1, 3, 2, "F#1"], [1, 7, 2, "F#1"], [1, 11, 2, "F#1"], [1, 15, 2, "F#1"]],
            "bars": 1, "from": 9, "to": 25}]}
    got = faults(score_(tracks={"bass": walk}))
    assert "track 'bass'" in got and "not the song's bass line" in got
    on_the_bass = song(hook_part="bass")
    as_tune = {"name": "bass", "sound": "bass.festival", "play": [{"tune": "hook", "from": 9, "to": 25}]}
    assert "not the song's bass line" not in faults(score_(tracks={"bass": as_tune}), on_the_bass)


def test_a_passage_of_the_song_s_bass_may_be_looped():
    line = LINE.copy()
    four = np.random.default_rng(1).integers(28, 40, 4 * 16).astype(float)      # four bars that come only once
    line[:len(four)] = four
    notes = [[bar, step, length, pitch, 0.9] for turn in range(4) for bar_, step, length, pitch, _ in style_rules.bass_clip(line, 1, 5)
             for bar in [bar_ + 4 * turn]]
    loop = {"name": "bass", "sound": "bass.festival", "play": [{"notes": notes, "bars": 16, "from": 9, "to": 25}]}
    assert "bass line" not in "\n".join(style_rules.faults(score_(tracks={"bass": loop}), song(), line=line))


def test_the_line_s_own_clip_is_the_song_s_line():
    assert style_rules.bass_clip(LINE, 9, 10) == BASS


# ---- bass with the beat ----
def test_every_section_with_a_beat_has_bass_unless_it_says_why():
    kick = {"name": "kick", "sound": "kick.punch", "play": [{"pattern": "X...X...X...X...", "from": 1, "to": 45}]}
    assert "'verse' (bars 9 to 25) has a beat and no bass" not in faults(score_())
    got = faults(score_(tracks={"bass": None, "kick": kick}))
    assert "'verse' (bars 9 to 25) has a beat and no bass" in got and "'intro'" not in got and "'outro'" not in got      # a DJ's ends
    assert "'build'" not in got
    score = score_(tracks={"bass": None})
    score["sections"][1]["why"] = "no bass: the singer stands on the drums alone"
    assert "'verse'" not in faults(score)


def test_bass_runs_under_the_singer_too_and_leaves_only_just_before_a_drop():
    """DJAI-711 and the released remix of store 66: a lighter bass under the singer, none only in the last bars before a drop."""
    got = faults(score_(tracks={"bass": None, "kick": None}))
    assert "'verse' (bars 9 to 25) has the singer and no bass" in got
    score = score_(tracks={"bass": None, "kick": None})
    score["sections"][1]["why"] = "the singer alone for a moment"                     # a reason that does not speak of the bass
    assert "'verse'" in faults(score)
    long = _drums_only_build(8)
    assert "'first build' (bars 1 to 9): a build of more than 4 bars keeps its bass until the last 4" in faults(long)
    kept = _drums_only_build(8)
    kept["tracks"].append({"name": "build bass", "sound": "bass.festival", "play": [{"notes": BASS, "bars": 1, "from": 1, "to": 5}]})
    assert "keeps its bass" not in faults(kept)
    assert "keeps its bass" not in faults(score_())                                   # four bars may go without


def test_the_studio_s_own_bass_line_is_taken_as_the_song_s():
    written = {"name": "bass line", "sound": "bass.sub", "play": [{"notes": [[1, 3, 2, "F#1"], [1, 11, 2, "F#1"]], "bars": 1, "from": 9, "to": 25}]}
    assert "not the song's bass line" not in faults(score_(tracks={"bass": written}))
    assert "has the singer and no bass" not in faults({**score_(tracks={"bass": None}), "bass_line": True})


def test_a_style_may_take_only_some_of_the_rules(monkeypatch, tmp_path):
    written = (styles.FOLDER / "house.toml").read_text(encoding="utf-8") + '\n[rules]\nlines_kept = 0.7\n'
    (tmp_path / "house.toml").write_text(written, encoding="utf-8")
    monkeypatch.setattr(styles, "FOLDER", tmp_path)
    assert styles.problems("house") == []
    score = {**score_(tracks={"recording": None, "qanun": None, "saw": SAW}), "style": "house", "why": "asked for"}
    assert faults(score, song(share=0.5)) == "the remix keeps 50% of the song's distinct lines; at least 70%"


# ---- the form ----
def _drums_only_build(bars=8):
    sections = score_()["sections"]
    sections[0] = {"name": "first build", "kind": "build", "from": 1, "to": 1 + bars, "energy": 0.6}
    sections[1:1] = [] if bars == 8 else [{"name": "gap", "kind": "break", "from": 1 + bars, "to": 9, "energy": 0.4}]
    return score_(sections=sections, fx=[{"kind": "silence", "from": bars + 0.5, "to": bars + 1}, {"kind": "silence", "from": 28.75, "to": 29}])


def test_builds_are_of_four_eight_or_sixteen_bars():
    assert "4, 8 or 16 bars" not in faults(_drums_only_build(8))                      # two builds may stand
    assert "4, 8 or 16 bars" in faults(_drums_only_build(6))
    sections = score_()["sections"]
    sections[2]["kind"] = "break"
    assert "has no build" in faults(score_(sections=sections))


def test_a_build_that_loops_the_singer_cuts_it_in_halves():
    again = {"name": "voice", "part": "voice", "play": [take(9, 25, 9), *[take(17, 18, 25 + k) for k in range(4)]]}
    assert "a half, a quarter and an eighth" in faults(score_(tracks={"voice": again}))
    on = {"name": "voice", "part": "voice", "play": [take(9, 25, 9), take(25, 29, 25)]}           # they sing on through it
    assert "a half, a quarter" not in faults(score_(tracks={"voice": on}))


def test_a_build_ends_in_a_hole():
    assert "end it in a hole" in faults(score_(fx=[]))
    assert "end it in a hole" in faults(score_(fx=[{"kind": "silence", "from": 25, "to": 29}]))
    assert "hole" not in faults(score_(fx=[{"kind": "silence", "from": 28.5, "to": 29, "but": ["voice"]}]))


def test_the_song_keeps_its_order():
    back = {"name": "voice", "part": "voice", "play": [take(41, 49, 9), take(9, 17, 17), *score_()["tracks"][1]["play"][1:]]}
    assert "keep the song's order" in faults(score_(tracks={"voice": back, "music": {"name": "song", "part": "music", "play": [take(41, 49, 9), take(9, 17, 17)]}}))


def test_seven_in_ten_of_the_lines_stay():
    assert "54% of the song's distinct lines" in faults(score_(), song(share=0.54))


# ---- the style file keeps its own rules ----
def test_an_arrangement_that_breaks_a_rule_is_a_wrong_style():
    import tomllib

    data = tomllib.loads((styles.FOLDER / "club.toml").read_text(encoding="utf-8"))
    verse = next(s for s in data["arrangements"][0]["sections"] if s["kind"] == "verse")
    verse["roles"] = ["voice", "chords"]
    assert any("only in the drops" in p for p in styles.problems(data))
    assert styles.problems(styles.FOLDER / "club.toml") == []
