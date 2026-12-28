"""The modulation family on one deck: chorus, ring and barber (a phaser that only rises, or only falls). ``every`` is in
beats of the mix.

Limits: textbook forms, measured on test sounds for doing what is written; how they sound is not judged.
"""
from __future__ import annotations

import numpy as np
from scipy.signal import sosfilt

from ..daw.devices import rbj
from .fx_registry import Param, register
from .fx_slice import GRID, Held

NOTCH_LOW_HZ, NOTCHES, NOTCH_DB = 100.0, 7, 30.0


class Chorus(Held):
    name = "fx_chorus"

    def render(self, x, t):
        turn = 2 * np.pi * self.beat_of(t) / self.fx.value("every")
        voices = np.zeros_like(x)
        for side in (0, 1):
            for base, at in ((0.012, 0.0), (0.019, 2.1)):
                delay = (base + 0.005 * np.sin(turn + at + 1.6 * side)) * self.rate
                voices[:, side] += 0.5 * self.read(t - delay)[:, side]
        wet = 0.5 * self.over("amount", t)[:, None]
        return self.blend(x, x * (1 - wet) + voices * wet, t)


class Ring(Held):
    name = "fx_ring"

    def reset(self):
        super().reset()
        self.phase = 2 * np.pi * np.cumsum(self.set["hz"].values(self.start, self.stop)) / self.rate

    def render(self, x, t):
        amount = self.over("amount", t)[:, None]
        return self.blend(x, x * (1 - amount) + x * np.sin(self.phase[t - self.start])[:, None] * amount, t)


class Barber(Held):
    """Notches an octave apart, all gliding the same way; one fades out at one end as a new one fades in at the other."""
    name = "fx_barber"

    def reset(self):
        super().reset()
        self.zi = np.zeros((NOTCHES, 2, 2))

    def render(self, x, t):
        y = np.empty_like(x)
        way = 1.0 if self.fx.value("up") >= 0.5 else -1.0
        at = 0
        while at < len(t):
            stop = min(len(t), at + GRID - int(t[at]) % GRID)
            first = max(int(t[at]) // GRID * GRID, self.start)
            turn = way * float(self.beat_of(np.array([first]))[0]) / self.fx.value("every")
            place = np.mod(np.arange(NOTCHES) + turn, NOTCHES)            # octaves above the lowest
            depth = NOTCH_DB * self.at("amount", first) * np.sin(np.pi * place / NOTCHES) ** 0.5
            sos = rbj("bell", NOTCH_LOW_HZ * 2.0 ** place, 2.0, -depth, self.rate)
            y[at:stop], self.zi = sosfilt(sos, x[at:stop], axis=0, zi=self.zi)     # each notch keeps its state
            at = stop
        return self.blend(x, y, t)


register("mod.chorus", Chorus, {"every": Param(1.0, 32.0, 8.0, movable=False), "amount": Param(0.0, 1.0, 1.0)},
         words="widen and soften a voice or a pad in a breakdown")
register("mod.ring", Ring, {"hz": Param(20.0, 4000.0, 300.0, hz=True), "amount": Param(0.0, 1.0, 1.0)},
         words="turn drums or a voice metallic and robotic for a bar (move hz)")
register("mod.barber", Barber, {"every": Param(1.0, 32.0, 8.0, movable=False), "up": Param(0, 1, 1, movable=False),
                                "amount": Param(0.0, 1.0, 1.0)},
         words="a sweep that seems to rise (up 1) or fall (up 0) for ever, under a long build or a way out")
