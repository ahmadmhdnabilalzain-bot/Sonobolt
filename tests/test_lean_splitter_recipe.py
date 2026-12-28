"""The three-part recipe on made-up sound: no model, the "heads" are built from the sounds themselves."""
from __future__ import annotations

import numpy as np
import pytest

from djai.lean.splitter_service import cleaning as C
from djai.lean.splitter_service import pipeline as P

RATE = 44100
N = 4 * RATE
T = np.arange(N) / RATE


def stereo(x):
    return np.stack([x, 0.9 * x], 1).astype(np.float32)


def chord():
    return stereo(sum(0.08 * np.sin(2 * np.pi * f * T) for f in (261.6, 329.6, 392.0)))


def snare():
    x, rng = np.zeros(N), np.random.default_rng(1)
    for at in range(RATE // 4, N - RATE // 4, RATE // 2):
        n = RATE // 8
        x[at:at + n] += 0.5 * rng.standard_normal(n) * np.exp(-np.arange(n) / (0.025 * RATE))
    return stereo(x)


def darbuka():
    x = np.zeros(N)
    for at in range(RATE // 4, N - RATE // 4, RATE // 3):
        n = RATE // 10
        k = np.arange(n) / RATE
        x[at:at + n] += 0.5 * np.sin(2 * np.pi * 220 * k) * np.exp(-k / 0.03)
    return stereo(x)


def heads(**given):
    silent = np.zeros((N, 2), np.float32)
    return {h: given.get(h.replace("-", "_"), silent) for h in C.HEADS}


def kept_db(got, sound, other):
    """How much of ``sound`` is in ``got``, in dB, by least squares next to ``other``."""
    basis = np.stack([sound.ravel(), other.ravel()], 1).astype(np.float64)
    gain = np.linalg.lstsq(basis, got.ravel().astype(np.float64), rcond=None)[0][0]
    return 20 * np.log10(abs(gain) + 1e-9)


RECIPES = (C.subtracted, C.clean_hits, C.clean_hits_floor, C.clean_hits_gated, C.high_passed)


@pytest.mark.parametrize("recipe", RECIPES)
def test_every_recipe_adds_up_and_blocks_equal_the_whole(recipe):
    voice = stereo(0.1 * np.sin(2 * np.pi * 800 * T))
    mix = chord() + snare() + voice
    h = heads(vocal=voice, piano=chord(), drums=0.4 * snare(), percussion=0.2 * snare())
    whole, blocks = recipe(mix, h, RATE), recipe(mix, h, RATE, block_s=0.7)
    assert np.abs(sum(whole.values()) - mix).max() < 1e-6 and np.array_equal(whole["vocals"], voice)
    assert all(np.abs(whole[k] - blocks[k]).max() < 1e-4 for k in whole)


@pytest.mark.parametrize("head_level", [0.7, 0.4])
def test_clean_hits_takes_more_of_a_quiet_snare_out_than_subtraction(head_level):
    mix = chord() + snare()
    h = heads(piano=chord(), drums=head_level * snare())
    plain, cleaned = C.subtracted(mix, h, RATE), C.clean_hits(mix, h, RATE)
    assert kept_db(cleaned["melody"], snare(), chord()) < kept_db(plain["melody"], snare(), chord()) - 6
    assert kept_db(cleaned["melody"], chord(), snare()) > -1.5


def test_clean_hits_leaves_an_instrument_no_head_knows_and_a_right_drums_head_alone():
    oud = stereo(sum(0.1 * np.sin(2 * np.pi * f * T) for f in (196.0, 587.3, 1174.7)))
    got = C.clean_hits(oud + snare(), heads(drums=snare()), RATE)
    assert kept_db(got["melody"], oud, snare()) > -1

@pytest.mark.parametrize("recipe", [C.clean_hits, C.clean_hits_floor])
def test_a_quiet_snare_is_lowered_and_the_held_chord_stays(recipe):
    mix = chord() + snare()
    h = heads(piano=chord(), drums=0.4 * snare())
    plain, got = C.subtracted(mix, h, RATE), recipe(mix, h, RATE)
    assert kept_db(got["melody"], snare(), chord()) < kept_db(plain["melody"], snare(), chord()) - 3
    assert kept_db(got["melody"], chord(), snare()) > -1.5


def test_the_floor_never_lowers_a_hit_below_the_held_sound():
    u = np.full((64, 40), 1.0, np.float32)
    u[:, 20] = 100.0                                          # one wide, short burst over a steady level
    em, eb = np.zeros_like(u), np.ones_like(u)
    a, b = C.hit_gain(u, em, eb, RATE), C.hit_gain(u, em, eb, RATE, floor_held=True)
    assert a[30, 20] < 0.05 and b[30, 20] == pytest.approx(0.1, abs=0.02)         # held amplitude 1 of 10


def test_an_instrument_the_floor_recipe_does_not_know_stays():
    oud = stereo(sum(0.1 * np.sin(2 * np.pi * f * T) for f in (196.0, 587.3, 1174.7)))
    assert kept_db(C.clean_hits_floor(oud + snare(), heads(drums=snare()), RATE)["melody"], oud, snare()) > -1


@pytest.mark.parametrize("recipe", RECIPES)
def test_four_files_add_up_and_drums_plus_bass_is_beat_bass(recipe):
    low = stereo(0.2 * np.sin(2 * np.pi * 60 * T))
    mix = chord() + snare() + low
    got = recipe(mix, heads(piano=chord(), drums=0.4 * snare(), bass=low), RATE)
    four = P.four_files(got | {"measuring/bass": low})
    assert np.abs(sum(four.values()) - mix).max() < 1e-6 and np.abs(four["drums"] + four["bass"] - got["beat_bass"]).max() < 1e-6
    assert np.array_equal(four["bass"], low)


def test_the_gate_reads_how_quiet_the_drums_head_is():
    mix = chord() + snare()
    right, quiet = heads(piano=chord(), drums=snare()), heads(piano=chord(), drums=0.5 * snare())
    assert C.drums_shortfall(mix, right) == pytest.approx(1.0, abs=0.05)
    assert C.drums_shortfall(mix, quiet) == pytest.approx(2.0, abs=0.1)
    assert C.drums_shortfall(mix, heads()) == 1.0


def test_the_gate_leaves_subtraction_alone_when_the_head_is_right_and_cleans_when_it_is_not():
    mix = chord() + snare()
    right, quiet = heads(piano=chord(), drums=snare()), heads(piano=chord(), drums=0.4 * snare())
    assert np.array_equal(C.clean_hits_gated(mix, right)["melody"], C.subtracted(mix, right)["melody"])
    assert np.abs(C.clean_hits_gated(mix, quiet)["melody"] - C.clean_hits_floor(mix, quiet)["melody"]).max() < 1e-6


def test_high_passed_sends_the_lows_to_the_beat_and_lowers_a_hit():
    low, high = stereo(0.2 * np.sin(2 * np.pi * 60 * T)), stereo(0.2 * np.sin(2 * np.pi * 1000 * T))
    got = C.high_passed(low + high, heads(piano=low + high))
    assert kept_db(got["melody"], low, high) < -18 and kept_db(got["melody"], high, low) > -0.5
    mix = chord() + snare()
    h = heads(piano=chord(), drums=0.4 * snare(), hh=0.2 * snare())
    assert kept_db(C.high_passed(mix, h)["melody"], snare(), chord()) < kept_db(C.subtracted(mix, h)["melody"], snare(), chord()) - 3
