"""The filter family (DJAI-576): sweep, notch, peak, formant, drive and noise. ``hz`` is where the filter sits: move it for
the sweep (it moves evenly in pitch).

Limits: textbook filters and a noise layer, measured for doing what is written; how they sound is not judged.
"""
from __future__ import annotations

import numpy as np
from scipy.signal import butter, sosfilt

from .fx_base import BLOCK, Span
from .fx_registry import Fx, Param, register

KINDS = ("sweep", "notch", "peak", "formant", "drive", "noise")
PARAMS = {"hz": Param(40.0, 16000.0, 800.0, hz=True), "q": Param(0.5, 12.0, 2.0), "amount": Param(0.0, 1.0, 1.0),
          "vowel": Param(0.0, 1.0, 0.0), "gain": Param(0.0, 18.0, 12.0), "drive": Param(0.0, 1.0, 0.5),
          "level": Param(-40.0, 0.0, -18.0)}
OWN = {"sweep": ("hz", "q", "amount"), "notch": ("hz", "q", "amount"), "peak": ("hz", "q", "gain"),
       "formant": ("vowel", "amount"), "drive": ("hz", "q", "drive"), "noise": ("hz", "q", "level")}
WORDS = {"sweep": "a band that walks up or down through a loop (move hz)", "notch": "a hollow swoosh through the mix (move hz)",
         "peak": "a ringing bump that screams on the way up (move hz)",
         "formant": "make the sound talk from ah to oo (move vowel)", "drive": "a dirty resonant low-pass into a break",
         "noise": "a wind of noise under a build, its pitch moved by hz"}
VOWELS = ((800.0, 1150.0), (350.0, 800.0))          # the two strongest bands of "ah" and of "oo"
LEVEL_S = 0.4               # ``drive`` keeps the deck's loudness, followed over about this long
MAKEUP_MAX, MAKEUP_MIN = 4.0, 1 / 30          # +12 dB; down as far as the drive lifts a quiet deck (+29 dB)


def _biquad(kind: str, hz: float, q: float, rate: int, gain_db: float = 0.0) -> np.ndarray:
    w = 2 * np.pi * min(max(hz, 20.0), 0.45 * rate) / rate
    alpha, c = np.sin(w) / (2 * q), np.cos(w)
    if kind == "band":
        b, a = (alpha, 0.0, -alpha), (1 + alpha, -2 * c, 1 - alpha)
    elif kind == "notch":
        b, a = (1.0, -2 * c, 1.0), (1 + alpha, -2 * c, 1 - alpha)
    elif kind == "low":
        b, a = ((1 - c) / 2, 1 - c, (1 - c) / 2), (1 + alpha, -2 * c, 1 - alpha)
    else:
        big = 10 ** (gain_db / 40)
        b, a = (1 + alpha * big, -2 * c, 1 - alpha * big), (1 + alpha / big, -2 * c, 1 - alpha / big)
    return np.array([[*(np.asarray(b) / a[0]), 1.0, a[1] / a[0], a[2] / a[0]]])


class Filter(Span):
    name = "fx_filter"

    def __init__(self, kind: str, start: int, stop: int, **given):
        if kind not in KINDS:
            raise ValueError(f"filter is one of {', '.join(KINDS)}")
        super().__init__(start, stop, {n: PARAMS[n] for n in OWN[kind]}, given)
        self.kind = kind

    def reset(self):
        self.zi = [np.zeros((1, 2, 2)) for _ in range(2)]
        self.power, self.sum, self.blocks = np.zeros(2), np.zeros(2), 0         # of what went into the drive and came out
        self.makeup = self.last = None

    def _level(self, x: np.ndarray, y: np.ndarray, t: np.ndarray, q: float, hz: float) -> np.ndarray:
        """``y`` at the loudness of ``x``: dirt and resonance change the colour, not how loud the deck is. The gain is
        worked out on whole blocks of the fixed grid, so any chunking of a render gives the same."""
        if self.makeup is None:          # until the deck itself has been heard: what the drive does to a soft noise
            noise = sosfilt(butter(1, 600, fs=self.rate, output="sos"), np.random.default_rng(2).standard_normal((8192, 2)), axis=0)
            noise *= 0.2 / noise.std()
            out = sosfilt(_biquad("low", hz, q, self.rate), self._shape(noise), axis=0)
            self.makeup = self.last = float(np.clip(noise.std() / max(out.std(), 1e-9), MAKEUP_MIN, MAKEUP_MAX))
        place = t % BLOCK
        gain = self.last + (self.makeup - self.last) * (place + 1) / BLOCK             # no step
        self.sum += (np.sum(x ** 2), np.sum(y ** 2))
        if place[-1] == BLOCK - 1:
            if self.sum[0] > 1e-6:
                self.blocks += 1
                keep = min(np.exp(-BLOCK / (LEVEL_S * self.rate)), 1 - 1 / self.blocks)         # a plain mean at first
                self.power = keep * self.power + (1 - keep) * self.sum
            self.sum = np.zeros(2)
            self.last = self.makeup
            if self.power[1] > 1e-10:
                self.makeup = float(np.clip(np.sqrt(self.power[0] / self.power[1]), MAKEUP_MIN, MAKEUP_MAX))
        return y * gain[:, None]

    def _shape(self, x: np.ndarray) -> np.ndarray:
        push = 1 + 12 * self.drive_now
        return np.tanh(push * x) / np.tanh(push * 0.5) * 0.5

    def _through(self, k: int, sos: np.ndarray, x: np.ndarray) -> np.ndarray:
        y, self.zi[k] = sosfilt(sos, x, axis=0, zi=self.zi[k])
        return y

    def block(self, x, t, heard):
        first, rate = int(t[0]) // BLOCK * BLOCK, self.rate
        inside = self.span(t)[:, None]
        if self.kind == "noise":
            raw = np.random.default_rng(first).standard_normal((BLOCK, 2))[t - first]     # by place: chunk-proof
            y = self._through(0, _biquad("band", self.at("hz", first), self.at("q", first), rate), raw)
            return x + y * inside * 10 ** (self.over("level", t) / 20)[:, None]
        if self.kind == "formant":
            u = self.at("vowel", first)
            bands = [VOWELS[0][k] * (VOWELS[1][k] / VOWELS[0][k]) ** u for k in (0, 1)]
            y = sum(self._through(k, _biquad("band", hz, 8.0, rate), x) * 4 for k, hz in enumerate(bands))
            wet = inside * self.over("amount", t)[:, None]
            return x * (1 - wet) + y * wet
        hz, q = self.at("hz", first), self.at("q", first)
        if self.kind == "drive":
            self.drive_now = self.at("drive", first)
            y = self._through(0, _biquad("low", hz, q, rate), self._shape(x))
            return x * (1 - inside) + self._level(x, y, t, q, hz) * inside
        if self.kind == "peak":
            y = self._through(0, _biquad("peak", hz, q, rate, self.at("gain", first)), x)
            return x * (1 - inside) + y * inside
        y = self._through(0, _biquad("band" if self.kind == "sweep" else "notch", hz, q, rate), x)
        wet = inside * self.over("amount", t)[:, None]
        return x * (1 - wet) + y * wet


def _make(kind: str):
    def make(fx: Fx) -> Filter:
        return Filter(kind, fx.start, fx.stop, **{name: fx.lane(name) for name in OWN[kind]})

    return make


for _kind in KINDS:
    register(f"filter.{_kind}", _make(_kind), {n: PARAMS[n] for n in OWN[_kind]}, words=WORDS[_kind])
