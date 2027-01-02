"""A control that moves while the part plays (DJAI-683): level, high-pass, low-pass, pan, width.

The renderer reads the score's points and shapes and gives the **finished curve**, one value per frame; this makes the
sound follow it without clicks. Level, pan and width steps are rounded over 3 ms, frequency steps over 10 ms.

The moving filters (24 dB an octave) are **not** one filter whose numbers are turned: a biquad turned quickly from 20 kHz to
200 Hz throws out what it holds (measured on the ``daw``'s: a step 27 times the signal's own). Fixed filters a sixth of an
octave apart run beside each other and the sound is faded from one to the next, so nothing can burst. A filter that stands still is
exactly itself; a filter that is out of the way (high-pass under 20 Hz, low-pass over 18 kHz) is not in the path at all.

Limits: between two of the fixed filters the corner is up to 0.3 dB off a true one. Measured on test
signals; how a sweep sounds is not judged.
"""
from __future__ import annotations

import os

import numpy as np
from scipy.ndimage import uniform_filter1d
from scipy.signal import butter, oaconvolve, sosfilt

from ..daw.devices import Pan
from .devices_base import Choice, Data, Strip, gain, spread

WHAT = ("level", "highpass", "lowpass", "pan", "width")
NEUTRAL = {"level": 0.0, "pan": 0.0, "width": 1.0}
OPEN_HZ = {"highpass": (20.0, 30.0), "lowpass": (18000.0, 16000.0)}      # (out of the path, fully in it)
STEPS_AN_OCTAVE = 6
FIRST_HZ = 10.0
SETTLE_S = 0.25             # a bank's filter is started this long before it is first heard
EASE_S = 0.025              # a moving filter leaves the path over this long


def _curve(name: str, value) -> np.ndarray:
    v = np.asarray(value, np.float64)
    if v.ndim != 1 or not len(v) or not np.isfinite(v).all():
        raise ValueError(f"{name} is one finite value per frame")
    return v


def swept(x: np.ndarray, hz: np.ndarray, kind: str, rate: int) -> np.ndarray:
    """``x`` through a ``kind`` ("high" or "low") filter whose corner is ``hz`` at every frame."""
    def sos(f: float) -> np.ndarray:
        return butter(4, float(np.clip(f, FIRST_HZ, 0.45 * rate)), kind, fs=rate, output="sos")

    if np.ptp(hz) < 1e-6 * hz[0]:
        return sosfilt(sos(hz[0]), x, axis=0)
    place = np.log2(np.maximum(hz, FIRST_HZ) / FIRST_HZ) * STEPS_AN_OCTAVE
    settle = int(SETTLE_S * rate)

    def bank(k: int):
        weight = np.maximum(0.0, 1.0 - np.abs(place - k))          # the weights of neighbouring banks add up to 1
        heard = np.flatnonzero(weight)
        if not len(heard):
            return None
        a, b = max(0, int(heard[0]) - settle), int(heard[-1]) + 1
        return a, b, weight[a:b, None] * sosfilt(sos(FIRST_HZ * 2 ** (k / STEPS_AN_OCTAVE)), x[a:b], axis=0)

    out = np.zeros_like(x)
    banks = range(int(place.min()), int(np.ceil(place.max())) + 1)
    step = 2 * (os.cpu_count() or 1)
    for i in range(0, len(banks), step):                # a few at a time: every bank is as long as the stretch it covers
        for got in spread(bank, banks[i:i + step]):
            if got:
                a, b, part = got
                out[a:b] += part
    return out


def _eased(wet: np.ndarray, rate: int, late: int) -> np.ndarray:
    """The filter leaves the path over ``EASE_S``, and is out ``late`` frames before the place where it would leave by
    itself (the second half of a jump's glide), so that a jump back on a beat finds the whole sound on the beat. Where it
    closes, nothing changes. Without the ease a jump crosses the last frequencies in under a millisecond, and a held bass
    note arrives with a thump."""
    length = int(EASE_S * rate)
    if length < 2 or np.ptp(wet) == 0:
        return wet
    weights = np.hanning(length + 2)[1:-1]
    out = oaconvolve(np.concatenate((wet, np.full(length - 1, wet[-1]))), weights[::-1] / weights.sum(), mode="valid")
    out[out < 1e-9] = 0.0                                    # exactly the untouched sound once it is out
    out = np.concatenate((out[late:], np.full(late, out[-1])))
    return np.minimum(wet, out)                             # the lower of the two: only a way out is eased


class Move(Strip):
    kind = "move"
    words = "a control drawn over time, as the score's moves: level dB, highpass or lowpass Hz, pan -1 to 1, width 0 to 2"
    PARAMS = {
        "what": Choice(WHAT, "level"),
        "curve": Data(None, "one value per frame of the part (the last one holds)", _curve),
    }

    def apply(self, x):
        what, drawn = self.set["what"], self.set["curve"]
        if drawn is None:
            return x
        curve = np.full(len(x), drawn[-1])
        curve[:min(len(x), len(drawn))] = drawn[:len(x)]
        if what in NEUTRAL and np.all(curve == NEUTRAL[what]):
            return x
        if what in OPEN_HZ:
            out_hz, in_hz = OPEN_HZ[what]
            if np.all(curve <= out_hz if what == "highpass" else curve >= out_hz):
                return x
            glide = int(0.010 * self.rate)
            if np.ptp(curve) > 0:               # a jump of the frequency (a "hold") becomes a glide, in pitch
                curve = np.exp2(uniform_filter1d(np.log2(np.maximum(curve, FIRST_HZ)), glide, mode="nearest"))
            wet = _eased(np.clip((curve - out_hz) / (in_hz - out_hz), 0.0, 1.0), self.rate, glide // 2 + 1)
            y = swept(x, curve, "high" if what == "highpass" else "low", self.rate)
            return x + wet[:, None] * (y - x)
        round_ms = int(0.003 * self.rate)
        if what == "level":
            return x * uniform_filter1d(gain(curve), round_ms, mode="nearest")[:, None]
        curve = uniform_filter1d(curve, round_ms, mode="nearest")
        if what == "pan":
            left, right = Pan.gains(curve)
            return x * np.stack((left, right), axis=1)
        move = (x[:, 0] - x[:, 1]) / 2 * (curve - 1)
        return x + np.stack((move, -move), axis=1)
