"""A control that moves while the part plays (DJAI-683): level, high-pass, low-pass, pan, width.

The renderer reads the score's points and shapes and gives the **finished curve**, one value per frame; this makes the
sound follow it without clicks. Level, pan and width steps are rounded over 3 ms, frequency steps over 10 ms.

The moving filters (24 dB an octave) are **not** one filter whose numbers are turned: a biquad turned quickly from 20 kHz to
200 Hz throws out what it holds (measured on the ``daw``'s: a step 27 times the signal's own). Fixed filters a sixth of an
octave apart run beside each other and the sound is faded from one to the next, so nothing can burst. A filter that stands still is
exactly itself; a filter that is out of the way (high-pass under 20 Hz, low-pass over 18 kHz) is not in the path at all.

A part is gone through piece by piece, each filter keeping its state, and only as far as it sounds, so that a long track
costs little more memory than itself.

Limits: between two of the fixed filters the corner is up to 0.3 dB off a true one. Measured on test
signals; how a sweep sounds is not judged.
"""
from __future__ import annotations

import os

import numpy as np
from scipy.ndimage import uniform_filter1d
from scipy.signal import butter, oaconvolve, sosfilt

from ..daw.devices import Pan
from .devices_base import PIECE, RING_S, Choice, Data, Strip, gain, sounding, spread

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


def _butter(f: float, kind: str, rate: int) -> np.ndarray:
    return butter(4, float(np.clip(f, FIRST_HZ, 0.45 * rate)), kind, fs=rate, output="sos")


def _drawn(drawn: np.ndarray, a: int, b: int) -> np.ndarray:
    """The drawn curve over [a, b): the last value holds."""
    got = drawn[a:b]
    return got if len(got) == b - a else np.concatenate((got, np.full(b - a - len(got), drawn[-1])))


class _Corner:
    """The corner of a moving filter and the share of the filtered sound, frame for frame, for any stretch of the part:
    nothing as long as the part is ever made of them."""

    def __init__(self, drawn: np.ndarray, n: int, what: str, rate: int):
        self.drawn, self.n, self.rate = drawn, n, rate
        self.out_hz, self.in_hz = OPEN_HZ[what]
        self.glide = int(0.010 * rate)                  # a jump of the frequency (a "hold") becomes a glide, in pitch
        self.ease = int(EASE_S * rate)
        self.late = self.glide // 2 + 1                 # out before the place a jump would leave by itself
        values = drawn[:n]
        self.least, self.most = float(values.min()), float(values.max())
        self.eased = self.ease >= 2                     # set False where the share never changes

    def hz(self, a: int, b: int) -> np.ndarray:
        if self.most <= self.least:
            return np.full(b - a, self.least)
        lo, hi = max(a - self.glide, 0), min(b + self.glide, self.n)
        glided = uniform_filter1d(np.log2(np.maximum(_drawn(self.drawn, lo, hi), FIRST_HZ)), self.glide, mode="nearest")
        return np.exp2(glided[a - lo:b - lo])

    def share(self, hz: np.ndarray) -> np.ndarray:
        return np.clip((hz - self.out_hz) / (self.in_hz - self.out_hz), 0.0, 1.0)

    def wet(self, a: int, b: int) -> np.ndarray:
        """The filtered share over [a, b). The filter leaves the path over ``EASE_S``, and is out before the place where it
        would leave by itself, so that a jump back on a beat finds the whole sound on the beat; where it closes, nothing
        changes. Without the ease a jump crosses the last frequencies in under a millisecond, and a held bass note arrives
        with a thump."""
        if not self.eased:
            return self.share(self.hz(a, b))
        end = b + self.late + self.ease
        wet = self.share(self.hz(a, min(end, self.n)))
        if end > self.n:
            wet = np.concatenate((wet, np.full(end - self.n, wet[-1])))
        weights = np.hanning(self.ease + 2)[1:-1]
        ahead = oaconvolve(wet, weights[::-1] / weights.sum(), mode="valid")      # [k]: the mean of the frames from a + k on
        ahead[ahead < 1e-9] = 0.0                                                 # exactly the untouched sound once it is out
        at = np.minimum(np.arange(a, b) + self.late, self.n - 1) - a
        return np.minimum(wet[:b - a], ahead[at])                                 # only a way out is eased


def _filtered(x: np.ndarray, corner: _Corner, kind: str) -> np.ndarray:
    """``x`` through the moving ``kind`` ("high" or "low") filter and as much of it in the path as the share says; piece by
    piece, each fixed filter keeping its own state, and only as far as the part sounds."""
    rate, n = corner.rate, len(x)
    out = np.zeros_like(x)
    if (span := sounding(x)) is None:
        return out
    start, end = span[0], min(n, span[1] + int(RING_S * rate))
    first, last = {}, {}                                        # the frames in which each fixed filter is heard
    low_hz, high_hz, low_wet, high_wet = np.inf, -np.inf, np.inf, -np.inf
    for a in range(0, n, PIECE):
        hz = corner.hz(a, min(a + PIECE, n))
        share = corner.share(hz)
        low_hz, high_hz = min(low_hz, float(hz.min())), max(high_hz, float(hz.max()))
        low_wet, high_wet = min(low_wet, float(share.min())), max(high_wet, float(share.max()))
        place = np.log2(np.maximum(hz, FIRST_HZ) / FIRST_HZ) * STEPS_AN_OCTAVE
        for k in range(int(place.min()), int(np.ceil(place.max())) + 1):
            heard = np.flatnonzero(np.abs(place - k) < 1.0)
            if len(heard):
                first.setdefault(k, a + int(heard[0]))
                last[k] = a + int(heard[-1]) + 1
    corner.eased = corner.eased and high_wet > low_wet
    still = high_hz - low_hz < 1e-6 * float(corner.hz(0, 1)[0])
    settle = int(SETTLE_S * rate)
    if still:
        banks = {None: (_butter(float(corner.hz(0, 1)[0]), kind, rate), 0, n)}
    else:                       # the weights of neighbouring banks add up to 1
        banks = {k: (_butter(FIRST_HZ * 2 ** (k / STEPS_AN_OCTAVE), kind, rate), max(0, first[k] - settle), last[k])
                 for k in sorted(first)}
    state = {k: np.zeros((len(sos), 2, 2)) for k, (sos, _, _) in banks.items()}
    step = 2 * (os.cpu_count() or 1)
    for a in range(start, end, PIECE):                          # before ``start`` there is nothing, in the part or in a filter
        b = min(a + PIECE, end)
        dry = x[a:b].astype(np.float64)
        hz = None if still else corner.hz(a, b)
        place = None if still else np.log2(np.maximum(hz, FIRST_HZ) / FIRST_HZ) * STEPS_AN_OCTAVE

        def bank(k):
            sos, frm, to = banks[k]
            lo, hi = max(a, frm), min(b, to)
            got, state[k] = sosfilt(sos, dry[lo - a:hi - a], axis=0, zi=state[k])
            if k is not None:
                got *= np.maximum(0.0, 1.0 - np.abs(place[lo - a:hi - a] - k))[:, None]
            return lo - a, hi - a, got

        here = [k for k, (_, frm, to) in banks.items() if frm < b and to > a]
        wet_sound = np.zeros_like(dry)
        for i in range(0, len(here), step):                     # a few at a time, added in the same order every time
            for lo, hi, got in spread(bank, here[i:i + step]):
                wet_sound[lo:hi] += got
        wet_sound -= dry
        wet_sound *= corner.wet(a, b)[:, None]
        wet_sound += dry
        out[a:b] = wet_sound
    return out


class Move(Strip):
    kind = "move"
    words = "a control drawn over time, as the score's moves: level dB, highpass or lowpass Hz, pan -1 to 1, width 0 to 2"
    PARAMS = {
        "what": Choice(WHAT, "level"),
        "curve": Data(None, "one value per frame of the part (the last one holds)", _curve),
    }
    pieces = True

    def apply(self, x):
        what, drawn = self.set["what"], self.set["curve"]
        if drawn is None:
            return x
        n = len(x)
        if what in NEUTRAL and np.all(drawn[:n] == NEUTRAL[what]):     # a shorter curve holds its last value, one of these
            return x
        if what in OPEN_HZ:
            corner = _Corner(drawn, n, what, self.rate)
            if corner.most <= corner.out_hz if what == "highpass" else corner.least >= corner.out_hz:
                return x
            return _filtered(x, corner, "high" if what == "highpass" else "low")
        round_ms = int(0.003 * self.rate)
        out = np.empty_like(x)
        for a in range(0, n, PIECE):
            b = min(a + PIECE, n)
            lo, hi = max(a - round_ms, 0), min(b + round_ms, n)
            curve = _drawn(drawn, lo, hi)
            curve = uniform_filter1d(gain(curve) if what == "level" else curve, round_ms, mode="nearest")[a - lo:b - lo]
            dry = x[a:b].astype(np.float64)
            if what == "level":
                dry *= curve[:, None]
            elif what == "pan":
                left, right = Pan.gains(curve)
                dry *= np.stack((left, right), axis=1)
            else:
                move = (dry[:, 0] - dry[:, 1]) / 2 * (curve - 1)
                dry += np.stack((move, -move), axis=1)
            out[a:b] = dry
        return out
