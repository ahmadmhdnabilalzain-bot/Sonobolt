"""Independent beat-phase estimate from an onset histogram folded at the beat period, and a raw-amplitude
off-beat check (BUILD-LIST item 14 family; study bpm-detectors-2 O6, O7).

* ``phase_vote``: fold the onsets at ``period`` into a circular histogram, take the strongest bin, refine by a
  Hamming-weighted circular mean of the onsets within +-23 ms of it (sub-bin precision). ``margin`` = best bin
  over the best bin further than 15 % of a period away (1.0 = a single clear phase, near 0 = two equal ones,
  which is what hats on the off-beat look like). ``phase_s`` is a phase in ``[0, period)``, not a file time.
* ``offbeat_check``: on the raw samples (no STFT window, so no window-centre latency), the rise
  ``S(p) = max(sum|x| over the 50 ms after p - sum|x| over the 50 ms before p, 0)`` summed over the beats at the
  candidate phase and over the points half a beat away. A larger half-beat sum means the grid probably sits on
  the off-beat.
* ``agreement``: the vote's phase against the main grid's, signed, and whether it is on the grid, half a beat
  away, or neither.

Heuristic evidence, not a probability. The slope test is known to be fooled by loud hats on the off-beat; a
disagreement is a flag. Tested on synthetic clicks only."""
from __future__ import annotations

import numpy as np

BINS = 48
REFINE_S = 0.023
NEAR_FRAC = 0.15
SLOPE_S = 0.05
ON_TOL_S = 0.0215               # the smallest In The Groove window, as in the accuracy protocol


def _wrap(d, period: float):
    """Signed distance wrapped to ``[-period/2, period/2)``."""
    return (np.asarray(d, float) + period / 2) % period - period / 2


def phase_vote(onsets, period: float, strengths=None) -> dict:
    """``{phase_s, margin, peak_share, n_onsets}`` or ``{status: "not_run", reason}`` (fewer than 8 onsets)."""
    t = np.asarray(onsets, float)
    if len(t) < 8 or period <= 0:
        return {"status": "not_run", "reason": "fewer than 8 onsets or no beat period"}
    w = np.ones(len(t)) if strengths is None else np.asarray(strengths, float)
    ph = np.mod(t, period)
    hist = np.bincount((ph / period * BINS).astype(int) % BINS, weights=w, minlength=BINS)
    hist = np.convolve(np.concatenate([hist[-1:], hist, hist[:1]]), [0.25, 0.5, 0.25], mode="valid")  # circular
    k = int(np.argmax(hist))
    centre = (k + 0.5) / BINS * period
    d = _wrap(ph - centre, period)
    near = np.abs(d) <= REFINE_S
    ham = 0.54 + 0.46 * np.cos(np.pi * d[near] / REFINE_S)
    shift = float(np.average(d[near], weights=ham * w[near])) if near.any() else 0.0
    far = np.abs(_wrap((np.arange(BINS) + 0.5) / BINS * period - centre, period)) > NEAR_FRAC * period
    rival = float(hist[far].max()) if far.any() else 0.0
    return {"phase_s": round(float((centre + shift) % period), 5),
            "margin": round(1.0 - rival / hist[k], 3) if hist[k] > 0 else 0.0,
            "peak_share": round(float(hist[k] / hist.sum()), 3), "n_onsets": int(len(t))}


def _rise(y: np.ndarray, rate: int, times: np.ndarray) -> float:
    w = int(SLOPE_S * rate)
    c = np.concatenate([[0.0], np.cumsum(np.abs(y))])
    i = np.round(times * rate).astype(int)
    i = i[(i - w >= 0) & (i + w < len(y))]
    return float(np.maximum(c[i + w] - c[i] - (c[i] - c[i - w]), 0.0).sum())


def offbeat_check(x, rate: int, beats) -> dict:
    """``{on_beat, half_beat, ratio, half_beat_suspect}``: the rise summed over ``beats`` and over the points
    half a beat after each. ``half_beat_suspect`` when the half-beat sum is larger. ``not_run`` for fewer than 8
    beats or silence."""
    b = np.asarray(beats, float)
    y = np.asarray(x, np.float64)
    y = y.mean(axis=1) if y.ndim == 2 else y
    if len(b) < 8 or not np.any(y):
        return {"status": "not_run", "reason": "fewer than 8 beats or silent audio"}
    half = b[:-1] + np.diff(b) / 2
    on, off = _rise(y, rate, b), _rise(y, rate, half)
    return {"on_beat": round(on, 3), "half_beat": round(off, 3), "ratio": round(off / on, 3) if on > 0 else None,
            "half_beat_suspect": bool(off > on)}


def agreement(vote: dict, grid_beats) -> dict:
    """The vote's phase against the grid's: ``{offset_ms, relation: "on" | "half_beat" | "other", margin}``.
    ``offset_ms`` is the vote's phase minus the grid's, wrapped to half a period (signed)."""
    b = np.sort(np.asarray(grid_beats, float))
    if "phase_s" not in vote or len(b) < 2:
        return {"status": "not_run", "reason": vote.get("reason", "no phase vote or grid")}
    period = float(np.median(np.diff(b)))
    d = float(_wrap(vote["phase_s"] - float(np.median(np.mod(b, period))), period))
    rel = "on" if abs(d) <= ON_TOL_S else "half_beat" if abs(abs(d) - period / 2) <= ON_TOL_S else "other"
    return {"offset_ms": round(d * 1000, 1), "relation": rel, "margin": vote["margin"]}
