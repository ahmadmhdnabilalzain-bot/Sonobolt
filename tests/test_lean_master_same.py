"""The meter and the limiter, worked side by side on several cores, give the same numbers to the last bit (DJAI-713)."""
import numpy as np
import pytest
from scipy.ndimage import maximum_filter1d, uniform_filter1d
from scipy.signal import lfilter

from djai.lean import limiter, mastering

RATE = 44100


def noise(seconds: float = 40.3) -> np.ndarray:
    x = np.random.default_rng(7).standard_normal((int(RATE * seconds), 2)) * 0.2
    return (x * np.linspace(0.2, 1.8, len(x))[:, None]).astype(np.float32)


def test_the_meter_reads_the_same_as_one_channel_after_the_other():
    x = noise()
    hop = int(round(mastering.HOP_S * RATE))
    n = len(x) // hop * hop
    y = np.empty((n, 2))
    for c in range(2):
        z = x[:n, c].astype(np.float64)
        for b, a, g in mastering._k_filters(RATE):
            z = lfilter(b, a, z) * g
        y[:, c] = z
    assert np.array_equal(mastering.hop_energy(x, RATE), (y ** 2).sum(axis=1).reshape(-1, hop).mean(axis=1))
    assert np.array_equal(mastering.hop_energy(x[:, :1], RATE), (y[:, :1] ** 2).sum(axis=1).reshape(-1, hop).mean(axis=1))


@pytest.mark.parametrize("ceiling", [0.3, 2.5])       # always limiting, and long rests at unity between
def test_the_limiters_gain_is_the_same_filled_in_pieces(ceiling):
    env = np.abs(noise()).max(axis=1)
    got = limiter.gain_curve(env[:, None], ceiling, RATE, lookahead_ms=limiter.LOOKAHEAD_MS, release_ms=limiter.RELEASE_MS)
    block, n = limiter.BLOCK, len(env)
    nb = -(-n // block)
    blk = np.pad(env, (0, nb * block - n)).reshape(nb, block).max(axis=1)
    la = max(1, int(limiter.LOOKAHEAD_MS * RATE / 1000 / block))
    target = np.minimum(1.0, ceiling / np.maximum(maximum_filter1d(blk, size=2 * la + 1, mode="nearest"), 1e-9))
    rel = np.exp(-block / (limiter.RELEASE_MS * RATE / 1000))
    g, cur = np.empty(nb, np.float32), 1.0
    for k in range(nb):
        cur = target[k] if target[k] < cur else target[k] + (cur - target[k]) * rel
        g[k] = cur
    want = np.interp((np.arange(n) + 0.5) / block - 0.5, np.arange(nb), g).astype(np.float32)
    over = env * want > ceiling
    want[over] = ceiling / env[over]
    assert np.array_equal(got, want)
    whole = np.minimum(uniform_filter1d(got, max(1, int(limiter.SMOOTH_MS * 1e-3 * RATE))),
                       np.minimum(1.0, ceiling / np.maximum(env, 1e-9)).astype(np.float32))
    assert np.array_equal(limiter.smooth_gain(env, ceiling, RATE), whole)
