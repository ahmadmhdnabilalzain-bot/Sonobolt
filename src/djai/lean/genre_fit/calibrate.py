"""Calibrated certainty words and abstention (study item 3).

The words come from the margin between the best and second family score (``genre.certainty``: "Fairly sure" at 0.30,
"Probably" at 0.15, else "Not sure"). Those two numbers are hand-set. This module fits them from a *validation* set
of (margin, correct) pairs so each word has a measured accuracy, and stores them as a small JSON config (numbers and a
class-list hash, not weights). Until a fitted file exists the hand-set 0.30/0.15 stay the default.

* ``ece`` expected calibration error of a confidence in [0, 1] against correctness.
* ``fit_thresholds`` smallest margin whose answered tracks reach a target accuracy with at least ``min_n`` tracks.
* ``risk_coverage`` the selective-risk curve; ``gate`` passes a threshold set only if, on a *different* split, each
  word's accuracy meets its target (Wilson lower bound within ``slack``) and coverage is not collapsed.
* ``word_for`` the word for a margin, with the cap for families that have no open labels ("Probably" at most).
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from . import RULE_ONLY_FAMILIES
from .measure import wilson

DEFAULT = {"clear_margin": 0.30, "likely_margin": 0.15, "fitted": False, "source": "hand-set default (docs/analysis/measurements/genre.md)"}
WORDS = {"clear": "Fairly sure", "likely": "Probably", "unsure": "Not sure"}
SCHEMA = 1
Z_FIT = 1.28


def ece(confidence: np.ndarray, correct: np.ndarray, bins: int = 10) -> float:
    """Expected calibration error with equal-width bins over [0, 1]; ``confidence`` must be a probability-like score."""
    c = np.clip(np.asarray(confidence, float), 0.0, 1.0)
    ok = np.asarray(correct, float)
    edges = np.linspace(0.0, 1.0, bins + 1)
    idx = np.clip(np.digitize(c, edges[1:-1]), 0, bins - 1)
    total = 0.0
    for b in range(bins):
        m = idx == b
        if m.any():
            total += m.mean() * abs(ok[m].mean() - c[m].mean())
    return float(total)


def risk_coverage(margin: np.ndarray, correct: np.ndarray) -> list[dict]:
    """Answer the highest-margin tracks first: (coverage, selective risk = error rate among answered) after each track,
    thinned to at most 50 points."""
    order = np.argsort(-np.asarray(margin, float), kind="stable")
    ok = np.asarray(correct, float)[order]
    n = len(ok)
    if n == 0:
        return []
    risk = 1.0 - np.cumsum(ok) / np.arange(1, n + 1)
    pick = np.unique(np.linspace(0, n - 1, min(50, n)).astype(int))
    return [{"coverage": round((i + 1) / n, 4), "risk": round(float(risk[i]), 4), "margin": round(float(np.asarray(margin)[order][i]), 4)} for i in pick]


def _threshold_for(margin: np.ndarray, correct: np.ndarray, target: float, min_n: int, z: float = Z_FIT) -> float | None:
    """Smallest margin m such that tracks with margin >= m number at least ``min_n`` and the Wilson lower bound (one-sided
    ~90 % at the default ``z``) of their accuracy is at least ``target``. Taking the lowest qualifying margin of a noisy
    curve is optimistic, so the bound, not the raw rate, has to clear the target. Scans distinct margins from high to low."""
    best = None
    order = np.argsort(-margin, kind="stable")
    mg, ok = margin[order], correct[order].astype(float)
    cum = np.cumsum(ok)
    for i in range(len(mg)):
        if i + 1 < min_n:
            continue
        if i + 1 < len(mg) and mg[i + 1] == mg[i]:
            continue                                     # a threshold cannot split equal margins
        if wilson(int(cum[i]), i + 1, z)[0] >= target:
            best = float(mg[i])
    return best


def _band_threshold(margin: np.ndarray, correct: np.ndarray, upper: float, target: float, min_n: int, z: float = Z_FIT) -> float | None:
    """Lowest margin t < ``upper`` such that the band [t, upper) holds at least ``min_n`` tracks that are right at least
    ``target`` of the time: the accuracy of the word "Probably" itself, not of everything above it."""
    sel = margin < upper
    return _threshold_for(margin[sel], correct[sel], target, min_n, z)


def fit_thresholds(margin, correct, classes_sha256: str, *, target_clear: float = 0.85, target_likely: float = 0.65,
                   min_n: int = 30, score_source: str = "rules") -> dict:
    """Config dict (JSON-ready). ``clear_margin``/``likely_margin`` fall back to the hand-set value when no margin reaches
    the target with ``min_n`` validation tracks; ``fitted`` is True only when both were fitted."""
    m = np.asarray(margin, float)
    ok = np.asarray(correct, bool)
    clear = _threshold_for(m, ok, target_clear, min_n)
    # the "Probably" band is [likely, clear): fitted as a band, so its own accuracy meets its target. Without a fitted
    # "Fairly sure" the band is open above (everything below the hand-set clear margin is considered).
    likely = _band_threshold(m, ok, clear if clear is not None else DEFAULT["clear_margin"], target_likely, min_n)
    out = {"schema": SCHEMA, "kind": "genre_certainty_thresholds", "score_source": score_source,
           "clear_margin": clear if clear is not None else DEFAULT["clear_margin"],
           "likely_margin": likely if likely is not None else DEFAULT["likely_margin"],
           "fitted": clear is not None and likely is not None,
           "fitted_words": {"clear": clear is not None, "likely": likely is not None},
           "targets": {"clear": target_clear, "likely": target_likely}, "min_n": min_n, "n_val": int(len(m)),
           "val_accuracy_overall": round(float(ok.mean()), 4) if len(ok) else None,
           "classes_sha256": classes_sha256,
           "method": "clear: smallest validation margin whose tracks at or above it have a Wilson lower bound (z=1.28) >= target with >= min_n tracks; "
                     "likely: lowest margin below clear whose band reaches its target with >= min_n tracks; "
                     "not a probability and not weights"}
    return out


def word_for(margin: float, thresholds: dict | None = None, family: str | None = None) -> str:
    """"clear" / "likely" / "unsure". A family in ``RULE_ONLY_FAMILIES`` is capped at "likely"."""
    t = thresholds or DEFAULT
    level = "clear" if margin >= t["clear_margin"] else "likely" if margin >= t["likely_margin"] else "unsure"
    if level == "clear" and family in RULE_ONLY_FAMILIES:
        level = "likely"
    return level


def check_words(thresholds: dict, margin, correct) -> dict:
    """Accuracy of each word on a given split: n, accuracy, Wilson interval, coverage."""
    m = np.asarray(margin, float)
    ok = np.asarray(correct, bool)
    bands = {"clear": m >= thresholds["clear_margin"],
             "likely": (m >= thresholds["likely_margin"]) & (m < thresholds["clear_margin"]),
             "unsure": m < thresholds["likely_margin"]}
    out = {}
    for w, mask in bands.items():
        n, k = int(mask.sum()), int(ok[mask].sum())
        lo, hi = wilson(k, n)
        out[w] = {"n": n, "accuracy": round(k / n, 4) if n else None, "wilson": [round(lo, 4), round(hi, 4)],
                  "coverage": round(n / len(m), 4) if len(m) else 0.0}
    return out


def gate(thresholds: dict, margin, correct, *, slack: float = 0.05, min_coverage: float = 0.05, min_n: int = 30) -> dict:
    """Risk-coverage gate on a split that was not used to fit: each *fitted* word must have Wilson lower bound
    >= target - ``slack`` (when it has at least ``min_n`` tracks), and the "clear" word must cover at least
    ``min_coverage`` of tracks. Returns ``{"passed", "reasons", "words"}``."""
    words = check_words(thresholds, margin, correct)
    reasons = []
    for w in ("clear", "likely"):
        if not thresholds["fitted_words"].get(w):
            continue
        info = words[w]
        if info["n"] < min_n:
            reasons.append(f"{w}: only {info['n']} tracks in the held-out split (< {min_n})")
        elif info["wilson"][0] < thresholds["targets"][w] - slack:
            reasons.append(f"{w}: Wilson lower bound {info['wilson'][0]} below target {thresholds['targets'][w]} - {slack}")
    if thresholds["fitted_words"].get("clear") and words["clear"]["coverage"] < min_coverage:
        reasons.append(f"clear covers {words['clear']['coverage']} of tracks (< {min_coverage})")
    return {"passed": not reasons, "reasons": reasons, "words": words}


def save_thresholds(path: str | Path, thresholds: dict) -> None:
    Path(path).write_text(json.dumps(thresholds, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def load_thresholds(path: str | Path | None, classes_sha256: str | None = None, score_source: str | None = None) -> dict:
    """The fitted config at ``path``, or the hand-set default when ``path`` is None, missing, malformed, unfitted or made
    for another class list (``classes_sha256`` given and different) or another kind of score (``score_source`` given and
    different: margins of rule scores and of fused scores are not on the same scale). Never raises: a bad file means the default."""
    if not path:
        return dict(DEFAULT)
    try:
        t = json.loads(Path(path).read_text(encoding="utf-8"))
        if (t.get("kind") != "genre_certainty_thresholds" or t.get("schema") != SCHEMA or not t.get("fitted")
                or not 0 < float(t["likely_margin"]) <= float(t["clear_margin"])):
            return dict(DEFAULT)
        if classes_sha256 and t.get("classes_sha256") != classes_sha256:
            return dict(DEFAULT)
        if score_source and t.get("score_source") != score_source:
            return dict(DEFAULT)
        return t
    except (OSError, ValueError, KeyError, TypeError):
        return dict(DEFAULT)
