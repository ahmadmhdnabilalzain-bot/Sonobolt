"""The distortion family on one deck: hard (hard clip), fuzz and lofi. Each keeps the deck's loudness, followed over
about 0.4 s of what went in and what came out, and drives by that loudness, so a quiet deck is bent as much as a loud one.

Limits: the loudness kept is a running RMS, not a loudness standard; a sudden change of the deck's level is matched only
after some tenths of a second. No oversampling: hard clipping folds back some high harmonics. How they sound is not judged.
"""
from __future__ import annotations

import numpy as np
from scipy.signal import butter, sosfilt

from .fx_registry import Param, register
from .fx_slice import GRID, Held

LEVEL_S = 0.4
MOST, LEAST = 8.0, 1 / 30


class Dist(Held):
    def reset(self):
        super().reset()
        self.zi = np.zeros((1, 2, 2))
        self.power = None

    def shape(self, z: np.ndarray, first: int) -> np.ndarray:
        """The dirt, of a sound at loudness 1."""
        raise NotImplementedError

    def source(self, x: np.ndarray, t: np.ndarray) -> np.ndarray:
        return x

    def noise(self, t: np.ndarray, first: int) -> float:
        return 0.0

    def straighten(self, y: np.ndarray) -> np.ndarray:
        """Takes out what the dirt added that is not sound (a standing offset)."""
        return y

    def _begin(self):
        """What the deck was just before the start says how loud it is; if it was silent, a soft noise stands for it."""
        n = int(LEVEL_S * self.rate) // GRID * GRID
        heard = self.mem[self.start - self.base - n:self.start - self.base]
        if np.mean(heard ** 2) < 1e-6:
            heard = np.random.default_rng(2).standard_normal((n, 2)) * 0.1
            heard = sosfilt(butter(1, 600, fs=self.rate, output="sos"), heard, axis=0) * 3
        ref = float(np.sqrt(np.mean(heard ** 2)))
        out = self.shape(heard / ref, self.start) * ref
        out = out - out.mean(0)
        self.power = np.array([ref ** 2, np.mean(out ** 2)]) * 2 * GRID
        self.sum, self.filled = np.zeros(2), 0
        self.ref = self.last_ref = ref
        self.gain = self.last_gain = float(np.clip(np.sqrt(self.power[0] / self.power[1]), LEAST, MOST))

    def render(self, x, t):
        if self.power is None:
            self._begin()
        y = np.empty_like(x)
        keep = np.exp(-GRID / (LEVEL_S * self.rate))
        at = 0
        while at < len(t):
            stop = min(len(t), at + GRID - int(t[at]) % GRID)
            now, part = t[at:stop], x[at:stop]
            first = int(now[0]) // GRID * GRID
            step = ((now % GRID + 1) / GRID)[:, None]
            ref = self.last_ref + (self.ref - self.last_ref) * step
            raw = (self.shape(self.source(part, now) / ref, first) + self.noise(now, first)) * ref
            raw = self.straighten(raw)
            y[at:stop] = raw * (self.last_gain + (self.gain - self.last_gain) * step)
            self.sum += (np.sum(part ** 2), np.sum(raw ** 2))
            self.filled += len(now)
            if int(now[-1]) % GRID == GRID - 1:
                self.last_ref, self.last_gain = self.ref, self.gain
                if self.sum[0] > 1e-6 * 2 * self.filled:          # silence says nothing about the level
                    self.power = keep * self.power + (1 - keep) * self.sum * (GRID / self.filled)
                    self.ref = float(np.sqrt(self.power[0] / (2 * GRID)))
                    self.gain = float(np.clip(np.sqrt(self.power[0] / max(self.power[1], 1e-20)), LEAST, MOST))
                self.sum, self.filled = np.zeros(2), 0
            at = stop
        return self.blend(x, y, t)


class Hard(Dist):
    name = "fx_hard"

    def shape(self, z, first):
        top = 1.5 - 1.3 * self.at("drive", first)
        return np.clip(z, -top, top) / top


class Fuzz(Dist):
    name = "fx_fuzz"

    def shape(self, z, first):
        push = 3 + 37 * self.at("drive", first)
        return np.tanh(push * (z + 0.35)) - np.tanh(push * 0.35)       # off centre: even harmonics too

    def reset(self):
        super().reset()
        self.hp = butter(2, 25, "high", fs=self.rate, output="sos")

    def straighten(self, y):
        y, self.zi = sosfilt(self.hp, y, axis=0, zi=self.zi)
        return y


class Lofi(Dist):
    name = "fx_lofi"

    def source(self, x, t):
        hold = max(self.rate / self.at("rate_hz", int(t[0]) // GRID * GRID), 1.0)
        place = np.floor(np.floor(t / hold) * hold)
        place = np.maximum(place, t - hold)
        turn = 2 * np.pi * self.beat_of(t) / 4             # one wow a bar
        wow = self.fx.value("wow") * 0.004 * self.rate * (1 - np.cos(turn))
        return self.read(place - np.round(wow))

    def shape(self, z, first):
        steps = 2.0 ** (self.at("bits", first) - 1)
        return np.round(np.clip(z / 4, -1, 1) * steps) / steps * 4

    def noise(self, t, first):
        seed = first - self.start // GRID * GRID          # by place from the start: the same every time
        hiss = np.random.default_rng(seed).standard_normal((GRID, 2))[t - first]
        return hiss * 10 ** (self.fx.value("hiss") / 20)


DRIVE = {"drive": Param(0.0, 1.0, 0.6)}
register("dist.hard", Hard, DRIVE, words="crunch the deck into the last bars of a build, at the same loudness")
register("dist.fuzz", Fuzz, DRIVE, words="a thick torn fuzz on a bass line or a break, at the same loudness")
register("dist.lofi", Lofi, {"rate_hz": Param(2000.0, 22050.0, 8000.0, hz=True), "bits": Param(4.0, 16.0, 8.0),
                             "wow": Param(0.0, 1.0, 0.4, movable=False), "hiss": Param(-60.0, -20.0, -36.0, movable=False)},
         words="make the song an old sampler or a worn record for an intro or a breakdown")
