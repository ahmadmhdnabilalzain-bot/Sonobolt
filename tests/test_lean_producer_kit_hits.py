"""A kit's hats are made hit by hit; side by side they are the same samples (DJAI-713)."""
import functools
import threading

import numpy as np
import pytest

from djai.lean.producer import sound_registry as reg
from djai.lean.producer import sounds_kits as K

RATE = 44100


def burst(spec, nth, velocity, rate, centred):
    rng = np.random.default_rng(nth % 5)
    t = np.arange(int(0.08 * rate))
    return (rng.standard_normal((len(t), 2)) * np.exp(-t / (0.01 * rate))[:, None] * (0.2 + velocity)).astype(np.float32)


@pytest.mark.parametrize("piece", ["openhat", "hat"])
def test_hats_made_side_by_side_are_the_same_as_one_after_another(monkeypatch, piece):
    monkeypatch.setattr(K, "_take", burst)
    sound = reg.sounds()[f"kit.club_{piece}"]
    events = [reg.Event(0.05 * i, 0.04, 42, 0.5 + 0.1 * (i % 3), i) for i in range(12)]
    used, real = set(), K.M.mono_safe
    monkeypatch.setattr(K.M, "mono_safe", lambda x, rate: used.add(threading.get_ident()) or real(x, rate))
    monkeypatch.setattr(K, "SIDE", 1)
    one = sound.make(events, RATE, sound.values({}))
    assert len(used) == 1
    used.clear()
    monkeypatch.setattr(K, "SIDE", 4)
    four = sound.make(events, RATE, sound.values({}))
    assert len(used) > 1
    assert np.array_equal(one, four)


def shared(spec, nth, velocity, rate, centred):
    """As the real recordings are handed out: the same array for the same take, each time."""
    return _held(nth % 5, velocity)


@functools.cache
def _held(nth, velocity):
    return burst(None, nth, velocity, RATE, False)


def counted(monkeypatch, name):
    calls, real = [], getattr(K.M, name)
    monkeypatch.setattr(K.M, name, lambda *a, **k: calls.append(1) or real(*a, **k))
    return calls


def test_a_recording_s_strike_is_found_once_however_many_hits_play_it(monkeypatch):
    sound = reg.sounds()["kit.club_openhat"]
    events = [reg.Event(0.05 * i, 0.04, 42, 0.7, i) for i in range(12)]
    monkeypatch.setattr(K, "SIDE", 1)
    monkeypatch.setattr(K, "_take", burst)                              # a fresh array each time: nothing to share
    strikes = counted(monkeypatch, "onto_beat")
    alone = sound.make(events, RATE, sound.values({}))
    assert len(strikes) == 24                                           # each hit's two sides
    monkeypatch.setattr(K, "_take", shared)
    strikes.clear()
    together = sound.make(events, RATE, sound.values({}))
    assert len(strikes) == 5                                            # five takes in turn
    assert np.array_equal(alone, together)


def test_two_strengths_of_a_take_are_two_recordings(monkeypatch):
    sound = reg.sounds()["kit.club_hat"]
    events = [reg.Event(0.05 * i, 0.04, 42, (0.9, 0.3)[i % 2], i) for i in range(10)]
    monkeypatch.setattr(K, "SIDE", 1)
    monkeypatch.setattr(K, "_take", burst)
    alone = sound.make(events, RATE, sound.values({}))
    monkeypatch.setattr(K, "_take", shared)
    assert np.array_equal(alone, sound.make(events, RATE, sound.values({})))
