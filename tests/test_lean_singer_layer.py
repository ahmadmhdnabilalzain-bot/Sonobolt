"""A voice no attempt could take out comes in with one layer: that layer is left out (DJAI-479, 481, 665)."""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest

from djai.lean import groove_build, groove_loop
from djai.lean.groove_types import Check, Groove

RATE = 22050
BAR = 2 * RATE
T = np.arange(BAR) / RATE


def _tone(hz: float, level: float = 0.1) -> np.ndarray:
    out = np.sin(2 * np.pi * np.cumsum(hz * 2 ** (0.05 * np.sin(2 * np.pi * 6.0 * T))) / RATE)
    return (np.stack([out * (1.0 + 0.5 * np.sin(2 * np.pi * 1.3 * T)) * level] * 2, axis=1)).astype(np.float32)


DRUMS, BASS, MELODY, VOICE = _tone(90.0), _tone(55.0), _tone(523.0), _tone(247.0)


def _intro(monkeypatch, leak: str, drums=DRUMS):
    """A two-bar own opening whose second bar holds the voice in the layer ``leak``."""
    monkeypatch.setattr(groove_loop, "render_like", lambda x, song, groove: x)
    layers = {name: np.concatenate((x, x)) for name, x in (("drums", drums), ("bass", BASS), ("other", MELODY))}
    layers[leak] = layers[leak] + np.concatenate((0 * VOICE, 0.6 * VOICE))
    vocals = np.concatenate((0 * VOICE, VOICE))
    song = SimpleNamespace(rate=RATE, bar=float(BAR), bpm=120.0, report={}, at=lambda b: int(round(b * BAR)),
                           stems={"vocals": vocals, "other": np.concatenate((MELODY, MELODY))})
    groove = Groove(sum(layers.values()), 2, 2, "stems", 0, 2, layers,
                    {"tier": "o", "continuous": True, "segments": [[0, 2, "lead"]],
                     "entry": {"entry_bar": 2, "pickup_beats": 0.0}})
    return song, groove


@pytest.mark.parametrize("leak", ["other", "drums", "bass"])
def test_the_layer_that_carries_the_voice_is_named(monkeypatch, leak):
    carried = groove_build.carrying_layers(*_intro(monkeypatch, leak))
    assert [k for k, (_, into_intro) in carried.items() if into_intro > groove_build.VOCAL_LIMIT_DB] == [leak]


def test_a_layer_too_faint_to_put_anything_in_the_intro_carries_nothing(monkeypatch):
    """Near silence the share of a layer that moves with the voice says nothing about the intro."""
    faint = (0.0005 * VOICE).astype(np.float32)                 # all of it moves with the voice, 60 dB down
    carried = groove_build.carrying_layers(*_intro(monkeypatch, "other", drums=faint))
    raw, into_intro = carried["drums"]
    assert raw > groove_build.VOCAL_LIMIT_DB > into_intro


def _donor(donors):
    """``groove_loop.donor_bar`` stubbed: the first of ``donors``, else none of 15 bars, and why."""
    def find(song, source, limit_db, seen):
        seen.update(bars=15, chords=11, level=1, voice=3, nearest=None if donors else (-19.7, 37))
        return donors[0] if donors else None
    return find


def _left_out(monkeypatch, leak: str, failed: dict, donors=(1,), remark="", trace=None) -> tuple[list, dict, list]:
    song, groove = _intro(monkeypatch, leak)
    built = []

    def attempt(label, make, shape, song, trace, seed, debug, **kw):
        built.append(label)
        checks = [Check(n, False, -10.0, -20.0, n) for n in failed.get(label, ())]
        return {"label": label, "checks": checks, "score": groove_build.score(checks), "groove": None}

    monkeypatch.setattr(groove_build, "_attempt", attempt)
    monkeypatch.setattr(groove_loop, "donor_bar", _donor(donors))
    monkeypatch.setattr(groove_build, "_ear_says", lambda song, attempt, ear: remark)
    voice = Check("intro_vocal", False, -10.0, -20.0, "voice")
    first = {"label": "first", "checks": [voice], "score": groove_build.score([voice]), "groove": groove, "laid": groove}
    best, tried = groove_build._leave_out(song, first, [first], groove, [] if trace is None else trace, 0, None, (False, None), object())
    return built, best, tried


def test_a_donor_bar_comes_first(monkeypatch):
    built, best, _ = _left_out(monkeypatch, "other", {})
    assert built == ["donor_melody"] and best["label"] == "donor_melody"


@pytest.mark.parametrize("fault", ["intro_vocal", "intro_level"])
def test_without_a_donor_that_cures_it_the_melody_goes(monkeypatch, fault):
    built, best, _ = _left_out(monkeypatch, "other", {"donor_melody": [fault]})
    assert built == ["donor_melody", "without_melody"] and best["label"] == "without_melody"
    assert _left_out(monkeypatch, "other", {}, donors=())[0] == ["without_melody"]


def test_the_ear_is_asked_before_the_melody_goes_and_turns_the_fault_into_a_remark(monkeypatch):
    built, best, _ = _left_out(monkeypatch, "other", {}, donors=(), remark="strings moving with a wordless part")
    assert built == [] and best["label"] == "first" and not groove_build.voice_left_over(best)
    voice = next(c for c in best["checks"] if c.name == "intro_vocal")
    assert voice.passed and voice.why.startswith("Warning:") and "wordless" in voice.why and voice.value == -10.0


@pytest.mark.parametrize("donors, ran", [((), []), ((1,), ["donor_melody"])])
def test_with_the_ear_off_the_melody_stays_and_the_line_reads_as_before(monkeypatch, donors, ran):
    """``_ear_says`` is the real one here: no listener, so nothing is known about what the layer holds."""
    song, groove = _intro(monkeypatch, "other")
    built = []

    def attempt(label, make, shape, song, trace, seed, debug, **kw):
        built.append(label)
        return {"label": label, "checks": [Check("intro_vocal", False, -10.0, -20.0, "voice")], "score": (1,), "groove": None}

    monkeypatch.setattr(groove_build, "_attempt", attempt)
    monkeypatch.setattr(groove_loop, "donor_bar", _donor(donors))
    voice = Check("intro_vocal", False, -10.0, -20.0, "voice")
    first = {"label": "first", "checks": [voice], "score": groove_build.score([voice]), "groove": groove, "laid": groove}
    best, _ = groove_build._leave_out(song, first, [first], groove, [], 0, None, (False, None), None)
    assert built == ran and best is first and best["checks"] == [voice]


@pytest.mark.parametrize("donors, decision, said", [
    ((), "no donor", "intro bar 2 (song bar 2): none of 15 bars: 11 other chords, 1 level over 6 dB apart, 3 with the voice, the nearest -19.7 dB at song bar 38"),
    ((30,), "a donor", "intro bar 2 (song bar 2): song bar 31"),
])
def test_the_trace_says_which_donor_came_or_why_none(monkeypatch, donors, decision, said):
    trace = []
    _left_out(monkeypatch, "other", {}, donors=donors, trace=trace)
    line = next(x for x in trace if x["stage"] == "donor_bar")
    assert (line["decision"], line["reason"]) == (decision, said)


def test_nothing_changes_when_nothing_cures_it(monkeypatch):
    failed = {"donor_melody": ["intro_vocal"], "without_melody": ["intro_gaps"]}
    assert _left_out(monkeypatch, "other", failed)[1]["label"] == "first"


@pytest.mark.parametrize("leak", ["drums", "bass"])
def test_a_voice_in_the_drums_or_bass_changes_nothing(monkeypatch, leak):
    built, best, _ = _left_out(monkeypatch, leak, {}, remark="strings")
    assert built == [] and best["label"] == "first" and groove_build.voice_left_over(best)


def test_the_layer_is_swapped_in_every_bar_alike(monkeypatch):
    song, groove = _intro(monkeypatch, "other")
    out = groove_build._without_melody(song, groove)
    np.testing.assert_allclose(out.audio, out.layers["drums"] + out.layers["bass"], atol=1e-6)
    assert not out.layers["other"].any() and "rest" not in out.layers and not out.report["continuous"]


def test_a_donor_replaces_only_the_failing_bar(monkeypatch):
    song, groove = _intro(monkeypatch, "other")
    donor = (0.5 * MELODY).astype(np.float32)
    out = groove_build._with_donors(song, groove, {1: donor})
    fade = int(0.01 * RATE)
    np.testing.assert_array_equal(out.layers["other"][: BAR - fade], groove.layers["other"][: BAR - fade])
    np.testing.assert_allclose(out.layers["other"][BAR : 2 * BAR], donor, atol=1e-6)
    np.testing.assert_allclose(out.audio, sum(out.layers.values()), atol=1e-6)
