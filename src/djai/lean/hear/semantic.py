"""The text-and-sound layer shared by describe, match, rank, find, compare, ab, timeline and realness (DJAI-311).

It joins three things: a text-audio embedding backend (``clap.ClapBackend`` in production, a stand-in in tests), the
calibration fitted for it (``calib.Calibration``) and our vocabulary (``vocab``). Everything that needs "what does this
sound like in words" asks this module, so a missing model is handled once: ``available()`` says why not, and each
caller lists its fields under ``unavailable`` instead of failing.

Nothing here is a probability. A z says how far a description stands out among the others for this sound; the
verdict bands carry the precision measured on held-out audio (``calibration.json``, docs/hear/PARITY.md).
"""
from __future__ import annotations

import logging
from contextlib import contextmanager

import numpy as np

from . import calib, clap, vocab
from .audio import Clip

log = logging.getLogger(__name__)

_OVERRIDE: tuple | None = None          # (backend, calibration) set by tests


@contextmanager
def use(backend, cal):
    """Run with a stand-in backend and calibration (tests); restores the real ones afterwards."""
    global _OVERRIDE
    old, _OVERRIDE = _OVERRIDE, (backend, cal)
    try:
        yield
    finally:
        _OVERRIDE = old


def available() -> tuple[bool, str | None]:
    if _OVERRIDE is not None:
        return True, None
    ok, why = clap.available()
    if not ok:
        return False, why
    cal = calib.load()
    if cal is None:
        return False, "no calibration file for this vocabulary (python -m djai.lean.hear.calibfit fit)"
    sha = clap._verified(str(clap.clap_dir()))["assets"]["model.safetensors"]["sha256"]
    return calib.usable(sha, cal)


def backend():
    return _OVERRIDE[0] if _OVERRIDE else clap.get_backend()


def calibration() -> calib.Calibration:
    return _OVERRIDE[1] if _OVERRIDE else calib.load()


def windows(clip: Clip, spans=None) -> tuple[np.ndarray, list[tuple[float, float]]]:
    """Per-window embeddings of a clip (cached on the clip) and their spans in seconds."""
    be = backend()
    spans = spans or clap.window_spans(clip.duration)
    key = ("semantic-windows", getattr(be, "name", "?"), tuple((round(a, 3), round(b, 3)) for a, b in spans))
    if key not in clip.cache:
        if hasattr(be, "window_embeddings"):
            clip.cache[key] = be.window_embeddings(clip, spans)[0]
        else:
            clip.cache[key] = np.vstack([be.embed_audio([clip.part(a, b)]) for a, b in spans])
    return clip.cache[key], spans


def embedding(clip: Clip) -> np.ndarray:
    w, _ = windows(clip)
    m = w.mean(axis=0)
    return m / max(np.linalg.norm(m), 1e-12)


def label(key: str) -> str:
    return vocab.BY_KEY[key].phrasings[0]


def validated(key: str, cal: calib.Calibration | None = None) -> bool:
    """True when the key was tested on labelled audio AND its held-out AUC was high enough (``calibration.json``).
    Without a fitted list (a stand-in calibration) the keys that have labelled audio count as tested."""
    cal = cal or calibration()
    listed = cal.meta.get("validated_keys")
    return key in listed if listed is not None else vocab.validated(key)


def _row(key: str, z: float, cos: float, cal: calib.Calibration) -> dict:
    e = vocab.BY_KEY[key]
    row = {"key": key, "description": label(key), "category": e.category, "z": round(float(z), 2),
           "cosine": round(float(cos), 3), "verdict": calib.verdict(float(z), cal), "validated": validated(key, cal),
           "tested": vocab.validated(key)}
    ev = (cal.evidence.get("per_key") or {}).get(key)
    if ev:
        row["heldout_auc"] = ev["auc"]
    return row


def tags(a: np.ndarray, top: int = 8, one_shot: bool = True) -> dict:
    """The calibrated reading of one audio embedding: best content tags, hints, faults, per-category best.

    ``one_shot`` False (a clip longer than a few seconds): descriptions of single struck sounds are hints, because they
    were validated on one-shot samples and a mix always has a hat somewhere."""
    cal = calibration()
    sc = calib.raw_scores(a, cal)
    z, cos = sc["z"][0], sc["cos"][0]
    order = np.argsort(-z)
    rows = [_row(vocab.KEYS[i], z[i], cos[i], cal) for i in order]
    content = [r for r in rows if r["category"] not in vocab.NOT_CONTENT]
    def counts(r):
        return r["validated"] and (one_shot or r["key"] not in vocab.ONE_SHOT_KEYS)

    best = [r for r in content if counts(r)][:top]
    hints = [r for r in content if not counts(r)][:top]
    faults = [r for r in rows if r["category"] in vocab.NOT_CONTENT and r["verdict"] != "no match"][:5]
    per = {}
    for r in content:
        per.setdefault(r["category"], []).append(r)
    other, seen = [], {b["category"] for b in content[:3]}
    for r in content[3:]:
        if r["category"] not in seen and len(other) < 2:
            other.append(r)
            seen.add(r["category"])
    return {"top": best, "hints": hints, "faults": faults, "other_readings": other,
            "best_per_category": {c: v[0] for c, v in per.items()}, "closest_any": content[:3]}


def describe_clip(clip: Clip, top: int = 8) -> dict:
    """``tags`` of the clip's mean embedding plus up to three windows that read differently from each other."""
    w, spans = windows(clip)
    short = clip.duration < vocab.ONE_SHOT_MAX_S
    out = tags(embedding(clip), top, short)
    out["windows_used"] = len(spans)
    if len(spans) > 1:
        per = [tags(w[i], 1, False) for i in range(len(spans))]
        mean = w.mean(axis=0)
        d0 = 1 - w @ (mean / max(np.linalg.norm(mean), 1e-12))
        picked: list[int] = []
        for i in np.argsort(-d0):
            if len(picked) >= 3:
                break
            t = (per[i]["top"] or per[i]["closest_any"])[0]["key"]
            if all(spans[i][1] <= spans[j][0] + 1e-6 or spans[i][0] >= spans[j][1] - 1e-6 for j in picked) and \
                    t not in {(per[j]["top"] or per[j]["closest_any"])[0]["key"] for j in picked}:
                picked.append(int(i))
        out["distinct_windows"] = [{"start": round(spans[i][0], 2), "end": round(spans[i][1], 2),
                                    "top": (per[i]["top"] or per[i]["closest_any"])[0]} for i in sorted(picked)] \
            if len(picked) > 1 else []
    return out


def query_rows(a: np.ndarray, queries: list[str], alts: list[str] | None = None) -> list[dict]:
    """Calibrated scores of free-text queries against one audio embedding, with the forced choice among alternatives."""
    cal, be = calibration(), backend()
    q = be.embed_text(list(queries) + list(alts or []))
    qs = calib.query_scores(a, q, cal)
    scale = getattr(be, "logit_scale", None) or getattr(getattr(be, "model", None), "logit_scale", 1.0)
    kind_rows = []
    nq = len(queries)
    for j in range(nq):
        cos = float(qs["cos"][0, j])
        z = float(qs["z"][0, j])
        row = {"query": queries[j], "cosine": round(cos, 3), "z": round(z, 2), "rank_in_vocab": int(qs["rank"][0, j]),
               "vocab_size": len(vocab.KEYS), "percentile": round(100 * float(qs["pct"][0, j]), 1),
               "verdict": calib.verdict(z, cal)}
        near = int(np.argmax(cal.desc @ q[j]))
        row["nearest_vocab_key"] = vocab.KEYS[near]
        row["validated"] = validated(vocab.KEYS[near], cal)
        kind_rows.append(row)
    if alts:
        cos_all = qs["cos"][0]
        for j, row in enumerate(kind_rows):
            p = calib.softmax([cos_all[j]] + [cos_all[nq + k] for k in range(len(alts))], scale)
            row["p_vs_alts"] = round(float(p[0]), 3)
            row["alts"] = [{"query": alts[k], "p": round(float(p[1 + k]), 3), "z": round(float(qs["z"][0, nq + k]), 2)}
                           for k in range(len(alts))]
    elif nq > 1:
        p = calib.softmax(qs["cos"][0, :nq], scale)
        for j, row in enumerate(kind_rows):
            row["p_vs_alts"] = round(float(p[j]), 3)
    else:
        kind_rows[0]["p_vs_alts"] = None
    return kind_rows


def pretty_z(z: float) -> str:
    return f"{z:+.1f}"
