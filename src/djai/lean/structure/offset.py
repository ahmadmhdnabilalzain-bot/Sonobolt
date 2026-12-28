"""Do the line starts sit where the voice rises? A warning when they all seem moved, never a shift (DJAI-569).

Line times come from the two models on the voice, not from a looked-up text, so this is a second look at them: the
voice's rises are weighed under every common shift of the starts from -3 to +3 s. A warning needs a clear peak away from
0. Chosen on the owner's 16 songs with our splitter's voice: none of them warns, 56 of 64 runs with the starts moved by
1 to 1.5 s do. Research data only scored it (docs/lyrics/MEASURED.md).
"""
from __future__ import annotations

from collections.abc import Sequence

import numpy as np

FRAME_S = 0.02
SHIFT_S, AWAY_S, NEAR_S = 3.0, 0.5, 0.3
AT_ZERO, OVER_NEXT = 0.7, 1.2        # the value at no shift against the peak; the peak against the next one
MIN_LINES = 12


def rises(voice: np.ndarray, rate: int) -> np.ndarray:
    """For every 20 ms: how much louder the voice is in the 300 ms after than in the 300 ms before (dB, 0 if not)."""
    hop = int(rate * FRAME_S)
    n = len(voice) // hop
    if not n:
        return np.zeros(0)
    db = 10 * np.log10(np.mean(np.asarray(voice[:n * hop], np.float64).reshape(n, hop) ** 2, axis=1) + 1e-14)
    db = np.maximum(db, np.percentile(db, 95) - 35)              # silence is silence, however deep
    k = 15
    total = np.concatenate(([0.0], np.cumsum(np.pad(db, (k, k), mode="edge"))))
    after = (total[2 * k:2 * k + n] - total[k:k + n]) / k
    before = (total[k:k + n] - total[:n]) / k
    return np.maximum(after - before, 0.0)


def moved_by(voice: np.ndarray, rate: int, starts: Sequence[float]) -> float | None:
    """The shift in seconds that fits the voice clearly better than none; None when the starts are not clearly off.
    Positive: the voice rises that much after the starts."""
    r = rises(voice, rate)
    if len(starts) < MIN_LINES or not len(r):
        return None
    shifts = np.arange(-SHIFT_S, SHIFT_S + FRAME_S / 2, FRAME_S)
    at = np.asarray(starts, float)
    fit = np.array([r[np.clip(((at + d) / FRAME_S).astype(int), 0, len(r) - 1)].mean() for d in shifts])
    best = int(fit.argmax())
    if abs(shifts[best]) <= AWAY_S or fit[best] <= 0:
        return None
    zero = fit[np.abs(shifts) <= 0.2].max()
    other = fit[np.abs(shifts - shifts[best]) > NEAR_S].max()
    if zero > AT_ZERO * fit[best] or fit[best] < OVER_NEXT * other:
        return None
    return round(float(shifts[best]), 2)
