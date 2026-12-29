"""Low hits of the song that a build lost or doubled (DJAI-538, 662)."""
from __future__ import annotations

import numpy as np

from djai.lean import hit_damage

RATE = 22050


def drums(times):
    x = np.zeros(RATE * 32, np.float32)
    n = int(0.06 * RATE)
    stroke = (np.sin(2 * np.pi * 60 * np.arange(n) / RATE) + 0.3 * np.sin(2 * np.pi * 3000 * np.arange(n) / RATE)) * np.exp(
        -np.arange(n) / (0.015 * RATE))
    for t in times:
        x[int(t * RATE) : int(t * RATE) + n] += stroke
    return x


def test_a_second_hit_and_a_lost_hit_are_counted_and_a_faithful_file_is_clean():
    times = 1.0 + 0.5 * np.arange(60)
    source = drums(times)
    same = np.array([0.0, 32.0])
    clean = hit_damage.read(source, source, source, RATE, same, same)
    assert clean.compared == 60 and clean.total == 0
    doubled = hit_damage.read(drums(np.sort(np.r_[times, times[10:14] + 0.07])), source, source, RATE, same, same)
    assert doubled.doubled == 4 and doubled.missing == 0
    lost = hit_damage.read(drums(np.delete(times, [20, 30])), source, source, RATE, same, same)
    assert lost.missing == 2 and lost.doubled == 0
