"""The small effects the sounds on Surge carry with them (DJAI-683): our own numpy and scipy, no code of anyone's.

Surge's own effect slots load on a thread of their own and did not hold their values when set by parameter, so the sounds bring
theirs. Each takes and gives (frames, 2) float32 and gives the same samples for the same input. Width is only ever added to the
side signal (left minus right), so the sum to mono is untouched by it.
"""
from __future__ import annotations

from collections.abc import Sequence

import numpy as np
from scipy.ndimage import minimum_filter1d, uniform_filter1d
from scipy.signal import butter, fftconvolve, istft, lfilter, resample_poly, sosfilt, stft

from .sound_registry import Event


def _biquad(x: np.ndarray, b: Sequence[float], a: Sequence[float]) -> np.ndarray:
    return lfilter(np.asarray(b) / a[0], np.asarray(a) / a[0], x, axis=0).astype(np.float32)


def shelf(x: np.ndarray, rate: int, hz: float, db: float, high: bool = True) -> np.ndarray:
    """A first-order-slope shelf (the RBJ cookbook's formulas)."""
    amp = 10.0 ** (db / 40.0)
    w = 2 * np.pi * hz / rate
    cos, alpha = np.cos(w), np.sin(w) / 2 * np.sqrt(2.0)
    sign = 1.0 if high else -1.0
    root = 2 * np.sqrt(amp) * alpha
    b = [amp * ((amp + 1) + sign * (amp - 1) * cos + root), -2 * sign * amp * ((amp - 1) + sign * (amp + 1) * cos),
         amp * ((amp + 1) + sign * (amp - 1) * cos - root)]
    a = [(amp + 1) - sign * (amp - 1) * cos + root, 2 * sign * ((amp - 1) - sign * (amp + 1) * cos),
         (amp + 1) - sign * (amp - 1) * cos - root]
    return _biquad(x, b, a)


def bell(x: np.ndarray, rate: int, hz: float, db: float, q: float = 1.0) -> np.ndarray:
    """A peak or a dip around ``hz``."""
    amp = 10.0 ** (db / 40.0)
    w = 2 * np.pi * hz / rate
    alpha = np.sin(w) / (2 * q)
    return _biquad(x, [1 + alpha * amp, -2 * np.cos(w), 1 - alpha * amp], [1 + alpha / amp, -2 * np.cos(w), 1 - alpha / amp])


def highpass(x: np.ndarray, rate: int, hz: float, order: int = 2) -> np.ndarray:
    return sosfilt(butter(order, hz, "high", fs=rate, output="sos"), x, axis=0).astype(np.float32)


def lowpass(x: np.ndarray, rate: int, hz: float, order: int = 2) -> np.ndarray:
    return sosfilt(butter(order, min(hz, 0.45 * rate), "low", fs=rate, output="sos"), x, axis=0).astype(np.float32)


def saturate(x: np.ndarray, drive_db: float, level: float = 0.3) -> np.ndarray:
    """Soft clipping at twice the rate, so that what it adds above half the rate does not fold back. Samples far under
    ``level`` pass unchanged; louder ones are pressed together."""
    if drive_db <= 0 or not len(x):
        return x
    g = 10.0 ** (drive_db / 20.0) / level
    up = resample_poly(x, 2, 1, axis=0)
    return resample_poly(np.tanh(g * up) / g, 1, 2, axis=0)[:len(x)].astype(np.float32)


def delayed(x: np.ndarray, frames: np.ndarray | float) -> np.ndarray:
    """A mono signal read ``frames`` late (a number, or one per frame), linear between samples."""
    at = np.arange(len(x)) - frames
    return np.interp(at, np.arange(len(x)), x, left=0.0).astype(np.float32)


def _allpass(x: np.ndarray, delay: int, g: float) -> np.ndarray:
    b = np.zeros(delay + 1)
    a = np.zeros(delay + 1)
    b[0], b[-1], a[0], a[-1] = -g, 1.0, 1.0, -g
    return lfilter(b, a, x).astype(np.float32)


def widen(x: np.ndarray, rate: int, amount: float, above: float = 350.0) -> np.ndarray:
    """A smeared copy of the middle (three all-passes), above ``above`` Hz, added to one side and taken from the other."""
    if amount <= 0 or not len(x):
        return x
    mid, side = (x[:, 0] + x[:, 1]) / 2, (x[:, 0] - x[:, 1]) / 2
    smear = mid
    for ms, g in ((3.1, 0.62), (7.7, 0.58), (13.3, 0.5)):
        smear = _allpass(smear, int(ms * rate / 1000), g)
    smear = highpass(smear, rate, above, 4)
    side = side + np.float32(amount) * smear
    return np.stack([mid + side, mid - side], axis=1)


def narrow(x: np.ndarray, keep: float) -> np.ndarray:
    """``keep`` of the side signal: a stack of voices panned too far apart, drawn in."""
    mid, side = (x[:, 0] + x[:, 1]) / 2, np.float32(keep) * (x[:, 0] - x[:, 1]) / 2
    return np.stack([mid + side, mid - side], axis=1)


def mono_safe(x: np.ndarray, rate: int, most_db: float = 1.0) -> np.ndarray:
    """The side signal held down, third octave by third octave and from moment to moment, wherever a sum to mono would lose
    more than ``most_db`` dB there. The middle is not touched."""
    if len(x) < 2:
        return x
    mid, side = (x[:, 0] + x[:, 1]) / 2, (x[:, 0] - x[:, 1]) / 2
    frame, step = 4096, 1024
    pad = np.zeros(frame, np.float32)
    f, _, m = stft(np.concatenate([pad, mid, pad]), rate, nperseg=frame, noverlap=frame - step)
    _, _, s = stft(np.concatenate([pad, side, pad]), rate, nperseg=frame, noverlap=frame - step)
    band = np.round(3 * np.log2(np.maximum(f, 40.0) / 50.0)).astype(int)
    allowed = 10.0 ** (0.8 * most_db / 10.0) - 1.0          # side over middle, with a margin for the frames' overlap
    for b in np.unique(band):
        at = band == b
        middle, sides = (np.abs(m[at]) ** 2).sum(axis=0), (np.abs(s[at]) ** 2).sum(axis=0)
        gain = np.minimum(1.0, np.sqrt(allowed * middle / (sides + 1e-20)))
        s[at] *= uniform_filter1d(minimum_filter1d(gain, 5), 3)
    _, held = istft(s, rate, nperseg=frame, noverlap=frame - step)
    held = held[frame:frame + len(x)].astype(np.float32)
    return np.stack([mid + held, mid - held], axis=1)


def chorus(x: np.ndarray, rate: int, amount: float, hz: float = 0.6, ms: float = 11.0, sweep_ms: float = 2.5,
           above: float = 350.0) -> np.ndarray:
    """A slowly moving late copy of the middle in the side: movement and width that a mono sum does not hear."""
    if amount <= 0 or not len(x):
        return x
    mid, side = (x[:, 0] + x[:, 1]) / 2, (x[:, 0] - x[:, 1]) / 2
    t = np.arange(len(x)) / rate
    wet = delayed(mid, (ms + sweep_ms * np.sin(2 * np.pi * hz * t)) * rate / 1000)
    side = side + np.float32(amount) * highpass(wet, rate, above, 4)
    return np.stack([mid + side, mid - side], axis=1)


def reverb(x: np.ndarray, rate: int, seconds: float, wet_db: float, predelay_ms: float = 12.0, low_hz: float = 350.0,
           high_hz: float = 9000.0) -> np.ndarray:
    """A room made of seeded noise that dies by 60 dB in ``seconds``; one such tail for each side. The result is longer than
    ``x`` by the tail."""
    if not len(x) or seconds <= 0:
        return x
    n = int(seconds * rate)
    t = np.arange(n) / rate
    tail = np.random.default_rng(683).standard_normal((n, 2)) * np.exp(-6.9 * t / seconds)[:, None]
    tail = lowpass(highpass(tail.astype(np.float32), rate, low_hz), rate, high_hz)
    tail = np.concatenate([np.zeros((int(predelay_ms * rate / 1000), 2), np.float32), tail])
    tail /= np.sqrt((tail ** 2).sum(axis=0, keepdims=True)) + 1e-12
    send = (x[:, 0] + x[:, 1]) / 2
    wet = np.stack([fftconvolve(send, tail[:, ch]) for ch in (0, 1)], axis=1).astype(np.float32)
    wet *= np.float32(10.0 ** (wet_db / 20.0))
    wet[:len(x)] += x
    return wet


def bursts(events: Sequence[Event], rate: int, frames: int, low_hz: float, high_hz: float, decay_ms: float,
           level: float) -> np.ndarray:
    """The attack layer: at every note a very short burst of seeded noise, as loud as the note is hard (squared)."""
    out = np.zeros((frames, 2), np.float32)
    n = int(decay_ms * 3 * rate / 1000)
    if n < 2 or level <= 0:
        return out
    t = np.arange(n) / rate
    # a rise of 2 ms: sharper, and a strike out of silence reads as a click in the finished file
    env = (np.sin(np.pi / 2 * np.minimum(t / 0.002, 1.0)) ** 2 * np.exp(-np.maximum(t - 0.002, 0) * 1000 * 3 / decay_ms)).astype(np.float32)
    sos = butter(2, [low_hz, min(high_hz, 0.45 * rate)], "band", fs=rate, output="sos")
    seen: set[float] = set()
    for e in events:
        at = int(round(e.start * rate))
        if round(e.start, 3) in seen or not 0 <= at < frames:       # one burst for a chord
            continue
        seen.add(round(e.start, 3))
        noise = np.random.default_rng(1000 + e.nth).standard_normal((n, 2)).astype(np.float32)
        burst = sosfilt(sos, noise, axis=0).astype(np.float32) * env[:, None]
        m = min(n, frames - at)
        out[at:at + m] += np.float32(level * e.velocity ** 2) * burst[:m]
    return out
