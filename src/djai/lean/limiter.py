"""Transparent look-ahead peak limiting and the true-peak envelope it is fed with.

``limit`` is the per-song limiter (DJAI-066), used only to bring a quietly-mastered song up to the set's loudness when its
transient peaks would otherwise force the whole mix down. Lookahead gain
computer on 32-frame blocks: instant (look-ahead) attack, smooth release; the
same gain curve is applied to the song's full mix and its vocal stem so the
engine's vocal/instrument split stays consistent. Not used on the master.

``smooth_gain`` over ``peak_envelope`` is the stereo-linked true-peak limiter of the finished intro edit
(``groove_finish``, ``standard_level``): the gain's attack is rounded inside the look-ahead, so it never acts as a clip.
"""
from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from scipy.ndimage import maximum_filter1d, uniform_filter1d
from scipy.signal import resample_poly

BLOCK = 32
OVERSAMPLE = 4  # BS.1770 true peak
LOOKAHEAD_MS = 5.0
RELEASE_MS = 80.0
SMOOTH_MS = 2.0  # rounds the gain's attack; shorter than the look-ahead, so the ceiling holds
PEAK_TAPS = 16  # samples each side for the interpolation of the finished file's peak


def gain_curve(pcm: np.ndarray, ceiling: float, rate: int, *, lookahead_ms: float = 5.0,
               release_ms: float = 80.0) -> np.ndarray:
    """Per-frame gain (<= 1) keeping |pcm * gain| <= ceiling."""
    peak = np.abs(np.asarray(pcm, np.float32))
    # one column or two are read directly: a maximum along so short an axis is many times slower and gives the same
    peak = peak[:, 0] if peak.shape[1] == 1 else np.maximum(peak[:, 0], peak[:, 1]) if peak.shape[1] == 2 else peak.max(axis=1)
    n = len(peak)
    nb = -(-n // BLOCK)
    pad = np.zeros(nb * BLOCK, np.float32)
    pad[:n] = peak
    blk = pad.reshape(nb, BLOCK).max(axis=1)
    la = max(1, int(lookahead_ms * rate / 1000 / BLOCK))
    env = maximum_filter1d(blk, size=2 * la + 1, mode="nearest")
    target = np.minimum(1.0, ceiling / np.maximum(env, 1e-9))
    rel = np.exp(-BLOCK / (release_ms * rate / 1000))
    g = _released(target, rel)
    gf, at = np.empty(n, np.float32), np.arange(nb)

    def fill(a: int) -> None:                 # a piece at a time: the places asked for are not held for a whole song in double
        b = min(a + (1 << 20), n)
        part = np.interp((np.arange(a, b) + 0.5) / BLOCK - 0.5, at, g).astype(np.float32)
        # interpolation can overshoot between blocks: enforce the ceiling exactly
        over = peak[a:b] * part > ceiling
        part[over] = ceiling / peak[a:b][over]
        gf[a:b] = part

    with ThreadPoolExecutor(os.cpu_count() or 1) as pool:
        list(pool.map(fill, range(0, n, 1 << 20)))
    return gf


def _released(target: np.ndarray, rel: float) -> np.ndarray:
    """The block gains: down at once, back exponentially. In plain numbers, which is several times as fast as in numpy's
    scalars, and to the same bits: the one difference taken between two single-precision numbers is rounded as there."""
    g = np.empty(len(target), np.float32)
    rel, cur, single, plain = float(rel), 1.0, False, target.dtype == np.float32
    for k, t in enumerate(target.tolist()):       # attack instant, release exponential
        if t < cur:
            cur, single = t, plain
        else:
            d = cur - t
            if single:
                d, single = float(np.float32(d)), False
            cur = t + d * rel
        g[k] = cur
    return g


def peak_envelope(x: np.ndarray, block: int = 1 << 18, pad: int = 64) -> np.ndarray:
    """Per frame, the largest 4x-oversampled sample of either channel at or next to it (chunked: songs are long)."""
    env = np.zeros(len(x), np.float32)
    for a in range(0, len(x), block):
        lo, hi = max(0, a - pad), min(len(x), a + block + pad)
        up = resample_poly(x[lo:hi].astype(np.float32), OVERSAMPLE, 1, axis=0)
        top = np.abs(up).reshape(hi - lo, -1).max(axis=1)
        n = min(block, len(x) - a)
        env[a : a + n] = top[a - lo : a - lo + n]
    return maximum_filter1d(env, 3)


def true_peak_db(x: np.ndarray) -> float:
    """True peak of ``(frames, channels)`` audio in dBTP (-240 for an empty one)."""
    return float(20 * np.log10(peak_envelope(x).max() + 1e-12)) if len(x) else -240.0


def smooth_gain(env: np.ndarray, ceiling: float, rate: int) -> np.ndarray:
    """Per-frame gain keeping ``env * gain <= ceiling``: look-ahead attack rounded over ``SMOOTH_MS``, exponential
    release. ``env`` is one envelope for all channels, so the stereo image holds."""
    need = np.minimum(1.0, ceiling / np.maximum(env, 1e-9)).astype(np.float32)
    g = gain_curve(env[:, None], ceiling, rate, lookahead_ms=LOOKAHEAD_MS, release_ms=RELEASE_MS)
    return np.minimum(uniform_filter1d(g, max(1, int(SMOOTH_MS * 1e-3 * rate))), need)


def limit(mix: np.ndarray, vocals: np.ndarray, ceiling: float, rate: int) -> tuple[np.ndarray, np.ndarray, dict]:
    g = gain_curve(mix, ceiling, rate)
    gr_db = -20 * np.log10(max(float(g.min()), 1e-9))
    active = float(np.mean(g < 0.999))
    return ((mix * g[:, None]).astype(np.float32), (vocals * g[:, None]).astype(np.float32),
            {"ceiling": ceiling, "max_gain_reduction_db": round(gr_db, 2),
             "fraction_limited": round(active, 4)})


def true_peak_dbtp(x: np.ndarray) -> tuple[float, int]:
    """Four-times interpolated peak in dBTP and the frame it is at. Every sample is looked at: in a clipped master
    millions share the top level, and the peak between two of them can be anywhere."""
    taps = np.arange(-PEAK_TAPS, PEAK_TAPS + 1)
    window = np.kaiser(len(taps) + 2, 6.0)[1:-1]
    best, frame = 0.0, 0
    for channel in x.T:
        padded = np.pad(np.asarray(channel, dtype=np.float64), PEAK_TAPS)
        for offset in (0.0, 0.25, 0.5, 0.75):
            peaks = np.abs(np.convolve(padded, (np.sinc(taps - offset) * window)[::-1], "valid"))
            k = int(np.argmax(peaks))
            if peaks[k] > best:
                best, frame = float(peaks[k]), k
    return float(20 * np.log10(best + 1e-12)), frame
