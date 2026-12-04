"""Second, independent tempo estimator from inter-onset-interval (IOI) clusters (BUILD-LIST item 14;
study virtualdj F5, F6, F7, F8, F14).

Input is a list of onset times and strengths, e.g. ``grid.drum_onsets`` on the drum stem; nothing here reads
audio or the neural tracker, so agreement with the grid is evidence from a different method.

1. ``ioi_clusters``: every pair of onsets within ``MAX_IOI_S`` (not just neighbours, so beat, two-beat and bar
   spacings all appear) gives an interval; intervals are clustered with a width **proportional** to the interval
   (``CLUSTER_FRAC``), not a fixed 25 ms, and clusters that end up within one width of each other are merged,
   repeating until none do (chains of close clusters merge fully).
2. ``relationship_scores``: a cluster gains weight from clusters at integer multiples and fractions
   d = 2..8 (weights 4, 3, 2, 1, 1, 1, 1): "how much of the rhythm this period explains". Ranking uses the
   boosted scores, and only then is the list cut (the model study found the reverse order in music-tempo).
3. ``tempo_from_onsets``: the best-scoring period in 0.3-1.0 s (60-200 BPM). ``octave_evidence``: the evidence
   at twice and half a reference tempo (the grid's) and a label-free octave-ambiguity number from their ratio.

Everything is a heuristic score, not a probability; constants are provisional and not tuned on audio.
Estimators work in seconds, never in hop counts, so the result does not depend on the sample rate (see
``tests/test_lean_rate_invariance.py``).
"""
from __future__ import annotations

import json

import numpy as np

MAX_IOI_S = 2.5
MIN_IOI_S = 0.07
CLUSTER_FRAC = 0.035                # cluster width as a fraction of the interval (our choice, to be tuned)
MIN_ONSETS = 8
REL_WEIGHTS = {2: 4.0, 3: 3.0, 4: 2.0, 5: 1.0, 6: 1.0, 7: 1.0, 8: 1.0}
REL_TOL = 0.03                      # relative: a cluster at d x (or 1/d of) the period within 3 %
FOLD_LO_S, FOLD_HI_S = 0.3, 1.0     # 60-200 BPM, the study's fold; a tie-break aid only
TOP_N = 5
AMBIGUITY = {"double_ratio": 0.5}   # provisional: cluster at the double tempo >= half as strong as the tempo


def _intervals(onsets: np.ndarray, strengths: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """All onset-pair intervals in ``[MIN_IOI_S, MAX_IOI_S]`` and their weights (mean strength of the pair,
    relative to the mean strength of all onsets). The inner loop stops at the first pair beyond the maximum,
    and indexing is bounds-checked, so a short list cannot raise."""
    n = len(onsets)
    iv, w = [], []
    mean_s = float(strengths.mean()) or 1.0
    for i in range(n - 1):
        j = i + 1
        while j < n and onsets[j] - onsets[i] <= MAX_IOI_S:
            d = onsets[j] - onsets[i]
            if d >= MIN_IOI_S:
                iv.append(d)
                w.append(0.5 * (strengths[i] + strengths[j]) / mean_s)
            j += 1
    return np.asarray(iv, float), np.asarray(w, float)


def ioi_clusters(onsets, strengths=None) -> list[dict]:
    """Clusters ``[{period_s, weight, count}]`` sorted by period. ``[]`` for fewer than ``MIN_ONSETS`` onsets.

    Greedy proportional clustering on the sorted intervals (an interval joins the open cluster while it is
    within ``CLUSTER_FRAC`` of the cluster's running mean), then a merge pass repeated until stable."""
    t = np.sort(np.asarray(onsets, float))
    if len(t) < MIN_ONSETS:
        return []
    s = np.ones(len(t)) if strengths is None else np.asarray(strengths, float)[np.argsort(np.asarray(onsets, float))]
    iv, w = _intervals(t, s)
    if not len(iv):
        return []
    order = np.argsort(iv)
    iv, w = iv[order], w[order]
    cl: list[list[float]] = []            # [sum(iv*w), sum(w), count]
    for d, wt in zip(iv, w):
        if cl and abs(d - cl[-1][0] / cl[-1][1]) <= CLUSTER_FRAC * (cl[-1][0] / cl[-1][1]):
            cl[-1][0] += d * wt
            cl[-1][1] += wt
            cl[-1][2] += 1
        else:
            cl.append([d * wt, wt, 1])
    merged = True
    while merged and len(cl) > 1:          # the next element is re-tested after every merge
        merged = False
        out = [cl[0]]
        for c in cl[1:]:
            a = out[-1]
            ca, cc = a[0] / a[1], c[0] / c[1]
            if abs(cc - ca) <= CLUSTER_FRAC * min(ca, cc):
                out[-1] = [a[0] + c[0], a[1] + c[1], a[2] + c[2]]
                merged = True
            else:
                out.append(c)
        cl = out
    return [{"period_s": c[0] / c[1], "weight": c[1], "count": int(c[2])} for c in cl]


def relationship_scores(clusters: list[dict]) -> list[float]:
    """Boosted score of every cluster: its own weight plus the weight of clusters at d x or 1/d of its period,
    d = 2..8, scaled by ``REL_WEIGHTS[d]``."""
    per = np.array([c["period_s"] for c in clusters])
    wt = np.array([c["weight"] for c in clusters])
    out = []
    for i, p in enumerate(per):
        s = wt[i]
        for d, rw in REL_WEIGHTS.items():
            for target in (p * d, p / d):
                hit = np.abs(per / target - 1.0) <= REL_TOL
                hit[i] = False
                s += rw * wt[hit].sum()
        out.append(float(s))
    return out


def _fold(period: float) -> float:
    while period < FOLD_LO_S:
        period *= 2
    while period > FOLD_HI_S:
        period /= 2
    return period


def _evidence(clusters, scores, period: float) -> float:
    """Boosted score of the cluster at ``period`` (within ``REL_TOL``), 0 if none."""
    best = 0.0
    for c, sc in zip(clusters, scores):
        if abs(c["period_s"] / period - 1.0) <= REL_TOL:
            best = max(best, sc)
    return best


def _ratios(clusters, scores, period: float) -> dict:
    own = _evidence(clusters, scores, period)
    e2, eh = _evidence(clusters, scores, period / 2), _evidence(clusters, scores, period * 2)
    r2 = e2 / own if own > 0 else 0.0
    rh = eh / own if own > 0 else 0.0
    return {"evidence_own": round(own, 3), "evidence_2x": round(e2, 3), "evidence_half": round(eh, 3),
            "ratio_2x": round(r2, 3), "ratio_half": round(rh, 3),
            "octave_ambiguity": round(min(1.0, r2 / AMBIGUITY["double_ratio"]), 3),
            "octave_ambiguous": bool(r2 >= AMBIGUITY["double_ratio"])}


def octave_evidence(onsets, strengths, bpm: float) -> dict:
    """Label-free octave evidence at a *reference* tempo (the grid's): the boosted score of the cluster at half
    the period (tempo x2) over the score at the period itself (study F7). A quarter-note-only pattern has no
    cluster at the double tempo, so the ratio is 0; hats on the eighths give a substantial one. ``ratio_half``
    (support for tempo /2) is reported but does **not** feed ``octave_ambiguous``: any steady pulse always has a
    strong two-beat cluster, so it carries no octave information by itself. Not a probability.
    ``{status: "not_run"}`` without enough onsets or when the tempo has no cluster of its own."""
    clusters = ioi_clusters(onsets, strengths)
    if not clusters or bpm <= 0:
        return {"status": "not_run", "reason": f"fewer than {MIN_ONSETS} onsets or no tempo"}
    scores = relationship_scores(clusters)
    r = _ratios(clusters, scores, 60.0 / bpm)
    if r["evidence_own"] <= 0:
        return {"status": "not_run", "reason": "no inter-onset cluster at the reference tempo"}
    return {**r, "reference_bpm": round(float(bpm), 3)}


def tempo_from_onsets(onsets, strengths=None) -> dict:
    """``{bpm, top: [{bpm, score}], evidence_*, ratio_*, octave_ambiguity, octave_ambiguous, n_onsets, method,
    limits}`` or ``{status: "not_run", reason}``.

    Candidates are the clusters whose period lies in 0.3-1.0 s (60-200 BPM; if none does, the strongest cluster
    folded by octaves into it). They are ranked by the *boosted* score and only then cut to ``TOP_N``; scores
    of different octaves are not added (adding folded scores would push the answer to the slow octave). The
    evidence fields are relative to the winner; use ``octave_evidence`` for another reference tempo."""
    t = np.asarray(onsets, float)
    if len(t) < MIN_ONSETS:
        return {"status": "not_run", "reason": f"fewer than {MIN_ONSETS} onsets"}
    clusters = ioi_clusters(t, strengths)
    if not clusters:
        return {"status": "not_run", "reason": "no inter-onset intervals in range"}
    scores = relationship_scores(clusters)
    cand = [(sc, c["period_s"]) for sc, c in zip(scores, clusters) if FOLD_LO_S <= c["period_s"] <= FOLD_HI_S]
    if not cand:
        sc, c = max(zip(scores, clusters), key=lambda x: x[0])
        cand = [(sc, _fold(c["period_s"]))]
    cand.sort(key=lambda x: -x[0])
    best_score, best_p = cand[0]
    kept: list[tuple[float, float]] = []
    for v, p in cand:                    # drop near-duplicates of a better candidate (one peak split by jitter)
        if all(abs(p / q - 1.0) > 2 * REL_TOL for _, q in kept):
            kept.append((v, p))
    top = [{"bpm": round(float(60.0 / p), 3), "score": round(float(v / best_score), 4)} for v, p in kept[:TOP_N]]
    return {"bpm": round(float(60.0 / best_p), 3), "top": top, **_ratios(clusters, scores, best_p),
            "n_onsets": int(len(t)),
            "method": "inter-onset-interval clusters (width 3.5 % of the interval) scored by multiples/fractions 2..8",
            "limits": ["Heuristic ranking, not a probability; constants provisional and untuned.",
                       "Octave and 3/2 errors are possible; compare to the main tracker only up to x2, /2, x3/2, x2/3.",
                       "Needs drum onsets: pads, a-cappella or silence give not_run or a weak, unrelated answer."]}


def agreement(grid_bpm: float, estimate: dict, *, exact_tol: float = 0.005, tol: float = 0.02) -> dict:
    """How the estimate relates to the grid tempo: ``agree`` (within ``tol``), ``octave``, ``three_halves`` or
    ``disagree``, with ``exact`` true when within ``exact_tol`` (0.5 %). A relation other than ``agree`` is a
    flag, never a correction. ``not_run`` when the estimator gave nothing."""
    from .tempo_map import compare_estimates
    if "bpm" not in estimate:
        return {"status": "not_run", "reason": estimate.get("reason", "estimator gave no tempo")}
    rel = compare_estimates(grid_bpm, estimate["bpm"], tol=tol)
    return {**rel, "exact": bool(abs(estimate["bpm"] / grid_bpm - 1.0) <= exact_tol)}


def load_drum_cache(ctx) -> dict | None:
    """The drum-onset cache of the analysis stage: ``{"times": [...], "strengths": [...], "offbeat": {...}}``
    from ``drum_onsets.json`` in the track folder (or ``ctx.caches["drum_onsets"]``); None if absent/unreadable."""
    data = (getattr(ctx, "caches", None) or {}).get("drum_onsets")
    p = getattr(ctx, "track_dir", None)
    if data is None and p is not None and (p / "drum_onsets.json").is_file():
        try:
            data = json.loads((p / "drum_onsets.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
    return data if isinstance(data, dict) and isinstance(data.get("times"), list) else None


def load_drum_onsets(ctx) -> tuple[np.ndarray, np.ndarray] | None:
    """``(times, strengths)`` from the drum-onset cache, or None (also when it holds no onsets)."""
    data = load_drum_cache(ctx)
    if data is None:
        return None
    try:
        t = np.asarray(data["times"], float)
        s = np.asarray(data.get("strengths") or np.ones(len(t)), float)
    except (TypeError, ValueError):
        return None
    return (t, s) if t.ndim == 1 and len(t) and t.shape == s.shape else None
