"""The distortion family on one deck: hard (hard clip), fuzz and lofi. Each keeps the deck's loudness, followed over
about 0.4 s of what went in and what came out, and drives by that loudness, so a quiet deck is bent as much as a loud one.

``band`` of hard and fuzz: 0 all of the sound, 1 its lows (under 250 Hz), 2 its middle, 3 its highs (over 2500 Hz); the
rest goes by clean (4th-order cross-overs). ``lofi``: ``wow`` (once a bar), ``flutter`` (9 times a second) and ``tape``
(how much of a soft tape-like saturation curve).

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
CROSS_HZ = (250.0, 2500.0)
FLUTTER_HZ, FLUTTER_S = 9.0, 0.0004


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
        heard = self.history(n)
        if np.mean(heard ** 2) < 1e-6:
            heard = np.random.default_rng(2).standard_normal((n, 2)) * 0.1
            heard = sosfilt(butter(1, 600, fs=self.rate, output="sos"), heard, axis=0) * 3
            heard = self.in_band(heard)
        ref = float(np.sqrt(np.mean(heard ** 2)))
        out = self.shape(heard / ref, self.start) * ref
        out = out - out.mean(0)
        self.power = np.array([ref ** 2, np.mean(out ** 2)]) * 2 * GRID
        self.sum, self.filled = np.zeros(2), 0
        self.ref = self.last_ref = ref
        self.gain = self.last_gain = float(np.clip(np.sqrt(self.power[0] / self.power[1]), LEAST, MOST))

    def history(self, n: int) -> np.ndarray:
        """The ``n`` frames before the start that the dirt is to work on."""
        return self.mem[self.start - self.base - n:self.start - self.base]

    def in_band(self, x: np.ndarray) -> np.ndarray:
        return x

    def render(self, x, t):
        return self.blend(x, self.dirt(x, t), t)

    def dirt(self, x, t):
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
        return y


class Banded(Dist):
    """The dirt on one band only."""

    def reset(self):
        super().reset()
        self.band = int(round(self.fx.value("band")))
        if not self.band:
            return

        def four(hz, way):          # a 4th-order cross-over: a 2nd-order filter twice
            return np.tile(butter(2, hz, way, fs=self.rate, output="sos"), (2, 1))

        low, high = CROSS_HZ
        self.under, self.over_low = four(low, "low"), four(low, "high")
        self.middle, self.top = four(high, "low"), four(high, "high")
        self.states = None

    def split(self, x: np.ndarray, states: list) -> tuple[np.ndarray, np.ndarray]:
        """(the chosen band, the rest); ``states`` carries the filters on."""
        low, states[0] = sosfilt(self.under, x, axis=0, zi=states[0])
        upper, states[1] = sosfilt(self.over_low, x, axis=0, zi=states[1])
        mid, states[2] = sosfilt(self.middle, upper, axis=0, zi=states[2])
        top, states[3] = sosfilt(self.top, upper, axis=0, zi=states[3])
        bands = (low, mid, top)
        return bands[self.band - 1], sum(b for k, b in enumerate(bands) if k != self.band - 1)

    def history(self, n):
        heard = super().history(n)
        return self.split(heard, self.states)[0] if self.band else heard

    def in_band(self, x):
        if not self.band:
            return x
        return self.split(x, [np.zeros((2, 2, 2)) for _ in range(4)])[0]

    def dirt(self, x, t):
        if not self.band:
            return super().dirt(x, t)
        if self.states is None:          # the filters have heard what came before the start
            self.states = [np.zeros((2, 2, 2)) for _ in range(4)]
            self._begin()
            self.states = [np.zeros((2, 2, 2)) for _ in range(4)]
            self.split(self.mem[:self.start - self.base], self.states)
        chosen, rest = self.split(x, self.states)
        return rest + super().dirt(chosen, t)


class Hard(Banded):
    name = "fx_hard"

    def shape(self, z, first):
        top = 1.5 - 1.3 * self.at("drive", first)
        return np.clip(z, -top, top) / top


class Fuzz(Banded):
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
        shake = self.fx.value("flutter") * FLUTTER_S * self.rate * (
            1 - np.cos(2 * np.pi * FLUTTER_HZ * (t - self.start) / self.rate))
        return self.read(place - np.round(wow + shake))

    def shape(self, z, first):
        tape = self.at("tape", first)
        if tape > 0:
            z = z + tape * (np.tanh(1.5 * z + 0.2) - np.tanh(0.2) - z)       # soft, a little more on one side
        steps = 2.0 ** (self.at("bits", first) - 1)
        return np.round(np.clip(z / 4, -1, 1) * steps) / steps * 4

    def noise(self, t, first):
        seed = first - self.start // GRID * GRID          # by place from the start: the same every time
        hiss = np.random.default_rng(seed).standard_normal((GRID, 2))[t - first]
        return hiss * 10 ** (self.fx.value("hiss") / 20)


DRIVE = {"drive": Param(0.0, 1.0, 0.6)}
BANDED = DRIVE | {"band": Param(0, 3, 0, movable=False)}
register("dist.hard", Hard, BANDED, words="crunch the deck into the last bars of a build, at the same loudness")
register("dist.fuzz", Fuzz, BANDED, words="a thick torn fuzz on a bass line or a break, at the same loudness")
register("dist.lofi", Lofi, {"rate_hz": Param(2000.0, 22050.0, 8000.0, hz=True), "bits": Param(4.0, 16.0, 8.0),
                             "wow": Param(0.0, 1.0, 0.4, movable=False), "hiss": Param(-60.0, -20.0, -36.0, movable=False),
                             "flutter": Param(0.0, 1.0, 0.0, movable=False), "tape": Param(0.0, 1.0, 0.0)},
         words="make the song an old sampler or a worn record for an intro or a breakdown")
