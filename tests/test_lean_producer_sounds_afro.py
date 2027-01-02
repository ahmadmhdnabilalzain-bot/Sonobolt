"""The Afro and amapiano sounds made here (DJAI-695, DJAI-696). Numbers only: nobody's ear is tested."""
import numpy as np
import pytest
from scipy.signal import butter, sosfilt

from djai.lean.producer import credits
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


# ---- shekere, talking drum, organ, stab -------------------------------------------------------------------------------

SHEKERE = ("shaker.shekere", "perc.shekere_slap")
TALK = ("perc.talk_open", "perc.talk_up", "perc.talk_down")
CHORDS = ("keys.organ_deep", "stab.deep")


@pytest.mark.parametrize("name", SHEKERE + TALK + CHORDS)
def test_the_other_sounds_are_made_ones_that_pass_the_yardstick(name):
    sound = registry.sounds()[name]
    assert sound.licence == "own synth"
    assert yardstick.faults(sound, yardstick.measure(sound)) == {}


def hit(name, nth=0, velocity=0.8):
    sound = registry.sounds()[name]
    x = sound.make([Event(0.1, 0.2, 0.0, velocity, nth)], RATE, sound.values())
    return np.asarray(x, np.float64).mean(axis=1)


def test_the_shekere_is_beads_and_no_two_strokes_are_alike():
    assert share_above(hit("shaker.shekere"), 3000) > 0.6
    assert share_above(hit("perc.shekere_slap"), 3000) < share_above(hit("shaker.shekere"), 3000)    # the gourd is struck too
    a, b = hit("shaker.shekere", 0), hit("shaker.shekere", 2)
    assert len(a) == len(b) and not np.allclose(a, b)
    assert np.array_equal(a, hit("shaker.shekere", 0))


def pitch_at(x, start, end, asked):
    return yardstick.pitch_of(part_of(x, start, end), asked)[0]


@pytest.mark.parametrize("pitch", [45, 52, 60])
def test_the_talking_drum_bends_and_lands_on_the_written_note(pitch):
    for name in TALK:
        assert abs(pitch_at(one(name, pitch), 0.16, 0.45, pitch)) <= 12
    low = butter(8, 1.1 * yardstick.hz(pitch), "low", fs=RATE, output="sos")        # the note itself, not the skin's higher modes
    crossings = lambda name, a, b: int(np.sum(np.diff(np.signbit(part_of(sosfilt(low, one(name, pitch)), a, b)).astype(int)) == 1))
    early = {name: crossings(name, 0.005, 0.065) for name in TALK}
    assert early["perc.talk_up"] <= early["perc.talk_open"] <= early["perc.talk_down"]
    assert early["perc.talk_up"] < early["perc.talk_down"]


def test_the_organ_holds_and_the_stab_falls_and_darkens():
    rms = lambda x, a, b: float(np.sqrt(np.mean(part_of(x, a, b) ** 2)))
    organ, stab = one("keys.organ_deep", 60), one("stab.deep", 60)
    assert rms(organ, 0.6, 0.8) > rms(organ, 0.15, 0.35) * 10 ** (-3 / 20)
    assert rms(stab, 0.5, 0.6) < rms(stab, 0.0, 0.1) * 10 ** (-15 / 20)
    assert share_above(part_of(stab, 0.0, 0.04), 1200) > 2 * share_above(part_of(stab, 0.15, 0.3), 1200)


@pytest.mark.parametrize("name", SHEKERE)
def test_the_shekere_is_not_spiky(name):
    """A bar of sixteenths: peaks no more than 20 dB over the average, or the limiter pays for it."""
    sound = registry.sounds()[name]
    x = sound.make([Event(i * 0.13, 0.1, 0.0, 0.8, i) for i in range(16)], RATE, sound.values()).mean(axis=1).astype(float)
    assert 20 * np.log10(np.abs(x).max() / np.sqrt(np.mean(x ** 2))) < 20


def test_the_talking_drum_has_a_skin_above_its_note():
    x = part_of(one("perc.talk_open", 52), 0.0, 0.1)                 # E3, 165 Hz
    assert share_above(x, 300) > 0.2


# ---- djembe strokes, recorded (CC0) ----------------------------------------------------------------------------------

DJEMBE = ("djembe.bass", "djembe.tone", "djembe.slap")


def here(name):
    sound = registry.sounds().get(name)
    return sound is not None and sound.ready()


def test_the_djembe_has_three_strokes_whose_recordings_are_credited():
    for name in DJEMBE:
        sound = registry.sounds()[name]
        assert (sound.role, sound.kind, sound.licence) == ("percussion", "drum", "CC0-1.0 (hits-swirly)")
        found = credits.sources(name)
        assert found and all(file.license.startswith("CC0") for _, file in found)
    names = {stroke: {file.name for _, file in credits.sources(stroke)} for stroke in DJEMBE}
    assert not names["djembe.bass"] & names["djembe.slap"]


@pytest.mark.skipif(not here("djembe.bass"), reason="the recordings are not fetched")
def test_each_stroke_is_what_its_name_says_and_passes_the_yardstick():
    def share(name, low, high):
        x = np.concatenate([hit(name, nth) for nth in range(4)])
        power, f = np.abs(np.fft.rfft(x)) ** 2, np.fft.rfftfreq(len(x), 1 / RATE)
        return float(power[(f >= low) & (f < high)].sum() / power.sum())

    assert share("djembe.bass", 0, 130) > 2 * max(share("djembe.tone", 0, 130), share("djembe.slap", 0, 130))
    assert share("djembe.slap", 2000, 20000) > share("djembe.tone", 2000, 20000)
    assert share("djembe.tone", 130, 500) > max(share("djembe.bass", 130, 500), share("djembe.slap", 130, 500))
    for name in DJEMBE:
        sound = registry.sounds()[name]
        assert yardstick.faults(sound, yardstick.measure(sound)) == {}
