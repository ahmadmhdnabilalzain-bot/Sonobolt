"""Small helpers that turn numbers into plain words, and numbers into JSON-safe values."""
from __future__ import annotations

import math

import numpy as np


def jsonable(x):
    """numpy scalars and arrays to plain Python; NaN and infinity to None (JSON has neither)."""
    if isinstance(x, dict):
        return {str(k): jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [jsonable(v) for v in x]
    if isinstance(x, np.ndarray):
        return jsonable(x.tolist())
    if isinstance(x, (np.floating, float)):
        v = float(x)
        return round(v, 4) if math.isfinite(v) else None
    if isinstance(x, np.integer):
        return int(x)
    if isinstance(x, np.bool_):
        return bool(x)
    return x


def r(v, n: int = 1):
    """Round a float; None and non-finite values become None."""
    if v is None:
        return None
    v = float(v)
    return round(v, n) if math.isfinite(v) else None


def hz(f: float) -> str:
    return f"{f / 1000:.1f} kHz" if f >= 1000 else f"{f:.0f} Hz"


def clock(t: float) -> str:
    t = max(0.0, float(t))
    return f"{int(t // 60)}:{t % 60:04.1f}"


def octaves_words(octs: float) -> str:
    """'3.5 octaves lower' for a log2 difference (negative = lower)."""
    mag = abs(octs)
    unit = "octave" if abs(mag - 1.0) < 0.05 else "octaves"
    return f"{mag:.1f} {unit} {'lower' if octs < 0 else 'higher'}"


def join_words(items: list[str]) -> str:
    items = [i for i in items if i]
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]
