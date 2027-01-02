"""A recorded hook under the drums is doubled by its own upper band: ordinary tracks written into the score."""
from __future__ import annotations

import numpy as np
import pytest

from djai.lean.producer import doubling, score


def plan(**more) -> dict:
    take = {"name": "drop hook", "part": "melody", "role": "lead", "duck": {"by": "kick", "depth_db": 2, "beats": 0.5},
            "play": [{"take": [9, 17], "at": 1}], **more}
    return {"bpm": 120, "bars": 16, "key": "G minor", "chords": [[1, "Gm"], [5, "Cm"]],
            "sections": [{"name": "d", "kind": "drop", "from": 1, "to": 17, "energy": 1}],
            "tracks": [{"name": "kick", "sound": "kick.house", "play": [{"pattern": "X...X...X...X...", "from": 1, "to": 17}]}, take]}


def test_the_double_is_a_take_of_the_upper_band_and_a_pad_on_the_chords():
    got = doubling.expand(plan(double="band"))
    names = [t["name"] for t in got["tracks"]]
    assert names == ["kick", "drop hook", "drop hook band", "drop hook pad"] and "double" not in got["tracks"][1]
    wide, pad = got["tracks"][2], got["tracks"][3]
    assert wide["part"] == "melody" and wide["role"] == "lead" and wide["play"] == got["tracks"][1]["play"]
    assert wide["strip"][0] == {"kind": "eq", "highpass": 500.0, "highpass_slope": 24} and wide["duck"] == got["tracks"][1]["duck"]
    assert pad["role"] == "chords" and [(p["from"], p["to"]) for p in pad["play"]] == [(1, 5), (5, 9)]
    assert {n[3] for n in pad["play"][0]["notes"]} != {n[3] for n in pad["play"][1]["notes"]}
    assert score.check(got) == [], score.check(got)


def test_without_chords_there_is_the_double_alone_and_nothing_is_changed_unasked():
    bare = plan(double="band")
    del bare["chords"]
    assert [t["name"] for t in doubling.expand(bare)["tracks"]] == ["kick", "drop hook", "drop hook band"]
    assert doubling.expand(plan()) == plan()


def test_the_singer_and_an_unknown_preset_are_refused():
    singer = plan()
    singer["tracks"][1] = {"name": "voice", "part": "voice", "double": "band", "play": [{"take": [9, 17], "at": 1}]}
    with pytest.raises(ValueError, match="never doubled"):
        doubling.expand(singer)
    with pytest.raises(ValueError, match="band"):
        doubling.expand(plan(double="octave"))


def test_the_pad_is_there_on_the_drops_first_beat_and_gone_soon_after_it():
    from djai.lean.producer import sound_registry

    sound, beat = sound_registry.sounds()[doubling.PAD], 60 / 125
    events = [sound_registry.Event(0.0, 16 * beat, p, 0.7, i) for i, p in enumerate((55, 58, 62))]
    y = sound.make(events, 44100, sound.values(doubling.PAD_VALUES)).mean(axis=1)

    def level(a, b):
        part = y[int(a * beat * 44100):int(b * beat * 44100)]
        return 10 * np.log10(np.mean(part ** 2) + 1e-15) if len(part) else -150.0

    assert level(0, 1) > level(1, 16) - 3.5             # its own attack left the first beat 9 dB under
    assert level(17, 18) < level(1, 16) - 40            # its own release rang two beats on


@pytest.mark.parametrize("style", ["club", "house", "afro_house", "amapiano"])
def test_a_doubled_hook_keeps_the_styles_rules_on_a_recording(style):
    from test_lean_producer_style_rules import faults, score_

    doubled = score_(style=style)
    hook = next(t for t in doubled["tracks"] if t["name"] == "recorded hook")
    hook["double"] = "band"
    got = doubling.expand(doubled)
    assert [t["part"] for t in got["tracks"] if t["name"] == "recorded hook band"] == ["melody"]
    assert [x for x in faults(got).splitlines() if "recorded hook band" in x] == []          # EQ and light compression only
