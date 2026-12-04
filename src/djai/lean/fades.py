"""Crossfade law and clip-edge declick (DJAI build list 27).

* ``crossfade_gains`` / ``crossfade``: equal-power across uncorrelated material, equal-gain across
  correlated material, any measured correlation in between. With sine/cosine base gains ``a, b`` and the
  measured correlation ``rho`` the pair is divided by ``sqrt(a^2 + b^2 + 2 rho a b)``, which holds the
  power of ``a*x + b*y`` constant for signals of correlation ``rho``: rho=0 is the plain cos/sin
  equal-power law, rho=1 gives gains that sum to 1 (a coherent splice does not bump +3 dB).
* ``splice_at``: a crossfade that ends a few ms before a transient, so the hit itself is never inside the fade.
* ``declick``: a short linear ramp on any clip edge that does not already sit at zero.

Measured behaviour is in tests/test_lean_fades.py; nothing here has been listened to.
"""
from __future__ import annotations

import numpy as np

SPLICE_MS = 8.0         # [owner 5-10 ms, my pick] length of a splice crossfade
SPLICE_LEAD_MS = 7.5    # [owner 5-10 ms, my pick] the crossfade ends this long before the transient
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


def splice_at(out_audio: np.ndarray, in_audio: np.ndarray, rate: int, attack_s: float, *,
              length_ms: float = SPLICE_MS, lead_ms: float = SPLICE_LEAD_MS) -> np.ndarray:
    """``out_audio`` until the splice, ``in_audio`` after it, joined by a crossfade of ``length_ms`` that ends
    ``lead_ms`` before ``attack_s`` (the attack time of the downbeat that ``in_audio`` brings). Both signals are
    on the same time axis and the same length; the gains come from ``crossfade_gains`` with the measured
    correlation of the two clips. Samples before the fade are exactly ``out_audio``, after it exactly ``in_audio``."""
    if len(out_audio) != len(in_audio):
        raise ValueError("splice parts must have the same length")
    n = max(1, int(round(length_ms * 1e-3 * rate)))
    end = int(round((attack_s - lead_ms * 1e-3) * rate))
    start = end - n
    if start < 0 or end > len(out_audio):
        raise ValueError("splice does not fit inside the signal")
    y = np.array(in_audio, copy=True)
    y[:start] = out_audio[:start]
    y[start:end] = crossfade(out_audio[start:end], in_audio[start:end])
    return y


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
