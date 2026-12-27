"""Colour effects on one deck, written as ``play["colour"]``: flanger, phaser, autopan, bitcrusher, distortion, width.

Each is a ``lean.daw`` insert that acts from mix bar ``at`` for ``beats`` and leaves the sound alone outside. The sweeps
take their place from the beats of the mix, so they stay on them while the tempo moves, wherever a render starts.

Limits: simple textbook forms, measured only for doing what is written; how they sound is not judged.
"""
from __future__ import annotations

import numpy as np
from scipy.signal import lfilter

from ..daw.devices import Device

KINDS = ("flanger", "phaser", "autopan", "bitcrusher", "distortion", "width")
SWEPT = ("flanger", "phaser", "autopan")
EDGE_S = 0.005
FLANGE_S = (0.0005, 0.005)          # the delay swings between these
PHASE_HZ = (200.0, 3000.0)
STAGES, BLOCK = 6, 64


class Colour(Device):
    """``amount`` 0..1 (width: 0 mono, 0.5 as it is, 1 twice as wide); ``marks``: the frame of every quarter of a sweep."""
    name = "colour"

    def __init__(self, kind: str, start: int, stop: int, amount: float, marks: list[int], mix: list[tuple[int, float]] = ()):
        if kind not in KINDS:
            raise ValueError(f"colour is one of {', '.join(KINDS)}")
        self.kind, self.start, self.stop, self.amount = kind, int(start), int(stop), float(amount)
        self.marks = np.asarray(marks, np.float64)
        self.mix = [(float(f), float(v)) for f, v in mix]

    def reset(self):
        self.tail = np.zeros((int(FLANGE_S[1] * self.rate) + 2, 2))
        self.zi = np.zeros((STAGES, 1, 2))
        self.held = np.zeros(2)

    def _turns(self, t: np.ndarray) -> np.ndarray:
        """Sweeps gone since the effect started, counted on the beats."""
        return np.interp(t, self.marks, np.arange(len(self.marks)) / 4)

    def _sweep(self, t: np.ndarray) -> np.ndarray:
        """0..1, starting at 0 where the effect starts."""
        return 0.5 - 0.5 * np.cos(2 * np.pi * self._turns(t))

    def _wet(self, x: np.ndarray, t: np.ndarray) -> np.ndarray:
        a = self.amount
        if self.kind == "flanger":
            full = np.concatenate((self.tail, x))
            self.tail = full[-len(self.tail):].copy()
            delay = (FLANGE_S[0] + (FLANGE_S[1] - FLANGE_S[0]) * self._sweep(t)) * self.rate
            place = np.arange(len(x)) + len(self.tail) - delay
            late = np.stack([np.interp(place, np.arange(len(full)), full[:, c]) for c in (0, 1)], axis=1)
            return (x + a * late) / (1 + a)
        if self.kind == "phaser":
            y = x.copy()
            for lo in range(0, len(x), BLOCK):
                hz = PHASE_HZ[0] * (PHASE_HZ[1] / PHASE_HZ[0]) ** float(self._sweep(t[lo:lo + 1])[0])
                k = np.tan(np.pi * hz / self.rate)
                c = (k - 1) / (k + 1)
                piece = y[lo:lo + BLOCK]
                for s in range(STAGES):
                    piece, self.zi[s] = lfilter([c, 1.0], [1.0, c], piece, axis=0, zi=self.zi[s])
                y[lo:lo + BLOCK] = piece
            return (x + a * y) / (1 + a)
        if self.kind == "autopan":
            side = np.sin(2 * np.pi * self._turns(t))
            return x * (1 - a * np.maximum(np.stack((side, -side), axis=1), 0))
        if self.kind == "bitcrusher":
            hold, levels = 1 + int(round(a * 15)), 2.0 ** (15 - 11 * a)
            rest = (t - self.start) % hold
            back = np.arange(len(x)) - rest          # the frame each held sample was taken on
            taken = np.where((back >= 0)[:, None], x[np.maximum(back, 0)], self.held)
            self.held = taken[-1].copy()
            return np.round(taken * levels) / levels
        if self.kind == "distortion":
            drive = 1 + 20 * a
            return 0.5 * np.tanh(drive * x) / np.tanh(0.5 * drive)
        mid, side = x.mean(1, keepdims=True), (x[:, :1] - x[:, 1:]) / 2
        return mid + 2 * a * side * np.array([1.0, -1.0])

    def process(self, x, a):
        t = np.arange(a, a + len(x))
        edge = EDGE_S * self.rate
        mix = np.clip(np.minimum(t - self.start, self.stop - t) / edge, 0, 1)
        if self.mix:
            mix = mix * np.interp(t, *zip(*self.mix))
        if not mix.any():
            self.tail = np.concatenate((self.tail, x))[-len(self.tail):]
            return x
        return x + mix[:, None] * (self._wet(x, t) - x)
