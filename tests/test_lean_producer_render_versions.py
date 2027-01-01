"""The versions of a remix (DJ and streaming, step 49 of the fifty): measured on stand-in sounds."""
import json

import numpy as np
import pytest
import soundfile as sf

from djai.lean.producer import render_mix as desk
from djai.lean.producer import render_versions as versions
from djai.lean.producer import score as sc
from djai.lean.producer.render import Cache, RenderError, render

import test_lean_producer_render as standin
from test_lean_producer_render import RATE, SONG, sections, track

stand_in_sounds, quick = standin.stand_in_sounds, standin.quick         # its fixtures, for this file too


def remix(**changes):
    tracks = [{"name": "kick", "sound": "standin.kick", "play": [{"pattern": "X...X...X...X...", "from": 1, "to": 41}]},
              {"name": "hats", "sound": "standin.hat", "moves": {"level": [[33, 0], [41, -60]]},
               "play": [{"pattern": "..x...x...x...x.|..x...x...x..xx.", "from": 9, "to": 41}]},
              {"name": "bass", "sound": "standin.bass", "duck": {"by": "kick", "depth_db": 9, "beats": 0.5},
               "play": [{"notes": [[1, 1, 16, "A1", 0.9]], "bars": 1, "from": 17, "to": 33}]},
              {"name": "voice", "part": "voice", "duck": {"by": "kick", "depth_db": 3, "beats": 0.5},
               "play": [{"take": [1, 9], "at": 17}]}]
    out = {"bpm": 175.0, "bars": 40, "key": "A minor",
           "sections": sections(("intro", 1, 17), ("drop", 17, 25), ("verse", 25, 33), ("outro", 33, 41)),
           "tracks": tracks, "buses": {"drums": {"tracks": ["kick", "hats"]}, "singer": {"tracks": ["voice"]}},
           "fx": [{"kind": "silence", "from": 16.75, "to": 17, "but": ["voice"]}, {"kind": "impact", "at": 17}]}
    out.update(changes)
    return out


def names(score):
    return [t["name"] for t in score["tracks"]]


def test_the_instrumental_is_the_remix_without_the_singer():
    got = versions.instrumental(remix())
    assert sc.check(got, SONG.facts()) == []
    assert names(got) == ["kick", "hats", "bass"] and list(got["buses"]) == ["drums"]
    assert [f["kind"] for f in got["fx"]] == ["silence", "impact"] and "but" not in got["fx"][0]
    assert names(remix())[-1] == "voice"                       # the score given is left as it was


def test_the_a_cappella_is_the_singer_alone():
    got = versions.a_cappella(remix())
    assert sc.check(got, SONG.facts()) == []
    assert names(got) == ["voice"] and list(got["buses"]) == ["singer"]
    assert got["fx"] == [] and "duck" not in got["tracks"][0]
    assert [s["kind"] for s in got["sections"]] == ["verse"] and got["master"] == {"lufs": -14, "clip_db": 0}
    with pytest.raises(RenderError, match="no voice"):
        versions.a_cappella(versions.instrumental(remix()))


def test_a_chop_of_the_voice_goes_with_the_singer():
    chopped = remix(chops={"ah": {"part": "voice", "from": 1, "beats": 1, "root": "A3"}})
    chopped["tracks"].append({"name": "chops", "sound": "chop.ah", "play": [{"pattern": "x...............", "from": 17, "to": 25}]})
    assert "chops" not in names(versions.instrumental(chopped))
    assert names(versions.a_cappella(chopped)) == ["voice", "chops"]


def test_the_extended_mix_gives_the_dj_sixteen_bars_more_of_the_beat_at_each_end(quick):
    got = versions.extended(remix())
    assert sc.check(got, SONG.facts()) == []
    assert got["bars"] == 72
    assert [(s["kind"], s["from"], s["to"]) for s in got["sections"]] == [
        ("intro", 1, 17), ("intro", 17, 33), ("drop", 33, 41), ("verse", 41, 49), ("outro", 49, 57), ("outro", 57, 73)]
    assert track(got, "voice")["play"][0]["at"] == 33 and track(got, "hats")["moves"]["level"] == [[49, 0], [57, -60]]
    assert [f.get("at", f.get("from")) for f in got["fx"]] == [32.75, 33]
    added = [t for t in got["tracks"] if t["name"].endswith(" mix")]
    assert [t["name"] for t in added] == ["kick mix", "hats mix"]                     # the beat only: no bass, no singer
    assert all("moves" not in t and "duck" not in t for t in added)
    assert got["buses"]["drums"]["tracks"] == ["kick", "hats", "kick mix", "hats mix"]
    played = render(got, SONG, cache=Cache())
    for a, b in ((1, 17), (57, 73)):
        assert np.abs(played.tracks["kick mix"][played.at(a):played.at(b)]).max() > 0.01
    assert np.abs(played.tracks["kick"][played.at(1):played.at(16)]).max() == 0


def test_the_radio_edit_has_four_bars_at_each_end():
    assert versions.radio(remix()) == (13.0, 37.0)
    assert versions.radio(remix(sections=sections(("drop", 1, 41)))) == (1.0, 41.0)


def test_export_writes_every_version_outside_the_checkout(quick, tmp_path):
    out = versions.export(remix(), SONG, tmp_path, cache=Cache())
    assert set(out) == {"mix", "extended", "radio", "instrumental", "a_cappella"}
    frames = {name: sf.info(tmp_path / f"{name}.flac").frames for name in out}
    assert frames["extended"] > frames["mix"] == frames["instrumental"] == frames["a_cappella"] > frames["radio"]
    assert frames["radio"] == pytest.approx(24 * 240 / 175 * RATE, abs=2)
    said = json.loads((tmp_path / "versions.json").read_text(encoding="utf-8"))
    assert said["radio"]["bars"] == [13.0, 37.0] and said["mix"]["seconds"] == pytest.approx(40 * 240 / 175, abs=0.01)
    assert desk.loudness(sf.read(tmp_path / "radio.flac", dtype="float32")[0], RATE) is not None
    with pytest.raises(RenderError, match="checkout"):
        versions.export(remix(), SONG, versions.CHECKOUT / "out", cache=Cache())
