"""The engineer's manual is tied to the knowledge pool and to the studio's tools both ways, and the reference desk says in
words what lies outside the human remixes."""
import types

import numpy as np
import pytest

from djai.lean import knowledge
from djai.lean.producer import checks, devices, mix, reference, score, sound_registry, standards, working_order

RATE = 44_100
MIXING = {"muddy", "harsh", "bass_clash", "mono_bass", "loudness", "true_peak", "effect_too_loud"}
MEASURES = {"thirds", "parts", "width", "peaks", "under_45", "voice_level", "singer_level"}      # what reference.py tells apart


def _mixing_entries():
    """The pool's entries on mixing or mastering: every studio-craft entry, and the remixer's that treat a mix fault."""
    return {e.id for e in knowledge.pool()
            if knowledge.PRODUCER in e.stages and (e.id.startswith("production.") or MIXING & set(e.symptoms))}


def test_every_mixing_entry_leads_to_a_stage_a_tool_and_a_check():
    links = mix.manual()["links"]
    assert _mixing_entries() - set(links) == set(), "entries that lead nowhere"
    assert set(links) - {e.id for e in knowledge.pool()} == set(), "links to entries the pool does not have"
    stages = {s["id"] for s in mix.stages()}
    for name, link in links.items():
        assert link["stage"] in stages and link["tools"] and link["checks"], name


def test_every_tool_exists():
    families = {n.split(".")[0] for n in sound_registry.sounds()}
    fields = set(score.KEYS["a track"].split()) | {"buses", "master", "chops", "hits", "notes", "pattern", "take", "tune"}
    for name, link in mix.manual()["links"].items():
        for tool in link["tools"]:
            kind, _, what = tool.partition(":")
            good = {"device": what in devices.KINDS, "score": what in fields, "sound": what in families,
                    "desk": what in ("voice", "balance", "room", "master"), "reference": not what, "ask": not what}
            assert good.get(kind), f"{name}: no tool {tool}"


def test_every_check_exists():
    for name, link in mix.manual()["links"].items():
        for check in link["checks"]:
            known = check in checks.NAMES or check == "not measured" or check.removeprefix("ref:") in MEASURES
            assert known or check.removeprefix("std:") in _standards(), f"{name}: no check {check}"


def test_no_device_and_no_check_is_without_an_entry():
    links = mix.manual()["links"].values()
    assert set(devices.KINDS) - {t.removeprefix("device:") for link in links for t in link["tools"]} == set()
    assert set(checks.NAMES) - {c for link in links for c in link["checks"]} == set()


def _standards():
    return {"tone"} | {r["id"] for r in standards.table()["standard"]}


def test_no_standard_is_without_an_entry():
    assert _standards() - {c.removeprefix("std:") for link in mix.manual()["links"].values() for c in link["checks"]} == set()


def test_the_stages_cover_the_owners_mixing_steps():
    numbers = {n for s in mix.stages() for n in s["fifty"]}
    assert {12, 13, 17, 18, 27, 36, 37, 38, *range(41, 51)} <= numbers
    assert numbers <= {row.number for row in working_order.steps()}


def test_every_trouble_word_names_causes_entries_and_moves():
    assert {"muddy", "harsh", "thin", "small", "the drop is weaker than the break", "the voice is buried"} <= set(mix.words())
    for t in mix.manual()["trouble"]:
        for c in t["causes"]:
            assert c["move"] and c["measure"] and c["entries"]
            assert set(c["entries"]) <= set(mix.manual()["links"]), t["word"]
            for m in c["measure"].split("; "):
                assert m.split()[0] in checks.NAMES or m.startswith("ref:") or m == "not measured", m
    assert "proved by" in mix.trouble("Muddy")
    assert "the words are" in mix.trouble("purple")
    assert "production.voice-highpass" in mix.stage("cleanup") and "no stage" in mix.stage("nothing")


# ------------------------------------------------------------------------------------------------ the reference desk
def _tone(hz, level, seconds=8.0):
    t = np.arange(int(seconds * RATE)) / RATE
    x = (level * np.sin(2 * np.pi * hz * t)).astype(np.float32)
    return np.stack((x, x), axis=1)


def _noise(level, seed, seconds=8.0, wide=False):
    rng = np.random.default_rng(seed)
    x = (level * rng.standard_normal((int(seconds * RATE), 2 if wide else 1))).astype(np.float32)
    return x if wide else np.repeat(x, 2, axis=1)


def _rendered(tracks, quiet_verse=1.0):
    """Two passages of four seconds: a drop, then a verse at ``quiet_verse`` of its level."""
    gain = np.ones((8 * RATE, 1), np.float32)
    gain[4 * RATE:] = quiet_verse
    stems = {name: x * gain for name, (role, x) in tracks.items()}
    rows = {name: {"role": role} for name, (role, _) in tracks.items()}
    return types.SimpleNamespace(rate=RATE, mix=sum(stems.values()), tracks=stems, report={"tracks": rows},
                                 at=lambda bar: int((bar - 1) * RATE))


SCORE = {"sections": [{"name": "drop 1", "kind": "drop", "from": 1, "to": 5}, {"name": "verse 1", "kind": "verse", "from": 5, "to": 9}]}


def _tracks(voice=0.1):
    return {"kick": ("kick", _tone(56, 0.5)), "bass": ("bass", _tone(112, 0.25)), "hats": ("hats", _noise(0.03, 1, wide=True)),
            "voice": ("voice", _tone(1000, voice))}


def test_passages_and_parts():
    got = reference.measure(SCORE, _rendered(_tracks()))
    assert [(p["kind"], p["section"]) for p in got] == [("drop", "drop 1"), ("beat under the singer", "verse 1")]
    for p in got:
        assert set(p["parts"]) == {"mix", "vocals", "drums", "bass"}, "a silent part is left out"
    assert got[0]["parts"]["mix"]["level_db"] == 0.0 and abs(got[1]["parts"]["mix"]["level_db"]) < 0.2
    assert len(got[0]["parts"]["mix"]["thirds_db"]) == len(reference.human()["centres"])
    assert got[0]["parts"]["bass"]["side_db"]["under_120"] < -40, "a mono bass"


def test_it_says_what_differs_and_the_move():
    said = "\n".join(reference.compare(SCORE, _rendered(_tracks(voice=0.01), quiet_verse=0.4))["said"])
    assert "vocals: level" in said and "raise the vocals" in said
    assert "under the drop" in said and "verse 1" in said
    text = reference.report(SCORE, _rendered(_tracks()))
    assert "Measured, not heard" in text
    assert "nothing to compare" in reference.report({"sections": []}, _rendered(_tracks()))


def test_the_human_figures_are_two_remixes_a_passage():
    told = reference.human()
    for kind in (reference.DROP, reference.SINGER):
        assert {k: len(v) for k, v in told[kind].items()} == dict.fromkeys(("mix", *reference.PARTS), 2), kind
        # a mix's third octaves add up to about its whole power: the same definition as ours
        for figures in told[kind]["mix"]:
            assert -3 < reference.region(figures["thirds_db"], told["centres"], 40, 12800) < 1


@pytest.mark.parametrize("hz", [60, 1000, 8000])
def test_a_tone_lands_in_its_third(hz):
    x = _tone(hz, 0.5, 2.0)
    thirds = reference.figures(x, float(np.mean(x ** 2)), RATE)["thirds_db"]
    centres = reference.human()["centres"]
    best = int(np.argmax(thirds))
    assert abs(np.log2(centres[best] / hz)) <= 1 / 6 and abs(thirds[best]) < 0.5


def test_leakage_of_the_splitter_is_not_asked_of_our_parts():
    tracks = _tracks() | {"pad": ("chords", _tone(900, 0.2))}
    said = reference.compare(SCORE, _rendered(tracks))["said"]
    assert not [s for s in said if ", other: 50 to 100 Hz" in s or ", other: 126 to 200 Hz" in s]
    assert not [s for s in said if (", bass: side" in s or ", vocals: side" in s)]
    assert any("the one remix with it" in s for s in said if "drop 1 (drop), vocals" in s), "one remix has no voice in its drop"
