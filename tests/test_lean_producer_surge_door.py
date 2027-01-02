"""The door to Surge XT. The timing of keys is tested everywhere; what comes out of the synthesizer only where it is installed
(``tools/ops/setup_surge.sh``)."""
from __future__ import annotations

import numpy as np
import pytest

from djai.lean.producer import surge_door as door
from djai.lean.producer.sound_registry import Event

RATE = 44100
NEEDS = pytest.mark.skipif(not door.ready(), reason="Surge XT is not installed: tools/ops/setup_surge.sh")


def ev(start, length, pitch, velocity=0.8):
    return Event(start, length, pitch, velocity, 0)


def test_without_surge_it_says_so(monkeypatch, tmp_path):
    monkeypatch.setenv(door.ENV, str(tmp_path))
    assert not door.ready()
    with pytest.raises(RuntimeError, match="not installed"):
        door.play([ev(0, 1, 60)], RATE, None)
    assert door.play([], RATE, None).shape == (0, 2)


def test_keys_go_down_and_up_on_the_grid_and_quarter_tones_get_channels_of_their_own():
    actions = door.schedule([ev(0.0, 0.5, 60, 1.0), ev(0.25, 0.5, 63.5), ev(0.5, 0.25, 66.5, 0.0), ev(0.5, 0.25, 64.25)], RATE, 32)
    step = door.BEND_RANGE / 8192
    for when, strike, channel, key, velocity, slides, bend in actions:
        assert not slides and 1 <= channel <= 15
        if strike:
            assert velocity >= 1
    struck = {key + bend * step: when * 32 / RATE for when, strike, c, key, _, _, bend in actions if strike}
    for pitch, start in ((60, 0.0), (63.5, 0.25), (66.5, 0.5), (64.25, 0.5)):
        (got, at), = [(p, t) for p, t in struck.items() if abs(p - pitch) < 0.006]
        assert at == pytest.approx(start, abs=0.0008)
    assert len({a[2] for a in actions}) == 3          # whole, the half below (63.5 and 66.5 share it) and the quarter above
    assert {a[2] for a in door.schedule([ev(0, 1, 60), ev(1, 1, 62)], RATE, 32)} == {0}


def test_more_fractions_than_channels_take_a_channel_that_is_free_again():
    one_after_another = door.schedule([ev(i * 0.2, 0.15, 60 + i / 40) for i in range(40)], RATE, 32)
    assert {a[2] for a in one_after_another} == set(range(1, 16))
    ringing = {}          # no channel is bent anew while a note on it is held
    for when, strike, channel, key, _, _, bend in one_after_another:
        if strike:
            assert all(b == bend for b in ringing.get(channel, []))
            ringing.setdefault(channel, []).append(bend)
        else:
            ringing[channel].remove(bend)
    with pytest.raises(ValueError, match="at once"):
        door.schedule([ev(0, 1, 60 + i / 40) for i in range(17)], RATE, 32)


def test_the_same_key_is_let_go_before_it_is_struck_again():
    actions = door.schedule([ev(0.0, 1.0, 60), ev(0.5, 1.0, 60)], RATE, 32)
    assert [a[1] for a in actions] == [1, 0, 1, 0] and actions[1][0] < actions[2][0]


def test_only_a_note_that_overlaps_the_one_before_slides():
    for second, slides in ((0.35, True), (0.4, False), (0.6, False)):          # the first is held to 0.4
        actions = door.schedule([ev(0.0, 0.4, 57), ev(second, 0.4, 69)], RATE, 32, glide=0.2)
        assert [a[5] for a in actions if a[1]] == [False, slides], second
        release, strike = [a[0] for a in actions if not a[1]][0], [a[0] for a in actions if a[1]][1]
        assert (release > strike) == slides
    chord = door.schedule([ev(0, 1, 60), ev(0, 1, 64)], RATE, 32, glide=0.2)
    assert not any(a[5] for a in chord)


# ---- with the synthesizer ----------------------------------------------------------------------------------------------

def pitch_of(y, start, seconds):
    seg = y[int(start * RATE):int((start + seconds) * RATE), 0].astype(np.float64)
    n = 1 << 20
    mag = np.abs(np.fft.rfft(seg * np.hanning(len(seg)), n))
    i = int(np.argmax(mag))
    a, b, c = np.log(mag[i - 1:i + 2])
    return 69 + 12 * np.log2((i + 0.5 * (a - c) / (a - 2 * b + c)) * RATE / n / 440)


@NEEDS
def test_pitches_are_within_two_cents_quarter_tones_too():
    for pitch in (57.0, 63.5, 69.5, 76.25):
        y = door.play([ev(0, 1.0, pitch)], RATE, None)
        assert abs(pitch_of(y, 0.15, 0.8) - pitch) * 100 < 2, pitch


@NEEDS
def test_it_starts_where_asked_and_ends_in_silence():
    y = door.play([ev(0.25, 0.3, 69)], RATE, None)
    assert y.dtype == np.float32 and y.ndim == 2 and np.abs(y[:int(0.249 * RATE)]).max() < door.SILENT
    assert np.argmax(np.abs(y).max(axis=1) > door.SILENT) / RATE == pytest.approx(0.25, abs=0.003)
    assert np.abs(y[-2:]).max() < 1e-3


@NEEDS
def test_the_same_arguments_give_the_same_samples():
    notes = [ev(0.0, 0.3, 62), ev(0.1, 0.4, 65.5, 0.6), ev(0.35, 0.3, 69)]
    every = door.patches()
    random_ones = [n for n in every if n.endswith(("Leads/Zappa Digilead.fxp", "Keys/Fake Bell.fxp", "Winds/Moon Flute.fxp"))]
    assert len(every) > 3000 and random_ones
    for patch in [None, *random_ones]:
        a, b = door.play(notes, RATE, patch), door.play(notes, RATE, patch)
        assert np.array_equal(a, b), patch


@NEEDS
def test_values_change_the_sound_and_wrong_names_are_said():
    notes = [ev(0, 0.4, 57)]
    plain = door.play(notes, RATE, None)
    names = door.parameters(None)
    assert "A Filter 1 Cutoff" in names
    shut = door.play(notes, RATE, None, {"A Filter 1 Type": 1, "A Filter 1 Cutoff": -40.0})
    assert np.sqrt(np.mean(shut ** 2)) < 0.3 * np.sqrt(np.mean(plain ** 2))
    with pytest.raises(ValueError, match="nonsense"):
        door.play(notes, RATE, None, {"nonsense": 1.0})
    with pytest.raises(ValueError, match="no patch"):
        door.play(notes, RATE, "patches_factory/not there.fxp")
    with pytest.raises(ValueError, match="no patch"):
        door.play(notes, RATE, "../../etc/passwd")


@NEEDS
def test_many_different_fractions_one_after_another_are_all_in_tune():
    notes = [ev(i * 0.25, 0.2, 69 + (i % 20) / 40) for i in range(20)]
    y = door.play(notes, RATE, None)
    for e in notes:
        assert pitch_of(y, e.start + 0.02, 0.17) == pytest.approx(e.pitch, abs=0.02)


@NEEDS
def test_the_settings_of_another_oscillator_type_hold():
    def note(values):
        return door.play([ev(0, 0.5, 57)], RATE, None, values)

    string = {"A Osc 1 Type": 9.0, "A Osc 1 String 1 Decay": 1.0, "A Osc 1 String 2 Decay": 1.0}
    long, short = note(string), note(string | {"A Osc 1 String 1 Decay": 0.5, "A Osc 1 String 2 Decay": 0.5})
    assert np.abs(long[int(0.3 * RATE):int(0.45 * RATE)]).max() > 3 * np.abs(short[int(0.3 * RATE):int(0.45 * RATE)]).max()
    power = np.abs(np.fft.rfft(long[int(0.05 * RATE):int(0.45 * RATE), 0], 1 << 19)) ** 2          # the note's own line
    f = np.fft.rfftfreq(1 << 19, 1 / RATE)
    near = (f > 220 * 2 ** (-1 / 12)) & (f < 220 * 2 ** (1 / 12))
    assert abs(1200 * np.log2(f[near][np.argmax(power[near])] / 220)) < 12          # its two strings are 10 cents apart


@NEEDS
def test_ramps_move_the_pitch_and_a_parameter_over_the_part():
    climb = {"Bend": [(0.0, -12.0), (1.0, 0.0), (2.0, 0.0)]}
    for pitch in (57.0, 60.5):          # whole and per-note mode
        y = door.play([ev(0, 2.0, pitch)], RATE, None, {"A Osc 1 Type": 1.0}, ramps=climb)
        assert pitch_of(y, 0.02, 0.05) == pytest.approx(pitch - 11.5, abs=0.5)
        assert pitch_of(y, 1.3, 0.5) == pytest.approx(pitch, abs=0.02)
    opening = {"A Filter 1 Cutoff": [(0.0, -30.0), (1.0, 50.0)]}
    y = door.play([ev(0, 1.0, 45)], RATE, None, {"A Filter 1 Type": 2.0}, ramps=opening)
    early, late = (np.sqrt(np.mean(np.diff(y[int(a * RATE):int((a + 0.1) * RATE), 0]) ** 2)) for a in (0.05, 0.85))
    assert late > 4 * early
    with pytest.raises(ValueError, match="to ramp"):
        door.play([ev(0, 0.2, 45)], RATE, None, ramps={"nonsense": [(0, 1)]})
    with pytest.raises(ValueError, match="at most"):
        door.play([ev(0, 0.2, 45)], RATE, None, ramps={"Bend": [(0, 30.0)]})


@NEEDS
def test_a_modulation_makes_harder_notes_brighter():
    tone = {"A Filter 1 Type": 1, "A Filter 1 Cutoff": -10.0}
    wired = [("velocity", "A Filter 1 Cutoff", 0.4)]

    def brightness(velocity, mods):
        y = door.play([ev(0, 0.5, 45, velocity)], RATE, None, tone, mods=mods)[:, 0]
        cut = y[:int(0.4 * RATE)]
        power = np.abs(np.fft.rfft(cut * np.hanning(len(cut)))) ** 2  # windowed: a cut-off sawtooth would leak upwards
        return float(np.sum(power * np.arange(len(power))) / np.sum(power))

    assert brightness(1.0, wired) > 1.3 * brightness(0.3, wired)
    assert brightness(1.0, ()) == pytest.approx(brightness(0.3, ()), rel=0.05)
    with pytest.raises(ValueError, match="no modulation"):
        door.play([ev(0, 0.2, 45)], RATE, None, mods=[("nonsense", "A Filter 1 Cutoff", 0.1)])


@NEEDS
def test_a_glide_slides_into_an_overlap_and_nowhere_else():
    for second, slides in ((0.35, True), (0.5, False)):
        y = door.play([ev(0.0, 0.4, 57), ev(second, 0.4, 69)], RATE, None, glide=0.3)
        assert (pitch_of(y, second + 0.01, 0.06) < 66) == slides, second
        assert pitch_of(y, second + 0.32, 0.08) == pytest.approx(69, abs=0.1)


@NEEDS
def test_the_tempo_times_what_the_patch_ties_to_it():
    (patch,) = door.patches("Sequences/Slow Mono.fxp")[:1]
    notes = [ev(0, 1.5, 57)]
    a, b = door.play(notes, RATE, patch, bpm=100), door.play(notes, RATE, patch, bpm=140)
    n = min(len(a), len(b))
    assert np.mean(np.abs(a[:n] - b[:n])) > 0.2 * np.mean(np.abs(a[:n]))
