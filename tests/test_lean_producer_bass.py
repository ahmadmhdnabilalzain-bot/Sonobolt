"""The made basses (DJAI-683): measured, not heard. Every test renders a few notes and reads numbers off them."""
from __future__ import annotations

import re
import time

import numpy as np
import pytest
from scipy.signal import butter, resample_poly, sosfiltfilt

from djai.lean.loudness import k_weight
from djai.lean.producer import score, sound_registry
from djai.lean.producer.sound_registry import Event

RATE = 44100
NAMES = ("sub", "house", "pluck", "rolling", "slap", "fm", "reese", "festival", "acid", "808", "log", "wobble")
GLIDING = ("sub", "reese", "festival", "acid", "808", "log", "wobble")
BASS = {n: sound_registry.sounds()[f"bass.{n}"] for n in NAMES}


def play(name, notes, rate=RATE, **given):
    """``notes``: (start s, length s, pitch[, velocity])."""
    sound = BASS[name]
    events = [Event(n[0], n[1], float(n[2]), n[3] if len(n) > 3 else 0.8, i) for i, n in enumerate(notes)]
    return sound.make(events, rate, sound.values(given))


def hz(pitch):
    return 440.0 * 2 ** ((pitch - 69) / 12)


def mono(x):
    return x.astype(np.float64).mean(axis=1)


def peak_near(x, f, rate=RATE):
    """Frequency of the strongest line within a semitone of ``f`` (windowed, zero-padded, parabolic)."""
    n = 1 << 20
    spec = np.log(np.abs(np.fft.rfft(x * np.hanning(len(x)), n)) + 1e-30)
    lo, hi = int(f * 2 ** (-1 / 12) * n / rate), int(f * 2 ** (1 / 12) * n / rate) + 2
    i = lo + int(np.argmax(spec[lo:hi]))
    a, b, c = spec[i - 1:i + 2]
    return (i + 0.5 * (a - c) / (a - 2 * b + c)) * rate / n


def test_twelve_basses_plug_into_the_registry():
    for name, sound in BASS.items():
        assert sound.kind == "notes" and sound.role == "bass" and sound.licence == "own synth" and sound.ready()
        assert 20 <= sound.low <= 31 and 52 <= sound.high <= 72, name
        assert len(sound.words) > 40 and "\n" not in sound.words
        assert sound.params and all(p.low <= p.default <= p.high and p.words for p in sound.params.values()), name
        assert ("glide" in sound.params) == (name in GLIDING), name
    made = {"style": "house", "bpm": 124, "bars": 16, "sections": [{"name": "all", "kind": "drop", "from": 1, "to": 17, "energy": 1}],
            "tracks": [{"name": "b", "sound": "bass.808", "values": {"drive": 0.5},
                        "play": [{"notes": [[1, 1, 4, "E1+50"]], "bars": 1, "from": 1, "to": 17}]}]}
    assert score.check(made) == []


@pytest.mark.parametrize("name", NAMES)
def test_a_part_is_stereo_float_the_same_every_time_and_long_enough(name):
    notes = [(0.0, 0.3, 33), (0.5, 0.2, 40.5), (0.6, 0.3, 45)]
    one, two = play(name, notes), play(name, notes)
    assert one.dtype == np.float32 and one.ndim == 2 and one.shape[1] == 2
    assert len(one) >= int(0.9 * RATE) and len(one) < 3 * RATE
    assert np.array_equal(one, two) and np.isfinite(one).all()
    assert 0.03 < np.abs(one).max() < 0.99
    assert np.abs(one[0]).max() < 1e-3 and np.abs(one[-1]).max() < 1e-3
    assert play(name, []).shape[1] == 2


@pytest.mark.parametrize("name", NAMES)
def test_notes_are_in_tune_quarter_tones_too(name):
    for pitch in (33.5, 46.5):
        x = mono(play(name, [(0.0, 1.6, pitch)]))[int(0.4 * RATE):int(1.5 * RATE)]
        cents = 1200 * np.log2(peak_near(x, hz(pitch)) / hz(pitch))
        assert abs(cents) < 3, (pitch, cents)


HARDEST = {"drive": 1.0, "brightness": 1.0, "resonance": 1.0, "envmod": 1.0, "metal": 1.0, "knock": 1.0, "depth": 1.0, "speed": 12.0, "drop": 36.0}


@pytest.mark.parametrize("name", NAMES)
def test_no_aliasing_above_minus_60_db(name):
    """The same notes made at four times the rate and brought down with a steep filter hold no folded content; what
    differs below 18 kHz is aliasing (or rounding), and it stays 60 dB under the strongest line of the note."""
    sound = BASS[name]
    given = {k: v for k, v in HARDEST.items() if k in sound.params}
    notes = [(0.0, 0.5, sound.high - 0.5, 1.0)]
    ours = mono(play(name, notes, **given))
    fine = mono(play(name, notes, rate=4 * RATE, **given))
    ref = resample_poly(fine, 1, 4, window=("kaiser", 14.0))
    n = min(len(ours), len(ref))
    ours, ref = ours[:n], ref[:n]
    ref = ref * (ours @ ref) / (ref @ ref)
    win = np.kaiser(n, 14.0)
    f = np.fft.rfftfreq(1 << 18, 1 / RATE)
    band = (f > 20) & (f < 16000)
    spec = np.abs(np.fft.rfft(ref * win, 1 << 18))[band]
    diff = np.abs(np.fft.rfft((ours - ref) * win, 1 << 18))[band]
    assert 20 * np.log10(diff.max() / spec.max()) < -60


@pytest.mark.parametrize("name", NAMES)
def test_every_note_starts_the_same(name):
    """The kick and the bass add up the same way each time: a note after silence, and a note that cuts off another."""
    alone = play(name, [(0.0, 0.2, 31)])
    later = play(name, [(0.0, 0.2, 43), (1.0, 0.2, 31)])
    cutting = play(name, [(0.0, 1.0, 43), (1.0, 0.2, 31)]) if name not in GLIDING else later
    n = int(0.15 * RATE)
    assert np.allclose(alone[:n], later[RATE:RATE + n], atol=2e-4)
    assert np.allclose(alone[:n], cutting[RATE:RATE + n], atol=2e-4)


@pytest.mark.parametrize("name", NAMES)
def test_low_end_is_mono(name):
    sound = BASS[name]
    given = {k: sound.params[k].high for k in ("width", "detune", "drive") if k in sound.params}
    x = play(name, [(0.0, 0.8, 28), (0.8, 0.8, 36.5)], **given).astype(np.float64)
    low = butter(8, 120, "low", fs=RATE, output="sos")
    mid, side = sosfiltfilt(low, x.mean(axis=1)), sosfiltfilt(low, (x[:, 0] - x[:, 1]) / 2)
    assert 10 * np.log10(np.sum(side ** 2) / np.sum(mid ** 2) + 1e-30) < -35


@pytest.mark.parametrize("name", NAMES)
def test_no_clicks_at_starts_ends_and_glides(name):
    """With everything dull, whatever lies above 9 kHz is a click: it stays 50 dB under the peak."""
    sound = BASS[name]
    dull = {k: sound.params[k].low for k in ("brightness", "drive", "knock", "resonance", "envmod", "metal", "depth", "drop") if k in sound.params}
    notes = [(0.013, 0.2, 31), (0.1507, 0.2, 38), (0.3, 0.0703, 33), (0.5011, 0.3, 31)]     # a glide, a cut, a short one
    x = mono(play(name, notes, **dull))
    high = sosfiltfilt(butter(6, 9000, "high", fs=RATE, output="sos"), np.concatenate([np.zeros(RATE // 10), x, np.zeros(RATE // 10)]))
    assert 20 * np.log10(np.abs(high).max() / np.abs(x).max()) < -50


def frequency(x, at, span=0.012):
    """From the rising zero crossings around ``at`` seconds, for a near sine."""
    a, b = int((at - span) * RATE), int((at + span) * RATE)
    y = x[a:b]
    i = np.nonzero((y[:-1] < 0) & (y[1:] >= 0))[0]
    t = i + y[i] / (y[i] - y[i + 1])
    return RATE * (len(t) - 1) / (t[-1] - t[0])


def test_overlapping_notes_glide_and_touching_notes_do_not():
    slid = mono(play("sub", [(0.0, 0.6, 33), (0.5, 0.5, 45)], glide=0.2, drive=0.0))
    assert hz(33) * 1.1 < frequency(slid, 0.545) < hz(45) * 0.93      # on the way
    assert abs(frequency(slid, 0.85, 0.08) / hz(45) - 1) < 0.002      # arrived, exactly
    struck = mono(play("sub", [(0.0, 0.5, 33), (0.5, 0.5, 45)], glide=0.2, drive=0.0))
    assert abs(frequency(struck, 0.53) / hz(45) - 1) < 0.01


def test_a_slid_808_is_not_struck_again_and_a_slid_log_drum_is():
    def level(x, at):
        return np.abs(x[int(at * RATE):int((at + 0.04) * RATE)]).max()

    for name, struck in (("808", False), ("log", True), ("acid", False)):
        x = mono(play(name, [(0.0, 1.2, 31), (1.0, 0.5, 38)]))
        assert (level(x, 1.02) > 1.6 * level(x, 0.95)) == struck, name


def bass_weighted(x):
    """K-weighted (BS.1770) mean square of a mono signal, in dB."""
    return 10 * np.log10(np.mean(k_weight(x, RATE) ** 2) + 1e-20)


@pytest.mark.parametrize("name", NAMES)
def test_even_loudness_over_the_playing_range(name):
    sound = BASS[name]
    levels = [bass_weighted(mono(play(name, [(0.0, 0.3, p)]))) for p in (*np.arange(sound.low, sound.high, 4.5), sound.high)]
    assert max(levels) - min(levels) < 2.0, levels
    assert -22 < np.mean(levels) < -12


def test_every_parameter_changes_the_sound():
    notes = [(0.0, 0.35, 33), (0.3, 0.25, 45), (0.65, 0.15, 40)]
    for name, sound in BASS.items():
        for key, p in sound.params.items():
            a, b = play(name, notes, **{key: p.low}), play(name, notes, **{key: p.high})
            n = min(len(a), len(b))
            change = np.sum((a[:n] - b[:n]) ** 2.0) + np.sum(a[n:] ** 2.0) + np.sum(b[n:] ** 2.0)
            assert change > 0.003 * np.sum(a ** 2.0), (name, key)


def test_a_long_part_renders_fast():
    """A guard, not the measurement: fifteen seconds of sixteenths, no two notes alike in velocity."""
    notes = [(i * 0.117, 0.1, 31 + (i % 7), 0.5 + (i % 50) / 100) for i in range(128)]
    for name in ("festival", "acid"):
        t0 = time.perf_counter()
        play(name, notes)
        assert time.perf_counter() - t0 < 4.0, name


def test_a_long_slid_line_takes_time_in_step_with_its_length():
    """A whole part slid together is one voice: twice the notes in it may not cost four times as much."""
    def seconds(count):
        notes = [(i * 0.1, 0.11, 33 + i % 5) for i in range(count)]
        t0 = time.perf_counter()
        play("log", notes)
        return time.perf_counter() - t0

    play("log", [(0.0, 0.2, p) for p in range(33, 38)])           # make the levels first
    assert seconds(480) < 5 * seconds(120) and seconds(480) < 4.0


@pytest.mark.parametrize("name", [n for n in NAMES if n != "acid"])
def test_the_fundamental_stays_put_over_the_range(name):
    """Layers may not cancel the note itself: over the whole range, and with the filter shut or open, the fundamental keeps
    its level (within 7 dB, most of it the weighting lifting low notes)."""
    sound = BASS[name]
    for brightness in (0.0, 1.0):
        given = {"brightness": brightness} if "brightness" in sound.params else {}
        level = []
        for p in np.arange(sound.low, sound.high + 0.1, 3.0):
            x = mono(play(name, [(0.0, 0.25, float(p))], **given))[int(0.05 * RATE):int(0.2 * RATE)]
            w = np.hanning(len(x))
            level.append(20 * np.log10(abs(np.sum(x * w * np.exp(-2j * np.pi * hz(p) * np.arange(len(x)) / RATE))) / w.sum() * 2 + 1e-9))
        assert max(level) - min(level) < 7.0, (brightness, np.round(level, 1))


@pytest.mark.parametrize("name", NAMES)
def test_the_words_say_what_is_measured(name):
    """The producer chooses by these lines, so their numbers are held to the audio: eighth notes at 124 bpm, notes 31, 36
    and 43, the usual settings."""
    step = 60 / 124 / 2
    fund, above = [], []
    for p in (31, 36, 43):
        x = mono(play(name, [(i * step, 0.9 * step, p) for i in range(8)]))
        power = np.abs(np.fft.rfft(x * np.hanning(len(x)), 1 << 18)) ** 2
        f = np.fft.rfftfreq(1 << 18, 1 / RATE)
        fund.append(100 * power[(f > hz(p) * 0.94) & (f < hz(p) * 1.06)].sum() / power.sum())
        above.append(100 * power[f > 200].sum() / power.sum())
    said = re.search(r"(\d+) to (\d+) % of the energy in the fundamental, (\d+) to (\d+) % above 200 Hz", BASS[name].words)
    assert said, BASS[name].words
    assert np.allclose([min(fund), max(fund), min(above), max(above)], [float(v) for v in said.groups()], atol=3), (fund, above)
    low, high = hz(BASS[name].low), hz(BASS[name].high)
    assert f"{low:.0f} to {high:.0f} Hz" in BASS[name].words
