"""Loudness, as both the engine and its critics measure it: BS.1770 integrated, K-weighting, R128 short-term."""
from __future__ import annotations

import numpy as np

_K_FILTERS: dict = {}


def db(p: float | np.ndarray, floor: float = 1e-12):
    return 10.0 * np.log10(np.maximum(p, floor))


def rms(x: np.ndarray) -> float:
    """Root-mean-square amplitude of a signal (0.0 for an empty one)."""
    return float(np.sqrt(np.mean(np.square(x, dtype=np.float64)))) if np.size(x) else 0.0


def rms_db(x: np.ndarray) -> float:
    """Mean-square level of a signal in dB (10 log10 of the mean power, +1e-12 so silence reads -120)."""
    return float(10 * np.log10(np.mean(np.square(x, dtype=np.float64)) + 1e-12))


def _lufs(x: np.ndarray, rate: int) -> float | None:
    """BS.1770 loudness of a stereo segment (None when shorter than 0.4 s or silent)."""
    import pyloudnorm     # deferred: pyloudnorm is heavy, only the integrated-loudness path needs it
    x = np.asarray(x, np.float64)
    if len(x) < int(0.4 * rate):
        return None
    v = float(pyloudnorm.Meter(rate).integrated_loudness(x))
    return v if np.isfinite(v) and v > -70 else None


def k_filters(rate: int) -> list[tuple]:
    """BS.1770 K-weighting as (b, a, gain) stages (pyloudnorm's high shelf + high pass)."""
    import pyloudnorm     # deferred: pyloudnorm is heavy, only building the K filters needs it
    if rate not in _K_FILTERS:
        _K_FILTERS[rate] = [(f.b, f.a, f.passband_gain) for f in pyloudnorm.Meter(rate)._filters.values()]
    return _K_FILTERS[rate]


def k_weight(x: np.ndarray, rate: int, zi: list | None = None):
    """BS.1770 K-weighting along time (axis 0; per channel for (frames, ch) input).

    With ``zi`` (a list of per-stage filter states, ``None`` entries = zero state)
    the states are updated in place, so a signal can be weighted chunk by chunk.

    Until Nov 2026 this applied pyloudnorm's ``apply_filter`` to (frames, 2)
    arrays, which filters along the *last* axis -- across the two channels of
    each frame, not along time -- so the short-term curve was close to
    unweighted. Fixed here; integrated loudness (pyloudnorm per channel) was
    always right."""
    from scipy.signal import lfilter     # deferred: scipy is heavy, this module is otherwise numpy only
    y = np.asarray(x, np.float64)
    for k, (b, a, g) in enumerate(k_filters(rate)):
        if zi is None:
            y = g * lfilter(b, a, y, axis=0)
        else:
            if zi[k] is None:
                zi[k] = np.zeros((max(len(a), len(b)) - 1,) + y.shape[1:])
            out, zi[k] = lfilter(b, a, y, axis=0, zi=zi[k])
            y = g * out
    return y


def short_term_lufs(x: np.ndarray, rate: int, win_s: float = 3.0, hop_s: float = 0.25):
    """EBU R128 short-term loudness (3 s, ungated, K-weighted along time) every ``hop_s``; returns
    (centre times, LUFS). Stereo: channel sum of mean squares (G=1)."""
    x = np.asarray(x, np.float64)
    if x.ndim == 1:
        x = x[:, None]
    y = k_weight(x, rate)
    w, h = int(win_s * rate), int(hop_s * rate)
    c = np.vstack((np.zeros((1, y.shape[1])), np.cumsum(y * y, axis=0)))
    starts = np.arange(0, max(1, len(y) - w + 1), h)
    ms = ((c[np.minimum(starts + w, len(y))] - c[starts]) / w).sum(axis=1)
    if x.shape[1] == 1:
        ms = ms * 2            # mono heard on two speakers
    return (starts + w / 2) / rate, -0.691 + db(ms)
