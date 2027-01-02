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
    song = SimpleNamespace(rate=RATE, bar=float(BAR), bpm=120.0, report={}, stems={"vocals": vocals})
    groove = Groove(sum(layers.values()), 2, 2, "stems", 0, 2, layers,
                    {"tier": "o", "continuous": True, "entry": {"entry_bar": 2, "pickup_beats": 0.0}})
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


def _left_out(monkeypatch, leak: str, failed: dict) -> tuple[list, str, list]:
    song, groove = _intro(monkeypatch, leak)
    built = []

    def attempt(label, make, shape, song, trace, seed, debug, **kw):
        built.append(label)
        checks = [Check(n, False, -10.0, -20.0, n) for n in failed.get(label, ())]
        return {"label": label, "checks": checks, "score": groove_build.score(checks), "groove": None}

    monkeypatch.setattr(groove_build, "_attempt", attempt)
    monkeypatch.setattr(groove_loop, "free_opening", lambda song, entry, first: (0, 2))
    first = {"label": "first", "checks": [Check("intro_vocal", False, -10.0, -20.0, "voice")], "score": (3, 1, 0.5)}
    trace: list = []
    best, tried = groove_build._leave_out(song, first, [first], groove, trace, 0, None, (False, None))
    return built, best["label"], tried


def test_the_melody_from_voice_free_bars_comes_before_no_melody(monkeypatch):
    assert _left_out(monkeypatch, "other", {})[:2] == (["melody_from_free_bars"], "melody_from_free_bars")


@pytest.mark.parametrize("fault", ["intro_vocal", "intro_level"])
def test_a_melody_that_keeps_the_voice_or_brings_a_fault_gives_way_to_no_melody(monkeypatch, fault):
    built, best, _ = _left_out(monkeypatch, "other", {"melody_from_free_bars": [fault]})
    assert built == ["melody_from_free_bars", "without_melody"] and best == "without_melody"


def test_nothing_changes_when_neither_cures_it(monkeypatch):
    failed = {"melody_from_free_bars": ["intro_vocal"], "without_melody": ["intro_gaps"]}
    assert _left_out(monkeypatch, "other", failed)[1] == "first"


@pytest.mark.parametrize("leak", ["drums", "bass"])
def test_a_voice_in_the_drums_or_bass_changes_nothing(monkeypatch, leak):
    built, best, _ = _left_out(monkeypatch, leak, {})
    assert built == [] and best == "first"


def test_the_layer_is_swapped_in_every_bar_alike(monkeypatch):
    song, groove = _intro(monkeypatch, "other")
    out = groove_build._without_melody(song, groove, None)
    np.testing.assert_allclose(out.audio, out.layers["drums"] + out.layers["bass"], atol=1e-6)
    assert not out.layers["other"].any() and "rest" not in out.layers and not out.report["continuous"]
