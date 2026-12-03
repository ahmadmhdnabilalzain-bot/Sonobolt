"""Crossfade law, clip-edge declick and automation curve family (DJAI build list 27-28).

* ``crossfade_gains`` / ``crossfade``: equal-power across uncorrelated material, equal-gain across
  correlated material, any measured correlation in between. With sine/cosine base gains ``a, b`` and the
  measured correlation ``rho`` the pair is divided by ``sqrt(a^2 + b^2 + 2 rho a b)``, which holds the
  power of ``a*x + b*y`` constant for signals of correlation ``rho``: rho=0 is the plain cos/sin
  equal-power law, rho=1 gives gains that sum to 1 (a coherent splice does not bump +3 dB).
* ``declick``: a short linear ramp on any clip edge that does not already sit at zero.
* ``curve``: curve families with one "curviness" ``c`` in [-1, 1] (0 = straight line, equal-gain with its mirror);
  ``equal_power_c`` finds the ``c`` at which a family pairs with its mirror at equal power.
* ``pchip_values`` / ``block_update``: PCHIP (shape-preserving, no overshoot) automation evaluated on a
  64-frame control grid and joined linearly, so a lane costs one evaluation per 64 frames and a step
  becomes a short ramp instead of a click.

Measured behaviour is in tests/test_lean_fades.py; nothing here has been listened to.
"""
from __future__ import annotations

import numpy as np

UPDATE_FRAMES = 64      # automation control-rate: one evaluated point per this many frames
DECLICK_MS = 5.0        # clip-edge ramp length
DECLICK_TOL = 1e-4      # an edge already within this of zero is left alone


# ---- crossfade --------------------------------------------------------------------------------------------

def correlation(a: np.ndarray, b: np.ndarray) -> float:
    """Normalised correlation of two equally long signals (all channels together), clamped to [0, 1].

    Anti-correlated material is treated as uncorrelated (equal-power is the safe law there).
    Silence on either side returns 0."""
    n = min(len(a), len(b))
    x = np.asarray(a[:n], np.float64).ravel()
    y = np.asarray(b[:n], np.float64).ravel()
    d = float(np.sqrt(np.dot(x, x) * np.dot(y, y)))
    return 0.0 if d <= 1e-20 else float(np.clip(np.dot(x, y) / d, 0.0, 1.0))


def crossfade_gains(n: int, rho: float = 0.0) -> tuple[np.ndarray, np.ndarray]:
    """Outgoing and incoming gains over ``n`` frames for signals of correlation ``rho`` (0 equal-power, 1 equal-gain)."""
    if n < 1:
        raise ValueError("crossfade needs at least one frame")
    rho = float(np.clip(rho, 0.0, 1.0))
    u = np.linspace(0.0, 1.0, n)
    g_out, g_in = np.cos(0.5 * np.pi * u), np.sin(0.5 * np.pi * u)
    norm = np.sqrt(g_out ** 2 + g_in ** 2 + 2.0 * rho * g_out * g_in)
    return g_out / norm, g_in / norm


def crossfade(out_tail: np.ndarray, in_head: np.ndarray, rho: float | None = None) -> np.ndarray:
    """Mix ``out_tail`` fading out with ``in_head`` fading in (same length). ``rho``: correlation; ``None`` measures it."""
    if len(out_tail) != len(in_head):
        raise ValueError("crossfade parts must have the same length")
    r = correlation(out_tail, in_head) if rho is None else rho
    go, gi = crossfade_gains(len(out_tail), r)
    shape = (-1,) + (1,) * (np.ndim(out_tail) - 1)
    return (out_tail * go.reshape(shape) + in_head * gi.reshape(shape)).astype(np.asarray(out_tail).dtype)


# ---- declick ----------------------------------------------------------------------------------------------

def declick(x: np.ndarray, rate: int, ms: float = DECLICK_MS, tol: float = DECLICK_TOL) -> np.ndarray:
    """Copy of ``x`` (frames x channels or mono) with a linear fade-in / fade-out of ``ms`` on each edge that
    does not already start or end within ``tol`` of zero. A clip already at zero on both edges comes back equal."""
    y = np.array(x, copy=True)
    n = len(y)
    if n < 2:
        return y
    k = max(1, min(int(round(ms * 1e-3 * rate)), n // 2))
    ramp = np.linspace(0.0, 1.0, k, endpoint=False)           # 0 at the edge frame itself
    sh = (-1,) + (1,) * (y.ndim - 1)
    if np.max(np.abs(y[0])) > tol:
        y[:k] = y[:k] * ramp.reshape(sh)
    if np.max(np.abs(y[-1])) > tol:
        y[-k:] = y[-k:] * ramp[::-1].reshape(sh)
    return y


# ---- curve family -----------------------------------------------------------------------------------------

CURVE_FAMILIES = ("linear", "scurve", "exponent", "superellipse", "vital")


def curve(u, family: str = "linear", c: float = 0.0) -> np.ndarray:
    """Rising curve on [0, 1] -> [0, 1]. ``c`` in [-1, 1]: 0 is a straight line, c > 0 starts fast (bows up),
    c < 0 starts slow; ``scurve`` ignores ``c``. Mirror with ``curve(1 - u, ...)`` for the fade-out."""
    x = np.clip(np.asarray(u, np.float64), 0.0, 1.0)
    c = float(np.clip(c, -1.0, 1.0))
    if family == "linear":
        return x
    if family == "scurve":
        return x * x * (3.0 - 2.0 * x)
    if family not in CURVE_FAMILIES:
        raise ValueError(f"unknown curve family {family!r}; choose from {CURVE_FAMILIES}")
    if c < 0:                                                   # slow start = the fast-start curve turned about the centre
        return 1.0 - curve(1.0 - x, family, -c)
    if c == 0.0:
        return x
    if family == "exponent":
        return x ** (1.0 - 0.95 * c)
    if family == "superellipse":
        p = 1.0 - 0.82 * c
        return 1.0 - (1.0 - x ** p) ** (1.0 / p)
    k = 10.0 * c                                                # vital: normalised exponential
    return np.expm1(-k * x) / np.expm1(-k)


def equal_power_c(family: str, grid: int = 201) -> tuple[float, float]:
    """Search ``c`` in [0, 1] for the value where ``curve(x)^2 + curve(1-x)^2`` stays closest to 1 over x in
    [0.01, 0.99]. Returns (c, worst deviation in dB)."""
    x = np.linspace(0.01, 0.99, 99)
    best = (0.0, np.inf)
    for c in np.linspace(0.0, 1.0, grid):
        p = curve(x, family, c) ** 2 + curve(1 - x, family, c) ** 2
        dev = float(np.max(np.abs(10 * np.log10(p))))
        if dev < best[1]:
            best = (float(c), dev)
    return best


# ---- PCHIP automation at control rate ----------------------------------------------------------------------

def pchip_values(times, values, a: int, b: int, update: int = UPDATE_FRAMES) -> np.ndarray:
    """One value per frame of [a, b) from breakpoints, PCHIP-interpolated at every ``update`` frames (an absolute grid, and every
    breakpoint frame, so breakpoints land exactly) and joined linearly. Held flat outside the breakpoints.
    Equal times (a jump) keep the last value at that time."""
    from scipy.interpolate import PchipInterpolator

    t = np.asarray(times, np.float64)
    v = np.asarray(values, np.float64)
    order = np.argsort(t, kind="stable")
    t, v = t[order], v[order]
    keep = np.append(t[1:] != t[:-1], True)                    # last of each run of equal times
    t, v = t[keep], v[keep]
    n = int(b) - int(a)
    if n <= 0:
        return np.zeros(0)
    if len(t) == 1:
        return np.full(n, v[0])
    f = PchipInterpolator(t, v, extrapolate=False)
    lo, hi = (int(a) // update) * update, -(-int(b) // update) * update     # absolute 64-frame grid, so windows agree with a full render
    grid = np.unique(np.concatenate((np.arange(lo, hi + 1, update), t[(t >= lo) & (t <= hi)]))).astype(np.float64)
    ctl = np.where(grid <= t[0], v[0], np.where(grid >= t[-1], v[-1], f(np.clip(grid, t[0], t[-1]))))
    return np.interp(np.arange(int(a), int(b), dtype=np.float64), grid, ctl)


def block_update(x: np.ndarray, update: int = UPDATE_FRAMES) -> np.ndarray:
    """Sample a per-frame control signal every ``update`` frames (plus the last frame) and join linearly: a step
    becomes a ramp of at most ``update`` frames, so stepped automation cannot click."""
    x = np.asarray(x, np.float64)
    if len(x) < 2:
        return x.copy()
    idx = np.unique(np.append(np.arange(0, len(x), update), len(x) - 1))
    return np.interp(np.arange(len(x)), idx, x[idx])
