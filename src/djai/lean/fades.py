"""Crossfade law and clip-edge declick (DJAI build list 27).

* ``crossfade_gains`` / ``crossfade``: equal-power across uncorrelated material, equal-gain across
  correlated material, any measured correlation in between. With sine/cosine base gains ``a, b`` and the
  measured correlation ``rho`` the pair is divided by ``sqrt(a^2 + b^2 + 2 rho a b)``, which holds the
  power of ``a*x + b*y`` constant for signals of correlation ``rho``: rho=0 is the plain cos/sin
  equal-power law, rho=1 gives gains that sum to 1 (a coherent splice does not bump +3 dB).
* ``declick``: a short linear ramp on any clip edge that does not already sit at zero.

Measured behaviour is in tests/test_lean_fades.py; nothing here has been listened to.
"""
from __future__ import annotations

import numpy as np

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
