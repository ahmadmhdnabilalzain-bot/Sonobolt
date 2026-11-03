"""Transparent per-song peak limiter (DJAI-066).

Used only to bring a quietly-mastered song up to the set's loudness when its
transient peaks would otherwise force the whole mix down. Lookahead gain
computer on 32-frame blocks: instant (look-ahead) attack, smooth release; the
same gain curve is applied to the song's full mix and its vocal stem so the
engine's vocal/instrument split stays consistent. Not used on the master.
"""
from __future__ import annotations

import numpy as np
from scipy.ndimage import maximum_filter1d

BLOCK = 32


def gain_curve(pcm: np.ndarray, ceiling: float, rate: int, *, lookahead_ms: float = 5.0,
               release_ms: float = 80.0) -> np.ndarray:
    """Per-frame gain (<= 1) keeping |pcm * gain| <= ceiling."""
    peak = np.abs(np.asarray(pcm, np.float32)).max(axis=1)
    n = len(peak)
    nb = -(-n // BLOCK)
    pad = np.zeros(nb * BLOCK, np.float32)
    pad[:n] = peak
    blk = pad.reshape(nb, BLOCK).max(axis=1)
    la = max(1, int(lookahead_ms * rate / 1000 / BLOCK))
    env = maximum_filter1d(blk, size=2 * la + 1, mode="nearest")
    target = np.minimum(1.0, ceiling / np.maximum(env, 1e-9))
    rel = np.exp(-BLOCK / (release_ms * rate / 1000))
    g = np.empty(nb, np.float32)
    cur = 1.0
    for k in range(nb):                       # attack instant, release exponential
        t = target[k]
        cur = t if t < cur else t + (cur - t) * rel
        g[k] = cur
    x = (np.arange(n) + 0.5) / BLOCK - 0.5
    gf = np.interp(x, np.arange(nb), g).astype(np.float32)
    # interpolation can overshoot between blocks: enforce the ceiling exactly
    over = peak * gf > ceiling
    gf[over] = ceiling / peak[over]
    return gf


def limit(mix: np.ndarray, vocals: np.ndarray, ceiling: float, rate: int) -> tuple[np.ndarray, np.ndarray, dict]:
    g = gain_curve(mix, ceiling, rate)
    gr_db = -20 * np.log10(max(float(g.min()), 1e-9))
    active = float(np.mean(g < 0.999))
    return ((mix * g[:, None]).astype(np.float32), (vocals * g[:, None]).astype(np.float32),
            {"ceiling": ceiling, "max_gain_reduction_db": round(gr_db, 2),
             "fraction_limited": round(active, 4)})
