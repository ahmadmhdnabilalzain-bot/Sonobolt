"""The block seams of the DJ edit use ``fades.crossfade_gains`` with the correlation measured on the seam (Build D adoption,
coordinator 4 Dec): the level across a seam stays within 0.5 dB whether the two sides are uncorrelated or coherent, and the
end points are exactly 1 and 0. The mixer's own overlap (``mix/overlap._last_fade``) is a tuned DJ overlap, not a crossfade,
and is not covered here. Synthetic signals only; nothing is listened to."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent))
from djai.lean.fades import correlation, crossfade_gains, declick  # noqa: E402
from test_lean_djedit import RATE, _grid, _render, _structure  # noqa: E402

N = int(0.008 * RATE)
LIMIT_DB = 0.5


def _db(x):
    return 10 * np.log10(np.mean(np.asarray(x, np.float64) ** 2) + 1e-20)


@pytest.mark.parametrize("kind", ["uncorrelated", "correlated"])
def test_the_summed_level_across_a_seam_stays_within_half_a_dB(kind):
    rng = np.random.default_rng(1)
    n = 200_000          # long enough that the level estimate of a noise window is within 0.1 dB
    a = rng.standard_normal(n)
    b = rng.standard_normal(n) if kind == "uncorrelated" else a.copy()
    rho = correlation(a, b)
    go, gi = crossfade_gains(len(a), rho)
    seam = a * go + b * gi
    ref = _db(a)
    # level over short windows along the seam against the level of either side alone
    for lo in range(0, n, 20_000):
        assert abs(_db(seam[lo:lo + 20_000]) - ref) < LIMIT_DB, (kind, lo)
    assert (go[0], gi[0], go[-1], gi[-1]) == pytest.approx((1.0, 0.0, 0.0, 1.0), abs=1e-12)          # the end points are 1 and 0


def test_the_old_equal_power_law_would_bump_a_correlated_seam():
    """Why the measured correlation is used: plain cos/sin on a coherent splice rises +3 dB in the middle."""
    n = 200_000
    a = np.random.default_rng(2).standard_normal(n)
    u = np.linspace(0.0, 1.0, n)
    mid = slice(n // 2 - 10_000, n // 2 + 10_000)
    seam = a * np.cos(0.5 * np.pi * u) + a * np.sin(0.5 * np.pi * u)
    assert _db(seam[mid]) - _db(a) > 2.5
    go, gi = crossfade_gains(n, 1.0)
    assert abs(_db((a * go + a * gi)[mid]) - _db(a)) < LIMIT_DB


def test_the_djedit_seam_carries_the_crossfade_and_ends_on_the_downbeat():
    g, mix, stems, ep, pcm, tl = _render(_structure(_grid()))
    j2 = tl["segment_out_frames"][1]
    f = lambda k: int(round(g.bars[k] * RATE))          # noqa: E731
    src_tail, src_pre = mix[f(24) - N:f(24)], mix[f(8) - N:f(8)]
    go, gi = crossfade_gains(N, correlation(src_tail, src_pre))
    want = (src_tail * go[:, None] + src_pre * gi[:, None]).astype(np.float32)
    got = pcm["mix"][j2 - N:j2]
    # without vocals at the join the seam is exactly the two sides under the measured law (a sung seam adds its tail)
    assert np.allclose(got, want, atol=1e-5)
    assert np.array_equal(pcm["mix"][j2:j2 + 50000], mix[f(8):f(8) + 50000])          # the body is untouched from the downbeat
    assert abs(_db(got) - 0.5 * (_db(src_tail) + _db(src_pre))) < 3.0          # sanity: no bump or hole of a few dB


def test_a_deck_edge_off_zero_gets_the_declick_and_one_at_zero_is_left_alone():
    g, mix, stems, ep, pcm, tl = _render(_structure(_grid()))
    k = int(0.005 * RATE)
    assert np.abs(pcm["mix"][0]).max() < 1e-6 or np.abs(pcm["mix"][:k]).max() <= np.abs(mix).max()
    x = np.ones((1000, 2), np.float32)
    y = declick(x, RATE)
    assert y[0, 0] == 0.0 and y[-1, 0] == 0.0 and y[500, 0] == 1.0
    z = np.zeros((1000, 2), np.float32)
    assert np.array_equal(declick(z, RATE), z)
