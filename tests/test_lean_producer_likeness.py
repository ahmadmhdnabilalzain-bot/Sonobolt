"""The likeness check (what the audio tagger hears) with a stand-in tagger: no weights, no recordings."""
from __future__ import annotations

import numpy as np
import pytest

from djai.lean.producer import likeness as L
from djai.lean.producer import sound_registry
from djai.lean.producer.sound_registry import Event, Sound

RATE = L.RATE
LABELS = sorted({c for f in L.FAMILIES.values() for c in f.classes} | set(L.STYLE_CLASSES))


def stand_in(score_of=lambda x: {}):
    """A tagger that keeps what it was given and answers with ``score_of(x)``, ``{class: score}``."""
    def tag(x):
        tag.got.append(x.copy())
        scores = np.full(len(LABELS), 0.001)
        for name, value in score_of(x).items():
            scores[LABELS.index(name)] = value
        return scores, np.array([np.mean(x ** 2), np.mean(np.abs(np.diff(x)))])
    tag.labels, tag.got = LABELS, []
    return tag


def test_every_clip_is_brought_to_one_level_with_a_floor_under_it():
    tag = stand_in()
    x = np.zeros((int(1.5 * RATE), 2), np.float32)
    x[:2000] = 0.001          # a quiet click, then digital silence
    L.hear(x, RATE, tag)
    (y,) = tag.got
    assert len(y) == int(1.5 * L.TAGGER_RATE) and np.abs(y).max() <= 1.0
    quiet = y[L.TAGGER_RATE:]
    assert 20 * np.log10(np.sqrt(np.mean(quiet ** 2))) == pytest.approx(L.LEVEL_DB + L.NOISE_DB, abs=1.0)
    L.hear(x, RATE, tag)
    assert np.array_equal(tag.got[0], tag.got[1])          # the floor is seeded


def test_a_long_clip_is_heard_in_windows_and_silence_is_refused():
    tag = stand_in()
    L.hear(0.1 * np.ones(25 * L.TAGGER_RATE, np.float32), L.TAGGER_RATE, tag)
    assert [len(y) / L.TAGGER_RATE for y in tag.got] == [10, 10, 5]
    tag.got.clear()
    L.hear(0.1 * np.ones(21 * L.TAGGER_RATE, np.float32), L.TAGGER_RATE, tag)          # a last second says little
    assert len(tag.got) == 2
    L.hear(np.full(100, 0.1, np.float32), L.TAGGER_RATE, tag)
    assert len(tag.got[-1]) == L.TAGGER_RATE          # at least a second
    with pytest.raises(ValueError):
        L.hear(np.zeros(RATE, np.float32), RATE, tag)


@pytest.mark.parametrize("made,recorded,control,said", [
    (0.4, 0.5, 0.01, "heard"), (0.1, 0.5, 0.01, "partly"), (0.02, 0.5, 0.01, "no"), (0.4, 0.04, 0.001, "cannot tell"),
    (0.4, 0.5, 0.2, "cannot tell"), (0.3, None, 0.05, "heard"), (0.03, None, 0.001, "no"), (0.3, None, 0.2, "no")])
def test_the_verdict(made, recorded, control, said):
    assert L.verdict(made, recorded, control) == said


def test_the_made_melody_sounds_and_the_obvious_ones_have_a_family():
    mine = [n for n, s in sound_registry.sounds().items() if s.make.__module__.endswith("sounds_synth")]
    assert mine and all(L.family_of(n) in L.FAMILIES for n in mine)
    for name, family in (("kick.punch", "kick"), ("bass.slap", "bass"), ("bass.reese", "synth"), ("synth.pluck_bright", "zither"),
                         ("synth.pluck_wood", "plucked"), ("synth.pipe_airy", "flute"), ("lead.pluck", "synth"), ("keys.organ", "organ")):
        assert L.family_of(name) == family, name
    assert L.family_of("hit.kick_deep") is None          # a recording is a yardstick, not judged


def _sound(name, low=0.0, high=127.0, role="lead", kind="notes", ready=True, value=0.1):
    def make(events, rate, values):
        end = int(max(e.start + e.length for e in events) * rate) + 1
        return np.full((end, 2), value, np.float32)
    return Sound(name, kind, role, "a stand-in", make, "own synth" if name.startswith("string.") else "a recording", low=low, high=high,
                 ready=lambda: ready)


@pytest.mark.parametrize("family", sorted(L.FAMILIES))
def test_the_phrases_lie_in_the_range_and_are_the_same_for_the_whole_family(family):
    sound = _sound("x.y", 48, 84, "chords" if family in ("organ", "piano") else "lead")
    got = L.phrases(family, sound)
    assert got and all(isinstance(e, Event) and e.length > 0 for p in got for e in p)
    if family not in L.DRUMS and family != "bass":
        assert all(sound.low <= e.pitch <= sound.high for p in got for e in p)
    assert got == L.phrases(family, sound)


def test_a_made_sound_is_judged_against_recordings_and_controls(monkeypatch):
    stub = {"synth.pluck_wood": _sound("synth.pluck_wood", value=0.5), "guitar.nylon": _sound("guitar.nylon", value=0.5),
            "guitar.steel": _sound("guitar.steel", value=0.5), "wind.flute": _sound("wind.flute"), "organ.pipe": _sound("organ.pipe"),
            "strings.section": _sound("strings.section"), "string.guitar": _sound("string.guitar", value=0.2)}
    monkeypatch.setattr(sound_registry, "sounds", lambda: stub)
    # the stand-in hears a guitar in the clips that were played at 0.5, told apart by how loud their floor came out
    marks = {}

    def play(sound, events):
        y = sound.make(events, RATE, {})
        marks[sound.name] = float(y[0, 0])
        y[::2] *= -1 if sound.name in ("synth.pluck_wood", "guitar.nylon", "guitar.steel") else 1          # "brightness"
        return y

    tag = stand_in(lambda x: {"Guitar": 0.6} if np.mean(np.abs(np.diff(x))) > 0.01 else {"Guitar": 0.004})
    got = L.judge(["synth.pluck_wood", "string.guitar"], tag, play)
    assert got["synth.pluck_wood"]["verdict"] == "heard" and got["synth.pluck_wood"]["recorded"] == 0.6
    assert got["synth.pluck_wood"]["control"] == 0.004 and got["synth.pluck_wood"]["near"] >= 0
    assert got["string.guitar"]["verdict"] == "no" and set(got["string.guitar"]["controls_by"]) == {"wind.flute", "organ.pipe", "strings.section"}
    stub["guitar.nylon"] = stub["guitar.steel"] = _sound("guitar.nylon", ready=False)
    assert L.judge(["synth.pluck_wood"], tag, play)["synth.pluck_wood"]["verdict"].startswith("not measured")


def test_a_remix_is_tagged_as_a_whole_and_by_section():
    score = {"bpm": 120, "sections": [{"name": "intro", "from": 1, "to": 3}, {"name": "drop", "from": 3, "to": 5}]}
    assert L.sections_of(score) == [("intro", 0.0, 4.0), ("drop", 4.0, 8.0)]
    audio = np.zeros((8 * RATE, 2), np.float32)
    audio[4 * RATE:] = 0.3
    audio[:4 * RATE] = 0.3 * np.random.default_rng(0).standard_normal((4 * RATE, 2)).astype(np.float32)
    got = L.remix_tags(audio, RATE, stand_in(lambda x: {"House music": 0.7} if np.mean(np.abs(np.diff(x))) < 0.01 else {}), L.sections_of(score))
    assert [s["name"] for s in got["sections"]] == ["intro", "drop"]
    assert got["sections"][1]["style"]["House music"] == 0.7 and got["sections"][0]["style"]["House music"] < 0.01
    assert got["whole"]["top"] and "Dance music" in got["whole"]["style"]
