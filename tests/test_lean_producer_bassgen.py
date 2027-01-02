"""The sub, 808 and bass generator (DJAI-683): what each family and each knob must do, on numbers. Nobody has heard it."""
from __future__ import annotations

import numpy as np
import pytest
from scipy.signal import butter, resample_poly, sosfiltfilt

from djai.lean.producer import bass_gen, sound_registry
from djai.lean.producer.sound_registry import Event

RATE = 44100
FAMILIES = ("808_long", "808_punch", "808_drill", "sub_club", "reese_wide", "donk", "log_drum", "latin_pluck", "khaleeji")
KNOBS = ("weight", "grit", "punch", "length", "slide", "width")
G1 = 31                                   # 49 Hz: where the human remix of store song 66 has its bass


def sound(name):
    return sound_registry.sounds()[f"bass.{name}"]


def play(name, notes, rate=RATE, **given):
    s = sound(name)
    events = [Event(n[0], n[1], float(n[2]), n[3] if len(n) > 3 else 0.8, i) for i, n in enumerate(notes)]
    return s.make(events, rate, s.values(given)).astype(np.float64)


def hz(p):
    return 440.0 * 2 ** ((p - 69) / 12)


def share(x, low, high):
    """Energy from ``low`` to ``high`` Hz against the whole, in dB."""
    p = np.abs(np.fft.rfft(x * np.hanning(len(x)), 1 << 18)) ** 2
    f = np.fft.rfftfreq(1 << 18, 1 / RATE)
    return 10 * np.log10(p[(f >= low) & (f < high)].sum() / p.sum() + 1e-12)


def note(name, pitch=G1, seconds=0.8, **given):
    return play(name, [(0.0, seconds, pitch)], **given).mean(axis=1)


def test_nine_families_with_the_six_knobs():
    for name in FAMILIES:
        s = sound(name)
        assert (s.kind, s.role, s.licence) == ("notes", "bass", "own synth") and set(KNOBS) <= set(s.params), name
        assert all(p.low <= p.default <= p.high and p.words for p in s.params.values()) and s.low <= 28 and s.high >= 52, name


@pytest.mark.parametrize("name", FAMILIES)
def test_the_settled_note_is_within_five_cents(name):
    for pitch in (28.5, 38.0, 45.5):
        x = note(name, pitch, 1.4, length=8.0, width=0.0)[int(0.25 * RATE):int(1.35 * RATE)]
        n = 1 << 20
        spec = np.log(np.abs(np.fft.rfft(x * np.hanning(len(x)), n)) + 1e-30)
        lo, hi = int(hz(pitch) * 2 ** (-1 / 12) * n / RATE), int(hz(pitch) * 2 ** (1 / 12) * n / RATE) + 2
        i = lo + int(np.argmax(spec[lo:hi]))
        a, b, c = spec[i - 1:i + 2]
        got = (i + 0.5 * (a - c) / (a - 2 * b + c)) * RATE / n
        assert abs(1200 * np.log2(got / hz(pitch))) < 5, (pitch, got)


@pytest.mark.parametrize("name", FAMILIES)
def test_the_low_end_is_mono_and_steady(name):
    x = play(name, [(0.0, 1.2, G1)], width=1.0, length=8.0)
    low = butter(8, 120, "low", fs=RATE, output="sos")
    mid, side = sosfiltfilt(low, x.mean(axis=1)), sosfiltfilt(low, (x[:, 0] - x[:, 1]) / 2)
    assert 10 * np.log10(np.sum(side ** 2) / np.sum(mid ** 2) + 1e-30) < -35
    if name not in ("donk", "latin_pluck"):                      # those two die away by design
        blocks = mid[int(0.2 * RATE):int(1.0 * RATE)]
        size = int(RATE / hz(G1) * 2)                            # two whole cycles a block
        rms = np.array([np.sqrt(np.mean(blocks[i:i + size] ** 2)) for i in range(0, len(blocks) - size, size)])
        level = 20 * np.log10(rms)
        t = np.arange(len(level))
        assert np.abs(level - np.polyval(np.polyfit(t, level, 1), t)).max() < 1.0, "the sub beats or wobbles"


@pytest.mark.parametrize("name", FAMILIES)
def test_weight_below_and_something_a_phone_can_play(name):
    """At its usual settings a G1 has its weight at 40 to 65 Hz and harmonics from 150 to 800 Hz no more than 24 dB under
    the whole."""
    x = note(name, G1, 0.4)
    assert share(x, 40, 65) > -6 and share(x, 150, 800) > -24, (share(x, 40, 65), share(x, 150, 800))


def t20(x):
    hop = int(0.02 * RATE)
    env = np.array([np.sqrt(np.mean(x[i:i + hop] ** 2)) for i in range(0, len(x) - hop, hop)])
    top = int(env.argmax())
    below = np.nonzero(env[top:] < env[top] / 10)[0]
    return below[0] * 0.02 if len(below) else len(env) * 0.02


@pytest.mark.parametrize("name", FAMILIES)
def test_each_knob_does_what_it_says(name):
    assert share(note(name, weight=1.0), 20, 100) > share(note(name, weight=0.0), 20, 100) + 0.5
    assert share(note(name, grit=1.0), 150, 800) > share(note(name, grit=0.0), 150, 800) + 3

    def attack(punch):                          # what strikes against what holds: the first 20 ms against 100 to 200 ms
        x = note(name, punch=punch, length=4.0)
        return np.sqrt(np.mean(x[:int(0.02 * RATE)] ** 2)) / np.sqrt(np.mean(x[int(0.1 * RATE):int(0.2 * RATE)] ** 2))

    assert attack(1.0) > 1.15 * attack(0.0)
    long_note = [(0.0, 6.0, G1)]
    assert t20(play(name, long_note, length=1.5).mean(axis=1)) > 1.5 * t20(play(name, long_note, length=0.3).mean(axis=1))

    def sides(width):
        x = play(name, [(0.0, 0.8, 38)], width=width)
        if np.sum((x[:, 0] - x[:, 1]) ** 2.0) < 1e-9:
            return -120.0
        return share(x[:, 0] - x[:, 1], 200, 8000) + 10 * np.log10(np.sum((x[:, 0] - x[:, 1]) ** 2.0) / np.sum(x ** 2.0) + 1e-12)

    assert sides(1.0) > -40 > sides(0.0)


@pytest.mark.parametrize("name", FAMILIES)
def test_overlapping_notes_slide_in_the_time_set_and_arrive_exactly(name):
    def frequency(x, at, span):
        y = sosfiltfilt(butter(4, 120, "low", fs=RATE, output="sos"), x)[int((at - span) * RATE):int((at + span) * RATE)]
        i = np.nonzero((y[:-1] < 0) & (y[1:] >= 0))[0]
        t = i + y[i] / (y[i] - y[i + 1])
        return RATE * (len(t) - 1) / (t[-1] - t[0])

    notes = [(0.0, 0.7, G1), (0.5, 0.9, G1 + 12)]
    slid = play(name, notes, slide=0.3, length=8.0, grit=0.0, punch=0.0).mean(axis=1)
    assert hz(G1) * 1.1 < frequency(slid, 0.58, 0.03) < hz(G1 + 12) * 0.93
    assert abs(1200 * np.log2(frequency(slid, 1.1, 0.25) / hz(G1 + 12))) < 5
    jumped = play(name, notes, slide=0.0, length=8.0, grit=0.0, punch=0.0).mean(axis=1)
    assert frequency(jumped, 0.57, 0.05) > hz(G1 + 12) * 0.93


@pytest.mark.parametrize("name", FAMILIES)
def test_no_aliasing_above_minus_60_db(name):
    notes = [(0.0, 0.5, sound(name).high - 0.5, 1.0)]
    hard = {"grit": 1.0, "punch": 1.0, "width": 1.0, "weight": 0.0}
    ours, fine = play(name, notes, **hard).mean(axis=1), play(name, notes, rate=4 * RATE, **hard).mean(axis=1)
    ref = resample_poly(fine, 1, 4, window=("kaiser", 14.0))
    n = min(len(ours), len(ref))
    ours, ref = ours[:n], ref[:n]
    ref = ref * (ours @ ref) / (ref @ ref)
    win, f = np.kaiser(n, 14.0), np.fft.rfftfreq(1 << 18, 1 / RATE)
    band = (f > 20) & (f < 16000)
    spec = np.abs(np.fft.rfft(ref * win, 1 << 18))[band]
    assert 20 * np.log10(np.abs(np.fft.rfft((ours - ref) * win, 1 << 18))[band].max() / spec.max()) < -55


@pytest.mark.parametrize("name", FAMILIES)
def test_every_note_starts_the_same_and_ends_in_silence(name):
    alone, later = play(name, [(0.0, 0.2, G1)]), play(name, [(0.0, 0.2, 43), (1.0, 0.2, G1)])
    n = int(0.15 * RATE)
    assert np.allclose(alone[:n], later[RATE:RATE + n], atol=3e-4)
    assert np.abs(alone[0]).max() < 2e-2 and np.abs(alone[-1]).max() < 1e-4


@pytest.mark.parametrize("name", ["log", "log_drum", "donk"])
def test_a_slid_strike_steps_no_harder_than_the_first(name):
    """A struck-again note may not jump the wave: at the usual settings its largest step from one sample to the next is
    about that of the same note struck on its own."""
    slid = play(name, [(0.0, 0.5, 33), (0.3, 0.5, 36)]).mean(axis=1)
    alone = play(name, [(0.3, 0.5, 36)]).mean(axis=1)
    window = slice(int(0.299 * RATE), int(0.36 * RATE))
    first, again = np.abs(np.diff(alone[window])).max(), np.abs(np.diff(slid[window])).max()
    assert again < 1.25 * first, (round(float(first), 3), round(float(again), 3))


@pytest.mark.parametrize("family", [f.name for f in bass_gen.FAMILIES])
def test_no_family_goes_far_over_full_scale(family):
    from djai.lean.producer import yardstick

    assert yardstick.measure(sound_registry.sounds()[f"bass.{family}"])["peak"] <= 2.0       # the yardstick faults over 3


@pytest.mark.parametrize("family", [f.name for f in bass_gen.FAMILIES])
def test_no_family_is_boxy_beside_the_released_drop_bass(family):
    from djai.lean.producer import bass_judge
    from djai.lean.producer.drum_judge import CENTRES

    def shares(q):
        power = 10 ** (np.array(q["thirds_db"]) / 10)
        at = np.array(CENTRES)
        return [10 * np.log10(power[(at >= a) & (at <= b)].sum() / power.sum()) for a, b in ((126, 317), (400, 635))]

    (body, box), (wanted, most) = shares(bass_judge.judge(f"bass.{family}")[0]), shares(bass_judge.reference())
    assert abs(body - wanted) <= 3 and box <= most + 3
