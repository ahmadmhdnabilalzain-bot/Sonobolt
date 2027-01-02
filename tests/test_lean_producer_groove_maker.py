"""The groove maker: played feel, variations, fills and cross-rhythms from recorded drummers (numbers only, CC BY 4.0)."""
import dataclasses
import json
import struct

import pytest

from djai.lean.producer import agent, credits, examples, groove_maker as gm, pattern_tools, score, sound_registry

HATS = "x.x.x.x.x.x.x.x."
STYLES = ("club", "house", "afro_house", "amapiano", "reggaeton", "khaleeji")


@pytest.fixture(autouse=True)
def kits_here(monkeypatch):
    """The kits' recordings may not be fetched on this machine: names and kinds are the real ones all the same."""
    every = sound_registry.sounds()
    for name, sound in list(every.items()):
        if name.startswith("kit."):
            monkeypatch.setitem(every, name, dataclasses.replace(sound, ready=lambda: True))


def playable(tracks: list, bars: int = 16) -> list[str]:
    return score.check({"bpm": 125, "bars": bars, "sections": [{"name": "a", "kind": "drop", "from": 1, "to": bars + 1, "energy": 1}],
                        "tracks": tracks}, examples.SONG)


def places(clip: dict) -> list[float]:
    return [(h[0] - 1) * 16 + h[1] - 1 for h in clip["hits"]]


def test_the_library_is_numbers_with_its_credit():
    data = json.loads(gm.DATA.read_text(encoding="utf-8"))
    assert "CC BY 4.0" in data["source"] and "Groove MIDI Dataset" in data["source"] and len(data["sha256"]) == 64
    assert gm.DATA.stat().st_size < 600_000
    for style in STYLES:
        assert len(gm.bars_of(style)) >= 40, style
        assert len(gm.bars_of(style, fills=True)) >= 10, style
    assert set(STYLES) == set(gm.FAMILIES)


def test_played_moves_and_weighs_hits_as_a_drummer_did():
    got = gm.played(HATS, "hats", "house", 124, seed=1)
    assert len(got["hits"]) == 8 and got["bars"] == 1 and got == gm.played(HATS, "hats", "house", 124, seed=1)
    moved = [abs(a - b) for a, b in zip(places(got), range(0, 16, 2))]
    assert 0 < max(moved) <= 0.5                              # under a thirty-second: still the written hit
    assert len({h[2] for h in got["hits"]}) > 3               # accents differ, as a hand's do
    assert got != gm.played(HATS, "hats", "house", 124, seed=2)


def test_played_at_nothing_is_what_was_written():
    got = gm.played("X...x...o...g...", "hats", "club", 128, amount=0)
    assert places(got) == [0, 4, 8, 12] and [h[2] for h in got["hits"]] == [1.0, 0.8, 0.55, 0.3]


def test_the_kick_stays_near_the_grid_and_fast_hits_stay_where_written():
    kick = gm.played("X...X...X...X...", "kick", "club", 128, seed=3)
    assert max(abs(a - b) for a, b in zip(places(kick), range(0, 16, 4))) <= 0.15
    roll = {"bars": 1, "hits": [[1, 13.5, 0.5], [1, 14.5, 0.6]]}
    assert places(gm.played(roll, "hats", "club", 128, seed=3)) == [12.5, 13.5]


def test_a_groove_is_tracks_for_the_score_and_its_knobs_do_what_they_say():
    quiet = gm.groove("club", 1, 17, busy=0.1, seed=4)
    full = gm.groove("club", 1, 17, busy=1.0, seed=4)
    count = lambda tracks: sum(len(t["play"][0]["hits"]) / t["play"][0]["bars"] for t in tracks)
    assert count(quiet) < count(full)
    assert not playable(quiet) and not playable(full)
    assert all(t["sound"].startswith("kit.club_") and "Groove MIDI Dataset" in t["why"] for t in full)
    assert not any(t["sound"].endswith(("_kick", "_clap")) for t in full)        # the kick and the clap stay the style's
    assert gm.groove("club", 1, 17, seed=4) == gm.groove("club", 1, 17, seed=4)
    family = {json.dumps(gm.groove("house", 1, 17, seed=k)) for k in range(6)}
    assert len(family) >= 4


def test_a_groove_leaves_the_singer_room_and_hits_with_the_melody():
    melody = [[1, s] for s in (1, 4, 7, 11)]
    voice = [[1, s] for s in range(9, 17)]
    plain = [gm.fit(gm.groove("house", 1, 17, seed=k), melody, voice) for k in range(8)]
    chosen = gm.fit(gm.groove("house", 1, 17, melody=melody, voice=voice, seed=0), melody, voice)
    assert chosen > sum(plain) / len(plain)


def test_a_fill_is_the_end_of_one_bar_and_leads_on():
    got = gm.drum_fill("house", 8, beats=1, energy=0.8, seed=2)
    assert got and not playable(got)
    for t in got:
        play = t["play"][0]
        assert (play["from"], play["to"]) == (8, 9) and min(places(play)) >= 11.5


def test_cross_rhythms_are_even():
    assert places(gm.poly(3)) == pytest.approx([0, 16 / 3, 32 / 3], abs=0.01)
    five = gm.poly(5, beats=4, bars=2)
    assert len(five["hits"]) == 10 and places(five)[5] == pytest.approx(16)
    every = places(gm.poly(1, beats=3 / 4 * 1, bars=3))                      # a hit every three sixteenths, across the bars
    assert [round(b - a) for a, b in zip(every, every[1:])] == [3] * (len(every) - 1) and len(every) == 16
    assert gm.poly(3)["hits"][0][2] > gm.poly(3)["hits"][1][2]


def test_a_style_it_does_not_know_is_said():
    with pytest.raises(ValueError, match="club"):
        gm.groove("techno", 1, 9)


def test_the_builder_reads_place_and_loudness_from_midi(tmp_path):
    def vlq(v):
        out = [v & 0x7F]
        while v >> 7:
            v >>= 7
            out.append((v & 0x7F) | 0x80)
        return bytes(reversed(out))

    events, last = b"", 0
    for tick, pitch, velocity in [(0, 36, 100), (244, 42, 60), (480, 38, 90), (961, 42, 80)]:
        events += vlq(tick - last) + bytes([0x99, pitch, velocity])
        last = tick
    events += vlq(0) + bytes([0xFF, 0x2F, 0])
    midi = b"MThd" + struct.pack(">IHHH", 6, 0, 1, 480) + b"MTrk" + struct.pack(">I", len(events)) + events
    assert gm.read_midi(midi) == (480, [(0, 36, 100), (244, 42, 60), (480, 38, 90), (961, 42, 80)])


def test_a_remix_that_uses_the_feel_owes_its_credit():
    tracks = gm.groove("house", 1, 17, seed=1)
    lines = credits.credits({"tracks": tracks})
    assert any("Groove MIDI Dataset" in line and "creativecommons.org/licenses/by/4.0" in line for line in lines)
    clip = gm.played("x...x...x...x...", "clap", "house", 124)              # the mark travels with a clip put into a play
    one = {"tracks": [{"name": "clap", "sound": "clap.house", "play": [{**clip, "from": 1, "to": 17}]}]}
    assert any("Groove MIDI Dataset" in line for line in credits.credits(one))
    assert credits.credits({"tracks": [{"name": "k", "sound": "kick.punch", "play": [{"pattern": "x...", "from": 1, "to": 2}]}]}) == []


def test_the_producer_can_ask_for_each_by_a_tool():
    for tool, args in (("drum_groove", {"style": "house", "from_bar": 1, "to_bar": 9}), ("drum_fill", {"style": "club", "bar": 8}),
                       ("drum_feel", {"clip": HATS, "role": "hats", "style": "club", "bpm": 128}), ("cross_rhythm", {"pulses": 3})):
        said = agent.look(None, [{"tool": tool, "args": args}])
        assert f"TOOL {tool}" in said and "could not" not in said and "cut off" not in said, said[:200]
    assert all(name in pattern_tools.manual() for name in ("drum_groove", "drum_feel", "drum_fill", "cross_rhythm"))


def test_the_lines_play_at_the_kits_suggested_levels():
    from djai.lean.producer.drum_kits import levels

    tracks = gm.groove("club", 1, 9, busy=0.8, seed=2) + gm.drum_fill("club", 8, beats=2, energy=1.0, seed=3)
    for track in tracks:
        piece = track["sound"].rsplit("_", 1)[1]
        wanted = levels("club")[piece] - (6 if track["name"].endswith("ghosts") else 0)       # each kit has its own levels
        assert track["level"] == wanted, track["name"]


@pytest.mark.parametrize("style", ("club", "house", "afro_house"))
def test_each_style_s_lines_play_at_its_own_kit_s_levels(style):
    from djai.lean.producer.drum_kits import levels

    for track in gm.groove(style, 1, 9, busy=0.8, seed=2):
        piece = track["sound"].rsplit("_", 1)[1]
        assert track["level"] == levels(style)[piece] - (6 if track["name"].endswith("ghosts") else 0), track["name"]


def alike(a: list, b: list) -> bool:
    """The same hits: the same strengths at places within a hundredth of a sixteenth (a clip writes three decimals)."""
    return len(a) == len(b) and all(x[1] == y[1] and abs(x[0] - y[0]) < 0.01 for x, y in zip(a, b))


def by_beat(play: dict) -> dict:
    """{beat of the clip: what is played in it, as (place in the beat, strength)}; a hit a touch early is its own beat's."""
    said: dict = {}
    for bar, step, velocity, *_ in play["hits"]:
        at = (bar - 1) * 16 + step - 1
        beat = int((at + 0.5) // 4)
        said.setdefault(beat % (4 * play["bars"]), []).append((at - 4 * beat, velocity))
    return {beat: sorted(hits) for beat, hits in said.items()}


@pytest.mark.parametrize("style", ("club", "house", "afro_house", "amapiano", "reggaeton"))
def test_a_groove_says_the_same_on_every_beat_and_changes_only_at_the_end_of_the_fourth_bar(style):
    changed = 0
    for seed in range(8):
        for track in gm.groove(style, 1, 17, busy=0.8, seed=seed):
            play = track["play"][0]
            assert play["bars"] == 4, track["name"]
            said = by_beat(play)
            assert all(alike(said.get(beat, []), said.get(0, [])) for beat in range(15)), (seed, track["name"])
            changed += not alike(said.get(15, []), said.get(0, []))
    assert changed                              # the drummer's own end of a phrase is heard
