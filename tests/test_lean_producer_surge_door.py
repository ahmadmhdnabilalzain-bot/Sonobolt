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
    actions, bends = door.schedule([ev(0.0, 0.5, 60, 1.0), ev(0.25, 0.5, 63.5), ev(0.5, 0.25, 66.5, 0.0), ev(0.5, 0.25, 64.25)], RATE, 32)
    step = door.BEND_RANGE / 8192
    for when, strike, channel, key, velocity, slides in actions:
        assert not slides and 1 <= channel <= 15
        if strike:
            assert velocity >= 1
    struck = {key + bends[c] * step: when * 32 / RATE for when, strike, c, key, _, _ in actions if strike}
    for pitch, start in ((60, 0.0), (63.5, 0.25), (66.5, 0.5), (64.25, 0.5)):
        (got, at), = [(p, t) for p, t in struck.items() if abs(p - pitch) < 0.006]
        assert at == pytest.approx(start, abs=0.0008)
    assert len(bends) == 3          # whole, the half below (63.5 and 66.5 share it) and the quarter above
    whole, _ = door.schedule([ev(0, 1, 60), ev(1, 1, 62)], RATE, 32)
    assert {a[2] for a in whole} == {0}
    with pytest.raises(ValueError):
        door.schedule([ev(0, 1, 60 + i / 40) for i in range(17)], RATE, 32)


def test_the_same_key_is_let_go_before_it_is_struck_again():
    actions, _ = door.schedule([ev(0.0, 1.0, 60), ev(0.5, 1.0, 60)], RATE, 32)
    assert [a[1] for a in actions] == [1, 0, 1, 0] and actions[1][0] < actions[2][0]


def test_only_a_note_that_overlaps_the_one_before_slides():
    for second, slides in ((0.35, True), (0.4, False), (0.6, False)):          # the first is held to 0.4
        actions, _ = door.schedule([ev(0.0, 0.4, 57), ev(second, 0.4, 69)], RATE, 32, glide=0.2)
        assert [a[5] for a in actions if a[1]] == [False, slides], second
        release, strike = [a[0] for a in actions if not a[1]][0], [a[0] for a in actions if a[1]][1]
        assert (release > strike) == slides
    chord, _ = door.schedule([ev(0, 1, 60), ev(0, 1, 64)], RATE, 32, glide=0.2)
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
