"""Held-out evaluation and the committed fit of the taste model (``python -m djai.lean.hear.tastefit fit``).

Window view: leave-one-group-out (a group is a song, a reference, or a family of demos made from the same two songs,
so near-identical renders never sit on both sides of a split), plus one strict split that holds out every demo made
from the owner's songs together with those songs. Join view: one-sided distance from the reference DJ's joins, each
join scored by a model fitted without it; rejected joins never take part in fitting.
"""
from __future__ import annotations

import datetime as dt
import json
import logging
from collections import defaultdict
from pathlib import Path

import numpy as np

from . import perceive as pc
from . import taste
from .tastefit import _key, load_cache, spans_of

log = logging.getLogger(__name__)

LEARNED = ["aes_PQ", "aes_PC", "aes_CE", "aes_CU", "cls_Music", "cls_Noise", "cls_Distortion",
           "cls_Scratching (performance technique)", "cls_Sine wave", "cls_Static", "cls_Cacophony",
           "cls_Electronic music", "cls_Speech", "cls_vocals"]
# Left out on purpose, because they track the file, not the music: absolute loudness (demos and commercial masters
# sit at different levels), bandwidth and the 12-20 kHz 'air' band (a lossy encoder's low-pass cuts them; in a first
# fit bandwidth was the strongest coefficient, i.e. the model was learning the encoder).
MEASURED = ["m_st_swing_lu", "m_crest_db", "m_centre_oct", "m_side_to_mid_db", "m_onsets_log2",
            "m_realness_z"] + [f"m_band_{b[0]}" for b in pc.measure.BANDS if b[0] != "air"]
VARIANTS = {"learned": LEARNED + MEASURED, "learned_only": LEARNED, "measures": MEASURED}
SHIP = ("learned", "measures")
L2 = 0.05
THRESH = {"bad_at": 0.65, "good_at": 0.35}
STRICT = {"bridge-pair1", "bridge-pair2", "scratch-pair1", "scratch-pair2", "song23", "song12", "song22", "song18"}
CATEGORY = {("song", "good"): "his playlist songs (real music)", ("ref", "good"): "reference DJs (gold standard)",
            ("bridge", "bad"): "bridge v1 and v2 (our renders)",
            ("synthetic-scratch", "bad"): "scratch v1-v2 on synthetic songs (our renders)",
            ("scratch", "bad"): "scratch v3-v7 on his songs (our renders)",
            ("composer", "bad"): "composer demos (our renders)"}


def _model(X, y, w, names):
    tX = np.vstack([taste.transform(row, names, {"log": [n for n in names if n.startswith("cls_")]}) for row in X])
    mean, sd = tX.mean(axis=0), tX.std(axis=0) + 1e-6
    coef, b = taste.fit_logistic(taste.standardise(tX, mean, sd), y, w, l2=L2)
    return {"features": names, "log": [n for n in names if n.startswith("cls_")], "mean": mean.tolist(),
            "sd": sd.tolist(), "coef": coef.tolist(), "intercept": b}


def _z(model, feats):
    return taste.model_z(feats, model)[0]


def auc(pos: list[float], neg: list[float]) -> float | None:
    if not pos or not neg:
        return None
    p, n = np.asarray(pos)[:, None], np.asarray(neg)[None, :]
    return float(((p > n).sum() + 0.5 * (p == n).sum()) / (p.size * n.size))


def run(manifest: Path, cache_path: Path, out: Path, report: Path) -> None:
    items = json.loads(manifest.read_text(encoding="utf-8"))["items"]
    cache = load_cache(cache_path)
    # ------------------------------------------------------------------ samples
    win, joins = [], []
    for i, it in enumerate(items):
        sp = spans_of(it)
        for s in sp["windows"]:
            row = cache.get(_key(it["path"], tuple(round(x, 2) for x in s)))
            if row is not None:
                win.append({"item": i, "feats": pc.flat(row), "label": it["label"], "group": it["group"]})
        for j in sp["joins"]:
            rr = [cache.get(_key(it["path"], tuple(round(x, 2) for x in s))) for s in j["region"]]
            ra = cache.get(_key(it["path"], tuple(round(x, 2) for x in j["a"])))
            rb = cache.get(_key(it["path"], tuple(round(x, 2) for x in j["b"])))
            if ra is None or rb is None or any(x is None for x in rr):
                continue
            joins.append({"item": i, "t": j["t"], "feats": taste.join_features(rr, ra, rb), "label": it["label"],
                          "group": it["group"]})
    lab = [s for s in win if s["label"] in ("good", "bad")]
    rep = {"windows_total": len(win), "joins_total": len(joins), "window_view": {}, "join_view": {}}
    shipped = {}
    for vname, names in VARIANTS.items():
        S = [s for s in lab if all(n in s["feats"] for n in names)]
        X = np.array([[s["feats"][n] for n in names] for s in S])
        y = np.array([1.0 if s["label"] == "bad" else 0.0 for s in S])
        g = [s["group"] for s in S]
        held = np.full(len(S), np.nan)
        for gg in sorted(set(g)):
            te = np.array([x == gg for x in g])
            m = _model(X[~te], y[~te], taste.balanced_weights(y[~te], [x for x, t in zip(g, te) if not t]), names)
            held[te] = [_z(m, s["feats"]) for s, t in zip(S, te) if t]
        strict = np.full(len(S), np.nan)
        te = np.array([x in STRICT for x in g])
        m = _model(X[~te], y[~te], taste.balanced_weights(y[~te], [x for x, t in zip(g, te) if not t]), names)
        strict[te] = [_z(m, s["feats"]) for s, t in zip(S, te) if t]
        full = _model(X, y, taste.balanced_weights(y, g), names)
        # per file
        per_item = defaultdict(lambda: {"logo": [], "strict": []})
        for s, h, st in zip(S, held, strict):
            per_item[s["item"]]["logo"].append(h)
            if np.isfinite(st):
                per_item[s["item"]]["strict"].append(st)
        files = []
        for i, d in per_item.items():
            it = items[i]
            files.append({"item": i, "kind": it["kind"], "label": it["label"], "group": it["group"],
                          "category": CATEGORY.get((it["kind"], it["label"]), it["kind"]),
                          "index_logo": float(taste.sigmoid(np.mean(d["logo"]))),
                          "index_strict": float(taste.sigmoid(np.mean(d["strict"]))) if d["strict"] else None,
                          "path": it["path"], "note": it.get("note", "")})
        cats = {}
        for c in sorted({f["category"] for f in files}):
            fs = [f for f in files if f["category"] == c]
            idx = [f["index_logo"] for f in fs]
            sidx = [f["index_strict"] for f in fs if f["index_strict"] is not None]
            cats[c] = {"files": len(fs), "groups": len({f["group"] for f in fs}),
                       "flagged_bad": int(sum(v >= THRESH["bad_at"] for v in idx)),
                       "passed_good": int(sum(v <= THRESH["good_at"] for v in idx)),
                       "unsure": int(sum(THRESH["good_at"] < v < THRESH["bad_at"] for v in idx)),
                       "index_median": round(float(np.median(idx)), 3),
                       "strict_split": None if not sidx else {
                           "files": len(sidx), "flagged_bad": int(sum(v >= THRESH["bad_at"] for v in sidx)),
                           "passed_good": int(sum(v <= THRESH["good_at"] for v in sidx)),
                           "index_median": round(float(np.median(sidx)), 3)}}
        good = [f["index_logo"] for f in files if f["label"] == "good"]
        bad = [f["index_logo"] for f in files if f["label"] == "bad"]
        wg = [h for h, s in zip(held, S) if s["label"] == "good"]
        wb = [h for h, s in zip(held, S) if s["label"] == "bad"]
        res = {"windows": len(S), "groups": len(set(g)), "auc_files_logo": auc(bad, good),
               "auc_windows_logo": auc(wb, wg), "by_category": cats,
               "auc_strict_files": auc([f["index_strict"] for f in files if f["label"] == "bad" and f["index_strict"] is not None],
                                       [f["index_strict"] for f in files if f["label"] == "good" and f["index_strict"] is not None]),
               "coefficients": dict(sorted(zip(names, np.round(full["coef"], 3).tolist()), key=lambda kv: -abs(kv[1])))}
        rep["window_view"][vname] = {**res, "files": files}
        if vname in SHIP:
            shipped[vname] = {**full, "thresholds": THRESH,
                              "heldout_summary": {"auc_files_logo": res["auc_files_logo"],
                                                  "auc_strict_files": res["auc_strict_files"],
                                                  "by_category": {c: {k: v for k, v in d.items()} for c, d in cats.items()}}}
        # unjudged and aux files with the full model
        others = defaultdict(list)
        for s in win:
            if s["label"] not in ("good", "bad") and all(n in s["feats"] for n in names):
                others[s["item"]].append(_z(full, s["feats"]))
        rep["window_view"][vname]["unjudged"] = [
            {"item": i, "kind": items[i]["kind"], "label": items[i]["label"], "verdict": items[i]["verdict"],
             "path": items[i]["path"], "index_full_model": float(taste.sigmoid(np.mean(v)))} for i, v in others.items()]

    # ------------------------------------------------------------------ join view
    jship = {}
    jl = [j for j in joins if j["label"] in ("good", "bad")]
    for vname, names in (("learned", list(taste.LEARNED_JOIN) + list(taste.MEASURED_JOIN)),
                         ("learned_only", list(taste.LEARNED_JOIN)), ("measures", list(taste.MEASURED_JOIN))):
        J = [j for j in jl if all(n in j["feats"] for n in names)]
        good = [j for j in J if j["label"] == "good"]
        bad = [j for j in J if j["label"] == "bad"]

        def fit(gs):
            X = np.array([[j["feats"][n] for n in names] for j in gs])
            return {"features": names, "mean": X.mean(axis=0).tolist(), "sd": (X.std(axis=0) + 1e-3).tolist()}
        loo = []
        for k, j in enumerate(good):
            m = fit([x for i2, x in enumerate(good) if i2 != k])
            loo.append(taste.onesided(j["feats"], m)[0])
        full = fit(good)
        th = {"bad_at": float(np.percentile(loo, 90)), "good_at": float(np.percentile(loo, 50))}
        bs = [taste.onesided(j["feats"], full)[0] for j in bad]
        rows = [{"item": j["item"], "t": j["t"], "label": j["label"], "group": j["group"],
                 "category": CATEGORY.get((items[j["item"]]["kind"], j["label"]), items[j["item"]]["kind"]),
                 "score": s, "path": items[j["item"]]["path"],
                 "parts": {p["feature"]: round(p["z"], 2) for p in taste.onesided(j["feats"], full)[1]}}
                for j, s in list(zip(good, loo)) + list(zip(bad, bs))]
        cats = {}
        for c in sorted({x["category"] for x in rows}):
            xs = [x["score"] for x in rows if x["category"] == c]
            cats[c] = {"joins": len(xs), "flagged_bad": int(sum(v >= th["bad_at"] for v in xs)),
                       "passed_good": int(sum(v <= th["good_at"] for v in xs)),
                       "unsure": int(sum(th["good_at"] < v < th["bad_at"] for v in xs)),
                       "score_median": round(float(np.median(xs)), 3)}
        un = [{"item": j["item"], "t": j["t"], "label": j["label"], "path": items[j["item"]]["path"],
               "score": taste.onesided(j["feats"], full)[0]} for j in joins
              if j["label"] not in ("good", "bad") and all(n in j["feats"] for n in names)]
        res = {"good_joins": len(good), "bad_joins": len(bad), "auc": auc(bs, loo), "thresholds": th,
               "by_category": cats, "joins": rows, "unjudged": un}
        rep["join_view"][vname] = res
        if vname in SHIP:
            jship[vname] = {**full, "thresholds": th,
                            "heldout_summary": {"auc": res["auc"], "by_category": cats}}

    counts = {
        "files": {"good": sum(1 for it in items if it["label"] == "good"),
                  "bad": sum(1 for it in items if it["label"] == "bad"),
                  "unjudged": sum(1 for it in items if it["label"] == "unjudged"),
                  "aux": sum(1 for it in items if it["label"] == "aux")},
        "groups": {"good": len({it["group"] for it in items if it["label"] == "good"}),
                   "bad": len({it["group"] for it in items if it["label"] == "bad"})},
        "labelled_windows": len(lab), "labelled_joins": len(jl),
        "by_category": {c: sum(1 for it in items if CATEGORY.get((it["kind"], it["label"])) == c) for c in CATEGORY.values()}}
    weights = {
        "version": 1, "fitted_on": dt.date.today().isoformat(),
        "method": ("Window view: L2-regularised logistic regression (penalty 0.05 on standardised features, clipped "
                   "+-3; AudioSet scores as log10(score+0.001)), sample weights so each group weighs the same within "
                   "its class and the classes weigh the same; clip score = mean window score. Join view: mean "
                   "one-sided z of join features over the reference DJ's joins (DJ Blakey mix); thresholds at the "
                   "50th and 90th percentiles of those joins, each scored without itself."),
        "limits": ("One listener's rule (DJAI-309), few sources: 'below reference' is every render we made (bridges, "
                   "scratch demos, composer demos); 'reference' is the two reference DJs and his playlist songs. The "
                   "window view therefore measures distance from finished records, which includes production "
                   "differences that are not about transitions. The join view's reference is one DJ mix (16 joins). "
                   "Held-out numbers below are leave-one-group-out on these files only; nothing was tested on new "
                   "kinds of work. Not a probability."),
        "counts": counts, "window_model": {"variants": shipped}, "join_model": {"variants": jship},
        "model_cards": [{"model_card": "facebook/audiobox-aesthetics", "licence": "CC-BY-4.0"},
                        {"model_card": "PANNs Cnn14 (Zenodo 3987831)", "licence": "CC-BY-4.0"}]}
    out.write_text(json.dumps(weights, indent=1) + "\n", encoding="utf-8")
    rep["counts"] = counts
    report.write_text(json.dumps(rep, indent=1, default=float) + "\n", encoding="utf-8")
    for vname in VARIANTS:
        v = rep["window_view"][vname]
        log.info(f"WINDOW {vname}: auc files {v['auc_files_logo']}, windows {v['auc_windows_logo']}, strict {v['auc_strict_files']}")
        for c, d in v["by_category"].items():
            log.info(f"   {c}: {d}")
    for vname, v in rep["join_view"].items():
        log.info(f"JOIN {vname}: auc {v['auc']} th {v['thresholds']}")
        for c, d in v["by_category"].items():
            log.info(f"   {c}: {d}")
