"""Measurement harness for the genre call: one JSON in, one JSON out.

Input rows are ``(track id, artist, label, scores)``: a CSV with columns ``id, artist, label`` and one
``score_<class>`` column per class (optional ``split`` = train/val/test, ``window`` = any value), or a JSON list of
``{"id", "artist", "label", "scores": {class: value}, "split"?}``. Several rows with the same id are windows of one
track and are aggregated (mean of per-window softmax, or majority vote) before anything is counted.

Reported: n tracks and n artists per class; top-1, top-3, macro-F1 with Wilson and artist-bootstrap intervals;
per-class one-vs-rest AUC and F1 (withheld below ``MIN_CLASS_TRACKS`` test tracks); confusion matrix (rows = true);
coverage vs accuracy over the top-1 margin; the hashed class list; a CPU-cost block.

``assert_artist_disjoint`` raises ``LeakageError`` when one artist is in two splits. The scores are whatever the
caller's model produced: this module measures, it does not claim a number is a probability.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import resource
import sys
import time
from contextlib import contextmanager
from pathlib import Path

import numpy as np

MIN_CLASS_TRACKS = 30      # below this a per-class number is not reported (study A5)
SPLITS = ("train", "val", "test")


class LeakageError(ValueError):
    """One artist appears in more than one split."""


# ---------------------------------------------------------------- intervals

def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Wilson score interval for k successes in n trials; (0, 1) when n == 0."""
    if n <= 0:
        return (0.0, 1.0)
    p = k / n
    d = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / d
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, centre - half), min(1.0, centre + half))


def bootstrap_by_group(metric, groups, n_boot: int = 500, seed: int = 0, alpha: float = 0.05) -> dict:
    """Percentile interval of ``metric(indices)`` resampling whole groups (artists), not tracks.
    ``metric`` takes an integer index array into the per-track arrays and returns a float (nan allowed)."""
    groups = np.asarray(groups)
    uniq = np.unique(groups)
    members = {g: np.flatnonzero(groups == g) for g in uniq}
    rng = np.random.default_rng(seed)
    vals = []
    for _ in range(n_boot):
        pick = rng.choice(len(uniq), len(uniq), replace=True)
        v = metric(np.concatenate([members[uniq[i]] for i in pick]))
        if v == v:
            vals.append(v)
    point = metric(np.arange(len(groups)))
    if not vals:
        return {"point": point, "lo": None, "hi": None, "n_boot": 0, "n_groups": int(len(uniq))}
    lo, hi = np.quantile(vals, [alpha / 2, 1 - alpha / 2])
    return {"point": round(float(point), 4), "lo": round(float(lo), 4), "hi": round(float(hi), 4),
            "n_boot": len(vals), "n_groups": int(len(uniq))}


# ---------------------------------------------------------------- splits

def group_split(rows: list[dict], fractions=(0.6, 0.2, 0.2), seed: int = 0, key: str = "artist") -> dict[str, list[str]]:
    """Track ids per split with every ``key`` (artist) in exactly one split. Whole artists are shuffled by a seeded
    RNG and dealt to the splits in order, so the fractions hold by artist count (tracks per artist vary)."""
    by_group: dict[str, list[str]] = {}
    for r in rows:
        by_group.setdefault(str(r[key]), []).append(str(r["id"]))
    names = sorted(by_group)
    np.random.default_rng(seed).shuffle(names)
    total = sum(fractions)
    out = {s: [] for s in SPLITS}
    n = len(names)
    cuts = [round(n * sum(fractions[:i + 1]) / total) for i in range(3)]
    for i, g in enumerate(names):
        out[SPLITS[0 if i < cuts[0] else 1 if i < cuts[1] else 2]].extend(by_group[g])
    return out


def assert_artist_disjoint(rows: list[dict], split_of: dict[str, str] | None = None) -> dict:
    """Raise ``LeakageError`` if an artist is in two splits. Rows carry ``split`` unless ``split_of`` maps id -> split.
    An empty artist is not a group and is rejected (it would hide a leak)."""
    seen: dict[str, str] = {}
    bad: dict[str, set] = {}
    for r in rows:
        split = (split_of or {}).get(str(r["id"]), r.get("split"))
        if split is None:
            continue
        artist = str(r.get("artist") or "").strip().casefold()
        if not artist:
            raise LeakageError(f"track {r['id']} has no artist: cannot prove the split is artist-disjoint")
        if artist in seen and seen[artist] != split:
            bad.setdefault(artist, {seen[artist]}).add(split)
        seen.setdefault(artist, split)
    if bad:
        raise LeakageError("artist in more than one split: " + "; ".join(f"{a!r} in {sorted(s)}" for a, s in sorted(bad.items())))
    return {"artists": len(seen), "splits": sorted({*seen.values()})}


# ---------------------------------------------------------------- IO and aggregation

def class_manifest(classes: list[str]) -> dict:
    """The class list in order with a hash: a head or a threshold file made for another list must not load."""
    canon = json.dumps(list(classes), ensure_ascii=False, separators=(",", ":"))
    return {"classes": list(classes), "n": len(classes), "sha256": hashlib.sha256(canon.encode("utf-8")).hexdigest()}


def load_rows(path: str | Path) -> list[dict]:
    p = Path(path)
    if p.suffix.lower() == ".json":
        rows = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(rows, dict):
            rows = rows["rows"]
        return [{**r, "id": str(r["id"]), "scores": {k: float(v) for k, v in r["scores"].items()}} for r in rows]
    rows = []
    with p.open(newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            scores = {k[len("score_"):]: float(v) for k, v in r.items() if k.startswith("score_") and v not in ("", None)}
            row = {"id": r["id"], "artist": r.get("artist", ""), "label": r["label"], "scores": scores}
            if r.get("split"):
                row["split"] = r["split"]
            rows.append(row)
    return rows


def softmax(x: np.ndarray, axis: int = -1) -> np.ndarray:
    z = x - x.max(axis=axis, keepdims=True)
    e = np.exp(z)
    return e / e.sum(axis=axis, keepdims=True)


def aggregate_windows(window_scores: np.ndarray, how: str = "mean_prob", valid: np.ndarray | None = None) -> np.ndarray:
    """One score vector per track from ``(windows, classes)`` window scores (already log-scores or probabilities
    treated alike through a softmax). ``valid`` marks windows to use (silent ones dropped); all-invalid falls back
    to all windows. ``vote`` returns the share of windows whose top class it is."""
    w = np.asarray(window_scores, float)
    if valid is not None and np.any(valid):
        w = w[np.asarray(valid, bool)]
    if how == "vote":
        return np.bincount(w.argmax(axis=1), minlength=w.shape[1]) / len(w)
    if how == "mean_logit":
        return softmax(w.mean(axis=0))
    return softmax(w).mean(axis=0)


def tracks_from_rows(rows: list[dict], classes: list[str], how: str = "mean_prob") -> list[dict]:
    """Collapse window rows to one record per track id: ``id, artist, label, split, windows, scores (np array)``."""
    order: list[str] = []
    grouped: dict[str, list[dict]] = {}
    for r in rows:
        if r["id"] not in grouped:
            order.append(r["id"])
        grouped.setdefault(r["id"], []).append(r)
    out = []
    for tid in order:
        g = grouped[tid]
        first = g[0]
        for r in g[1:]:
            if str(r.get("artist") or "") != str(first.get("artist") or "") or r["label"] != first["label"]:
                raise ValueError(f"track {tid}: windows disagree on artist or label")
        m = np.array([[r["scores"].get(c, -np.inf if how == "mean_logit" else 0.0) for c in classes] for r in g], float)
        agg = aggregate_windows(m, how) if len(g) > 1 or how != "mean_prob" else m[0]
        out.append({"id": tid, "artist": first.get("artist", ""), "label": first["label"], "split": first.get("split"),
                    "windows": len(g), "scores": np.asarray(agg, float)})
    return out


# ---------------------------------------------------------------- metrics

def top_k_hits(scores: np.ndarray, y: np.ndarray, k: int) -> np.ndarray:
    order = np.argsort(-scores, axis=1, kind="stable")[:, :k]
    return (order == y[:, None]).any(axis=1)


def confusion(y: np.ndarray, pred: np.ndarray, n: int) -> np.ndarray:
    m = np.zeros((n, n), int)
    np.add.at(m, (y, pred), 1)
    return m


def f1_per_class(conf: np.ndarray) -> np.ndarray:
    tp = np.diag(conf).astype(float)
    prec = np.divide(tp, conf.sum(axis=0), out=np.zeros_like(tp), where=conf.sum(axis=0) > 0)
    rec = np.divide(tp, conf.sum(axis=1), out=np.zeros_like(tp), where=conf.sum(axis=1) > 0)
    return np.divide(2 * prec * rec, prec + rec, out=np.zeros_like(tp), where=(prec + rec) > 0)


def macro_f1(y: np.ndarray, pred: np.ndarray, n: int) -> float:
    """Mean F1 over the classes present in ``y`` (a class with no true track says nothing about recall)."""
    conf = confusion(y, pred, n)
    present = conf.sum(axis=1) > 0
    return float(f1_per_class(conf)[present].mean()) if present.any() else float("nan")


def auc_binary(pos: np.ndarray, neg: np.ndarray) -> float:
    """Mann-Whitney AUC with tied scores counted half; nan when either side is empty."""
    if len(pos) == 0 or len(neg) == 0:
        return float("nan")
    allv = np.concatenate([pos, neg])
    ranks = np.empty(len(allv))
    order = np.argsort(allv, kind="stable")
    sorted_v = allv[order]
    i = 0
    while i < len(sorted_v):
        j = i
        while j + 1 < len(sorted_v) and sorted_v[j + 1] == sorted_v[i]:
            j += 1
        ranks[order[i:j + 1]] = (i + j) / 2 + 1
        i = j + 1
    return float((ranks[:len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))


def margins(scores: np.ndarray) -> np.ndarray:
    s = np.sort(scores, axis=1)
    return s[:, -1] - s[:, -2] if scores.shape[1] > 1 else s[:, -1]


def coverage_accuracy(margin: np.ndarray, correct: np.ndarray, thresholds: list[float]) -> list[dict]:
    """For each margin threshold: share of tracks answered, and accuracy on the answered ones (with Wilson interval)."""
    out = []
    for t in thresholds:
        keep = margin >= t
        n = int(keep.sum())
        k = int(correct[keep].sum())
        lo, hi = wilson(k, n)
        out.append({"margin_min": round(t, 4), "coverage": round(n / len(margin), 4) if len(margin) else 0.0, "n": n,
                    "accuracy": round(k / n, 4) if n else None, "wilson_lo": round(lo, 4), "wilson_hi": round(hi, 4)})
    return out


# ---------------------------------------------------------------- CPU cost

class CostTracker:
    """Wall seconds per stage, decode count and peak memory, so the cost of a method is measured and not guessed."""

    def __init__(self) -> None:
        self.stages: dict[str, float] = {}
        self.decodes = 0
        self.tracks = 0

    @contextmanager
    def stage(self, name: str):
        t0 = time.perf_counter()
        try:
            yield
        finally:
            self.stages[name] = self.stages.get(name, 0.0) + time.perf_counter() - t0

    def count_decode(self, n: int = 1) -> None:
        self.decodes += n

    def count_track(self, n: int = 1) -> None:
        self.tracks += n

    def block(self) -> dict:
        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        peak_mb = peak / (1024 * 1024) if sys.platform == "darwin" else peak / 1024
        n = max(self.tracks, 1)
        return {"tracks": self.tracks, "wall_s_total": {k: round(v, 4) for k, v in self.stages.items()},
                "wall_s_per_track": {k: round(v / n, 5) for k, v in self.stages.items()},
                "decodes": self.decodes, "decodes_per_track": round(self.decodes / n, 3),
                "peak_rss_mb": round(peak_mb, 1), "method": "time.perf_counter around each stage; ru_maxrss of this process"}


# ---------------------------------------------------------------- report

def evaluate(rows: list[dict], classes: list[str] | None = None, *, eval_split: str = "test", how: str = "mean_prob",
             n_boot: int = 500, seed: int = 0, cost: CostTracker | None = None) -> dict:
    """Full report. Splits are checked for artist leakage first (raises ``LeakageError``); only ``eval_split`` rows are
    scored when the rows carry splits, otherwise every row is."""
    cost = cost or CostTracker()
    classes = list(classes) if classes else sorted({c for r in rows for c in r["scores"]} | {r["label"] for r in rows})
    cidx = {c: i for i, c in enumerate(classes)}
    unknown = sorted({r["label"] for r in rows} - set(cidx))
    if unknown:
        raise ValueError(f"labels not in the class list: {unknown}")
    has_split = any(r.get("split") for r in rows)
    leak = assert_artist_disjoint(rows) if has_split else None
    with cost.stage("aggregate"):
        tracks = tracks_from_rows(rows, classes, how)
    if has_split:
        tracks = [t for t in tracks if t["split"] == eval_split]
    if not tracks:
        raise ValueError("no tracks to evaluate")
    cost.count_track(len(tracks))
    with cost.stage("metrics"):
        S = np.stack([t["scores"] for t in tracks])
        y = np.array([cidx[t["label"]] for t in tracks])
        artists = np.array([str(t["artist"]).strip().casefold() or f"_{t['id']}" for t in tracks])
        pred = S.argmax(axis=1)
        n, k = len(tracks), len(classes)
        hit1, hit3 = pred == y, top_k_hits(S, y, min(3, k))
        conf = confusion(y, pred, k)
        mg = margins(S)

        def f1_metric(idx):
            return macro_f1(y[idx], pred[idx], k)

        per_class = {}
        f1s = f1_per_class(conf)
        for c, i in cidx.items():
            mask = y == i
            nt = int(mask.sum())
            entry = {"n_tracks": nt, "n_artists": int(len(set(artists[mask])))}
            if nt < MIN_CLASS_TRACKS:
                entry.update(reported=False, note=f"n too small ({nt} < {MIN_CLASS_TRACKS} test tracks): no per-class number")
            else:
                lo, hi = wilson(int(hit1[mask].sum()), nt)
                entry.update(reported=True, recall=round(float(hit1[mask].mean()), 4), recall_wilson=[round(lo, 4), round(hi, 4)],
                             f1=round(float(f1s[i]), 4), auc=round(auc_binary(S[mask, i], S[~mask, i]), 4))
            per_class[c] = entry
        k1, k3 = int(hit1.sum()), int(hit3.sum())
        thresholds = [float(t) for t in np.quantile(mg, [0.0, 0.25, 0.5, 0.75, 0.9])] if n > 1 else [0.0]
        report = {
            "classes": class_manifest(classes),
            "split": {"evaluated": eval_split if has_split else "all rows (no split column)",
                      "artist_disjoint_checked": bool(has_split), "leak_check": leak},
            "aggregation": how, "n_tracks": n, "n_artists": int(len(set(artists))),
            "top1": {"value": round(k1 / n, 4), "wilson": [round(v, 4) for v in wilson(k1, n)], "n": n},
            "top3": {"value": round(k3 / n, 4), "wilson": [round(v, 4) for v in wilson(k3, n)], "n": n},
            "macro_f1": bootstrap_by_group(f1_metric, artists, n_boot, seed),
            "per_class": per_class,
            "confusion": {"axis": "rows = true class, columns = predicted", "classes": classes, "matrix": conf.tolist()},
            "coverage_vs_accuracy": coverage_accuracy(mg, hit1, thresholds),
            "limits": ["Scores are whatever the caller supplied; margin is a score gap, not a probability.",
                       "Per-class numbers are withheld below %d test tracks; macro-F1 averages classes present in the test set." % MIN_CLASS_TRACKS,
                       "Intervals: Wilson for proportions, percentile bootstrap over artists for macro-F1."],
        }
    report["cost"] = cost.block()
    return report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m djai.lean.genre_fit.measure", description=__doc__.splitlines()[0])
    ap.add_argument("input", help="CSV or JSON of (id, artist, label, scores[, split])")
    ap.add_argument("output", help="JSON report to write")
    ap.add_argument("--eval-split", default="test")
    ap.add_argument("--aggregation", choices=("mean_prob", "mean_logit", "vote"), default="mean_prob")
    ap.add_argument("--n-boot", type=int, default=500)
    ap.add_argument("--classes", help="comma-separated class order (default: sorted union)")
    a = ap.parse_args(argv)
    cost = CostTracker()
    with cost.stage("load"):
        rows = load_rows(a.input)
    try:
        report = evaluate(rows, a.classes.split(",") if a.classes else None, eval_split=a.eval_split, how=a.aggregation,
                          n_boot=a.n_boot, cost=cost)
    except LeakageError as e:
        print(f"LEAKAGE: {e}", file=sys.stderr)
        return 2
    Path(a.output).write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
