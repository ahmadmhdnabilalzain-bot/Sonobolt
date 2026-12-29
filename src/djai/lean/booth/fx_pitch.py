"""The pitch family on one deck: sweep, halftime, brake and rollout.

Limits: measured on test sounds for doing what is written; how they sound is not judged. ``sweep`` shifts with a two-tap
delay line, which wavers on long low notes and is late by half its 40 ms window. ``halftime`` and ``brake`` play the deck
slower as a record does: the pitch falls with the speed.
"""
from __future__ import annotations

import numpy as np

from .fx_registry import Param, register
from .fx_slice import SLICE_EDGE_S, Held, window

GRAIN_S = 0.04


class Sweep(Held):
    name = "fx_pitch_sweep"

    def reset(self):
        super().reset()
        semitones = self.set["semitones"].values(self.start, self.stop)
        self.phase = np.cumsum(1 - 2.0 ** (semitones / 12))          # how far the delay has moved, over the whole span

    def render(self, x, t):
        grain = GRAIN_S * self.rate
        phase = self.phase[t - self.start]
        wet = np.zeros_like(x)
        for k in (0, 1):
            tap = np.mod(phase + k * grain / 2, grain)
            wet += self.read(t - tap - 1) * (np.sin(np.pi * tap / grain) ** 2)[:, None]
        return self.blend(x, wet, t)


class Halftime(Held):
    name = "fx_halftime"

    def reset(self):
        super().reset()
        self.steps = self.marks(self.fx.value("every"))

    def render(self, x, t):
        k = np.clip(np.searchsorted(self.steps, t, "right") - 1, 0, len(self.steps) - 2)
        pos = t - self.steps[k]
        wet = self.read(self.steps[k] + 0.5 * pos) * window(pos, np.diff(self.steps)[k], SLICE_EDGE_S * self.rate)[:, None]
        return self.blend(x, wet, t)


class Brake(Held):
    name = "fx_brake"

    def reset(self):
        super().reset()
        self.still = max(self.fx.frame(self.beats * self.fx.value("over")) - self.start, 1)     # frames until it stands

    def render(self, x, t):
        u = np.clip((t - self.start) / self.still, 0, 1)
        power = self.fx.value("curve")
        place = self.start + self.still * (1 - (1 - u) ** (power + 1)) / (power + 1)       # speed is (1 - u) ** power
        gain = np.clip((1 - u) ** power / 0.08, 0, 1)          # a record that stands gives no sound
        return self.blend(x, self.read(place) * gain[:, None], t)


class Rollout(Held):
    name = "fx_rollout"

    def reset(self):
        super().reset()
        size, grow = self.fx.value("size"), self.fx.value("grow")
        beats, at, k = [], 0.0, 0
        while at < self.beats - 1e-9:
            beats.append(at)
            k += 1
            at += size + k * grow
        self.cuts = np.array([*(self.fx.frame(b) for b in beats), self.stop])
        self.length = max(self.fx.frame(size) - self.start, 8)

    def render(self, x, t):
        k = np.clip(np.searchsorted(self.cuts, t, "right") - 1, 0, len(self.cuts) - 2)
        pos = t - self.cuts[k]
        length = np.minimum(self.length, np.diff(self.cuts)[k])
        u = (t - self.start) / (self.stop - self.start)
        gain = window(pos, length, SLICE_EDGE_S * self.rate) * 10 ** (-self.fx.value("fall") * k / 20) * np.clip(4 * (1 - u), 0, 1)
        return self.blend(x, self.read(self.start + pos) * gain[:, None], t)


register("pitch.sweep", Sweep, {"semitones": Param(-12.0, 12.0, 3.0)},
         words="bend the deck up into a change or down out of it (move semitones)")
register("pitch.halftime", Halftime, {"every": Param(0.5, 16.0, 4.0, movable=False)},
         words="drop to half speed an octave down for a heavy break before the drop")
register("pitch.brake", Brake, {"over": Param(0.1, 1.0, 0.75, movable=False), "curve": Param(0.5, 3.0, 1.0, movable=False)},
         words="stop the record at the end of a song or before a hard cut into the next")
register("pitch.rollout", Rollout, {"size": Param(0.0625, 2.0, 0.5, movable=False), "grow": Param(0.0, 1.0, 0.125, movable=False),
                                    "fall": Param(0.5, 12.0, 3.0, movable=False)},
         words="let the last word or hit bounce away, further apart and quieter, to leave a song")
