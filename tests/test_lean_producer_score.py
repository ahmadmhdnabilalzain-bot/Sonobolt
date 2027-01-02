"""The producer's score: what can be played is let through, what cannot is refused in words (DJAI-683)."""
import copy

import numpy as np
import pytest

from djai.lean.producer import score, sound_registry as registry

GOOD = {
    "style": "house", "bpm": 124, "bars": 32, "key": "A minor",
    "sections": [{"name": "in", "kind": "intro", "from": 1, "to": 17, "energy": 0.3}, {"name": "drop", "kind": "drop", "from": 17, "to": 33, "energy": 1.0}],
    "chops": {"ah": {"part": "voice", "from": 5.25, "beats": 1}},
    "tracks": [
        {"name": "kick", "sound": "test.kick", "play": [{"pattern": "X...x...x...x...", "from": 17, "to": 33}]},
        {"name": "bass", "sound": "test.bass", "duck": {"by": "kick", "depth_db": 9, "beats": 0.5},
         "play": [{"notes": [[1, 3, 2, "A1", 0.9], [2, 1.5, 4, "E2-50"]], "bars": 2, "from": 17, "to": 33}]},
        {"name": "cut", "sound": "chop.ah", "play": [{"pattern": "..x.............", "from": 17, "to": 33}]},
        {"name": "voice", "part": "voice", "play": [{"take": [9, 17], "at": 17}], "moves": {"highpass": [[1, 30], [16, 800, "slow"]]}}],
    "fx": [{"kind": "riser", "from": 13, "to": 17}, {"kind": "impact", "at": 17}], "master": {"lufs": -9}}
SONG = {"bars": 80, "parts": ["voice", "music"], "tunes": ["hook"]}


@pytest.fixture(autouse=True)
def two_sounds(monkeypatch):
    def silent(events, rate, values):
        return np.zeros((rate, 2), np.float32)
    made = {s.name: s for s in (registry.Sound("test.kick", "drum", "kick", "a kick", silent, "own synth"),
                                registry.Sound("test.bass", "notes", "bass", "a bass", silent, "own synth", 24, 60, {"drive": registry.Param(0, 1, 0.3)}))}
    monkeypatch.setattr(registry, "_SOUNDS", made)
    monkeypatch.setattr(registry, "_found", True)
    monkeypatch.setattr(score, "_strip_problems", lambda strip: ["no drive that high"] if any(d.get("drive", 0) > 1 for d in strip) else [])


def test_what_a_studio_can_do_is_let_through():
    """Triplets and thirty-seconds, single hits off the grid and repitched, one hat cutting the other, a shaped duck on the lows
    alone, the song's own timing, strips, buses and the booth's effects."""
    s = copy.deepcopy(GOOD)
    s["tracks"][0].update(choke="low", groove=0.5, strip=[{"kind": "saturation", "drive": 0.3}], why="one kick all through")
    s["tracks"][0]["play"] += [{"pattern": "x" * 24 + "|" + "x" * 32 + "|" + "x" * 12, "from": 1, "to": 9},
                               {"hits": [[1, 15.5, 0.6], [2, 16.75, 1, -12]], "bars": 2, "from": 9, "to": 17}]
    s["tracks"][1]["duck"].update(curve="soft", below=150)
    s["tracks"][3]["fx"] = [{"kind": "delay.dub", "at": 20, "beats": 4}]
    s["buses"] = {"drums": {"tracks": ["kick", "cut"], "strip": [], "level": -1}}
    assert score.check(s, SONG) == []


def test_a_good_score_has_nothing_wrong():
    assert score.check(GOOD, SONG) == []


@pytest.mark.parametrize("change, said", [
    (lambda s: s.update(bars=5), "bars is a whole number"),
    (lambda s: s.update(bpm=300), "bpm is"),
    (lambda s: s["sections"][1].update({"from": 18}), "the one before ends at 17"),
    (lambda s: s["sections"].pop(), "the sections end at bar 17"),
    (lambda s: s["tracks"][0].update(sound="kick.none"), "there is no sound"),
    (lambda s: s["tracks"][0]["play"][0].update(pattern="x..."), "16 characters"),
    (lambda s: s["tracks"][0]["play"][0].update(to=40), "does not lie in bars"),
    (lambda s: s["tracks"][1]["play"][0]["notes"].append([1, 1, 1, "H2"]), "is no pitch"),
    (lambda s: s["tracks"][1]["play"][0]["notes"].append([1, 1, 1, "C6"]), "plays MIDI 24 to 60"),
    (lambda s: s["tracks"][1]["play"].append({"pattern": "x" * 16, "from": 1, "to": 2}), "plays notes, not a pattern"),
    (lambda s: s["tracks"][1]["play"].append({"tune": "verse", "from": 1, "to": 2}), "has no tune"),
    (lambda s: s["tracks"][1]["duck"].update(by="bass"), "another track's name"),
    (lambda s: s["tracks"][1].update(values={"drive": 3}), "no parameter 'drive', or 3 is outside"),
    (lambda s: s["tracks"][3]["play"][0].update(at=30), "runs past the end"),
    (lambda s: s["tracks"][3]["play"][0].update(take=[75, 90]), "the song has 80 bars"),
    (lambda s: s["tracks"][3].update(part="bass"), "no part 'bass'"),
    (lambda s: s["tracks"][3]["moves"].update(level=[[9, 0], [4, 0]]), "go back in time"),
    (lambda s: s["tracks"][2].update(name="kick"), "a name of its own"),
    (lambda s: s["fx"].append({"kind": "siren", "at": 3}), "fx kind 'siren'"),
    (lambda s: s.update(tempo=120), "the score has no 'tempo'"),
    (lambda s: s["tracks"][0].update(volume=3), "a track has no 'volume'"),
    (lambda s: s["tracks"][3]["play"][0].update(speed=2), "a take has no 'speed'"),
    (lambda s: s["tracks"][0]["play"][0].update(pattern="x" * 20), "16 characters, or 12, 24 or 32"),
    (lambda s: s["tracks"][0]["play"].append({"hits": [[3, 1, 0.5]], "bars": 2, "from": 1, "to": 5}), "hit [3, 1, 0.5]"),
    (lambda s: s["tracks"][0]["play"].append({"hits": [[1, 1, 0.5, 40]], "bars": 1, "from": 1, "to": 5}), "hit [1, 1, 0.5, 40]"),
    (lambda s: s["tracks"][1]["play"].append({"hits": [[1, 1, 0.5]], "bars": 1, "from": 1, "to": 5}), "plays notes, not a pattern or hits"),
    (lambda s: s["tracks"][1]["duck"].update(curve="wobble"), "duck curve is one of"),
    (lambda s: s["tracks"][1]["duck"].update(below=5000), "duck below is"),
    (lambda s: s["tracks"][0].update(groove=2), "groove is 0 to 1"),
    (lambda s: s["tracks"][0].update(choke=""), "choke is the name of a group"),
    (lambda s: s["tracks"][3].update(fx=[{"kind": "nonsense", "at": 17, "beats": 4}]), "fx: kind is one of"),
    (lambda s: s["tracks"][0].update(strip=[{"kind": "saturation", "drive": 9}]), "strip: no drive that high"),
    (lambda s: s["tracks"][0].update(strip={"drive": 1}), "strip is a list of devices"),
    (lambda s: s.update(buses={"drums": {"tracks": ["kick", "snare"]}}), "bus 'drums': there is no track 'snare'"),
    (lambda s: s.update(buses={"a": {"tracks": ["kick"]}, "b": {"tracks": ["kick"]}}), "'kick' is in the bus 'a' already"),
])
def test_what_cannot_be_played_is_refused_in_words(change, said):
    s = copy.deepcopy(GOOD)
    change(s)
    assert any(said in line for line in score.check(s, SONG)), score.check(s, SONG)


def test_pitches_and_patterns():
    assert score.midi("A4") == 69 and score.midi("E4-50") == 63.5 and score.midi("Bb-1") == 10 and score.midi(61.5) == 61.5
    assert score.hits("X..g............|....x...........") == [(0, 0, 1.0), (0, 3, 0.3), (1, 4, 0.8)]
    assert score.hits("x..x........") == [(0, 0, 0.8), (0, 4, 0.8)]                                       # triplets: 12 to the bar
    assert score.hits("." * 31 + "x") == [(0, 15.5, 0.8)]                                                 # thirty-seconds


def test_a_sound_that_is_not_ready_is_neither_offered_nor_accepted(monkeypatch):
    registry.register(registry.Sound("lead.gone", "notes", "lead", "not fetched", lambda *a: None, "own synth", ready=lambda: False))
    assert "lead.gone" not in score.manual() and "test.bass" in score.manual()
    s = copy.deepcopy(GOOD)
    s["tracks"][1]["sound"] = "lead.gone"
    assert any("there is no sound 'lead.gone'" in line for line in score.check(s, SONG))


def test_a_name_is_registered_once():
    with pytest.raises(ValueError, match="twice"):
        registry.register(registry.Sound("test.kick", "drum", "kick", "again", lambda *a: None, "own synth"))


@pytest.mark.parametrize("ms", [-30, -7.5, 0, 12, 30])
def test_a_track_may_be_nudged_a_few_milliseconds(ms):
    s = copy.deepcopy(GOOD)
    s["tracks"][0]["nudge_ms"] = ms
    assert score.check(s, SONG) == []


@pytest.mark.parametrize("ms", [-31, 30.5, "5", True, None, float("nan")])
def test_a_nudge_beyond_thirty_milliseconds_is_refused(ms):
    s = copy.deepcopy(GOOD)
    s["tracks"][0]["nudge_ms"] = ms
    assert any("nudge_ms is -30 to 30" in line for line in score.check(s, SONG))
