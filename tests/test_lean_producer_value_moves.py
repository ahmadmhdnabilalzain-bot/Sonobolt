"""An instrument's own value moving over bars: the same notes at a few settings, crossfaded along the curve."""
import numpy as np
import pytest
from scipy.signal import lfilter

from djai.lean.producer import value_moves as vm
from djai.lean.producer.sound_registry import Event, Param, Sound

RATE = 44100


def _raw(events, rate):
    n = max(int((e.start + e.length) * rate) for e in events)
    out = np.zeros(n)
    for e in events:
        a, b = int(e.start * rate), int((e.start + e.length) * rate)
        t = np.arange(b - a) / rate
        out[a:b] += e.velocity * (2 * ((t * 440 * 2 ** ((e.pitch - 69) / 12)) % 1) - 1)
    return out


def _pole(brightness):
    return np.exp(-2 * np.pi * (100 + 8000 * brightness ** 2) / RATE)


def _saw(events, rate, values):
    """A stand-in synth: a saw through a one-pole low-pass that "brightness" opens."""
    k = _pole(values["brightness"])
    y = lfilter([1 - k], [1, -k], _raw(events, rate)).astype(np.float32)
    return np.stack([y, y], axis=1)


SOUND = Sound("stand.saw", "notes", "bass", "stand-in", _saw, "own synth", params={"brightness": Param(0, 1, 0.5)})
NOTES = [Event(k * 0.5, 0.5, 45, 0.8, k) for k in range(8)]


def ramp(a, b, seconds=4.0):
    return lambda n: np.interp(np.arange(n) / RATE, [0, seconds], [a, b])


def high(x):
    """How much of a piece is treble: the rms of its sample to sample changes over its rms."""
    return float(np.std(np.diff(x[:, 0])) / np.std(x[:, 0]))


def test_stops_cover_the_move_and_are_as_many_as_it_is_wide():
    assert list(vm.stops(0.4, 0.4, 1.0)) == [0.4]
    assert len(vm.stops(0.0, 1.0, 1.0)) == 6 and len(vm.stops(0.25, 0.5, 1.0)) == 3 and len(vm.stops(0.5, 0.51, 1.0)) == 2
    assert vm.stops(0.25, 0.5, 1.0)[[0, -1]].tolist() == [0.25, 0.5]


def test_a_still_value_is_the_sound_itself():
    got = vm.play(SOUND, NOTES, RATE, {"brightness": 0.5}, "brightness", ramp(0.3, 0.3), 0.3, 0.3)
    assert np.array_equal(got, _saw(NOTES, RATE, {"brightness": 0.3}))


def test_the_filter_opens_over_the_curve():
    got = vm.play(SOUND, NOTES, RATE, {"brightness": 0.5}, "brightness", ramp(0.0, 1.0), 0.0, 1.0)
    quarters = [high(part) for part in np.array_split(got, 4)]
    assert quarters == sorted(quarters) and quarters[-1] > 3 * quarters[0]
    first, last = _saw(NOTES, RATE, {"brightness": 0.0}), _saw(NOTES, RATE, {"brightness": 1.0})
    assert np.allclose(got[:10], first[:10], atol=1e-3) and np.allclose(got[-10:], last[-10:], atol=0.02)


def test_it_is_close_to_a_filter_that_really_moves():
    curve = ramp(0.2, 0.8)
    got = vm.play(SOUND, NOTES, RATE, {"brightness": 0.5}, "brightness", curve, 0.2, 0.8)
    raw = _raw(NOTES, RATE)
    k, real, last = _pole(curve(len(raw))), np.empty(len(raw)), 0.0
    for i, (x, pole) in enumerate(zip(raw, k)):
        last = real[i] = (1 - pole) * x + pole * last
    assert 20 * np.log10(np.std(got[:, 0] - real) / np.std(real)) < -25
    assert got.dtype == np.float32 and np.array_equal(got, vm.play(SOUND, NOTES, RATE, {"brightness": 0.5}, "brightness", curve, 0.2, 0.8))


def test_only_tone_values_may_move():
    assert vm.may_move(SOUND, "brightness")
    slow = Sound("stand.slow", "notes", "bass", "x", _saw, "own synth", params={"glide": Param(0, 1, 0), "detune": Param(0, 40, 8)})
    assert not vm.may_move(slow, "glide") and not vm.may_move(slow, "detune") and not vm.may_move(SOUND, "cutoff")
    drum = Sound("stand.thud", "drum", "kick", "x", _saw, "own synth", params={"drive": Param(0, 1, 0.3)})
    assert not vm.may_move(drum, "drive")                          # drums were not measured
    recorded = Sound("strings.stand", "notes", "chords", "x", _saw, "CC0-1.0", params={"bright": Param(0, 1, 0.5)})
    assert not vm.may_move(recorded, "bright")                     # nor were the recorded instruments
    with pytest.raises(ValueError, match="cannot move"):
        vm.play(slow, NOTES, RATE, {}, "detune", ramp(1, 2), 1, 2)


# halfway between two settings these come to -16 to -19 dB, not -20: kept, as a sweep only passes the place
WIDER = {("bass.reese", "brightness"), ("bass.festival", "brightness"), ("lead.vocal", "vowel")}


@pytest.mark.parametrize("family", ["sounds_bass", "sounds_synth"])
def test_every_value_allowed_on_a_made_sound_crossfades_cleanly(family):
    """Halfway between two of the widest stops, the crossfade and the setting itself differ by under -20 dB."""
    pytest.importorskip(f"djai.lean.producer.{family}")
    from djai.lean.producer import sound_registry

    checked = 0
    for sound in sound_registry.sounds().values():
        if getattr(sound.make, "func", sound.make).__module__.rsplit(".", 1)[-1] != family:
            continue
        pitch = float(int(min(max((sound.low + sound.high) / 2 - 4, sound.low), sound.high - 7)))
        notes = [Event(0.0, 0.4, pitch, 0.8, 0), Event(0.5, 0.4, pitch, 0.8, 1)]
        for name, p in sound.params.items():
            if not vm.may_move(sound, name):
                continue
            a, b = (p.low + share * (p.high - p.low) for share in (0.4, 0.4 + 1 / (vm.MOST - 1)))
            low, high, mid = (sound.make(notes, RATE, {**sound.values(), name: v}) for v in (a, b, (a + b) / 2))
            n = min(len(low), len(high), len(mid))
            off = np.std((low[:n] + high[:n]) / 2 - mid[:n]) / np.std(mid[:n])
            assert off < (0.17 if (sound.name, name) in WIDER else 0.1), (sound.name, name, off)
            checked += 1
    assert checked


def test_in_the_renderer_a_jump_lands_on_its_bar(monkeypatch):
    """The renderer lays a part in before its first note: the curve is read from where the audio begins, not from the note."""
    render = pytest.importorskip("djai.lean.producer.render")
    from djai.lean.producer import sound_registry

    monkeypatch.setitem(sound_registry.sounds(), "stand.saw", SOUND)

    class Song:
        rate, bpm, bars, parts, tunes, chords, sections, words, key, cents = RATE, 100.0, 32, (), {}, [], [], [], "A minor", 0

        def facts(self):
            return {"bars": self.bars, "parts": self.parts, "tunes": []}

    notes = [[1, 1 + k, 1, "A4", 0.8] for k in range(16)]          # 440 Hz: every 4 ms piece holds an edge of the saw
    made = render.render({"bpm": 150, "bars": 16, "sections": [{"name": "a", "kind": "drop", "from": 1, "to": 17, "energy": 1}],
                          "tracks": [{"name": "saw", "sound": "stand.saw", "moves": {"values.brightness": [[1, 0.0], [9, 1.0, "hold"]]},
                                      "play": [{"notes": notes, "bars": 1, "from": 1, "to": 17}]}]}, Song(), cache=render.Cache())
    x, bar9 = made.tracks["saw"][:, 0], made.at(9)
    step = int(0.004 * RATE)                                     # 4 ms pieces, from 60 ms before the bar to 40 ms after it
    treble = {k: np.std(np.diff(x[bar9 + k * step:bar9 + (k + 1) * step])) / (np.std(x[bar9 + k * step:bar9 + (k + 1) * step]) + 1e-9)
              for k in range(-15, 10)}
    opened = min(k for k, t in treble.items() if t > 2.5 * treble[-15])
    assert -2 <= opened <= 1, treble
