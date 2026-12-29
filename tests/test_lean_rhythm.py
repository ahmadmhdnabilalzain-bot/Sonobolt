"""The rhythm reader on made-up loops: right grids are not refused, planted shifts are caught."""
from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("scipy")

from djai.lean import rhythm as R  # noqa: E402

RATE = 22050
BEAT = 0.6


def _loop(pattern: R.Pattern, bars: int = 8, swing: float = 0.0, seed: int = 0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    n = int((bars * 4 + 1) * BEAT * RATE)
    x = 0.003 * rng.standard_normal(n)
    u = np.arange(int(0.12 * RATE)) / RATE
    deep = np.sin(2 * np.pi * 75 * u) * np.exp(-u / 0.03)
    sharp = np.convolve(rng.standard_normal(len(u)), [1, -1], "same") * np.exp(-u / 0.008) * 0.4

    def put(hit, beats, gain):
        a = int(beats * BEAT * RATE)
        x[a : a + len(hit)] += gain * hit[: max(n - a, 0)]

    for start in np.arange(0, bars * 4, pattern.beats):
        for p in pattern.low:
            put(deep, start + p - (swing if p % 1 else 0), 0.8 * rng.uniform(0.8, 1.0))
        for p in pattern.high:
            put(sharp, start + p, 0.6 * rng.uniform(0.8, 1.0))
    for k in range(bars * 16):                                  # ghost strokes on the sixteenths
        if rng.random() < 0.15:
            put(sharp, k / 4, 0.1)
    return x


def _read(x, shift_beats: float = 0.0):
    return R.read(x, RATE, shift_beats * BEAT, BEAT)            # the grid's beat 1 laid this far from the loop's


@pytest.mark.parametrize("pattern", R.PATTERNS, ids=lambda p: p.name)
def test_a_right_grid_is_not_refused(pattern):
    got = _read(_loop(pattern))
    off = R.beat_one_off(got)
    assert off in (None, 0.0), (got.name, got.shift, got.score, got.margin)


@pytest.mark.parametrize("pattern", [p for p in R.PATTERNS if p.name in
                                     ("khaleeji 2/4", "maqsum", "saidi", "ayyub or dembow", "four on the floor", "backbeat")],
                         ids=lambda p: p.name)
@pytest.mark.parametrize("shift", [0.5, 1.0])
def test_a_planted_shift_is_caught(pattern, shift):
    if pattern.beats == 1 and shift == 1.0:
        pytest.skip("a pattern that repeats every beat cannot say which beat is 1")
    if pattern.name == "ayyub or dembow" and shift == 1.0:
        pytest.skip("its two deep strokes are a beat apart: only the sharp strokes tell; covered by the 0.5 case")
    got = _read(_loop(pattern), shift)
    off = R.beat_one_off(got)
    assert off is not None and abs(abs(off) - shift) < 1e-6, (got.name, got.shift, got.score, got.margin, off)


def test_a_swung_khaleeji_loop_reads_as_on_the_beat_not_half_off():
    got = _read(_loop(R.PATTERNS[0], swing=0.08))
    assert got.known and got.name == "khaleeji 2/4" and R.beat_one_off(got) == 0.0


def test_noise_is_not_known():
    x = np.random.default_rng(1).standard_normal(int(32 * BEAT * RATE)) * 0.1
    assert not _read(x).known
