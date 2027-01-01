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
])
def test_what_cannot_be_played_is_refused_in_words(change, said):
    s = copy.deepcopy(GOOD)
    change(s)
    assert any(said in line for line in score.check(s, SONG)), score.check(s, SONG)


def test_pitches_and_patterns():
    assert score.midi("A4") == 69 and score.midi("E4-50") == 63.5 and score.midi("Bb-1") == 10 and score.midi(61.5) == 61.5
    assert score.hits("X..g............|....x...........") == [(0, 0, 1.0), (0, 3, 0.3), (1, 4, 0.8)]


def test_a_sound_that_is_not_ready_is_neither_offered_nor_accepted(monkeypatch):
    registry.register(registry.Sound("lead.gone", "notes", "lead", "not fetched", lambda *a: None, "own synth", ready=lambda: False))
    assert "lead.gone" not in score.manual() and "test.bass" in score.manual()
    s = copy.deepcopy(GOOD)
    s["tracks"][1]["sound"] = "lead.gone"
    assert any("there is no sound 'lead.gone'" in line for line in score.check(s, SONG))


def test_a_name_is_registered_once():
    with pytest.raises(ValueError, match="twice"):
        registry.register(registry.Sound("test.kick", "drum", "kick", "again", lambda *a: None, "own synth"))
