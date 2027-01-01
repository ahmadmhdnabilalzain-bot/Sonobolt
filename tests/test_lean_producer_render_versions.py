"""What the versions of a remix are made from (step 49): the singer alone or left out at the mix's own levels, and the longer
and shorter shapes of a score. Measured on stand-in sounds."""
import numpy as np
import pytest

import test_lean_producer_render as standin
from djai.lean.producer import render_mix as desk
from djai.lean.producer import render_versions as versions
from djai.lean.producer import score as sc
from djai.lean.producer.render import Cache, RenderError, render
from test_lean_producer_render import RATE, SONG, sections, track

stand_in_sounds, quick = standin.stand_in_sounds, standin.quick
held_master, only_master = standin.held_master, standin.only_master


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


def test_the_voice_alone_and_the_rest_are_at_the_levels_of_the_mix(only_master):
    cache, quiet = Cache(), remix(master={"lufs": -14})
    full = render(quiet, SONG, cache=cache)
    voice = versions.stem(quiet, SONG, "voice", full, cache=cache)
    rest = versions.stem(quiet, SONG, "instrumental", full, cache=cache)
    assert voice.mix.shape == rest.mix.shape == full.mix.shape
    sung = slice(full.at(17), full.at(25))
    assert np.abs(voice.mix[:full.at(16)]).max() < 1e-6                           # no drums, no effects in it
    assert desk.loudness(full.mix[sung], RATE) == pytest.approx(desk.loudness((voice.mix + rest.mix)[sung], RATE), abs=0.7)
    off = (voice.mix + rest.mix - full.mix)[sung]
    assert 20 * np.log10(standin.rms(off) / standin.rms(full.mix[sung])) < -15
    assert voice.report["master"]["gain_db"] == rest.report["master"]["gain_db"] == full.report["master"]["gain_db"]


def test_a_stem_takes_the_mixs_gain_even_where_the_master_held_it(held_master):
    cache, loud = Cache(), remix(master={"lufs": -6}, sections=sections(("drop", 1, 41)))     # no quiet part: the master holds
    full = render(loud, SONG, cache=cache)
    assert full.report["master"]["held_by_the_hits"]
    for which in ("voice", "instrumental"):
        got = versions.stem(loud, SONG, which, full, cache=cache).report["master"]
        assert got["gain_db"] == full.report["master"]["gain_db"] and not got.get("held_by_the_hits")


def test_a_stem_without_the_mix_given_renders_it_first(quick):
    voice = versions.stem(remix(), SONG, "voice", cache=Cache())
    assert np.abs(voice.mix).max() > 0.01
    with pytest.raises(RenderError, match="no voice"):
        versions.stem(remix(tracks=remix()["tracks"][:3], buses={}, fx=[]), SONG, "voice", cache=Cache())
    with pytest.raises(RenderError, match="voice.*instrumental"):
        versions.stem(remix(), SONG, "drums", cache=Cache())


def test_a_chop_of_the_voice_goes_with_the_singer():
    chopped = remix(chops={"ah": {"part": "voice", "from": 1, "beats": 1, "root": "A3"}})
    chopped["tracks"].append({"name": "chops", "sound": "chop.ah", "play": [{"pattern": "x...............", "from": 17, "to": 25}]})
    assert versions.voices(chopped) == {"voice", "chops"}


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
    assert remix()["bars"] == 40                                                       # the score given is left as it was


def test_the_radio_edit_has_four_bars_at_each_end():
    assert versions.radio(remix()) == (13.0, 37.0)
    assert versions.radio(remix(sections=sections(("drop", 1, 41)))) == (1.0, 41.0)
