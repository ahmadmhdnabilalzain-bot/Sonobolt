"""A learned head for ``realness``: a logistic regression on the CLAP embedding, fused with the measurement head (DJAI-311).

Same shape as the published idea (a linear head on a text-audio embedding next to a head on signal measurements), with
our own labels and our own question. The labelled set is the one the taste model uses (DJAI-309): windows of his 30
playlist songs and the two reference DJ mixes against windows of our own renders (scratch, bridge, composer demos).
So the head answers "does this sound like finished records or like our renders?", which is not the question of the
published figure (real recordings against simple code-made sound effects).

``realness_clap.json`` holds the fitted numbers only (mean embedding, coefficients, fusion weights, held-out results).
It is tied to the CLAP weights by their SHA-256. Every held-out figure comes from leave-one-group-out: all windows of
a song, a reference or a family of demos leave together.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path

import numpy as np

from . import taste

log = logging.getLogger(__name__)

WEIGHTS_FILE = Path(__file__).with_name("realness_clap.json")
L2_GRID = (0.003, 0.01, 0.03, 0.1, 0.3)
CLIP_Z = 8.0


def load() -> dict | None:
    if not WEIGHTS_FILE.is_file():
        return None
    try:
        return json.loads(WEIGHTS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def head_z(emb: np.ndarray, w: dict) -> np.ndarray:
    """Logit of 'reads like our renders' for each embedding row."""
    return np.clip((np.atleast_2d(emb) - np.asarray(w["mean"])) @ np.asarray(w["coef"]) + w["intercept"], -CLIP_Z, CLIP_Z)


def fuse(z_clap: np.ndarray, z_measure: np.ndarray, w: dict) -> np.ndarray:
    f = w["fusion"]
    return f["w_clap"] * z_clap + f["w_measure"] * z_measure + f["intercept"]


def auc(pos, neg) -> float | None:
    if not len(pos) or not len(neg):
        return None
    p, n = np.asarray(pos)[:, None], np.asarray(neg)[None, :]
    return float(((p > n).sum() + 0.5 * (p == n).sum()) / (p.size * n.size))


def _fit(X, y, groups, l2):
    mean = X.mean(axis=0)
    w = taste.balanced_weights(y, groups)
    coef, b = taste.fit_logistic(X - mean, y, w, l2=l2)
    return mean, coef, b


def fit(rows: list[dict], A: dict, out_dir: Path, measure_cache: Path | None = None, sha: str = "") -> dict:
    """Leave-one-group-out evaluation, then the shipped fit on everything. Returns the report; writes the weights."""
    from .tastefit import _key, load_cache
    lab = [r for r in rows if r.get("label") in ("good", "bad") and r["id"] in A and r["recipe"] == "file"]
    X = np.vstack([A[r["id"]] for r in lab])
    y = np.array([1.0 if r["label"] == "bad" else 0.0 for r in lab])
    g = [r["group"] for r in lab]
    files = [r["path"] for r in lab]
    zm = None
    if measure_cache is not None and Path(measure_cache).is_file():
        cache = load_cache(Path(measure_cache))
        got = [cache.get(_key(r["path"], tuple(round(x, 2) for x in r["span"]))) for r in lab]
        zm = np.array([np.nan if c is None else c["measures"].get("realness_z", np.nan) for c in got])
    ug = sorted(set(g))
    garr = np.asarray(g)

    def logo(l2):
        held = np.zeros(len(y))
        for gg in ug:
            te = garr == gg
            if te.all() or not (~te).any():
                continue
            mean, coef, b = _fit(X[~te], y[~te], list(garr[~te]), l2)
            held[te] = (X[te] - mean) @ coef + b
        return held

    best = None
    for l2 in L2_GRID:
        h = logo(l2)
        a = auc(h[y == 1], h[y == 0])
        log.info("l2 %.3g window AUC %.3f", l2, a)
        if best is None or a > best[1]:
            best = (l2, a, h)
    l2, a_win, held = best

    def per_file(score):
        out: dict = {}
        for f, s, yy in zip(files, score, y):
            out.setdefault(f, [yy, []])[1].append(s)
        v = [(k, d[0], float(np.mean(d[1]))) for k, d in out.items()]
        return auc([s for _, yy, s in v if yy == 1], [s for _, yy, s in v if yy == 0]), len(v)

    a_file, n_files = per_file(held)
    rep = {"labelled_windows": len(lab), "groups": len(ug), "files": n_files, "l2": l2,
           "heldout_clap_head": {"auc_windows": round(a_win, 3), "auc_files": round(a_file, 3)},
           "label_note": "good = his 30 songs and two reference DJ mixes; bad = our own renders (DJAI-309). Not the same "
                         "question as real recordings against simple code-made sound."}
    fusion = {"w_clap": 1.0, "w_measure": 0.0, "intercept": 0.0}
    if zm is not None and np.isfinite(zm).mean() > 0.9:
        ok = np.isfinite(zm)
        zc = np.clip(held, -CLIP_Z, CLIP_Z)
        a_m = auc(zm[ok & (y == 1)], zm[ok & (y == 0)])
        a_m_f, _ = per_file(np.where(ok, zm, 0.0))
        rep["measurement_head_as_stored"] = {"auc_windows": round(a_m, 3), "auc_files": round(a_m_f, 3),
                                             "note": "the stored fit saw part of these windows: optimistic"}
        # stacked fusion: weights fitted on the held-out CLAP logits, itself evaluated leave-one-group-out
        Z = np.column_stack([zc[ok], np.clip(zm[ok], -CLIP_Z, CLIP_Z)])
        yy, gg = y[ok], garr[ok]
        fused_held = np.zeros(len(yy))
        for q in sorted(set(gg)):
            te = gg == q
            coef, b = taste.fit_logistic(Z[~te], yy[~te], taste.balanced_weights(yy[~te], list(gg[~te])), l2=0.01)
            fused_held[te] = Z[te] @ coef + b
        coef, b = taste.fit_logistic(Z, yy, taste.balanced_weights(yy, list(gg)), l2=0.01)
        fusion = {"w_clap": round(float(coef[0]), 4), "w_measure": round(float(coef[1]), 4), "intercept": round(float(b), 4)}
        full = np.full(len(y), np.nan)
        full[ok] = fused_held
        rep["heldout_fused"] = {"auc_windows": round(auc(fused_held[yy == 1], fused_held[yy == 0]), 3),
                                "auc_files": round(per_file(np.where(ok, full, 0.0))[0], 3), "fusion": fusion}
    mean, coef, b = _fit(X, y, g, l2)
    weights = {"label": "HEURISTIC weights, not probabilities", "model_sha256": sha, "l2": l2,
               "mean": [round(float(x), 6) for x in mean], "coef": [round(float(x), 5) for x in coef],
               "intercept": round(float(b), 5), "fusion": fusion, "report": rep}
    (out_dir / "realness_clap.json").write_text(json.dumps(weights) + "\n", encoding="utf-8")
    return rep
