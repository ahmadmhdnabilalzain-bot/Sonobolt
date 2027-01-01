"""The build-up sounds on numbers; skipped where Surge XT is not installed. Numbers are not listening: nobody has heard them."""
from __future__ import annotations

import numpy as np
import pytest

from djai.lean.producer import delivery, sound_registry
from djai.lean.producer import sounds_buildups as B
from djai.lean.producer import surge_door as door
from djai.lean.producer import surge_fx as fx
from djai.lean.producer.sound_registry import Event

RATE = 44100
NAMES = ("riser.pitched", "sweep.down", "swell.strings", "pulse.opening", "drop.sub")
NEEDS = pytest.mark.skipif(not door.ready(), reason="Surge XT is not installed: tools/ops/setup_surge.sh")


def hz(p):
    return 440.0 * 2 ** ((p - 69) / 12)


def play(name, events, **values):
    return sound_registry.sounds()[name].make(events, RATE, values)


def db(x):
    return 20 * np.log10(np.sqrt(np.mean(x.astype(np.float64) ** 2)) + 1e-9)


def test_they_are_fx_sounds_that_need_surge():
    for name in NAMES:
        s = sound_registry.sounds()[name]
        assert (s.role, s.kind, s.needs) == ("fx", "notes", "surge")


@NEEDS
@pytest.mark.parametrize("name, grows", [("riser.pitched", True), ("swell.strings", True), ("sweep.down", False), ("drop.sub", False)])
def test_the_length_of_the_note_is_the_length_of_the_gesture(name, grows):
    for length in (2.0, 4.0):
        y = play(name, [Event(0.5, length, 45 if name == "drop.sub" else 60, 0.8, 0)])
        first, last = (db(y[int((0.5 + length * a) * RATE):int((0.5 + length * (a + 0.2)) * RATE)]) for a in (0.05, 0.75))
        assert (last > first + 8) if grows else (first > last + 4), (length, first, last)
        assert np.abs(y[:int(0.49 * RATE)]).max() < 1e-3 and delivery.clicks(y, RATE) is None and np.abs(y).max() <= 0.97
        after = y[int((0.5 + length + 0.4) * RATE):]          # it stops with its note: only a room rings on
        assert not len(after) or db(after) < db(y[int((0.5 + length * 0.8) * RATE):int((0.5 + length) * RATE)]) - 10
        assert np.array_equal(y, play(name, [Event(0.5, length, 45 if name == "drop.sub" else 60, 0.8, 0)]))


@NEEDS
@pytest.mark.parametrize("name", NAMES)
def test_it_sounds_the_note_it_is_given(name, monkeypatch):
    """A riser on its last part, a sweep and a drop on their first, the others all along: three notes, one voice a stack."""
    for effect in ("chorus", "widen", "reverb", "saturate"):
        monkeypatch.setattr(fx, effect, lambda x, *a, **k: x)
    monkeypatch.setattr(B, "STACK", B._saw(1, 1, 0.0))
    saw = B._saw
    monkeypatch.setattr(B, "_saw", lambda which, voices, detune, volume=1.0, octave=0: saw(which, 1, 0.0, volume, octave))
    length = 4.0
    at = {"riser.pitched": (0.935, 0.995), "sweep.down": (0.005, 0.075), "drop.sub": (0.005, 0.075)}.get(name, (0.5, 0.9))
    for p in (45.0, 50.5, 55.0) if name == "drop.sub" else (57.0, 62.5, 69.0):
        y = play(name, [Event(0.0, length, p, 0.8, 0)], noise=0.0, pulses=1.0)
        cut = y[int(at[0] * length * RATE):int(at[1] * length * RATE)].mean(axis=1)
        n = 1 << 19
        power = np.abs(np.fft.rfft(cut * np.hanning(len(cut)), n)) ** 2
        f = np.fft.rfftfreq(n, 1 / RATE)
        near = (f > 30) & (f < hz(p) * 2 ** (1 / 24))          # the lowest line: nothing under the note, and the note there
        peak = f[near][np.argmax(power[near])]
        assert abs(1200 * np.log2(peak / hz(p))) < (12 if length * (at[1] - at[0]) < 0.5 else 4), (p, peak)


@NEEDS
def test_a_pulse_pulses_and_a_chord_is_one_gesture():
    chord = [Event(0.0, 4.0, p, 0.8, i) for i, p in enumerate((57, 60, 64))]
    y = play("pulse.opening", chord, pulses=4.0)
    on, off = (db(y[int((2.0 + a) * RATE):int((2.0 + a + 0.05) * RATE)]) for a in (0.03, 0.18))
    assert on > off + 5
    assert play("swell.strings", []).shape == (0, 2)
    two = play("swell.strings", [Event(0.0, 1.0, 60, 0.8, 0), Event(2.0, 1.0, 64, 0.8, 1)])
    assert db(two[int(0.7 * RATE):int(0.9 * RATE)]) > db(two[int(1.7 * RATE):int(1.95 * RATE)]) + 8
