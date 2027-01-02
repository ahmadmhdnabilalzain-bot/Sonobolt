"""A count that slips inside a song, found by the song against itself (DJAI-662)."""
from __future__ import annotations

import numpy as np
import pytest

from djai.lean import slip_profile

RATE, BPM, BARS = 22050, 120, 72
STEP = 60.0 / BPM / 4                                    # a sixteenth
KICK, SNARE, HAT = {0: 1.0, 6: 0.7, 8: 1.0, 11: 0.6}, {4: 1.0, 12: 1.0, 15: 0.4}, {k: 1.0 if k % 4 == 2 else 0.35 for k in range(0, 16, 2)}
OTHER = ({0: 1.0, 3: 0.8, 8: 1.0, 14: 0.5}, {4: 1.0, 10: 0.5, 12: 1.0}, {k: 0.6 for k in range(0, 16, 2)})   # another section's drums


def song(other_bars=(), kinds=(KICK, SNARE, HAT), seed=1):
    """A made song of one drum pattern; ``other_bars`` play another, on the same count."""
    n = int((BARS * 16 + 8) * STEP * RATE)
    x, rng = np.zeros(n), np.random.default_rng(seed)
    t = np.arange(int(0.05 * RATE)) / RATE
    for bar in range(BARS):
        for pattern, hz in zip(OTHER if bar in other_bars else kinds, (60.0, 900.0, 6000.0)):
            for step, gain in pattern.items():
                at = int((bar * 16 + step) * STEP * RATE)
                x[at:at + len(t)] += gain * rng.uniform(0.85, 1.15) * np.sin(2 * np.pi * hz * t) * np.exp(-t * 60)
    return x.astype(np.float32)


def lines(moved_from=BARS + 1, sixteenths=0):
    """Bar lines in seconds; from bar ``moved_from`` (from 1) on they stand ``sixteenths`` later."""
    at = np.arange(BARS + 1) * 16 * STEP
    at[moved_from - 1:] += sixteenths * STEP
    return at


def test_a_song_on_one_count_all_through_is_ok():
    found = slip_profile.read(song(), RATE, lines())
    assert (found["verdict"], found["bar"], found["told"], found["untold"]) == ("ok", None, [1, 2, 4], []), found


@pytest.mark.parametrize("sixteenths", [1, -1, 2, -2, 4])
@pytest.mark.parametrize("from_bar", [25, 41])
def test_a_count_that_slips_is_a_fault_with_its_bar(sixteenths, from_bar):
    found = slip_profile.read(song(), RATE, lines(from_bar, sixteenths))
    assert found["verdict"] == "slip" and abs(found["bar"] - from_bar) <= 1, found
    assert abs(found["sixteenths"]) == abs(sixteenths)


def test_other_drums_on_the_same_count_are_no_slip():
    found = slip_profile.read(song(other_bars=range(40, 72)), RATE, lines())
    assert found["verdict"] != "slip", found


@pytest.mark.parametrize("kinds", [({0: 1.0, 4: 1.0, 8: 1.0, 12: 1.0}, {}, {}), ({}, {}, {})])
def test_a_song_that_cannot_tell_is_not_known_and_never_ok(kinds):
    found = slip_profile.read(song(kinds=kinds), RATE, lines())
    assert found["verdict"] == "not known", found


EVERY_BEAT = ({0: 1.0, 4: 1.0, 8: 1.0, 12: 1.0}, {3: 1.0, 7: 1.0, 11: 1.0, 15: 1.0}, {2: 1.0, 6: 1.0, 10: 1.0, 14: 1.0})


@pytest.mark.parametrize("moved", [(BARS + 1, 0), (41, 4)])
def test_a_pattern_that_repeats_on_the_beat_says_it_cannot_tell_a_beat(moved):
    found = slip_profile.read(song(kinds=EVERY_BEAT), RATE, lines(*moved))
    assert (found["verdict"], found["told"], found["untold"]) == ("ok", [1, 2], [4]), found
