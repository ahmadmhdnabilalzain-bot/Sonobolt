"""The slice family on one deck: gate, stutter, roll, chop and retro (each grain ``repeats`` times over, so the deck goes on
at that fraction of its speed with its pitch kept, and is on time again after the span). Also ``Held``, what the other one-file families here share:
an effect that keeps what it has heard by absolute frame, so that what it makes of frame ``t`` depends on ``t`` and the
sound up to ``t`` alone: any chunking of a render gives the same. Steps lie on the beats of the mix (``fx.frame``).

Limits: textbook forms, measured on test sounds for doing what is written; how they sound is not judged. A slice taken at
one tempo and repeated at a slower one leaves a short gap before the next beat.
"""
from __future__ import annotations

from functools import cached_property

import numpy as np

from .fx_base import Span
from .fx_registry import Fx, Param, register

PRE_S = 0.5                 # heard before the start: what a delay line or a level follower reads back into
SLICE_EDGE_S = 0.002
GRID = 1024                 # frames a setting or a level holds for in the families that work block by block


def window(pos: np.ndarray, length, edge: float) -> np.ndarray:
    """0 outside [0, length), 1 inside, ``edge`` frames of straight way at both ends."""
    return np.clip(np.minimum(pos + 0.5, length - pos - 0.5) / edge, 0, 1)


class Held(Span):
    """``render(x, t)`` returns the output for the frames ``t`` from ``start`` up to ``end`` (``after`` beats past the span).
    ``makes``: it sounds with nothing going in, or from what it holds."""
    makes = False

    def __init__(self, fx: Fx, after: float = 0.0):
        super().__init__(fx.start, fx.stop, fx.params, {name: fx.lane(name) for name in fx.params})
        self.fx, self.beats = fx, float(fx.item["beats"])
        self.end = max(fx.frame(self.beats + after), self.stop) if after else self.stop

    def reset(self):
        self.base = self.start - int(PRE_S * self.rate)
        self.mem = np.zeros((self.end - self.base, 2))
        self.ringing = False
        self.loudest = 0.0                      # of all that ``mem`` holds

    def marks(self, every: float) -> np.ndarray:
        """The frame of every ``every`` beats of the span, and of its end."""
        return np.array([self.fx.frame(b) for b in [*np.arange(0, self.beats - 1e-9, every), self.beats]])

    def beat_of(self, t: np.ndarray) -> np.ndarray:
        """Beats since the start, at the tempo the mix has there."""
        return np.interp(t, *self._beat_map)

    @cached_property
    def _beat_map(self) -> tuple[np.ndarray, np.ndarray]:
        """The frame of every beat, and the beats: the tempo does not change once the effect is made."""
        return self.marks(1.0), np.array([*np.arange(0, self.beats - 1e-9, 1.0), self.beats])

    def read(self, at: np.ndarray) -> np.ndarray:
        """What was heard at the frames ``at`` (between two frames: a straight line)."""
        place = np.clip(np.asarray(at, float) - self.base, 0, len(self.mem) - 1)
        i = np.minimum(place.astype(np.int64), len(self.mem) - 2)
        part = (place - i)[:, None]
        return self.mem[i] * (1 - part) + self.mem[i + 1] * part

    def blend(self, x: np.ndarray, wet: np.ndarray, t: np.ndarray) -> np.ndarray:
        return x + (wet - x) * self.span(t)[:, None]

    def process(self, x, a):
        out = np.array(x, np.float64)
        low, high = max(a, self.base), min(a + len(x), self.end)
        if high > low:
            heard = out[low - a:high - a]
            self.mem[low - self.base:high - self.base] = heard
            self.loudest = max(self.loudest, float(heard.max()), -float(heard.min()))
        low = max(a, self.start)
        if high > low:
            out[low - a:high - a] = self.render(out[low - a:high - a].copy(), np.arange(low, high))
            self.ringing = high < self.end and (self.makes or self.loudest > 1e-6)
        elif a >= self.end:
            self.ringing = False
        return out

    def render(self, x: np.ndarray, t: np.ndarray) -> np.ndarray:
        raise NotImplementedError

    def tail_silent(self):
        return not self.ringing


class Gate(Held):
    name = "fx_gate"

    def reset(self):
        super().reset()
        self.steps = self.marks(self.fx.value("every"))
        self.whole = np.diff(self.steps)
        self.share = self.fx.value("open")
        self.edge = max(self.fx.value("soft"), 1.0) / 1000 * self.rate

    def gain(self, t: np.ndarray) -> np.ndarray:
        k = np.clip(np.searchsorted(self.steps, t, "right") - 1, 0, len(self.whole) - 1)
        if self.share >= 0.999:
            return np.ones(len(t))
        return window(t - self.steps[k], self.whole[k] * self.share, self.edge)

    def render(self, x, t):
        return self.blend(x, x * self.gain(t)[:, None], t)


PATTERNS = ("x.x.x.x.x.x.x.x.", "x..x..x.x..x..x.", "xxx.xxx.xxx.xx.x", "x.xx.x.xx.xx.x.x",
            "x...x...x.x.xxxx", "xx.x..x.xx.x..x.", "x..xx..xx..xx.x.", "xxxx....xx..x.x.")


class Chop(Gate):
    name = "fx_chop"

    def reset(self):
        self.pattern = np.array([c == "x" for c in PATTERNS[int(round(self.fx.value("pattern"))) - 1]])
        Held.reset(self)
        steps = self.marks(self.fx.value("every"))
        on = self.pattern[np.arange(len(steps) - 1) % 16]
        first = [i for i in range(len(on)) if i == 0 or on[i] != on[i - 1]]      # open steps side by side: one stretch
        self.runs, self.on = np.array([*steps[first], self.stop]), on[first]
        self.edge = 0.003 * self.rate

    def gain(self, t):
        k = np.clip(np.searchsorted(self.runs, t, "right") - 1, 0, len(self.on) - 1)
        return np.where(self.on[k], window(t - self.runs[k], np.diff(self.runs)[k], self.edge), 0.0)


class Repeat(Held):
    """A slice from the start of each step, again until the step ends."""
    name = "fx_stutter"

    def plan(self) -> tuple[np.ndarray, np.ndarray]:
        """Frame of every step (and the end), and the beats of the slice each repeats."""
        steps = self.marks(self.fx.value("every"))
        n = len(steps) - 1
        size, last = self.fx.value("size"), self.fx.value("to_size")
        halvings = np.round(np.arange(n) / max(n - 1, 1) * np.log2(size / last))
        return steps, size * 2.0 ** -halvings

    def reset(self):
        super().reset()
        self.steps, sizes = self.plan()
        every = self.fx.value("every")
        self.cuts, self.source, self.length = [], [], []
        for k, size in enumerate(sizes):
            begin = self.steps[k]
            held = max(self.fx.frame(k * every + size) - begin, 8)          # captured at the step's start
            for b in np.arange(k * every, min((k + 1) * every, self.beats) - 1e-9, size):
                self.cuts.append(self.fx.frame(b))
                self.source.append(begin)
                self.length.append(held)
        self.cuts = np.array([*self.cuts, self.stop])
        self.source, self.length = np.array(self.source), np.array(self.length)

    def render(self, x, t):
        k = np.clip(np.searchsorted(self.cuts, t, "right") - 1, 0, len(self.source) - 1)
        pos = t - self.cuts[k]
        length = np.minimum(self.length[k], np.diff(self.cuts)[k])
        edge = np.minimum(SLICE_EDGE_S * self.rate, length / 4)        # the shortest slices keep a flat middle
        wet = self.read(self.source[k] + pos) * window(pos, length, edge)[:, None]
        return self.blend(x, wet, t)


class Roll(Repeat):
    """One slice, from the start of the span to its end."""
    name = "fx_roll"

    def plan(self):
        return np.array([self.start, self.stop]), np.array([self.fx.value("size")])

    def reset(self):
        Held.reset(self)
        size = self.fx.value("size")
        self.cuts = self.marks(size)
        self.source = np.full(len(self.cuts) - 1, self.start)
        self.length = np.full(len(self.cuts) - 1, max(self.fx.frame(size) - self.start, 8))


class Retro(Repeat):
    """Grain ``k`` of the output is grain ``k // repeats`` of the deck."""
    name = "fx_retro"

    def reset(self):
        Held.reset(self)
        self.cuts = self.marks(self.fx.value("grain"))
        n = len(self.cuts) - 1
        of = np.arange(n) // int(round(self.fx.value("repeats")))
        self.source = self.cuts[of]
        self.length = np.maximum(np.diff(self.cuts)[of], 8)


STEP = Param(0.0625, 4.0, 0.5, movable=False)
register("slice.gate", Gate, {"every": STEP, "open": Param(0.05, 1.0, 0.5, movable=False),
                              "soft": Param(1.0, 50.0, 5.0, movable=False)},
         words="chop a held chord or pad into a pulse on the beat for a few bars")
register("slice.stutter", Repeat, {"every": Param(0.25, 8.0, 1.0, movable=False), "size": Param(0.0625, 2.0, 0.5, movable=False),
                                   "to_size": Param(0.03125, 2.0, 0.125, movable=False)},
         words="a build on a phrase end: each step repeats its own first bit, shorter and shorter")
register("slice.retro", Retro, {"grain": Param(0.015625, 0.5, 0.125, movable=False),
                                "repeats": Param(2, 4, 2, movable=False)},
         words="an old sampler's time stretch: the phrase drags at half speed, grainy, same pitch, then is back on time")
register("slice.roll", Roll, {"size": Param(1 / 128, 4.0, 0.5, movable=False)},
         words="hold one beat or less over and over, then let the song go on")
register("slice.chop", Chop, {"pattern": Param(1, len(PATTERNS), 1, movable=False),
                              "every": Param(0.0625, 1.0, 0.25, movable=False)},
         words="play the deck through a written 16-step rhythm (pattern 1 to 8) to make it a new groove")
