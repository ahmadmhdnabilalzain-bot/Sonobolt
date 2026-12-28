"""The three-part recipe on made-up sound: no model, the "heads" are built from the sounds themselves."""
from __future__ import annotations

import numpy as np
import pytest

from djai.lean.splitter_service import cleaning as C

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


def test_parts_add_up_exactly_and_vocals_are_the_vocal_head():
    voice = stereo(0.1 * np.sin(2 * np.pi * 800 * T))
    mix = chord() + snare() + voice
    got = C.masked(mix, heads(vocal=voice, piano=chord(), drums=0.4 * snare()), RATE)
    assert np.abs(got["beat_bass"] + got["melody"] + got["vocals"] - mix).max() < 1e-6
    assert np.array_equal(got["vocals"], voice)


@pytest.mark.parametrize("head_level", [0.7, 0.4])          # a drums head 1.4 x and 2.5 x too quiet
def test_a_snare_over_a_held_chord_leaves_the_melody(head_level):
    mix = chord() + snare()
    got = C.masked(mix, heads(piano=chord(), drums=head_level * snare()), RATE)
    assert kept_db(got["melody"], snare(), chord()) < -12
    assert kept_db(got["melody"], chord(), snare()) > -1.5
    subtraction = mix - head_level * snare()                  # what "song less drums" would have left
    assert kept_db(subtraction, snare(), chord()) > -11


def test_an_instrument_no_head_knows_stays_in_the_melody():
    oud = stereo(sum(0.1 * np.sin(2 * np.pi * f * T) for f in (196.0, 587.3, 1174.7)))
    got = C.masked(oud + snare(), heads(drums=0.5 * snare()), RATE)
    assert kept_db(got["melody"], oud, snare()) > -2 and kept_db(got["beat_bass"], oud, snare()) < -12


def test_a_tuned_darbuka_goes_to_the_beat():
    mix = chord() + darbuka()
    got = C.masked(mix, heads(piano=chord(), congas=0.6 * darbuka()), RATE)
    assert kept_db(got["beat_bass"], darbuka(), chord()) > -3 and kept_db(got["melody"], darbuka(), chord()) < -10


def test_blocks_give_what_the_whole_song_gives():
    mix = chord() + snare()
    h = heads(piano=chord(), drums=0.4 * snare())
    a, b = C.masked(mix, h, RATE), C.masked(mix, h, RATE, block_s=0.7)
    assert np.abs(a["melody"] - b["melody"]).max() < 1e-4


def test_silence_stays_silent():
    got = C.masked(np.zeros((N, 2), np.float32), heads(), RATE)
    assert all(np.abs(v).max() == 0 for v in got.values())

RECIPES = (C.subtracted, C.clean_hits, C.masked)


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
