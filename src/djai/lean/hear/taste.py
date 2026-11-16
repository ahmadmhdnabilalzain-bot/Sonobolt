"""Our own taste model: how far is this from the reference DJs' level? (DJAI-305, DJAI-309)

The owner's rule (DJAI-309): nothing we rendered so far is good. Bridges v1 and v2, scratch demos v1-v7 and the
composer demos are all below average next to the reference material he shared (a DJ Blakey mix for transitions, a
Mr Viktor freestyle for scratching). His playlist songs are real, finished music, not transitions. So the question
here is not "would he accept it" but "how far is this from the references".

Two views, both fitted on that labelling (``taste_weights.json``; method, counts and held-out results inside):

* **Window view.** Each 10 s window's learned scores (Audiobox axes, a few Cnn14 AudioSet classes) and ``hear``
  measurements go through a regularised logistic model fitted on windows of reference material (the two reference
  DJs and his playlist songs) against windows of our renders.
* **Join view.** "Does this part sound like it belongs between these songs?" The region around a join is compared
  with the two sides it joins: learned quality drops, the Cnn14 embedding's distance from the path between the two
  sides, loudness dip, band holes. Scored as a one-sided distance from the reference DJ's own joins. Each join also
  gets a description (what happens where: low end, loudness, vocals, scratch sound, quality across the join) in the
  same terms for our joins and the references', so the two can be compared.

Every score is a heuristic: the output says so and never calls it a probability. Labels are few (one listener,
a few dozen sources); the held-out numbers in the weights file are the honest measure of what this is worth.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import numpy as np

from . import perceive as pc
from .audio import load_clip
from .words import clock, join_words, r

WEIGHTS_FILE = Path(__file__).with_name("taste_weights.json")
CLIP_Z = 3.0                     # standardised features are clipped to +-3 before the model sees them
JOIN_REGION = (-5.0, 3.0)        # default join region around a join time t, seconds
JOIN_SIDE_S = 8.0                # default context length on each side

JOIN_WORDS = {
    "j_aes_drop_PQ": "learned production quality falls at the join (below both sides)",
    "j_aes_drop_CE": "learned enjoyment falls at the join (below both sides)",
    "j_aes_drop_CU": "learned usefulness falls at the join (below both sides)",
    "j_aes_drop_PC": "learned complexity falls at the join (it goes thin or empty)",
    "j_music_drop": "the AudioSet 'Music' score falls at the join",
    "j_off_path": "the join does not sound like anything between the two sides (Cnn14 embedding off the path)",
    "j_loud_dip": "loudness dips at the join below both sides",
    "j_swing": "loudness swings more inside the join than on either side",
    "j_centre_out": "the spectral centre leaves the range of the two sides",
    "j_band_hole": "a frequency band is thinner at the join than on both sides",
    "j_realness_rise": "the join reads more code-made than either side (hear.realness)",
}
LEARNED_JOIN = ("j_aes_drop_PQ", "j_aes_drop_CE", "j_aes_drop_CU", "j_aes_drop_PC", "j_music_drop", "j_off_path")
MEASURED_JOIN = ("j_loud_dip", "j_swing", "j_centre_out", "j_band_hole", "j_realness_rise")

VERDICT_WORDS = {
    "bad": "below the reference level (sounds like our earlier renders): do not send it to him",
    "unsure": "between our renders and the references: needs his ear",
    "good": "close to the reference level by this model (his ear still decides)",
}


# --------------------------------------------------------------------------------------------- maths
def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-np.clip(z, -30.0, 30.0)))


def standardise(X: np.ndarray, mean: np.ndarray, sd: np.ndarray) -> np.ndarray:
    return np.clip((X - mean) / sd, -CLIP_Z, CLIP_Z)


def fit_logistic(X: np.ndarray, y: np.ndarray, w: np.ndarray | None = None, l2: float = 1.0,
                 iters: int = 100) -> tuple[np.ndarray, float]:
    """L2-regularised logistic regression by Newton steps on already standardised ``X`` (intercept not penalised).

    ``l2`` is the penalty on the sum of squared coefficients relative to a total sample weight of 1, so its strength
    does not depend on how many windows there are.
    """
    n, k = X.shape
    w = np.ones(n) if w is None else np.asarray(w, np.float64)
    w = w / w.sum()
    A = np.hstack([np.ones((n, 1)), X])
    beta = np.zeros(k + 1)
    pen = np.full(k + 1, l2)
    pen[0] = 0.0
    for _ in range(iters):
        p = sigmoid(A @ beta)
        g = A.T @ (w * (p - y)) + pen * beta
        H = (A * (w * p * (1 - p))[:, None]).T @ A + np.diag(pen) + 1e-9 * np.eye(k + 1)
        step = np.linalg.solve(H, g)
        beta -= step
        if np.abs(step).max() < 1e-8:
            break
    return beta[1:], float(beta[0])


def balanced_weights(y: np.ndarray, groups: list[str]) -> np.ndarray:
    """Each group weighs the same within its class, and the two classes weigh the same in total."""
    g = np.asarray(groups)
    w = np.zeros(len(y))
    for cls in (0, 1):
        idx = np.where(y == cls)[0]
        gs = sorted(set(g[idx]))
        for gg in gs:
            sel = idx[g[idx] == gg]
            w[sel] = 1.0 / (len(gs) * len(sel))
    return w


def transform(x: np.ndarray, names: list[str], model: dict) -> np.ndarray:
    """AudioSet scores are skewed towards 0: those named in ``model['log']`` enter as log10(score + 0.001)."""
    logs = set(model.get("log", []))
    return np.array([np.log10(max(v, 0.0) + 1e-3) if n in logs else v for v, n in zip(x, names)], np.float64)


def model_z(feats: dict, model: dict) -> tuple[float | None, list[dict]]:
    """Logistic score of one window and each feature's part. None when a model feature is missing."""
    names = model["features"]
    if any(n not in feats for n in names):
        return None, []
    x = np.array([feats[n] for n in names], np.float64)
    zs = standardise(transform(x, names, model), np.array(model["mean"]), np.array(model["sd"]))
    parts = np.array(model["coef"]) * zs
    z = float(model["intercept"] + parts.sum())
    contrib = [{"feature": n, "value": float(x[i]), "z": float(zs[i]), "part": float(parts[i])}
               for i, n in enumerate(names)]
    return z, contrib


def onesided(feats: dict, model: dict) -> tuple[float | None, list[dict]]:
    """Mean one-sided distance from good joins: each feature's excess over the good mean, in good-join SDs."""
    names = model["features"]
    if any(n not in feats for n in names):
        return None, []
    parts = []
    for i, n in enumerate(names):
        z = (feats[n] - model["mean"][i]) / model["sd"][i]
        parts.append({"feature": n, "value": float(feats[n]), "z": float(z),
                      "part": float(np.clip(max(z, 0.0), 0.0, CLIP_Z))})
    return float(np.mean([p["part"] for p in parts])), parts


# --------------------------------------------------------------------------------------------- join features
def _seg_dist(e: np.ndarray, a: np.ndarray, b: np.ndarray) -> float:
    """Distance of embedding ``e`` from the straight path between ``a`` and ``b``."""
    d = b - a
    lam = float(np.clip(np.dot(e - a, d) / max(float(np.dot(d, d)), 1e-12), 0.0, 1.0))
    return float(np.linalg.norm(e - (a + lam * d)))


def join_features(region: list[dict], a: dict, b: dict) -> dict:
    """Join features from window rows (``perceive.window_features``): the region's windows and one row per side."""
    out = {}
    if all(x.get("aes") for x in region + [a, b]):
        for ax in pc.AXES:
            out[f"j_aes_drop_{ax}"] = min(a["aes"][ax], b["aes"][ax]) - min(x["aes"][ax] for x in region)
    if all(x.get("classes") for x in region + [a, b]):
        out["j_music_drop"] = min(a["classes"]["Music"], b["classes"]["Music"]) - \
            min(x["classes"]["Music"] for x in region)
    if all(x.get("emb") is not None for x in region + [a, b]):
        out["j_off_path"] = max(_seg_dist(np.asarray(x["emb"]), np.asarray(a["emb"]), np.asarray(b["emb"]))
                                for x in region)
    ma, mb = a["measures"], b["measures"]
    mr = [x["measures"] for x in region]
    if ma.get("lufs") is not None and mb.get("lufs") is not None:
        out["j_loud_dip"] = min(ma["lufs"], mb["lufs"]) - min(m["lufs"] for m in mr)
    out["j_swing"] = max(m["st_swing_lu"] for m in mr) - max(ma["st_swing_lu"], mb["st_swing_lu"])
    if all(m.get("centre_oct") for m in mr + [ma, mb]):
        lo, hi = sorted((ma["centre_oct"], mb["centre_oct"]))
        out["j_centre_out"] = max(max(lo - m["centre_oct"], m["centre_oct"] - hi, 0.0) for m in mr)
    bands = [k for k in ma if k.startswith("band_")]
    out["j_band_hole"] = max(max(min(ma[k], mb[k]) - m[k] for k in bands) for m in mr)
    if all(m.get("realness_z") is not None for m in mr + [ma, mb]):
        out["j_realness_rise"] = max(m["realness_z"] for m in mr) - max(ma["realness_z"], mb["realness_z"])
    return out


def _low_share(m: dict) -> float:
    """Sub plus bass share of the window's power, dB (how much low end plays)."""
    return float(10 * np.log10(10 ** (m["band_sub"] / 10) + 10 ** (m["band_bass"] / 10)))


def describe_join(region: list[dict], a: dict, b: dict) -> dict:
    """What happens across a join, in the same terms for any join (ours or a reference DJ's), so they can be compared.

    ``profile`` has one entry per window, in time order: the side before (A), each region window, the side after (B),
    with loudness, low-end share, spectral centre and, when the models are present, Audiobox PQ and the Cnn14
    'Scratching', 'vocals' and 'Music' scores. ``what_happens`` puts the biggest moves into sentences.
    """
    seq = [("A", a)] + [("join", x) for x in region] + [("B", b)]
    prof = []
    for role, x in seq:
        m = x["measures"]
        e = {"role": role, "start_s": r(x["start"], 1), "end_s": r(x["end"], 1), "lufs": r(m.get("lufs"), 1),
             "low_end_share_db": r(_low_share(m), 1),
             "centre_hz": r(2 ** m["centre_oct"], 0) if m.get("centre_oct") else None}
        if x.get("aes"):
            e["production_quality"] = r(x["aes"]["PQ"], 2)
        if x.get("classes"):
            e.update(scratching=r(x["classes"].get("Scratching (performance technique)"), 3),
                     vocals=r(x["classes"].get("vocals"), 3), music=r(x["classes"].get("Music"), 3))
        prof.append(e)
    words = []
    pa, pb, pr = prof[0], prof[-1], prof[1:-1]
    if pa["lufs"] is not None and pb["lufs"] is not None and all(p["lufs"] is not None for p in pr):
        low = min(pr, key=lambda p: p["lufs"])
        dip = min(pa["lufs"], pb["lufs"]) - low["lufs"]
        if dip > 1.0:
            words.append(f"loudness dips {dip:.1f} LU below both sides around {clock(low['start_s'])}-"
                         f"{clock(low['end_s'])}")
        else:
            words.append(f"loudness holds across the join (lowest window {dip:+.1f} LU against the quieter side)")
    lows = [p["low_end_share_db"] for p in pr]
    thin = min(pa["low_end_share_db"], pb["low_end_share_db"]) - min(lows)
    words.append(f"low end: {pa['low_end_share_db']:.0f} dB share before, {min(lows):.0f} to {max(lows):.0f} dB in "
                 f"the join, {pb['low_end_share_db']:.0f} dB after" + (" (the join goes thin)" if thin > 3 else ""))
    if pr and pr[0].get("scratching") is not None:
        sc = max(pr, key=lambda p: p["scratching"])
        side = max(pa["scratching"], pb["scratching"])
        if sc["scratching"] >= 0.1 and sc["scratching"] > 2 * side:
            words.append(f"a scratch sound is heard at {clock(sc['start_s'])}-{clock(sc['end_s'])} (Cnn14 "
                         f"'Scratching' {sc['scratching']:.2f} against {side:.2f} on the sides)")
        else:
            words.append(f"no clear scratch sound (Cnn14 'Scratching' at most {sc['scratching']:.2f})")
        vj = min(p["vocals"] for p in pr)
        words.append(f"vocals score {pa['vocals']:.2f} before, {vj:.2f} at the lowest in the join, {pb['vocals']:.2f} "
                     "after")
    if pr and pr[0].get("production_quality") is not None:
        q = min(pr, key=lambda p: p["production_quality"])
        words.append(f"learned production quality {pa['production_quality']:.1f} before, {q['production_quality']:.1f} "
                     f"lowest in the join ({clock(q['start_s'])}), {pb['production_quality']:.1f} after")
    return {"profile": prof, "what_happens": words}


# --------------------------------------------------------------------------------------------- weights
@lru_cache(maxsize=4)
def _load(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def weights(path: str | Path | None = None) -> dict:
    return _load(str(path or WEIGHTS_FILE))


def _verdict(index: float, th: dict) -> str:
    return "bad" if index >= th["bad_at"] else "good" if index <= th["good_at"] else "unsure"


def _reasons(contrib: list[dict], toward_bad: bool, n: int = 3) -> list[str]:
    sign = 1 if toward_bad else -1
    top = sorted([c for c in contrib if sign * c["part"] > 0.05], key=lambda c: -sign * c["part"])[:n]
    out = []
    for c in top:
        words = pc.feature_words(c["feature"])
        if c["feature"].startswith("j_"):
            out.append(f"{words} ({c['value']:+.2f}; {c['z']:+.1f} SD from the reference DJ's joins)")
        else:
            side = "above" if c["z"] > 0 else "below"
            out.append(f"{words} {c['value']:.2f}, {abs(c['z']):.1f} SD {side} the training average")
    return out


def _parse_join(j, duration: float) -> dict:
    if isinstance(j, (int, float)):
        t = float(j)
        j = {"t": t}
    t = float(j["t"])
    region = j.get("region") or [t + JOIN_REGION[0], t + JOIN_REGION[1]]
    a_ctx = j.get("a_ctx") or [region[0] - JOIN_SIDE_S, region[0]]
    b_ctx = j.get("b_ctx") or [region[1], region[1] + JOIN_SIDE_S]
    clamp = lambda s: (max(0.0, float(s[0])), min(duration, float(s[1])))  # noqa: E731
    return {"t": t, "region": clamp(region), "a": clamp(a_ctx), "b": clamp(b_ctx)}


# --------------------------------------------------------------------------------------------- judge
def judge(src, *, joins: list | None = None, start: float | None = None, end: float | None = None,
          rate: int | None = None, windows: int = 6, names: bool = False, aes_model=None, cnn_model=None,
          weights_path: str | Path | None = None) -> dict:
    """Verdict words, heuristic scores and reasons for a clip (window view) and for each join given (join view).

    ``joins``: join times in seconds, or dicts {"t", "region": [a, b], "a_ctx": [a, b], "b_ctx": [a, b]}. Without
    ``joins`` only the window view runs.
    """
    w = weights(weights_path)
    clip = load_clip(src, rate, start=start, end=end, names=names)
    avail = pc.availability(aes_model, cnn_model)
    aes = pc.get_aesthetics(aes_model) if avail["aesthetics"][0] else None
    cnn = pc.get_cnn(cnn_model) if avail["cnn14"][0] else None
    unavailable = [{"field": f"learned:{k}", "why": why} for k, (ok, why) in avail.items() if not ok]
    learned = aes is not None and cnn is not None
    variant = "learned" if learned else "measures"
    wm = w["window_model"]["variants"][variant]

    rows = [pc.window_features(clip, s, aes=aes, cnn=cnn) for s in pc.window_spans(clip.duration, windows)]
    wins = []
    for row in rows:
        z, contrib = model_z(pc.flat(row), wm)
        if z is None:
            continue
        wins.append({"start": r(row["start"], 1), "end": r(row["end"], 1), "z": z, "contrib": contrib})
    window_view = {"variant": variant, "verdict": "cannot judge", "verdict_words": "no window could be scored"}
    if wins:
        z = float(np.mean([x["z"] for x in wins]))
        idx = float(sigmoid(z))
        v = _verdict(idx, wm["thresholds"])
        worst = max(wins, key=lambda x: x["z"])
        mean_contrib = [{**c, "part": float(np.mean([x["contrib"][i]["part"] for x in wins])),
                         "z": float(np.mean([x["contrib"][i]["z"] for x in wins])),
                         "value": float(np.mean([x["contrib"][i]["value"] for x in wins]))}
                        for i, c in enumerate(wins[0]["contrib"])]
        window_view = {
            "variant": variant, "verdict": v, "verdict_words": VERDICT_WORDS[v],
            "taste_index": r(idx, 2), "score": r(z, 2),
            "reasons": _reasons(mean_contrib, toward_bad=v != "good"),
            "worst_window": {"start_s": worst["start"], "end_s": worst["end"], "taste_index": r(sigmoid(worst["z"]), 2),
                             "reasons": _reasons(worst["contrib"], True)},
            "windows": [{"start_s": x["start"], "end_s": x["end"], "taste_index": r(sigmoid(x["z"]), 2)} for x in wins],
            "heldout": wm.get("heldout_summary")}

    join_view = []
    if joins:
        jm_all = w["join_model"]["variants"]
        jvar = "learned" if learned else "measures"
        jm = jm_all[jvar]
        for j in joins:
            jj = _parse_join(j, clip.duration)
            reg = pc.window_spans(clip.duration, None, hop=5.0, start=jj["region"][0], end=jj["region"][1])
            if jj["a"][1] - jj["a"][0] < pc.MIN_WINDOW_S or jj["b"][1] - jj["b"][0] < pc.MIN_WINDOW_S:
                join_view.append({"t_s": r(jj["t"], 2), "verdict": "cannot judge",
                                  "verdict_words": "less than 1 s of audio on one side of the join"})
                continue
            rr = [pc.window_features(clip, s, aes=aes, cnn=cnn) for s in reg]
            ra = pc.window_features(clip, (jj["a"][0], min(jj["a"][1], jj["a"][0] + pc.WINDOW_S)), aes=aes, cnn=cnn)
            rb = pc.window_features(clip, (jj["b"][0], min(jj["b"][1], jj["b"][0] + pc.WINDOW_S)), aes=aes, cnn=cnn)
            f = join_features(rr, ra, rb)
            score, parts = onesided(f, jm)
            if score is None:
                join_view.append({"t_s": r(jj["t"], 2), "verdict": "cannot judge",
                                  "verdict_words": "a join feature could not be read"})
                continue
            v = "bad" if score >= jm["thresholds"]["bad_at"] else "good" if score <= jm["thresholds"]["good_at"] \
                else "unsure"
            join_view.append({"t_s": r(jj["t"], 2), "at": clock(jj["t"]), "region_s": [r(x, 1) for x in jj["region"]],
                              "verdict": v, "verdict_words": VERDICT_WORDS[v], "distance_from_reference_joins": r(score, 2),
                              "reasons": _reasons(parts, toward_bad=True),
                              "features": {k: r(val, 3) for k, val in f.items()},
                              "description": describe_join(rr, ra, rb)})
    res = {"kind": "judge", "source": {"name": clip.name, "duration_s": r(clip.duration, 2)},
           "label": "HEURISTIC: distance from reference material (the DJs he shared, real songs), fitted on a few "
                    "dozen sources; not a probability and not his ear",
           "window_view": window_view, "join_view": join_view, "unavailable": unavailable,
           "fitted": {"method": w["method"], "counts": w["counts"], "limits": w["limits"], "fitted_on": w["fitted_on"]}}
    res["summary"] = summary(res)
    return res


def summary(res: dict) -> str:
    wv = res["window_view"]
    parts = []
    if wv.get("taste_index") is not None:
        parts.append(f"Taste model ({wv['variant']} features): {wv['verdict_words']} (index {wv['taste_index']:.2f} "
                     "of 1, heuristic, not a probability).")
        if wv["reasons"]:
            parts.append("Mainly: " + join_words(wv["reasons"]) + ".")
        ww = wv["worst_window"]
        parts.append(f"Worst window {clock(ww['start_s'])}-{clock(ww['end_s'])} (index {ww['taste_index']:.2f}).")
    else:
        parts.append("The window view could not score this clip.")
    for j in res["join_view"]:
        if "distance_from_reference_joins" in j:
            parts.append(f"Join at {j['at']}: {j['verdict_words']} (distance {j['distance_from_reference_joins']:.2f})"
                         + (": " + join_words(j["reasons"]) if j["reasons"] and j["verdict"] != "good" else "") + ".")
        else:
            parts.append(f"Join at {clock(j['t_s'])}: cannot judge ({j['verdict_words']}).")
    if res["unavailable"]:
        parts.append("Learned models missing, measurement-only variant used (weaker on held-out data).")
    return " ".join(parts)
