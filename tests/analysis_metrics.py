"""Tempo and phase accuracy metric: the ArrowVortex-style protocol (study bpm-detectors-2 O8, paper 4.2-4.4).

A helper for tests and the PR-11 measurement harness, not a test module. Pure Python, imports nothing from
``djai``: the oracle must stay independent of the code it judges (it must never import ``grid.py``).

* Offset tolerances: ``ACCURATE_S`` = 21.5 ms (the smallest In The Groove window) and ``CLOSE_S`` = 102 ms.
* BPM window scaled by duration ``d``: ``[truth * d / (d + t), truth * d / (d - t)]``. At 128 BPM over 134 s and
  t = 21.5 ms that is +-0.021 BPM (0.016 %), so a drift of ``t`` seconds over the song is the most it allows.
* Accepted ratios of the estimate to the truth: 1, 1/2, 2, 2/3, 3/2, 3/4, 4/3. The ratio that matched is
  reported (``RATIO_LABELS``), never merged into one "correct".
* Phase: the wrapped distance to the truth is ``on`` within the tolerance, ``off`` when it is half a period away
  within the tolerance (the off-beat hit), else ``wrong``. Off-beat hits are marked separately and never
  counted as correct (``phase_correct`` is True only for ``on``).
* Top-k: ``top_k_rank`` is the 1-based rank of the first candidate that passes, or None.
"""
from __future__ import annotations

from collections import Counter
from fractions import Fraction

ACCURATE_S = 0.0215
CLOSE_S = 0.102
RATIOS = (Fraction(1), Fraction(1, 2), Fraction(2), Fraction(2, 3), Fraction(3, 2), Fraction(3, 4), Fraction(4, 3))
RATIO_LABELS = tuple(f"{r.numerator}/{r.denominator}" if r.denominator != 1 else str(r.numerator) for r in RATIOS)


def bpm_window(truth_bpm: float, dur_s: float, tol_s: float = ACCURATE_S) -> tuple[float, float]:
    """Allowed estimate range for a truth BPM over ``dur_s``; the window scales with the duration."""
    if dur_s <= tol_s:
        raise ValueError("duration must exceed the tolerance")
    return truth_bpm * dur_s / (dur_s + tol_s), truth_bpm * dur_s / (dur_s - tol_s)


def bpm_match(est: float, truth: float, dur_s: float, tol_s: float = ACCURATE_S, allow=RATIOS) -> str | None:
    """Label of the first accepted ratio ``r`` for which ``est`` lies in the window of ``truth * r`` (``"1"``,
    ``"1/2"``, ``"2"``, ...), else None. The exact ratio 1 is tried first."""
    for r, label in zip(RATIOS, RATIO_LABELS):
        if r in allow:
            lo, hi = bpm_window(truth * float(r), dur_s, tol_s)
            if lo <= est <= hi:
                return label
    return None


def bpm_ok(est: float, truth: float, dur_s: float, tol_s: float = ACCURATE_S, allow=RATIOS) -> bool:
    return bpm_match(est, truth, dur_s, tol_s, allow) is not None


def phase_class(est_s: float, truth_s: float, period_s: float, tol_s: float = ACCURATE_S) -> str:
    """``"on"``, ``"off"`` (half a period away) or ``"wrong"``."""
    d = abs((est_s - truth_s + period_s / 2) % period_s - period_s / 2)
    if d <= tol_s:
        return "on"
    return "off" if abs(d - period_s / 2) <= tol_s else "wrong"


def phase_correct(est_s: float, truth_s: float, period_s: float, tol_s: float = ACCURATE_S) -> bool:
    """True only for an on-beat hit; an off-beat one is never correct."""
    return phase_class(est_s, truth_s, period_s, tol_s) == "on"


def top_k_rank(cands, truth: float, dur_s: float, tol_s: float = ACCURATE_S, k: int = 3, allow=RATIOS) -> int | None:
    """1-based rank of the first of the first ``k`` candidates that passes ``bpm_ok``, else None."""
    for i, c in enumerate(list(cands)[:k], 1):
        if bpm_ok(c, truth, dur_s, tol_s, allow):
            return i
    return None


def summarise(rows) -> dict:
    """Aggregate ``rows`` of ``{"bpm_candidates", "truth_bpm", "dur_s", "phase_est_s", "truth_phase_s",
    "period_s"}`` (phase keys optional). Each ratio, each phase class and the top-1 / top-3 counts are reported
    separately; ``n`` is the number of rows."""
    out = {"n": 0, "bpm": Counter(), "bpm_close": 0, "phase": Counter(), "top1": 0, "top3": 0, "wrong_bpm": 0}
    for r in rows:
        out["n"] += 1
        cands = list(r["bpm_candidates"])
        label = bpm_match(cands[0], r["truth_bpm"], r["dur_s"]) if cands else None
        out["bpm"][label or "none"] += 1
        if label is None and cands and bpm_match(cands[0], r["truth_bpm"], r["dur_s"], CLOSE_S):
            out["bpm_close"] += 1
        out["wrong_bpm"] += label is None
        out["top1"] += top_k_rank(cands, r["truth_bpm"], r["dur_s"], k=1) is not None
        out["top3"] += top_k_rank(cands, r["truth_bpm"], r["dur_s"], k=3) is not None
        if "phase_est_s" in r:
            out["phase"][phase_class(r["phase_est_s"], r["truth_phase_s"], r["period_s"])] += 1
    out["bpm"], out["phase"] = dict(out["bpm"]), dict(out["phase"])
    return out
