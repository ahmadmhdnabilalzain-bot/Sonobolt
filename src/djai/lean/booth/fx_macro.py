"""Macros on one deck: build (high-pass and riser up, then one beat of nothing) and merge (the build, then an impact on the
beat where the span ends, which rings for ``tail`` beats).

Limits: textbook filters and made noise, measured for doing what is written; how they sound is not judged.
"""
from __future__ import annotations

import numpy as np
from scipy.signal import butter, sosfilt

from ..daw.devices import rbj
from .fx_base import EDGE_S
from .fx_registry import Fx, Param, register
from .fx_slice import GRID, Held

LOW_HZ = 30.0
RISER_HZ = (300.0, 9000.0)


class Build(Held):
    name = "fx_build"
    makes = True

    def reset(self):
        super().reset()
        quiet = min(self.fx.value("drop"), self.beats / 2)
        self.drop_at = self.fx.frame(self.beats - quiet)
        self.thin_zi = np.zeros((2, 2, 2))      # the same high-pass twice, in one pass
        self.riser_zi = np.zeros((1, 2, 2))

    def render(self, x, t):
        thin, riser = np.empty_like(x), np.empty_like(x)
        at = 0
        while at < len(t):                      # the filters move block by block
            stop = min(len(t), at + GRID - int(t[at]) % GRID)
            first = int(t[at]) // GRID * GRID
            u = min(max((first - self.start) / max(self.drop_at - self.start, 1), 0.0), 1.0)
            sos = rbj("hp", LOW_HZ * (self.fx.value("to_hz") / LOW_HZ) ** u, 0.707, 0.0, self.rate)
            thin[at:stop], self.thin_zi = sosfilt(np.array((sos, sos)), x[at:stop], axis=0, zi=self.thin_zi)
            seed = first - self.start // GRID * GRID
            raw = np.random.default_rng(seed).standard_normal((GRID, 2))[int(t[at]) - first:int(t[stop - 1]) + 1 - first]
            hz = RISER_HZ[0] * (RISER_HZ[1] / RISER_HZ[0]) ** u
            riser[at:stop], self.riser_zi = sosfilt(rbj("bp", hz, 1.0, 0.0, self.rate)[None], raw, axis=0, zi=self.riser_zi)
            at = stop
        grow = np.clip((t - self.start) / max(self.drop_at - self.start, 1), 0, 1) ** 2
        edge = EDGE_S * self.rate
        riser *= (grow * np.clip((self.drop_at - t) / edge, 0, 1) * self.span(t) * 10 ** (self.over("level", t) / 20))[:, None]
        # nothing from the drop until the span ends; the deck is back on that beat
        open_ = np.clip(np.maximum((self.drop_at - t) / edge, (t - self.stop) / edge + 1), 0, 1)[:, None]
        return self.blend(x, thin, t) * open_ + riser


class Merge(Build):
    name = "fx_merge"

    def __init__(self, fx: Fx):
        super().__init__(fx, after=fx.value("tail"))

    def reset(self):
        super().reset()
        n = self.end - self.stop
        hit = np.random.default_rng(7).standard_normal((n, 2))
        hit = sosfilt(butter(2, 5000, fs=self.rate, output="sos"), hit, axis=0)
        hit /= np.sqrt(np.mean(hit[:max(int(0.05 * self.rate), 1)] ** 2))
        k = np.arange(n)
        env = 10 ** (-3 * k / max(n, 1)) * np.clip(k / (0.001 * self.rate), 0, 1) * np.clip((n - k) / (EDGE_S * self.rate), 0, 1)
        self.hit = np.clip(hit * env[:, None] * 10 ** (self.fx.value("impact") / 20), -0.9, 0.9)

    def render(self, x, t):
        cut = int(np.searchsorted(t, self.stop))
        y = x.copy()
        if cut:
            y[:cut] = super().render(x[:cut], t[:cut])
        y[cut:] += self.hit[t[cut:] - self.stop]
        return y


BUILD = {"to_hz": Param(500.0, 12000.0, 4000.0, movable=False, hz=True), "level": Param(-40.0, -6.0, -16.0),
         "drop": Param(0.0, 4.0, 1.0, movable=False)}
register("macro.build", Build, BUILD,
         words="the whole build in one: the bass leaves, a riser grows, one beat of nothing, then the drop")
register("macro.merge", Merge, {**BUILD, "impact": Param(-30.0, -6.0, -12.0, movable=False),
                                "tail": Param(0.5, 8.0, 4.0, movable=False)},
         words="a build that lands on an impact: cover the change from one song to the next",
         tail_beats=lambda item: float(item.get("tail", 4.0)))
