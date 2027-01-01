"""The Afro and amapiano sounds made here (DJAI-695, DJAI-696). Numbers only: nobody's ear is tested."""
import numpy as np
import pytest

from djai.lean.producer import sound_registry as registry
from djai.lean.producer import yardstick
from djai.lean.producer.sound_registry import Event

RATE = yardstick.RATE
LOGS = ("bass.log_deep", "bass.log_wood", "bass.log_dirt")


def one(name, pitch, length=1.2, velocity=0.8):
    sound = registry.sounds()[name]
    x = sound.make([Event(0.1, length, pitch, velocity, 0)], RATE, sound.values())
    return np.asarray(x, np.float64).mean(axis=1)


def part_of(x, start, end):
    return x[int((0.1 + start) * RATE):int((0.1 + end) * RATE)]


def share_above(x, hz):
    power = np.abs(np.fft.rfft(x)) ** 2
    return float(power[int(hz * len(x) / RATE):].sum() / power.sum())


@pytest.mark.parametrize("name", LOGS)
def test_a_log_drum_is_a_made_bass_that_passes_the_yardstick(name):
    sound = registry.sounds()[name]
    assert (sound.role, sound.kind, sound.licence) == ("bass", "notes", "own synth")
    assert yardstick.faults(sound, yardstick.measure(sound)) == {}


@pytest.mark.parametrize("name", LOGS)
@pytest.mark.parametrize("pitch", [28, 31, 33, 38, 45])
def test_the_long_tail_stays_in_tune(name, pitch):
    cents, octaves = yardstick.pitch_of(part_of(one(name, pitch), 0.3, 0.9), pitch)
    assert octaves == 0 and abs(cents) <= 5


@pytest.mark.parametrize("name", LOGS)
def test_a_log_drum_starts_above_the_note_and_falls_onto_it(name):
    crossings = lambda x: int(np.sum((x[1:] > 0) & (x[:-1] <= 0)))
    x = one(name, 33)
    assert crossings(part_of(x, 0.0, 0.04)) > crossings(part_of(x, 0.4, 0.44))


@pytest.mark.parametrize("name", LOGS)
def test_the_tail_is_long_and_dies_away(name):
    x = one(name, 33, length=1.6)
    rms = lambda a, b: float(np.sqrt(np.mean(part_of(x, a, b) ** 2)))
    assert rms(0.6, 0.7) > rms(0.05, 0.15) * 10 ** (-20 / 20)       # still there after half a second
    assert rms(1.4, 1.5) < rms(0.05, 0.15) * 10 ** (-10 / 20)       # but falling


def test_the_three_characters_differ():
    early = {n: share_above(part_of(one(n, 33), 0.0, 0.03), 500) for n in LOGS}
    late = {n: share_above(part_of(one(n, 33), 0.2, 0.6), 100) for n in LOGS}
    assert early["bass.log_wood"] > 2 * early["bass.log_deep"]       # the knock
    assert late["bass.log_dirt"] > 2 * late["bass.log_deep"]         # the growl that small speakers hear


@pytest.mark.parametrize("name", LOGS)
def test_an_overlapping_note_slides_without_a_click(name):
    """The slid note is struck again, so it may be as steep as the hardest of the sound's own strikes, not steeper."""
    sound = registry.sounds()[name]
    x = sound.make([Event(0.1, 0.5, 33, 0.8, 0), Event(0.5, 0.5, 36, 0.8, 1)], RATE, sound.values())[:, 0]
    step = np.abs(np.diff(x.astype(np.float64)))
    own = max(np.abs(np.diff(one(name, pitch))).max() for pitch in (33, 36, 45))
    join = int(0.5 * RATE)
    assert step[join - 40:join + 400].max() < 1.5 * own
