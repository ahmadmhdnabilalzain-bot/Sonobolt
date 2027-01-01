"""The sounds on Surge XT, on numbers; skipped where it is not installed (``tools/ops/setup_surge.sh``). Numbers are not
listening: nobody has heard these sounds."""
from __future__ import annotations

import numpy as np
import pytest
from scipy.signal import butter, lfilter, sosfilt

from djai.lean.loudness import k_filters
from djai.lean.producer import delivery, sound_registry, tunes
from djai.lean.producer import sounds_surge
from djai.lean.producer import surge_door as door
from djai.lean.producer import surge_fx as fx
from djai.lean.producer.sound_registry import Event

RATE = 44100
NAMES = ("lead.club", "pluck.pop", "chords.wide", "lead.khaleeji", "strings.khaleeji", "bell.dark", "pad.atmos", "pluck.sharp_string")
NEEDS = pytest.mark.skipif(not door.ready(), reason="Surge XT is not installed: tools/ops/setup_surge.sh")


def hz(p):
    return 440.0 * 2 ** ((p - 69) / 12)


def play(name, events):
    return sound_registry.sounds()[name].make(events, RATE, {})


def loudness(y):
    x = y.astype(np.float64)
    for b, a, g in k_filters(RATE):
        x = lfilter(b, a, x, axis=0) * g
    return 10 * np.log10(np.mean(np.sum(x ** 2, axis=1)) + 1e-12)


def test_they_are_registered_and_left_out_without_surge(monkeypatch, tmp_path):
    every = sound_registry.sounds()
    monkeypatch.setenv(door.ENV, str(tmp_path))
    for name in NAMES:
        assert every[name].licence == "own synth" and not every[name].ready()


@NEEDS
@pytest.mark.parametrize("name", NAMES)
def test_even_across_the_range_and_mono_safe(name):
    sound = sound_registry.sounds()[name]
    levels = []
    for p in range(int(sound.low) + 2, int(sound.high), 9):
        y = play(name, [Event(0.0, 0.6, p, 0.8, 0)])
        levels.append(loudness(y[:int(0.4 * RATE)]))
        mid, side = y.mean(axis=1), (y[:, 0] - y[:, 1]) / 2
        assert 10 * np.log10(np.mean(mid ** 2) / np.mean(y ** 2)) > -3.5, p          # what a mono sum loses
        low = butter(6, 120, "low", fs=RATE, output="sos")
        assert np.sum(sosfilt(low, side) ** 2) < 0.01 * np.sum(y ** 2) / 2, p
    assert max(levels) - min(levels) <= 2.0


@NEEDS
@pytest.mark.parametrize("name", ["lead.club", "pluck.pop", "lead.khaleeji", "pluck.sharp_string", "bell.dark"])
def test_a_lead_loses_at_most_1_db_in_mono_in_any_third_octave(name):
    sound = sound_registry.sounds()[name]
    phrase = [Event(i * 0.4, 0.35, p, 0.8, i) for i, p in enumerate((60, 63, 65, 67, 65, 63, 62, 60))]
    notes = [[Event(0.0, 0.6, p, 0.8, 0)] for p in range(int(sound.low) + 2, int(sound.high), 7)]
    for events in [phrase, *notes]:
        y = play(name, events).astype(np.float64)
        left, right = np.fft.rfft(y[:, 0]), np.fft.rfft(y[:, 1])
        whole, middle = (np.abs(left) ** 2 + np.abs(right) ** 2) / 2, np.abs((left + right) / 2) ** 2
        f = np.fft.rfftfreq(len(y), 1 / RATE)
        for centre in 50.0 * 2 ** (np.arange(25) / 3):
            at = (f >= centre * 2 ** (-1 / 6)) & (f < centre * 2 ** (1 / 6))
            if whole[at].sum() > 1e-6 * whole.sum():
                assert 10 * np.log10(middle[at].sum() / whole[at].sum()) > -1.0, (round(centre), events[0].pitch)


@NEEDS
@pytest.mark.parametrize("name", NAMES)
def test_in_tune_with_one_voice_a_stack(name, monkeypatch):
    """The stacks are tuned around the note, so one voice each shows where their middle is. Effects are left out and the first
    0.2 s too: while a pluck's filter sweeps shut it reads up to 8 cents flat, and the room holds that on."""
    for effect in ("chorus", "widen", "reverb", "saturate"):
        monkeypatch.setattr(fx, effect, lambda x, *a, **k: x)
    monkeypatch.setattr(fx, "bursts", lambda events, rate, frames, *a: np.zeros((frames, 2), np.float32))
    saw = sounds_surge._saw
    monkeypatch.setattr(sounds_surge, "_saw", lambda which, voices, detune, volume=1.0, octave=0: saw(which, 1, 0.0, volume, octave))
    for p in (60.0, 69.5, 76.25):
        y = play(name, [Event(0.0, 1.0, p, 0.8, 0)])[int(0.2 * RATE):int(0.9 * RATE)].mean(axis=1)
        n = 1 << 19
        power = np.abs(np.fft.rfft(y * np.hanning(len(y)), n)) ** 2
        f = np.fft.rfftfreq(n, 1 / RATE)
        best = max(((power[m].sum(), 1200 * np.log2(np.sum(f[m] * power[m]) / power[m].sum() / (h * hz(p))))
                    for h in (1, 2, 3, 4) for m in [(f > h * hz(p) * 2 ** (-40 / 1200)) & (f < h * hz(p) * 2 ** (40 / 1200))]))
        assert abs(best[1]) < 2.0, p


@NEEDS
@pytest.mark.parametrize("name", NAMES)
def test_nothing_folds_back_under_a_high_note(name, monkeypatch):
    monkeypatch.setattr(fx, "reverb", lambda x, *a, **k: x)          # its noise answers the attack at every frequency
    played = door.play          # the pad's breath is noise on purpose, under the note as anywhere
    monkeypatch.setattr(door, "play", lambda ev, rate, patch, values=None, **k: played(
        ev, rate, patch, values | {"A Noise Mute": 1.0} if "A Noise Mute" in (values or {}) else values, **k))
    sound = sound_registry.sounds()[name]
    p = min(96.0, sound.high)
    y = play(name, [Event(0.0, 1.0, p, 1.0, 0)])[int(0.2 * RATE):int(0.9 * RATE)].mean(axis=1)
    n = 1 << 19
    power = np.abs(np.fft.rfft(y * np.hanning(len(y)), n)) ** 2
    f = np.fft.rfftfreq(n, 1 / RATE)
    assert 10 * np.log10(power[(f > 60) & (f < 0.9 * hz(p - 12))].sum() / power.sum() + 1e-15) < -55


@NEEDS
@pytest.mark.parametrize("name", NAMES)
def test_touch_chords_silence_and_the_same_twice(name):
    sound = sound_registry.sounds()[name]
    soft, hard = (loudness(play(name, [Event(0, 0.5, 69, v, 0)])[:int(0.4 * RATE)]) for v in (0.4, 1.0))
    assert hard - soft > 3.0
    six = [Event(0.0, 1.0, sound.low + 6 + k, 1.0, k) for k in (0, 4, 7, 12, 16, 19)]
    y = play(name, six)
    assert y.dtype == np.float32 and y.shape[1] == 2 and 0.01 < np.abs(y).max() <= 0.97
    assert np.abs(y[-1]).max() < 1e-3 and np.array_equal(y, play(name, six))
    assert play(name, []).shape == (0, 2)
    later = play(name, [Event(0.5, 0.5, 69, 0.8, 0)])
    assert np.abs(later[:int(0.49 * RATE)]).max() < 1e-3


@NEEDS
@pytest.mark.parametrize("name", NAMES)
def test_the_delivery_checks_hear_the_notes_and_no_click(name):
    """The delivery refuses a remix whose melody instrument cannot be heard as written, or that clicks."""
    sound = sound_registry.sounds()[name]
    notes = [Event(0.1 + i * 0.6, 0.5, 69 + step, 0.8, i) for i, step in enumerate((0, 3, 7, 5, 3))]
    y = play(name, notes)
    assert delivery.clicks(y, RATE) is None
    if sound.role != "lead":
        return
    midi, _, step = tunes.pitch_track(y.mean(axis=1), RATE)
    heard = [midi[int((n.start + 0.02) / step):int((n.start + 0.49) / step)] for n in notes]
    right = sum(np.isfinite(h).sum() >= 3 and abs((float(np.nanmedian(h)) - n.pitch + 6) % 12 - 6) <= 0.5 for h, n in zip(heard, notes))
    assert right >= 4, right
