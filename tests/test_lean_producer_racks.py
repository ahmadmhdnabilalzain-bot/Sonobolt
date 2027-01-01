"""The layered racks (DJAI-683): several registered sounds played as one. Level, pitch, velocity, onset and dirt are held
by the yardstick (``test_lean_producer_sound_yardstick``); here is what only a rack has: its layers."""
from __future__ import annotations

import dataclasses

import numpy as np
import pytest
from scipy.signal import butter, sosfiltfilt

from djai.lean.producer import racks, sound_registry, sounds_racks, yardstick
from djai.lean.producer.sound_registry import Event

RATE = 44100
RACKS = sounds_racks.RACKS
NAMES = sorted(RACKS)


def sound(name):
    return sound_registry.sounds()[f"rack.{name}"]


def need(name):
    if not sound(name).ready():
        pytest.skip("its recordings are not here (python -m djai.lean.producer.packs fetch)")
    return RACKS[name], sound(name)


def reference(rack, at=0.25, length=0.8, velocity=0.8):
    return [Event(at, length, yardstick.usual(sound(rack.name)) if rack.kind == "notes" else 0.0, velocity, 0)]


def test_about_two_dozen_racks_of_two_to_four_registered_layers():
    assert len(RACKS) >= 24
    every = sound_registry.sounds()
    for name, rack in RACKS.items():
        s = sound(name)
        assert (s.kind, s.role) == (rack.kind, rack.role) and len(s.words) > 40 and "blend" in s.params, name
        assert 2 <= len(rack.layers) <= 4, name
        for layer in rack.layers:
            under = every[layer.sound]
            assert under.licence in s.licence, (name, layer.sound)
            if rack.kind == "notes":                       # every note the rack offers, its layers can play
                low, high = max(s.low, layer.keys[0]), min(s.high, layer.keys[1])
                assert under.low <= low + 12 * layer.octave and high + 12 * layer.octave <= under.high, (name, layer.sound)
            else:
                assert under.kind == "drum" or layer.note is not None, (name, layer.sound)


def test_a_rack_with_a_missing_recording_is_not_ready(monkeypatch):
    name = next(n for n in NAMES if sound(n).ready())
    layer = RACKS[name].layers[-1].sound
    every = dict(sound_registry.sounds())
    every[layer] = dataclasses.replace(every[layer], ready=lambda: False)
    monkeypatch.setattr(sound_registry, "_SOUNDS", every)
    assert not sound(name).ready()


def test_credits_follow_the_recordings():
    assert "Alexander Holm" in racks.credits(RACKS["air_piano"])
    assert racks.credits(RACKS["log_sub"]) == ""


@pytest.mark.parametrize("name", NAMES)
def test_a_rack_plays_the_same_every_time_and_ends_in_silence(name):
    rack, s = need(name)
    events = reference(rack) + [Event(1.2, 0.3, s.low + 5 if rack.kind == "notes" else 0.0, 1.0, 1)]
    one, two = s.make(events, RATE, s.values()), s.make(events, RATE, s.values())
    assert one.dtype == np.float32 and one.shape[1] == 2 and np.array_equal(one, two) and np.isfinite(one).all()
    assert 0.03 < np.abs(one).max() < 1.5 and np.abs(one[-1]).max() < 1e-4 and np.abs(one[:200]).max() < 1e-3
    assert s.make([], RATE, s.values()).shape[1] == 2


@pytest.mark.parametrize("name", NAMES)
def test_the_layers_strike_together(name):
    """Each layer on its own, as it goes into the rack: where it strikes is within 2 ms of the others. A layer that swells
    by design, or is set late on purpose, is not in the count."""
    rack, s = need(name)
    strikes = []
    for layer, audio in zip(rack.layers, racks.layers(rack, reference(rack), RATE, s.values())):
        if layer.late_ms:
            continue
        heard, attack, slow = yardstick.onsets(np.abs(audio).max(axis=1))
        if rack.kind == "drum" or layer.note is not None:
            attack, slow = yardstick.strikes(audio.mean(axis=1)), False
        if not slow:
            strikes.append(attack)
    assert not strikes or max(strikes) - min(strikes) <= 2.0, np.round(strikes, 1)


@pytest.mark.parametrize("name", NAMES)
def test_only_the_owner_has_the_low_end(name):
    rack, s = need(name)
    low = butter(8, 100, "low", fs=RATE, output="sos")
    events = [Event(0.25, 0.8, s.low if rack.kind == "notes" else 0.0, 0.8, 0)]
    made = racks.layers(rack, events, RATE, s.values())
    under = [float(np.sum(sosfiltfilt(low, a.mean(axis=1)) ** 2)) for a in made]
    whole = [float(np.sum(a.mean(axis=1) ** 2)) for a in made]
    for i, layer in enumerate(rack.layers[1:], 1):
        assert under[i] < 0.05 * under[0] or under[i] < 0.01 * whole[i], (layer.sound, under[i] / (under[0] + 1e-20))


def test_blend_turns_the_other_layers_up_and_down():
    rack, s = need("festival_lead")
    low, high = s.make(reference(rack), RATE, s.values({"blend": -12})), s.make(reference(rack), RATE, s.values({"blend": 6}))
    n = min(len(low), len(high))
    assert np.sum((low[:n] - high[:n]) ** 2.0) > 0.01 * np.sum(high ** 2.0)
