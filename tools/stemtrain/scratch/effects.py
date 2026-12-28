"""Mixing effects for the training mixer (numpy/scipy, arrays (t, 2) float32 at 44.1 kHz).

Per-stem effects (EQ, compression, saturation, width, pan, reverb) change the stem AND so its target. Bus effects (glue
compression, ducking, limiting) are computed as one gain curve and multiplied into every stem, so stems still sum to the mix."""
from __future__ import annotations

import numpy as np
from scipy.signal import fftconvolve, lfilter

RATE = 44100


def db(x: float) -> float:
    return float(10 ** (x / 20))


def biquad(x: np.ndarray, kind: str, freq: float, gain_db: float = 0.0, q: float = 0.707) -> np.ndarray:
    """RBJ cookbook biquad: kind = peak, lowpass or highpass."""
    a = 10 ** (gain_db / 40)
    w = 2 * np.pi * min(freq, RATE * 0.45) / RATE
    cw, alpha = np.cos(w), np.sin(w) / (2 * q)
    if kind == "peak":
        b, den = [1 + alpha * a, -2 * cw, 1 - alpha * a], [1 + alpha / a, -2 * cw, 1 - alpha / a]
    elif kind == "lowpass":
        b, den = [(1 - cw) / 2, 1 - cw, (1 - cw) / 2], [1 + alpha, -2 * cw, 1 - alpha]
    elif kind == "highpass":
        b, den = [(1 + cw) / 2, -(1 + cw), (1 + cw) / 2], [1 + alpha, -2 * cw, 1 - alpha]
    else:
        raise ValueError(kind)
    return lfilter(np.array(b) / den[0], np.array(den) / den[0], x, axis=0).astype(np.float32)


def envelope(x: np.ndarray, tau_s: float) -> np.ndarray:
    """One-pole RMS envelope (t,) of a (t, 2) signal."""
    k = np.exp(-1.0 / (tau_s * RATE))
    return np.sqrt(np.maximum(lfilter([1 - k], [1, -k], np.mean(x.astype(np.float64) ** 2, axis=1)), 0.0))


def comp_gain(key: np.ndarray, threshold_db: float, ratio: float, tau_s: float) -> np.ndarray:
    """Gain curve (t, 1) of a compressor keyed by ``key``."""
    over = np.maximum(20 * np.log10(envelope(key, tau_s) + 1e-9) - threshold_db, 0.0)
    return (10 ** (-over * (1 - 1 / ratio) / 20)).astype(np.float32)[:, None]


def reverb(rng: np.random.Generator, x: np.ndarray, seconds: float, wet: float) -> np.ndarray:
    """Synthetic room: decaying stereo noise (no third-party impulse responses), convolved and added at ``wet``."""
    n = max(64, int(seconds * RATE))
    ir = rng.standard_normal((n, 2)).astype(np.float32) * np.exp(-6.9 * np.arange(n) / n).astype(np.float32)[:, None]
    ir[: int(rng.uniform(0.005, 0.03) * RATE)] = 0
    ir /= np.sqrt(np.sum(ir ** 2, axis=0, keepdims=True)) + 1e-9
    y = fftconvolve(x, ir, axes=0)[: len(x)]
    return (x + wet * y).astype(np.float32)


def stem_chain(rng: np.random.Generator, x: np.ndarray) -> np.ndarray:
    """A random channel strip. Each stage is applied with its own probability."""
    for _ in range(int(rng.integers(0, 3))):
        x = biquad(x, "peak", float(10 ** rng.uniform(np.log10(60), np.log10(12000))), float(rng.uniform(-8, 8)),
                   float(rng.uniform(0.5, 2.5)))
    if rng.random() < 0.1:
        x = biquad(x, "lowpass", float(rng.uniform(4000, 16000)))
    if rng.random() < 0.1:
        x = biquad(x, "highpass", float(rng.uniform(30, 200)))
    if rng.random() < 0.4:
        level = 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-9)
        x = x * comp_gain(x, float(level + rng.uniform(-6, 3)), float(rng.uniform(2, 6)), float(rng.uniform(0.01, 0.15)))
    if rng.random() < 0.2:
        peak = float(np.abs(x).max()) + 1e-9
        drive = float(rng.uniform(1.0, 4.0))
        x = (np.tanh(drive * x / peak) * peak / np.tanh(drive)).astype(np.float32)
    mid, side = (x[:, :1] + x[:, 1:]) / 2, (x[:, :1] - x[:, 1:]) / 2
    side = side * float(rng.uniform(0.0, 1.5))
    pan = float(rng.uniform(-0.4, 0.4))
    x = np.concatenate([(mid + side) * (1 - max(pan, 0)), (mid - side) * (1 + min(pan, 0))], axis=1).astype(np.float32)
    if rng.random() < 0.35:
        x = reverb(rng, x, float(rng.uniform(0.2, 1.8)), float(rng.uniform(0.05, 0.4)))
    return x


def bus(rng: np.random.Generator, stems: np.ndarray, ceiling: float = 0.99) -> np.ndarray:
    """(4, t, 2) drums, bass, vocals, melody -> the same with shared mix-bus gain moves (sum stays the mix)."""
    stems = stems.copy()
    if rng.random() < 0.3:                                      # side-chain: drums duck bass and melody
        g = comp_gain(stems[0], float(rng.uniform(-30, -18)), float(rng.uniform(2, 8)), 0.05)
        stems[1] *= g
        stems[3] *= g
    mix = stems.sum(0)
    if rng.random() < 0.5:                                      # glue compression
        level = 20 * np.log10(np.sqrt(np.mean(mix ** 2)) + 1e-9)
        stems *= comp_gain(mix, float(level + rng.uniform(-3, 6)), float(rng.uniform(1.5, 4)), float(rng.uniform(0.05, 0.3)))
        mix = stems.sum(0)
    peak = float(np.abs(mix).max())
    if peak > ceiling:
        stems *= ceiling / peak
    return stems
