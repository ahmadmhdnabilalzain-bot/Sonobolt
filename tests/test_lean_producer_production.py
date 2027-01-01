"""The measuring tool of the mix references (``tools/analysis/producer_reference.py``), on signals whose answers are known."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np
import pytest

SPEC = importlib.util.spec_from_file_location("producer_reference",
                                              Path(__file__).resolve().parents[1] / "tools/analysis/producer_reference.py")
ref = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ref)
RATE = 44100
T = np.arange(4 * RATE) / RATE


def tone(hz, left=1.0, right=1.0):
    x = np.sin(2 * np.pi * hz * T)
    return np.stack((left * x, right * x), axis=1)


def test_a_tone_is_counted_in_its_own_third_octave_and_as_all_the_power():
    got = ref.measure(tone(63), RATE)
    assert got["bands"][ref.SHOWN.index(63)] == pytest.approx(0, abs=0.01)
    assert max(b for c, b in zip(ref.SHOWN, got["bands"]) if c != 63) < -60
    assert got["peak_rms"] == pytest.approx(3.01, abs=0.01) and got["under_45"] < -60
    assert ref.measure(tone(40), RATE)["under_45"] == pytest.approx(0, abs=0.01)


def test_two_equal_tones_share_the_power():
    got = ref.measure(tone(63) + tone(1008), RATE)["bands"]
    assert got[ref.SHOWN.index(63)] == pytest.approx(-3.01, abs=0.05) == got[ref.SHOWN.index(1008)]


def test_side_against_mid_is_nothing_for_mono_and_equal_for_one_channel():
    assert ref.measure(tone(4032), RATE)["side"]["2k_8k"] < -60
    assert ref.measure(tone(4032, right=0.0), RATE)["side"]["2k_8k"] == pytest.approx(0, abs=0.01)
    assert ref.measure(tone(4032, right=0.5), RATE)["side"]["2k_8k"] == pytest.approx(20 * np.log10(0.25 / 0.75), abs=0.01)


def test_what_is_said_names_the_distance_and_what_lies_outside():
    text = ref.said(ref.measure(tone(63), RATE))
    assert "17 of 18 more than 4 dB off" in text or "18 of 18 more than 4 dB off" in text
    assert "side against mid 2k_8k" in text and "outside -9 to -0.5" in text
