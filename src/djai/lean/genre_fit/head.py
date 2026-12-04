"""Standardised multinomial logistic-regression head on the Cnn14 embedding, and late fusion with the rule scores
(study item 4). numpy + scipy only (both already dependencies); no sklearn.

* Training rows are *windows*: every window of a track carries the track's label, weighted ``1 / windows_in_track`` so a
  long track does not outvote a short one, times a class-balance weight. The split is by artist (``check_artist_split``).
  Prediction aggregates a track's windows by the mean of log-probabilities.
* The scaler is fitted on the training rows only.
* The head covers only the families that have open labels. ``RULE_ONLY_FAMILIES`` (arabic, amapiano, reggaeton, afrobeats)
  are refused as head classes: they stay rule-based and their certainty word is capped at "Probably".
* Fusion: ``p = (1-w) * softmax(rule/T) + w * head_full`` where the head only re-divides the rule's own mass on the head
  classes (the rule layer still decides how much belongs to the open-label families vs the rule-only ones). ``w`` and ``T``
  are fitted on validation by log-loss. ``w = 0`` (no head) is the default.
* Save/load is JSON with a label-order manifest (class list + sha256). A head file is a trained artefact: it goes to the
  private release, never to Git (DJAI-037), and is loaded from a path in config (``DJAI_GENRE_HEAD`` or ``config["genre_head"]``).
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from scipy.optimize import minimize

from . import RULE_ONLY_FAMILIES
from .measure import LeakageError, class_manifest, softmax

SCHEMA = 1
KIND = "genre_embedding_head"
ENV_PATH = "DJAI_GENRE_HEAD"


def check_windows(windows: np.ndarray, dim: int | None = None) -> np.ndarray:
    """Validate and return a float64 ``(n_windows, dim)`` array: 2-D, non-empty, finite, ``dim`` columns when given.
    A 1-D vector (already averaged) is accepted as one window."""
    w = np.asarray(windows, float)
    if w.ndim == 1:
        w = w[None, :]
    if w.ndim != 2 or w.shape[0] == 0:
        raise ValueError(f"embedding windows must be (n_windows, dim), got shape {w.shape}")
    if dim is not None and w.shape[1] != dim:
        raise ValueError(f"embedding dimension {w.shape[1]} != expected {dim}")
    if not np.isfinite(w).all():
        raise ValueError("embedding contains NaN or inf")
    return w


@dataclass
class Head:
    classes: list[str]
    mean: np.ndarray
    scale: np.ndarray
    coef: np.ndarray            # (n_classes, dim)
    intercept: np.ndarray       # (n_classes,)
    C: float = 1.0
    fusion: dict | None = None  # {"weight", "temperature"} once fitted
    meta: dict = field(default_factory=dict)

    @property
    def dim(self) -> int:
        return int(self.coef.shape[1])

    def logits(self, windows: np.ndarray) -> np.ndarray:
        x = (check_windows(windows, self.dim) - self.mean) / self.scale
        return x @ self.coef.T + self.intercept

    def log_proba_windows(self, windows: np.ndarray) -> np.ndarray:
        z = self.logits(windows)
        z = z - z.max(axis=1, keepdims=True)
        return z - np.log(np.exp(z).sum(axis=1, keepdims=True))

    def predict_track(self, windows: np.ndarray) -> np.ndarray:
        """Class probabilities for one track: softmax of the mean window log-probability (mean-logit aggregation)."""
        return softmax(self.log_proba_windows(windows).mean(axis=0))


def check_artist_split(train_artists, other_artists) -> None:
    """Raise ``LeakageError`` if an artist is in both the training rows and the rows used to validate or test."""
    a = {str(x).strip().casefold() for x in train_artists}
    b = {str(x).strip().casefold() for x in other_artists}
    both = sorted(a & b)
    if both:
        raise LeakageError(f"{len(both)} artist(s) in both train and evaluation, e.g. {both[:3]}")


def _objective(w, X, Y, sw, C, k):
    d = X.shape[1]
    W, b = w[:k * d].reshape(k, d), w[k * d:]
    z = X @ W.T + b
    z -= z.max(axis=1, keepdims=True)
    lse = np.log(np.exp(z).sum(axis=1, keepdims=True))
    logp = z - lse
    loss = -(sw * (Y * logp).sum(axis=1)).sum() + 0.5 / C * (W ** 2).sum()
    p = np.exp(logp)
    g = sw[:, None] * (p - Y)
    return loss, np.concatenate([(g.T @ X + W / C).ravel(), g.sum(axis=0)])


def fit_head(windows_by_track: dict[str, np.ndarray], label_of: dict[str, str], artist_of: dict[str, str],
             classes: list[str], *, C: float = 1.0, max_iter: int = 300, balance: bool = True,
             eval_artists=()) -> Head:
    """Fit on all tracks given (the caller passes the training split only). ``eval_artists``, when given, is checked
    against the training artists first. Classes with no training track raise: a head must not invent a class."""
    bad = sorted(set(classes) & set(RULE_ONLY_FAMILIES))
    if bad:
        raise ValueError(f"{bad} have no open labels: they stay rule-based and are not head classes")
    if list(eval_artists):
        check_artist_split([artist_of[t] for t in windows_by_track], eval_artists)
    cidx = {c: i for i, c in enumerate(classes)}
    ids = list(windows_by_track)
    missing = sorted({label_of[t] for t in ids} - set(cidx))
    if missing:
        raise ValueError(f"training labels not in the head class list: {missing}")
    present = {label_of[t] for t in ids}
    empty = [c for c in classes if c not in present]
    if empty:
        raise ValueError(f"no training track for class(es) {empty}")
    X = np.concatenate([check_windows(windows_by_track[t]) for t in ids])
    lens = [len(check_windows(windows_by_track[t])) for t in ids]
    y = np.repeat([cidx[label_of[t]] for t in ids], lens)
    sw = np.repeat([1.0 / n for n in lens], lens)
    if balance:
        per_class = np.bincount(y, weights=sw, minlength=len(classes))
        sw = sw / per_class[y] * (sw.sum() / len(classes))
    sw = sw / sw.mean()
    mean = X.mean(axis=0)
    scale = np.where(X.std(axis=0) < 1e-8, 1.0, X.std(axis=0))
    Xs = (X - mean) / scale
    k, d = len(classes), X.shape[1]
    Y = np.eye(k)[y]
    res = minimize(_objective, np.zeros(k * d + k), args=(Xs, Y, sw / len(Xs) * len(ids), C, k), jac=True,
                   method="L-BFGS-B", options={"maxiter": max_iter})
    return Head(list(classes), mean, scale, res.x[:k * d].reshape(k, d), res.x[k * d:], C,
                meta={"n_tracks": len(ids), "n_windows": int(len(X)), "converged": bool(res.success), "iterations": int(res.nit),
                      "tracks_per_class": {c: int(sum(label_of[t] == c for t in ids)) for c in classes}})


def track_log_loss(head: Head, windows_by_track, label_of) -> float:
    cidx = {c: i for i, c in enumerate(head.classes)}
    return float(np.mean([-np.log(max(head.predict_track(windows_by_track[t])[cidx[label_of[t]]], 1e-12)) for t in windows_by_track]))


def select_C(train, val, classes, grid=(0.01, 0.1, 1.0, 10.0)) -> tuple[float, dict]:
    """Pick C by track-level validation log-loss. ``train`` and ``val`` are ``(windows_by_track, label_of, artist_of)``.
    The artist split between them is checked."""
    check_artist_split([train[2][t] for t in train[0]], [val[2][t] for t in val[0]])
    losses = {}
    for C in grid:
        losses[C] = track_log_loss(fit_head(train[0], train[1], train[2], classes, C=C), val[0], val[1])
    best = min(losses, key=losses.get)
    return best, {str(c): round(v, 5) for c, v in losses.items()}


# ---------------------------------------------------------------- fusion

def rule_probs(rule_scores: dict[str, float], classes: list[str], temperature: float) -> np.ndarray:
    return softmax(np.array([rule_scores.get(c, 0.0) for c in classes], float) / temperature)


def head_full(head: Head | None, windows: np.ndarray | None, rule_p: np.ndarray, classes: list[str]) -> np.ndarray:
    """The head's distribution over all ``classes``: it re-divides the rule's mass on the head classes and leaves the
    rule's mass on the other (rule-only) classes alone. No head or no windows: the rule's own distribution."""
    if head is None or windows is None:
        return rule_p
    hp = head.predict_track(windows)
    out = rule_p.copy()
    idx = [classes.index(c) for c in head.classes]
    out[idx] = hp * rule_p[idx].sum()
    return out


def fuse(rule_scores: dict[str, float], classes: list[str], head: Head | None = None, windows: np.ndarray | None = None,
         weight: float = 0.0, temperature: float = 0.25) -> np.ndarray:
    rp = rule_probs(rule_scores, classes, temperature)
    return (1 - weight) * rp + weight * head_full(head, windows, rp, classes)


def fit_fusion(rule_scores: list[dict[str, float]], windows: list[np.ndarray], labels: list[str], head: Head,
               classes: list[str], weights=np.linspace(0, 1, 11), temps=(0.1, 0.15, 0.25, 0.4, 0.7, 1.0)) -> dict:
    """Grid-search weight and temperature on validation tracks by mean log-loss of the fused distribution."""
    y = [classes.index(c) for c in labels]
    best = None
    for T in temps:
        for w in weights:
            ll = np.mean([-np.log(max(fuse(r, classes, head, win, float(w), T)[i], 1e-12)) for r, win, i in zip(rule_scores, windows, y)])
            if best is None or ll < best[0] - 1e-12:
                best = (ll, float(w), float(T))
    rule_only = np.mean([-np.log(max(fuse(r, classes, None, None, 0.0, best[2])[i], 1e-12)) for r, i in zip(rule_scores, y)])
    return {"weight": round(best[1], 4), "temperature": best[2], "val_log_loss_fused": round(float(best[0]), 5),
            "val_log_loss_rule_only": round(float(rule_only), 5), "n_val": len(labels),
            "method": "grid over weight and temperature, minimum validation log-loss; fused score is not a calibrated probability"}


def predict_family(rule_scores: dict[str, float], classes: list[str], head: Head | None = None,
                   windows: np.ndarray | None = None) -> dict:
    """Fused call with the head's own fitted weight (0 without a head or a fitted fusion). Returns scores, family,
    margin and whether the head was used."""
    f = (head.fusion if head is not None else None) or {"weight": 0.0, "temperature": 0.25}
    use = head is not None and windows is not None and f["weight"] > 0
    p = fuse(rule_scores, classes, head if use else None, windows if use else None, f["weight"], f["temperature"])
    order = np.argsort(-p, kind="stable")
    return {"family": classes[order[0]], "margin": round(float(p[order[0]] - p[order[1]]), 4),
            "scores": {c: round(float(v), 4) for c, v in zip(classes, p)}, "head_used": bool(use),
            "alternatives": [classes[i] for i in order[1:3]], "score_kind": "fused heuristic score, not a probability"}


# ---------------------------------------------------------------- save / load

def head_to_dict(head: Head) -> dict:
    return {"schema": SCHEMA, "kind": KIND, "class_manifest": class_manifest(head.classes), "dim": head.dim, "C": head.C,
            "mean": head.mean.tolist(), "scale": head.scale.tolist(), "coef": head.coef.tolist(),
            "intercept": head.intercept.tolist(), "fusion": head.fusion, "meta": head.meta,
            "note": "trained artefact: private release only, never committed (DJAI-037)"}


def save_head(path: str | Path, head: Head) -> None:
    Path(path).write_text(json.dumps(head_to_dict(head)), encoding="utf-8")


def load_head(path: str | Path, expected_classes: list[str] | None = None) -> Head:
    """Read a head. Raises ``ValueError`` on a wrong kind/schema, a class-list hash that does not match its own list, array
    shapes that disagree, or (when given) a class order different from ``expected_classes``."""
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    if d.get("kind") != KIND or d.get("schema") != SCHEMA:
        raise ValueError(f"{path}: not a genre head file (kind/schema)")
    man = d["class_manifest"]
    if class_manifest(man["classes"])["sha256"] != man["sha256"]:
        raise ValueError(f"{path}: class list does not match its hash")
    if expected_classes is not None and class_manifest(expected_classes)["sha256"] != man["sha256"]:
        raise ValueError(f"{path}: label order {man['classes']} differs from the expected {list(expected_classes)}")
    if set(man["classes"]) & set(RULE_ONLY_FAMILIES):
        raise ValueError(f"{path}: head lists rule-only families")
    coef = np.array(d["coef"], float)
    k, dim = coef.shape
    if k != len(man["classes"]) or len(d["mean"]) != dim or len(d["scale"]) != dim or len(d["intercept"]) != k or d["dim"] != dim:
        raise ValueError(f"{path}: array shapes disagree with the class list")
    return Head(list(man["classes"]), np.array(d["mean"], float), np.array(d["scale"], float), coef,
                np.array(d["intercept"], float), float(d["C"]), d.get("fusion"), d.get("meta") or {})


def head_path_from_config(config: dict | None = None) -> Path | None:
    """The head file path: ``config["genre_head"]`` if set, else env ``DJAI_GENRE_HEAD``, else None (no head)."""
    p = (config or {}).get("genre_head") or os.environ.get(ENV_PATH)
    return Path(p) if p else None


def load_head_from_config(config: dict | None = None, expected_classes: list[str] | None = None) -> Head | None:
    """The configured head, or None when no path is set. A path that is set but unreadable or mismatched raises, so a
    wrong file is never silently ignored."""
    p = head_path_from_config(config)
    return load_head(p, expected_classes) if p else None
