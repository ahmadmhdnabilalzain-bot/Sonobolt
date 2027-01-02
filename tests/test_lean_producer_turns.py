"""Turns: every border between two sections gets a small, fitting mark, never the same twice in a row and never over a sung
word; a check names the borders that have none."""
import dataclasses
import json

import pytest

from djai.lean.producer import agent, buildups, score, sound_registry, turns

SECTIONS = [{"name": n, "kind": k, "from": a, "to": b} for n, k, a, b in (
    ("intro", "intro", 1, 9), ("verse", "verse", 9, 25), ("pre", "pre", 25, 33), ("chorus", "chorus", 33, 49), ("build", "build", 49, 57),
    ("drop", "drop", 57, 73), ("break", "break", 73, 81), ("verse 2", "verse", 81, 97), ("chorus 2", "chorus", 97, 113),
    ("outro", "outro", 113, 121))]
SUNG = [[9.25, 15.0], [17.0, 24.9], [33.0, 40.0], [82.0, 96.75], [97.0, 104.0]]


def sounding(made, turn):
    """The bars over which a turn's own sound is heard."""
    at = turn["at"]
    return {"fill": (at - turn.get("beats", 2) / 4, at), "reverse_hit": (at - 1, at), "sweep_down": (at, at + 1)}.get(turn["means"])


def test_every_border_gets_one_and_the_build_keeps_its_own():
    made = turns.turns(SECTIONS, SUNG)
    assert [t["at"] for t in made["turns"]] == [s["from"] for s in SECTIONS[1:]]
    by_at = {t["at"]: t for t in made["turns"]}
    assert by_at[57]["means"] == "build"                                       # from a build into its drop: nothing added
    assert (by_at[33]["way"], by_at[73]["way"], by_at[81]["way"]) == ("up", "out", "up")
    assert by_at[113]["way"] == "down"
    assert all(t["means"] in turns.MEANS for t in made["turns"] if t["means"] != "build")


@pytest.mark.parametrize("seed", range(6))
def test_never_the_same_twice_in_a_row_and_never_over_a_sung_word(seed):
    made = turns.turns(SECTIONS, SUNG, seed=seed)
    means = [t["means"] for t in made["turns"]]
    assert all(a != b for a, b in zip(means, means[1:]))
    for turn in made["turns"]:
        if heard := sounding(made, turn):
            assert not any(a < heard[1] and b > heard[0] for a, b in SUNG), turn
        if turn["means"] == "echo_word":
            end = max(b for a, b in SUNG if b <= turn["at"] + 1e-6)
            assert turn["at"] - end <= 1 and not any(a < turn["at"] + 0.5 and b > turn["at"] for a, b in SUNG)


def test_it_can_be_played_with_the_voice_left_in_the_empty_beat(monkeypatch):
    # as on a machine that has its packs: what is asked here is whether the score's form is right, not what is fetched
    here = {n: dataclasses.replace(s, ready=lambda: True) for n, s in sound_registry.sounds().items()}
    monkeypatch.setattr(sound_registry, "sounds", lambda: here)
    made = turns.turns(SECTIONS, SUNG, voice_tracks=["voice"])
    voice = {"name": "voice", "part": "voice", "play": [{"take": [1, 113], "at": 1}]}
    if made["voice_fx"]:
        voice["fx"] = made["voice_fx"]
    whole = {"bpm": 124, "bars": 120, "key": "A minor", "sections": [{**s, "energy": 0.5} for s in SECTIONS],
             "tracks": [voice, *made["tracks"]], "fx": made["fx"]}
    assert score.check(whole, {"bars": 130, "parts": ["voice"], "tunes": []}) == []
    assert all(f.get("but") == ["voice"] for f in made["fx"] if f["kind"] == "silence")
    assert turns.bare_borders({**whole, "tracks": whole["tracks"], "fx": made["fx"] + [{"kind": "riser", "from": 49, "to": 57}]}) == []


def test_the_check_names_the_borders_that_have_nothing():
    bare = {"sections": SECTIONS[:3], "tracks": [{"name": "kick", "play": [{"pattern": "X...", "from": 1, "to": 33}]}],
            "fx": [{"kind": "crash", "at": 25}]}
    said = turns.bare_borders(bare)
    assert len(said) == 1 and "bar 9" in said[0] and "intro" in said[0] and "verse" in said[0]
    early = {**bare, "tracks": [{"name": "kick", "play": [{"pattern": "X...", "from": 1, "to": 8.75}]}]}
    assert turns.bare_borders(early) == []                                     # the beat leaving a beat early is a turn
    built = buildups.build("toms", 1, 8)
    assert turns.bare_borders({"sections": SECTIONS[:2], "tracks": built["tracks"], "fx": built["fx"]}) == []


def test_the_producer_asks_with_one_tool():
    said = agent.look(None, [{"tool": "section_turns", "args": {"sections": SECTIONS, "sung": SUNG, "style": "afro_house"}}])
    assert "TOOL section_turns" in said and "cut off" not in said, len(said)
    got = json.loads(said.split("\n", 1)[1])
    assert len(got["turns"]) == len(SECTIONS) - 1 and got["tracks"] is not None


def test_fewer_than_two_sections_have_no_border():
    assert turns.turns(SECTIONS[:1])["turns"] == []
    assert turns.bare_borders({"sections": SECTIONS[:1], "tracks": []}) == []


def test_long_singing_breathes_and_a_long_drop_turns_half_way():
    made = turns.turns(SECTIONS + [{"name": "long", "kind": "verse", "from": 121, "to": 193}],
                       [[121.0, 192.0]])
    assert made["bass_out"] == [64, 152, 184]                # the drop of 16 at its 8th bar, the long verse every 32 bars
    points = made["bass_highpass"]
    assert points == [p for bar in (64, 152, 184) for p in ([bar, 20], [bar, 250, "hold"], [bar + 1, 20, "hold"])]
    voice = {"name": "bass", "sound": "bass.sub", "moves": {"highpass": points},
             "play": [{"notes": [[1, 1, 16, "A1"]], "bars": 1, "from": 1, "to": 193}]}
    whole = {"bpm": 124, "bars": 192, "key": "A minor", "tracks": [voice],
             "sections": [{"name": "all", "kind": "verse", "from": 1, "to": 193, "energy": 0.5}]}
    assert score.check(whole) == []
    assert turns.turns(SECTIONS, SUNG)["bass_out"] == [64]    # no sung stretch here is 32 bars long
