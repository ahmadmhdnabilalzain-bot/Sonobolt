"""Whether a steady grid sits on the beats or between them (DJAI-538, 662)."""
from __future__ import annotations

import numpy as np

from djai.lean import half_beat

RATE, BEAT, BARS = 22050, 0.5, 16


def burst(x, at_s, hz, length=0.05, gain=1.0):
    at, n = int(at_s * RATE), int(length * RATE)
    x[at : at + n] += (gain * np.sin(2 * np.pi * hz * np.arange(n) / RATE) * np.hanning(n))[:, None]


def test_the_grid_between_the_beats_is_told_apart_from_the_grid_on_them():
    drums, bass = (np.zeros((int(BEAT * 4 * (BARS + 1) * RATE), 2), np.float32) for _ in range(2))
    beats = 1.0 + BEAT * np.arange(4 * BARS)
    for k, t in enumerate(beats):
        burst(drums, t, 60.0)
        burst(drums, t + BEAT / 2, 2500.0, gain=0.2)          # a light stroke between
        if k % 2 == 0:
            burst(bass, t, 90.0, 0.2)
    parts = {"drums": drums, "bass": bass}
    on = half_beat.read(parts, RATE, 1.0, BEAT, BARS, beats)
    moved = half_beat.read(parts, RATE, 1.0 + BEAT / 2, BEAT, BARS - 1, beats)
    assert (on.verdict, moved.verdict) == ("on", "off"), (on.leans, moved.leans)


def test_one_witness_or_an_even_split_is_not_enough():
    assert half_beat.judge({"tracker": -1.0}) == "not known"
    assert half_beat.judge({"tracker": -1.0, "low": -0.5, "voice": 1.0, "bass": 0.3}) == "not known"
    assert half_beat.judge({"tracker": -1.0, "high": -0.6, "low": 0.05}) == "off"
