"""``lean/slips.py``: a section heard late by half beats is named only where independent readings agree (DJAI-538)."""

from __future__ import annotations

import numpy as np
import pytest

from djai.lean import slips

BEAT, BARS = 0.5, 64
LOW, HIGH, HARMONY = (0, 4), (2, 6, 7), (0,)          # eighths of a bar


def readings(late=0, first=32, last=64):
    """Readings of a song whose bars ``first:last`` are heard ``late`` eighths after their bar lines."""
    rows = {}
    for name, places in (("low", LOW), ("high", HIGH), ("harmony", HARMONY)):
        r = np.zeros((BARS, 8))
        r[:, list(places)] = 1.0
        r[first:last] = np.roll(r[first:last], late, axis=1)
        rows[name] = r
    downs = np.arange(BARS) * 4 * BEAT
    downs[first:last] += late * BEAT / 2
    return rows, downs


def found(rows, downs):
    return slips.slips(rows, downs, 0.0, BEAT, BARS)


def test_a_song_in_place_has_no_slip():
    assert found(*readings()) == []


@pytest.mark.parametrize("late", [1, 2, 4])
def test_a_slip_is_named_with_its_size_and_start(late):
    (first, last, eighths), *others = found(*readings(late))
    assert not others and eighths == late and abs(first - 33) <= 2 and last >= 60


def test_one_reading_alone_names_nothing():
    rows, downs = readings()
    rows["high"][32:] = np.roll(rows["high"][32:], 1, axis=1)
    assert found(rows, downs) == []


def test_a_break_with_nothing_to_read_is_not_a_slip():
    rows, downs = readings()
    for r in rows.values():
        r[24:32] *= 0.05
        r[24:32] = np.roll(r[24:32], 3, axis=1)
    assert found(rows, downs) == []
