"""The modulation family on one deck: chorus, ring, barber (a phaser that only rises, or only falls) and flanger.
``every`` is in beats of the mix. The flanger's sweep goes on in steps of ``step`` beats (0: smoothly) and stands still
while ``freeze`` is 0.5 or more.

Limits: textbook forms, measured on test sounds for doing what is written; how they sound is not judged.
"""
from __future__ import annotations

import numpy as np
from scipy.signal import sosfilt

from ..daw.devices import rbj
from .fx_registry import Param, register
from .fx_slice import GRID, Held

NOTCH_LOW_HZ, NOTCHES, NOTCH_DB = 100.0, 7, 30.0
FLANGE_LOW_S, FLANGE_HIGH_S, GLIDE_S = 0.0002, 0.005, 0.005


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


class Flanger(Held):
    """The sound with itself a moment later. The whole path of the delay is worked out at the start."""
    name = "fx_flanger"

    def reset(self):
        super().reset()
        n = self.stop - self.start
        frozen = self.set["freeze"].values(self.start, self.stop) >= 0.5
        at = np.where(frozen, 0, np.arange(n))
        at = np.maximum.accumulate(at)          # the last frame that was not frozen
        beat = self.beat_of(self.start + at)
        step = self.fx.value("step")
        if step > 0:
            beat = np.floor(beat / step + 1e-3) * step
        path = FLANGE_LOW_S + (FLANGE_HIGH_S - FLANGE_LOW_S) * 0.5 * (1 - np.cos(2 * np.pi * beat / self.fx.value("every")))
        glide = max(int(GLIDE_S * self.rate), 1)          # a step is a short glide, not a jump
        total = np.cumsum(np.concatenate((np.full(glide, path[0]), path)))
        self.path = (total[glide:] - total[:-glide]) / glide * self.rate

    def render(self, x, t):
        half = 0.5 * self.over("amount", t)[:, None]
        return self.blend(x, x * (1 - half) + self.read(t - self.path[t - self.start]) * half, t)


register("mod.flanger", Flanger, {"every": Param(1.0, 32.0, 8.0, movable=False), "step": Param(0.0, 4.0, 0.0, movable=False),
                                  "freeze": Param(0, 1, 0), "amount": Param(0.0, 1.0, 1.0)},
         words="a jet sweep that can jump on the beat (step) or be held where it is (move freeze to 1)")
register("mod.chorus", Chorus, {"every": Param(1.0, 32.0, 8.0, movable=False), "amount": Param(0.0, 1.0, 1.0)},
         words="widen and soften a voice or a pad in a breakdown")
register("mod.ring", Ring, {"hz": Param(20.0, 4000.0, 300.0, hz=True), "amount": Param(0.0, 1.0, 1.0)},
         words="turn drums or a voice metallic and robotic for a bar (move hz)")
register("mod.barber", Barber, {"every": Param(1.0, 32.0, 8.0, movable=False), "up": Param(0, 1, 1, movable=False),
                                "amount": Param(0.0, 1.0, 1.0)},
         words="a sweep that seems to rise (up 1) or fall (up 0) for ever, under a long build or a way out")
