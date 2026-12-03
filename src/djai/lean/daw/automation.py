"""Breakpoint automation lanes (DJAI-063).

A ``Lane`` is a list of breakpoints ``(time, value, curve)``; ``curve`` shapes
the segment from that point to the next:

* ``linear``  straight line
* ``exp``     geometric (equal ratio per frame) -- for frequencies in Hz; falls
              back to linear when the two values are not both > 0
* ``scurve``  smoothstep 3u^2 - 2u^3 (zero slope at both ends, a DJ's knob turn)
* ``hold``    step: keeps the value until the next point

Times are ``Position`` (resolved through the tempo map by ``bind``) or frame
ints. Before the first point the lane holds the first value, after the last
point the last value. Two points at the same time make a jump.

Units by convention: gains/EQ/sends in dB (``<= KILL_DB`` means silence),
cutoff in Hz, resonance as Q, pan -1..+1.
"""
from __future__ import annotations

from typing import Callable, Iterable

import numpy as np

from .timeline import Position, TempoMap, TimeSpec

CURVES = ("linear", "exp", "scurve", "hold")
KILL_DB = -96.0          # dB lane values at or below this are exact silence


def db_to_gain(db) -> np.ndarray:
    db = np.asarray(db, float)
    g = np.power(10.0, db / 20.0)
    return np.where(db <= KILL_DB, 0.0, g)


def gain_to_db(g) -> np.ndarray:
    g = np.asarray(g, float)
    with np.errstate(divide="ignore"):
        return np.where(g <= 10 ** (KILL_DB / 20), KILL_DB, 20 * np.log10(np.maximum(g, 1e-300)))


def shape(u: np.ndarray, curve: str) -> np.ndarray:
    if curve == "linear":
        return u
    if curve == "scurve":
        return u * u * (3.0 - 2.0 * u)
    if curve == "hold":
        return np.zeros_like(u)
    raise ValueError(curve)


class Lane:
    """Breakpoint automation; ``values(a, b)`` gives one value per frame of [a, b)."""

    def __init__(self, points: Iterable = (), default: float = 0.0, name: str = ""):
        self.default = float(default)
        self.name = name
        self.points: list[tuple[TimeSpec, float, str]] = []
        for p in points:
            self.add(*p)
        self._t = None

    @classmethod
    def const(cls, value: float, name: str = "") -> "Lane":
        return cls((), default=value, name=name)

    @classmethod
    def ramp(cls, t0: TimeSpec, t1: TimeSpec, v0: float, v1: float, curve: str = "linear",
             name: str = "") -> "Lane":
        return cls([(t0, v0, curve), (t1, v1)], name=name)

    @classmethod
    def from_function(cls, t0: int, t1: int, fn: Callable[[np.ndarray], np.ndarray],
                      n: int = 64, name: str = "") -> "Lane":
        """Dense linear breakpoints of ``fn(u)``, u in [0, 1], over frames [t0, t1]."""
        u = np.linspace(0.0, 1.0, n + 1)
        fr = np.rint(t0 + (t1 - t0) * u).astype(np.int64)
        return cls([(int(f), float(v)) for f, v in zip(fr, fn(u))], name=name)

    def add(self, t: TimeSpec, value: float, curve: str = "linear") -> "Lane":
        if curve not in CURVES:
            raise ValueError(f"curve must be one of {CURVES}")
        self.points.append((t, float(value), curve))
        self._t = None
        return self

    def extend(self, other: "Lane") -> "Lane":
        for p in other.points:
            self.add(*p)
        return self

    # ---- binding -----------------------------------------------------------
    def bind(self, tempo: TempoMap | None) -> "Lane":
        """Resolve Position times to frames (stable sort keeps same-time order)."""
        fr = []
        for t, _, _ in self.points:
            if isinstance(t, Position):
                if tempo is None:
                    raise ValueError("Position times need a tempo map")
                fr.append(tempo.frame(t))
            else:
                fr.append(int(t))
        order = np.argsort(np.asarray(fr, np.int64), kind="stable") if fr else np.zeros(0, int)
        self._t = np.asarray(fr, np.int64)[order]
        self._v = np.asarray([self.points[i][1] for i in order], float)
        self._c = [self.points[i][2] for i in order]
        return self

    def _ensure(self):
        if self._t is None:
            ints = all(not isinstance(p[0], Position) for p in self.points)
            if not ints:
                raise RuntimeError(f"lane {self.name!r} has Position times: call bind(tempo) first")
            self.bind(None)

    @property
    def is_static(self) -> bool:
        self._ensure()
        return len(self._t) <= 1 or bool(np.all(self._v == self._v[0]))

    def value_at(self, frame: int) -> float:
        return float(self.values(frame, frame + 1)[0])

    def values(self, a: int, b: int) -> np.ndarray:
        """One value per frame of [a, b)."""
        self._ensure()
        n = int(b) - int(a)
        t, v = self._t, self._v
        if len(t) == 0:
            return np.full(n, self.default)
        if len(t) == 1 or b <= t[0]:
            return np.full(n, v[0])
        if a >= t[-1]:
            return np.full(n, v[-1])
        i0 = int(np.searchsorted(t, a, side="right")) - 1
        i1 = int(np.searchsorted(t, b - 1, side="right")) - 1
        if i0 == i1 and i0 >= 0 and (v[i0] == v[i0 + 1] or self._c[i0] == "hold"):
            return np.full(n, v[i0])                      # inside one flat segment
        return self.sample(np.arange(a, b, dtype=np.int64))

    def values_pchip(self, a: int, b: int, update: int = 64) -> np.ndarray:
        """Per-frame values of [a, b) with the breakpoints joined by PCHIP (no overshoot), evaluated every ``update``
        frames and breakpoint and linearly in between (``fades.pchip_values``). Ignores the per-point curve names."""
        from ..fades import pchip_values

        self._ensure()
        if len(self._t) == 0:
            return np.full(int(b) - int(a), self.default)
        return pchip_values(self._t, self._v, a, b, update)

    def sample(self, frames) -> np.ndarray:
        """Values at arbitrary frames (int array)."""
        self._ensure()
        f = np.asarray(frames, np.int64)
        t, v = self._t, self._v
        if len(t) == 0:
            return np.full(f.shape, self.default)
        if len(t) == 1:
            return np.full(f.shape, v[0])
        i = np.searchsorted(t, f, side="right") - 1          # segment start index
        out = np.empty(f.shape)
        before = i < 0
        after = i >= len(t) - 1
        out[before] = v[0]
        out[after] = v[-1]
        mid = ~(before | after)
        if np.any(mid):
            im = i[mid]
            t0, t1 = t[im], t[im + 1]
            v0, v1 = v[im], v[im + 1]
            u = (f[mid] - t0) / np.maximum(t1 - t0, 1)
            res = np.empty(len(im))
            curves = np.asarray(self._c, dtype=object)[im]
            for c in set(curves.tolist()):
                m = curves == c
                if c == "exp":
                    ok = (v0[m] > 0) & (v1[m] > 0)
                    r = v0[m] + (v1[m] - v0[m]) * u[m]
                    r[ok] = v0[m][ok] * np.power(v1[m][ok] / v0[m][ok], u[m][ok])
                    res[m] = r
                else:
                    res[m] = v0[m] + (v1[m] - v0[m]) * shape(u[m], c)
            out[mid] = res
        return out


def as_lane(x, name: str = "") -> Lane:
    """Floats become constant lanes; lanes pass through."""
    if isinstance(x, Lane):
        return x
    return Lane.const(float(x), name=name)


def concat(*lanes: Lane, name: str = "") -> Lane:
    """One lane holding all breakpoints of ``lanes`` (they should not overlap in time)."""
    out = Lane(name=name)
    for ln in lanes:
        out.extend(ln)
    return out
