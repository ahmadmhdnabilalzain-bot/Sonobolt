"""Small signal tools the composer's renderer uses to make its voices less thin: saturation, transient shaping, stereo width
with a mono low end, a short seeded room reverb, and a low-pass that follows the energy curve.

Method. Everything is plain numpy / scipy on float64 arrays, deterministic for a seed. Linear steps (width, reverb, filter)
are applied per stem, so stems still sum to the mix. Limits: the reverb is an exponential-decay noise impulse response, not a
measured room; the filter bank steps through six fixed low-passes and blends them, which is cheap, not an analogue filter; none of
it has been compared with other products by ear.
"""
from __future__ import annotations

import numpy as np
from scipy.signal import butter, fftconvolve, lfilter, sosfilt


def saturate(x: np.ndarray, drive: float) -> np.ndarray:
    """tanh soft clip with unity small-signal gain: adds odd harmonics and rounds peaks."""
    return np.tanh(drive * x) / drive


def transient(x: np.ndarray, rate: int, amount: float = 0.5, fast_ms: float = 1.0, slow_ms: float = 40.0) -> np.ndarray:
    """Boost the attack: gain follows (fast envelope / slow envelope), so only the first few ms rise. ``amount`` 0 = off."""
    if amount <= 0:
        return x
    mono = np.abs(x if x.ndim == 1 else x.mean(axis=1))
    af, as_ = np.exp(-1.0 / (fast_ms * 1e-3 * rate)), np.exp(-1.0 / (slow_ms * 1e-3 * rate))
    fast = lfilter([1 - af], [1, -af], mono)
    slow = lfilter([1 - as_], [1, -as_], mono)
    g = np.clip(fast / (slow + 1e-6), 1.0, 4.0) ** amount
    return x * (g if x.ndim == 1 else g[:, None])


def highpass(x: np.ndarray, hz: float, rate: int, order: int = 2) -> np.ndarray:
    return sosfilt(butter(order, hz, "high", fs=rate, output="sos"), x, axis=0)


def lowpass(x: np.ndarray, hz: float, rate: int, order: int = 2) -> np.ndarray:
    return sosfilt(butter(order, min(hz, rate * 0.45), "low", fs=rate, output="sos"), x, axis=0)


def widen(x: np.ndarray, rate: int, width: float, mono_below_hz: float = 120.0) -> np.ndarray:
    """Scale the side signal by ``1 + width`` after removing everything below ``mono_below_hz`` from it (a mono low end)."""
    if x.ndim == 1:
        return x
    mid, side = (x[:, 0] + x[:, 1]) / 2, (x[:, 0] - x[:, 1]) / 2
    side = highpass(side, mono_below_hz, rate, order=4) * (1 + width)
    return np.stack([mid + side, mid - side], axis=1)


def decorrelate(x: np.ndarray, rate: int, hp_hz: float = 150.0, spread_ms: float = 0.55) -> np.ndarray:
    """Mono hit to stereo: left and right get differently delayed, high-passed copies, so hats and shakers have width while the
    lows stay in the centre. Returns (frames + 2 * delay, 2)."""
    x = x if x.ndim == 1 else x.mean(axis=1)
    d = max(1, int(spread_ms * 1e-3 * rate))
    h = highpass(x, hp_hz, rate)
    n = len(x) + 2 * d
    left, right = np.zeros(n), np.zeros(n)
    left[:len(x)] += 0.85 * x
    right[:len(x)] += 0.85 * x
    left[d:d + len(x)] += 0.35 * h
    right[2 * d:2 * d + len(x)] -= 0.35 * h
    return np.stack([left, right], axis=1)


def room_ir(rate: int, seconds: float, seed: int, bright: float = 0.5, predelay_ms: float = 8.0) -> np.ndarray:
    """Stereo impulse response (frames, 2): decaying noise, a darker long tail over a brighter short one, 2 seeds for width."""
    n = int(seconds * rate)
    t = np.arange(n) / rate
    out = np.zeros((n, 2))
    common = np.random.default_rng([seed & 0xFFFFFFFF, 99]).standard_normal(n)     # shared part keeps the two ears correlated
    for ch in range(2):
        rng = np.random.default_rng([seed & 0xFFFFFFFF, ch, 77])
        w = 0.7 * common + 0.71 * rng.standard_normal(n)
        dark = lowpass(w, 2500, rate) * np.exp(-t / (seconds / 4.5))
        light = highpass(w, 3500, rate) * np.exp(-t / (seconds / 9.0)) * bright
        out[:, ch] = dark + light
    pre = int(predelay_ms * 1e-3 * rate)
    out = np.concatenate([np.zeros((pre, 2)), out])
    out[:, :] /= np.sqrt((out ** 2).sum(axis=0, keepdims=True)) + 1e-12
    return out


def reverb(send: np.ndarray, ir: np.ndarray, rate: int, level: float, hp_hz: float = 220.0) -> np.ndarray:
    """Wet signal for ``send`` (frames, 2): high-passed so the low end stays dry, convolved, scaled by ``level``."""
    s = highpass(send, hp_hz, rate)
    wet = np.stack([fftconvolve(s[:, 0], ir[:, 0])[:len(s)], fftconvolve(s[:, 1], ir[:, 1])[:len(s)]], axis=1)
    return wet * level


CUTOFFS = (500.0, 1000.0, 2000.0, 4000.0, 8000.0, 16000.0)


def lowpass_follow(x: np.ndarray, rate: int, cutoff_hz: np.ndarray) -> np.ndarray:
    """Low-pass ``x`` (frames, 2) with a cutoff that changes over time (``cutoff_hz`` per frame): blends the outputs of fixed
    low-passes in log-frequency, so a brighter section really sounds brighter."""
    banks = [lowpass(x, c, rate) for c in CUTOFFS]
    pos = np.interp(np.log2(np.clip(cutoff_hz, CUTOFFS[0], CUTOFFS[-1])), np.log2(CUTOFFS), np.arange(len(CUTOFFS)))
    lo = np.clip(np.floor(pos).astype(int), 0, len(CUTOFFS) - 2)
    frac = (pos - lo)[:, None]
    stack = np.stack(banks)                       # (bank, frames, 2)
    idx = np.arange(len(x))
    return stack[lo, idx] * (1 - frac) + stack[lo + 1, idx] * frac


__all__ = ["saturate", "transient", "highpass", "lowpass", "widen", "decorrelate", "room_ir", "reverb", "lowpass_follow"]
