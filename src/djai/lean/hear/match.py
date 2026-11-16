"""Does this sound match this sentence? ``match`` (one clip, several queries), ``rank`` (many clips, one query), ``ab``.

All three use the calibrated z of ``calib``: a sentence's cosine with the sound, minus what that sentence scores on
reference music, set against the other vocabulary descriptions for the same sound. The verdict bands ("strong",
"plausible", "weak", "no match") and their measured precision come from ``calibration.json``. Without the CLAP weights
or the calibration each function returns ``available: false`` and the reason, never a guess.
"""
from __future__ import annotations

import logging

import numpy as np

from . import calib, semantic
from .audio import HearError, load_clip
from .words import join_words, r

log = logging.getLogger(__name__)

SILENT_DBFS = -70.0
CLOSE_DZ = 0.3
METHODS = {
    "z": {"method": "z = (cosine(sentence, sound) - mean cosine of the sentence over reference audio, minus the mean over all "
                    "vocabulary descriptions for this sound) / their standard deviation for this sound",
          "limits": "relative to our vocabulary and reference set; a sentence unlike anything in the vocabulary can score "
                    "high by being odd. Never a probability"},
    "verdict": {"method": "bands of z fitted on tuning audio and measured on held-out audio (calibration.json evidence)",
                "limits": "evidence is for the validated vocabulary keys only (kit one-shots, constructed probes, plain "
                          "signals, one reference freestyle); music genre, mood, instruments and voices are hints"},
    "p_vs_alts": {"method": "softmax of the model's logit scale times cosine over the query and your alternatives",
                  "limits": "a forced choice, only as meaningful as the alternatives you give"},
}


def _off(kind: str, why: str, **extra) -> dict:
    return {"kind": kind, "available": False, "reason": why, "unavailable": [{"field": kind, "why": why}],
            "summary": f"Text matching is not available: {why}.", "methods": METHODS, **extra}


def _peak_db(clip) -> float:
    return 20 * np.log10(max(float(np.abs(clip.stereo).max()), 1e-9))


def _evidence(verdict: str, cal: calib.Calibration, validated: bool) -> str | None:
    ev = (cal.evidence.get("held_out") or {}).get("bands", {}).get(verdict)
    if not ev or not validated:
        return None
    return (f"On held-out audio '{verdict}' was right {ev['precision_in_sample'] * 100:.0f}% of the time in the labelled "
            f"pairs and {ev['precision_at_3pct'] * 100:.0f}% when about 3% of candidate pairs are true.")


def match(src, query, *, alts=None, start: float | None = None, end: float | None = None, rate: int | None = None,
          names: bool = False) -> dict:
    """Calibrated match of one or several descriptions against a clip (or the part from ``start`` to ``end``)."""
    queries = [query] if isinstance(query, str) else list(query or [])
    if not queries or not all(isinstance(q, str) and q.strip() for q in queries):
        raise ValueError("match needs one or more non-empty descriptions.")
    if any(len(q) > 300 for q in queries + list(alts or [])):
        raise ValueError("a description is limited to 300 characters.")
    clip = load_clip(src, rate, start=start, end=end, names=names)
    ok, why = semantic.available()
    if not ok:
        return _off("match", why, source={"name": clip.name})
    cal = semantic.calibration()
    a = semantic.embedding(clip)
    rows = sorted(semantic.query_rows(a, queries, list(alts) if alts else None), key=lambda x: -x["z"])
    near = [{"key": t["key"], "description": t["description"], "z": t["z"]} for t in semantic.tags(a, 3)["closest_any"]]
    best = rows[0]
    parts = []
    for x in rows:
        flag = "" if x["validated"] else " (unvalidated kind of description: a hint)"
        parts.append(f"'{x['query']}' -> {x['verdict']}{flag} (z {x['z']:+.1f}; would rank #{x['rank_in_vocab']} among "
                     f"{x['vocab_size']} vocabulary descriptions)")
    s = f"{clip.name}: " + "; ".join(parts) + "."
    if best.get("alts"):
        s += " Forced choice against your alternatives: " + ", ".join(
            [f"'{best['query']}' {best['p_vs_alts'] * 100:.0f}%"] + [f"'{x['query']}' {x['p'] * 100:.0f}%" for x in best["alts"]]) + "."
    elif len(rows) > 1:
        s += " Forced choice among your queries: " + ", ".join(f"'{x['query']}' {x['p_vs_alts'] * 100:.0f}%" for x in rows) + "."
    s += " It reads most like: " + join_words([f"{n['description']} (z {n['z']:+.1f})" for n in near]) + "."
    ev = _evidence(best["verdict"], cal, best["validated"]) if best["verdict"] != "no match" else None
    if ev:
        s += " " + ev
    if _peak_db(clip) < SILENT_DBFS:
        s = f"WARNING: near-silent input (peak {_peak_db(clip):.0f} dBFS), scores mean nothing. " + s
    return {"kind": "match", "available": True, "source": {"name": clip.name, "duration_s": r(clip.duration, 2)},
            "results": rows, "closest_vocabulary": near, "thresholds_z": cal.thresholds,
            "verdict_evidence": (cal.evidence.get("held_out") or {}).get("bands"), "unavailable": [], "methods": METHODS,
            "summary": s}


def rank(clips, query: str, *, top: int | None = None, rate: int | None = None, names: bool = False) -> dict:
    """Clips sorted by the calibrated z of one description (paths, arrays as (array, rate), or Clips)."""
    if not isinstance(query, str) or not query.strip():
        raise ValueError("rank needs a text query.")
    if len(query) > 300:
        raise ValueError("The query is limited to 300 characters.")
    loaded, skipped = [], []
    for i, c in enumerate(clips):
        try:
            loaded.append(load_clip(c, rate, names=names, label=f"clip{i + 1}"))
        except HearError as exc:                       # one unreadable clip must not sink the ranking
            skipped.append({"index": i, "why": str(exc)})
    if not loaded:
        raise ValueError("rank needs at least one readable clip.")
    ok, why = semantic.available()
    if not ok:
        return _off("rank", why, query=query)
    cal, be = semantic.calibration(), semantic.backend()
    A = np.vstack([semantic.embedding(c) for c in loaded])
    q = be.embed_text([query])
    qs = calib.query_scores(A, q, cal)
    z, cos, pct = qs["z"][:, 0], qs["cos"][:, 0], qs["pct"][:, 0]
    silent = np.array([_peak_db(c) < SILENT_DBFS for c in loaded])
    order = sorted(range(len(loaded)), key=lambda i: (bool(silent[i]), -float(z[i])))
    res = []
    for i in order[:top] if top else order:
        near = semantic.tags(A[i], 1)["closest_any"][0]
        res.append({"rank": len(res) + 1, "name": loaded[i].name, "index": int(i), "z": round(float(z[i]), 2),
                    "cosine": round(float(cos[i]), 3), "vocab_percentile": round(100 * float(pct[i]), 1),
                    "verdict": "no match" if silent[i] else calib.verdict(float(z[i]), cal), "near_silent": bool(silent[i]),
                    "sounds_most_like": near["description"]})
    counts = {n: sum(1 for i in order if not silent[i] and calib.verdict(float(z[i]), cal) == n) for n in calib.BANDS}
    head = ", ".join(f"{x['name']} (z {x['z']:+.1f}, {x['verdict']})" for x in res[:3] if not x["near_silent"])
    s = (f"Ranked {len(loaded)} clips for '{query}'. Best: {head or 'none (all near-silent)'}. {counts['strong']} strong, "
         f"{counts['plausible']} plausible, {counts['weak']} weak match(es).")
    if res and not res[0]["near_silent"] and res[0]["verdict"] in ("weak", "no match"):
        s += f" Even the best is {'not a match' if res[0]['verdict'] == 'no match' else 'only a ' + res[0]['verdict'] + ' match'}: it reads more like {res[0]['sounds_most_like']}."
    if silent.any():
        s += f" {int(silent.sum())} near-silent clip(s) ranked last."
    if skipped:
        s += f" Skipped {len(skipped)} unreadable clip(s)."
    return {"kind": "rank", "available": True, "query": query, "results": res, "n_clips": len(loaded), "skipped": skipped,
            "thresholds_z": cal.thresholds, "unavailable": [], "methods": METHODS, "summary": s}


def ab(a, b, *, query: str | None = None, refs=None, k: int = 5, a_range=None, b_range=None, rate: int | None = None,
       names: bool = False) -> dict:
    """Which of two sounds is closer to a description and/or a reference set, and how B differs from A in measurements."""
    from . import compare
    ra, rb = a_range or (None, None), b_range or (None, None)
    ca = load_clip(a, rate, start=ra[0], end=ra[1], names=names, label="A")
    cb = load_clip(b, rate, start=rb[0], end=rb[1], names=names, label="B")
    unavailable: list[dict] = []
    out: dict = {"kind": "ab", "a": {"name": ca.name, "duration_s": r(ca.duration, 2)},
                 "b": {"name": cb.name, "duration_s": r(cb.duration, 2)}, "methods": METHODS}
    parts = []
    ok, why = semantic.available()
    ea = eb = None
    if ok:
        ea, eb = semantic.embedding(ca), semantic.embedding(cb)
        sim = float(ea @ eb)
        out["cosine_ab"] = round(sim, 3)
        same = ("nearly the same sound" if sim >= 0.9 else "similar" if sim >= 0.75 else "related" if sim >= 0.5
                else "different sounds")
        if query:
            rows = [semantic.query_rows(e, [query])[0] for e in (ea, eb)]
            d = abs(rows[0]["z"] - rows[1]["z"])
            win = None if d < CLOSE_DZ else ("B" if rows[1]["z"] > rows[0]["z"] else "A")
            out["query"] = {"query": query, "a": rows[0], "b": rows[1], "closer": win, "dz": round(d, 2)}
            parts.append((f"{'Neither is closer' if win is None else win + (' is clearly closer' if d >= 1 else ' is slightly closer')}"
                          f" to '{query}' (z A {rows[0]['z']:+.1f}, B {rows[1]['z']:+.1f})."))
        if refs is not None:
            from .compare import collect_refs
            rc = [load_clip(x, names=names, label=f"ref{i + 1}") for i, x in enumerate(collect_refs(refs))]
            if len(rc) >= 3:
                R = np.vstack([semantic.embedding(c) for c in rc])
                ta, tb = calib.typicality(ea, R, k), calib.typicality(eb, R, k)
                d = abs(ta["z"] - tb["z"])
                win = None if d < CLOSE_DZ else ("B" if tb["z"] > ta["z"] else "A")
                out["refs"] = {"n_refs": len(rc), "a": ta, "b": tb, "closer": win}
                parts.append(f"{'Neither is closer' if win is None else win + ' is closer'} to the {len(rc)} references "
                             f"(typicality z A {ta['z']:+.1f}, B {tb['z']:+.1f}; at or above -1 fits the set).")
            else:
                unavailable.append({"field": "refs", "why": "needs at least 3 reference clips"})
        parts.append(f"CLAP hears them as {same} (cosine {sim:.2f}).")
    else:
        unavailable.append({"field": "query, refs, cosine_ab", "why": why})
    sa = compare.statistics(ca, None, with_tags=False)
    sb = compare.statistics(cb, None, with_tags=False)
    diffs = [x for x in compare.differences(sb, [sa])
             if x["stat"] not in ("vocal_share",)][:4]
    for x in diffs:
        x["words"] = x["words"].replace("Ours", "B").replace("ours", "B").replace("in the references", "in A")
    out["differences"] = diffs
    out["statistics"] = {"a": sa, "b": sb}
    parts.append("B vs A: " + " ".join(x["words"].rstrip(".") + "." for x in diffs) if diffs
                 else "Measured: no difference big enough to hear (level, spectrum, onsets, width, noise).")
    out["unavailable"] = unavailable
    out["summary"] = f"A = {ca.name}, B = {cb.name}. " + " ".join(parts)
    return out
