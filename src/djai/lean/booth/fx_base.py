"""What the effect families share: the sound goes into an effect over a few milliseconds and leaves it the same way, the
work is done in blocks on a fixed grid (so any chunking of a render gives the same sound), and a setting is a lane."""
from __future__ import annotations

import numpy as np

from ..daw.automation import Lane
from ..daw.devices import Device

BLOCK = 128
EDGE_S = 0.005


class Span(Device):
    """An effect from frame ``start`` to ``stop``; ``params``: ``{name: Param}``; ``given``: a lane or a number for each
    that is not the usual one. ``block(x, t, heard)`` returns the output for the frames ``t`` (``heard``: the input the
    effect has been given, silent outside its span)."""

    def __init__(self, start: int, stop: int, params: dict, given: dict):
        self.start, self.stop = int(start), int(stop)
        if self.stop <= self.start:
            raise ValueError("an effect ends after it starts")
        if unknown := set(given) - set(params):
            raise ValueError(f"this effect takes {', '.join(params)}, not {', '.join(sorted(unknown))}")
        self.set = {}
        for name, p in params.items():
            value = given.get(name, p.default)
            self.set[name] = value if isinstance(value, Lane) else Lane.const(float(value), name)

    def at(self, name: str, frame: int) -> float:
        return self.set[name].value_at(int(frame))

    def over(self, name: str, t: np.ndarray) -> np.ndarray:
        return self.set[name].values(int(t[0]), int(t[-1]) + 1)

    def most(self, name: str) -> float:
        lane = self.set[name]
        return max((v for _, v, _ in lane.points), default=lane.default)

    def span(self, t: np.ndarray) -> np.ndarray:
        """0 outside the effect, 1 inside, a short straight way between."""
        edge = max(int(EDGE_S * self.rate), 1)
        return np.clip(np.minimum(t - self.start + 0.5, self.stop - t - 0.5) / edge, 0, 1)

    def process(self, x, a):
        out = np.array(x, np.float64)
        end = a + len(x)
        at = max(a, self.start)
        while at < end and not self.done(at):
            stop = min(end, (at // BLOCK + 1) * BLOCK)
            t = np.arange(at, stop)
            out[at - a:stop - a] = self.block(x[at - a:stop - a], t, x[at - a:stop - a] * self.span(t)[:, None])
            at = stop
        return out

    def done(self, frame: int) -> bool:
        """Nothing more to add from ``frame`` on: by default once the span is over."""
        return frame >= self.stop

    def block(self, x: np.ndarray, t: np.ndarray, heard: np.ndarray) -> np.ndarray:
        raise NotImplementedError
