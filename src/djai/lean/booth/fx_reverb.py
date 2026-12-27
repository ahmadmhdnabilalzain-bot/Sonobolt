"""The reverb family (DJAI-576): hall, plate, spring, inverse, gated, shimmer and the drop.

``decay`` is the seconds until the room is 60 dB down; ``level`` (dB) how loud it is next to the sound; ``low_hz`` and
``high_hz`` what of it is kept (the knob of a colour reverb: move them). The rooms are made of noise that fades, the same
every time.

Limits: textbook rooms, measured on test sounds for doing what is written; how they sound is not judged. ``shimmer``
shifts with a two-tap delay line, which wavers on long low notes.
"""
from __future__ import annotations

import numpy as np
from scipy.signal import butter, fftconvolve, oaconvolve, sosfilt

from .fx_base import BLOCK, Span
from .fx_registry import Fx, Param, register

KINDS = ("hall", "plate", "spring", "inverse", "gated", "shimmer", "drop")
PARAMS = {"decay": Param(0.2, 8.0, 2.0, movable=False), "level": Param(-30.0, 6.0, -8.0),
          "low_hz": Param(20.0, 2000.0, 200.0, hz=True), "high_hz": Param(1000.0, 18000.0, 8000.0, hz=True)}
WORDS = {"hall": "space behind a voice or a break, and a tail to leave a song on",
         "plate": "a bright short sheen on a snare or a word",
         "spring": "a boinging dub splash on a stab",
         "inverse": "a swell that runs up into a hit before the drop",
         "gated": "a big room that shuts at once: punch on drums",
         "shimmer": "a rising halo, an octave up, over a breakdown",
         "drop": "the release before a drop: the room grows over the span, the dry sound leaves, the tail rings"}
GRAIN_S = 0.05


def impulse(kind: str, decay: float, rate: int) -> np.ndarray:
    """``(frames, 2)``, the room, energy 1 a side."""
    rng = np.random.default_rng(1)
    n = int((0.35 if kind == "gated" else decay) * rate)
    t = np.arange(n) / rate
    fall = 10 ** (-3 * t / (decay if kind != "gated" else 4.0))
    x = rng.standard_normal((n, 2)) * fall[:, None]
    if kind == "plate":
        x = sosfilt(butter(2, 600, "high", fs=rate, output="sos"), x, axis=0)
    elif kind == "spring":                       # echoes a spring length apart, each smeared
        step = int(0.033 * rate)
        comb = np.zeros(n)
        comb[::step] = 1
        x = x * (0.15 + fftconvolve(comb, np.hanning(int(0.008 * rate)))[:n])[:, None]
    elif kind == "inverse":
        x = x[::-1].copy()
    elif kind in ("hall", "shimmer", "drop"):
        x[:int(0.02 * rate)] *= 0.2              # the walls are far away
    return x / np.sqrt((x ** 2).sum(0, keepdims=True))


class Reverb(Span):
    name = "fx_reverb"

    def __init__(self, kind: str, start: int, stop: int, **given):
        if kind not in KINDS:
            raise ValueError(f"reverb is one of {', '.join(KINDS)}")
        super().__init__(start, stop, PARAMS, given)
        self.kind = kind

    def reset(self):
        self.room = impulse(self.kind, self.most("decay"), self.rate)
        self.past = np.zeros((len(self.room), 2))       # what went in
        self.dry_past = np.zeros((int(2 * GRAIN_S * self.rate) + BLOCK, 2))
        self.zi = None
        self.ringing = False

    def _octave_up(self, heard: np.ndarray, t: np.ndarray) -> np.ndarray:
        full = np.concatenate((self.dry_past, heard))
        self.dry_past = full[-len(self.dry_past):].copy()
        grain, out = GRAIN_S * self.rate, np.zeros_like(heard)
        for k in (0, 1):
            tap = (np.mod(-(t - self.start), grain) + k * grain / 2) % grain
            place = np.arange(len(heard)) + len(full) - len(heard) - tap - 1
            read = np.stack([np.interp(place, np.arange(len(full)), full[:, c]) for c in (0, 1)], axis=1)
            out += read * (np.sin(np.pi * tap / grain) ** 2)[:, None]
        return out

    def process(self, x, a):
        """The whole chunk at once: one convolution, not one a block; only the tone filter goes block by block."""
        out = np.array(x, np.float64)
        begin = max(a, self.start)
        if begin >= a + len(x):
            return out
        x = x[begin - a:]
        t = np.arange(begin, begin + len(x))
        heard = x * self.span(t)[:, None]
        into = 0.5 * heard + 0.5 * self._octave_up(heard, t) if self.kind == "shimmer" else heard
        u = np.clip((t - self.start) / (self.stop - self.start), 0, 1)
        if self.kind == "drop":
            into = into * (0.25 + 0.75 * u)[:, None]
        full = np.concatenate((self.past, into))
        self.past = full[-len(self.past):].copy()
        wet = np.zeros_like(x)
        if np.abs(full).max() > 1e-7:          # nothing in the room and nothing coming: no sum to do
            tail = full[len(full) - len(into) - len(self.room) + 1:]
            wet = np.stack([oaconvolve(tail[:, c], self.room[:, c], "valid") for c in (0, 1)], axis=1)
        at, designed = 0, None
        if self.zi is None:
            self.zi = np.zeros((2, 2, 2))
        fixed = self.set["low_hz"].is_static and self.set["high_hz"].is_static
        while at < len(t):
            stop = min(len(t), (int(t[at]) // BLOCK + 1) * BLOCK - begin)
            first = int(t[at]) // BLOCK * BLOCK
            if fixed:
                stop = len(t)
            band = (self.at("low_hz", first), min(self.at("high_hz", first), 0.45 * self.rate))
            if band != designed:         # a filter is made only when the knob has moved
                designed = band
                sos = np.vstack([butter(2, band[0], "high", fs=self.rate, output="sos"),
                                 butter(2, band[1], "low", fs=self.rate, output="sos")])
            wet[at:stop], self.zi = sosfilt(sos, wet[at:stop], axis=0, zi=self.zi)
            at = stop
        self.ringing = bool(np.abs(wet).max() > 1e-6 or np.abs(into).max() > 1e-6)
        dry = x
        if self.kind == "drop":          # the dry sound leaves over the last quarter and stays away until the end
            gone = np.clip((u - 0.75) * 4, 0, 1)
            dry = x * np.where(t < self.stop, 1 - gone, 1.0)[:, None]
        out[begin - a:] = dry + wet * 10 ** (self.over("level", t) / 20)[:, None]
        return out

    def tail_silent(self):
        return not self.ringing


def _make(kind: str):
    def make(fx: Fx) -> Reverb:
        return Reverb(kind, fx.start, fx.stop, decay=fx.value("decay"),
                      **{name: fx.lane(name) for name in ("level", "low_hz", "high_hz")})

    return make


def _tail(item: dict) -> float:
    return float(item.get("decay", PARAMS["decay"].default)) * 3.0      # beats, at up to 180 BPM


for _kind in KINDS:
    register(f"reverb.{_kind}", _make(_kind), PARAMS, words=WORDS[_kind], tail_beats=_tail)
