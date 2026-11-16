"""Calibrated text-to-sound scores: a CLAP cosine turned into a number that can be compared between sounds (DJAI-311).

A raw cosine between a sentence and a sound cannot be compared across sounds (busy sounds score high on everything)
or across sentences (some sentences score high on everything). Two corrections, fitted on reference audio:

1. **bias**: subtract each description's mean cosine over a reference set of music and one-shots;
2. **z**: for one sound, turn the corrected scores of all vocabulary descriptions into z-scores (mean and standard
   deviation over the descriptions), so a number says "this description stands out by so many spreads among the
   others for this sound".

Bands of z (strong, plausible, weak, none) come with the precision measured on held-out audio. The method is the
published idea; the vocabulary (``vocab.py``), the reference set, the thresholds and every number here are ours.
``calibration.json`` holds the fitted numbers (no audio): the description embeddings, the bias, a small reference
matrix for biases of free-text queries, the bands and the held-out evidence. It is tied to one model (SHA-256 of its
weights) and one vocabulary (hash); a mismatch makes the scores unavailable instead of wrong.
"""
from __future__ import annotations

import base64
import hashlib
import json
import logging
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import numpy as np

from . import vocab

log = logging.getLogger(__name__)

CAL_FILE = Path(__file__).with_name("calibration.json")
BANDS = ("strong", "plausible", "weak")
DEFAULT_THRESHOLDS = {"strong": 3.0, "plausible": 2.5, "weak": 2.0}
EVENT_ANCHORS = ("a single short hit", "one drum hit sample", "a quick one-shot sound", "a short percussive sound",
                 "a click or a tap")
TEXTURE_ANCHORS = ("a continuous sound", "a long steady texture", "a full piece of music", "a sustained drone",
                   "a looping groove that goes on")


def _enc(a: np.ndarray) -> str:
    return base64.b64encode(np.asarray(a, np.float16).tobytes()).decode("ascii")


def _dec(s: str, shape: tuple[int, ...]) -> np.ndarray:
    return np.frombuffer(base64.b64decode(s), dtype=np.float16).astype(np.float64).reshape(shape)


def vocab_hash() -> str:
    h = hashlib.sha256()
    for e in vocab.ENTRIES:
        h.update(("|".join((e.key, e.category) + e.phrasings) + "\n").encode("utf-8"))
    return h.hexdigest()[:16]


def _unit(a: np.ndarray) -> np.ndarray:
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-12)


def description_embeddings(model) -> np.ndarray:
    """(D, 512) one row per vocabulary entry: the normalised mean of its normalised phrasing embeddings."""
    rows = []
    for e in vocab.ENTRIES:
        rows.append(_unit(_unit(model.embed_text(list(e.phrasings))).mean(axis=0)))
    return np.vstack(rows)


@dataclass
class Calibration:
    desc: np.ndarray                    # (D, 512)
    bias: np.ndarray                    # (D,)
    refs: np.ndarray                    # (N, 512) reference audio embeddings (for biases of free-text queries)
    thresholds: dict
    model_sha: str
    vocab_sha: str
    kind: dict = field(default_factory=dict)
    evidence: dict = field(default_factory=dict)
    meta: dict = field(default_factory=dict)

    def to_json(self) -> dict:
        return {"label": "fitted numbers, no audio; see docs/hear/PARITY.md", "model_sha256": self.model_sha,
                "vocab_hash": self.vocab_sha, "keys": list(vocab.KEYS), "dim": int(self.desc.shape[1]),
                "n_refs": int(len(self.refs)), "thresholds_z": self.thresholds, "kind": self.kind,
                "evidence": self.evidence, "meta": self.meta, "bias": [round(float(x), 5) for x in self.bias],
                "desc_f16": _enc(self.desc), "refs_f16": _enc(self.refs)}

    @classmethod
    def from_json(cls, d: dict) -> "Calibration":
        dim, n, k = d["dim"], d["n_refs"], len(d["keys"])
        return cls(_dec(d["desc_f16"], (k, dim)), np.asarray(d["bias"], np.float64), _dec(d["refs_f16"], (n, dim)),
                   d["thresholds_z"], d["model_sha256"], d["vocab_hash"], d.get("kind", {}), d.get("evidence", {}),
                   d.get("meta", {}))


@lru_cache(maxsize=2)
def load(path: str = str(CAL_FILE)) -> Calibration | None:
    p = Path(path)
    if not p.is_file():
        return None
    try:
        cal = Calibration.from_json(json.loads(p.read_text(encoding="utf-8")))
    except (ValueError, KeyError, OSError) as exc:
        log.warning("calibration file unreadable: %s", exc)
        return None
    if cal.vocab_sha != vocab_hash():
        log.warning("calibration.json belongs to another vocabulary; refit with calibfit")
        return None
    return cal


def usable(model_sha: str | None, cal: Calibration | None = None) -> tuple[bool, str | None]:
    """(True, None) when a calibration exists and was fitted for this model, else (False, why)."""
    cal = cal or load()
    if cal is None:
        return False, "no calibration file for this vocabulary (run calibfit)"
    if model_sha and cal.model_sha != model_sha:
        return False, "calibration.json was fitted for different CLAP weights"
    return True, None


# ----------------------------------------------------------------------------------------------------- scoring
def raw_scores(a: np.ndarray, cal: Calibration) -> dict:
    """Corrected scores of one or many audio embeddings against every description: cosine, s = cosine - bias, z."""
    a = np.atleast_2d(a)
    cos = a @ cal.desc.T
    s = cos - cal.bias[None, :]
    z = (s - s.mean(axis=1, keepdims=True)) / np.maximum(s.std(axis=1, keepdims=True), 1e-9)
    return {"cos": cos, "s": s, "z": z}


def query_bias(q: np.ndarray, cal: Calibration) -> np.ndarray:
    """Mean cosine of each query embedding with the reference audio (the bias of a sentence the vocabulary lacks)."""
    return (cal.refs @ np.atleast_2d(q).T).mean(axis=0)


def query_scores(a: np.ndarray, q: np.ndarray, cal: Calibration) -> dict:
    """For audio embeddings ``a`` (n, 512) and query embeddings ``q`` (m, 512): cosine, z among the vocabulary
    descriptions of each audio (the query is not part of that distribution), rank it would take, and percentile."""
    a, q = np.atleast_2d(a), np.atleast_2d(q)
    base = raw_scores(a, cal)
    mu, sd = base["s"].mean(axis=1, keepdims=True), np.maximum(base["s"].std(axis=1, keepdims=True), 1e-9)
    cos = a @ q.T
    s = cos - query_bias(q, cal)[None, :]
    z = (s - mu) / sd
    rank = np.array([[1 + int((base["s"][i] > s[i, j]).sum()) for j in range(len(q))] for i in range(len(a))])
    pct = np.array([[float((base["s"][i] <= s[i, j]).mean()) for j in range(len(q))] for i in range(len(a))])
    return {"cos": cos, "z": z, "rank": rank, "pct": pct}


def verdict(z: float, cal: Calibration | None = None) -> str:
    th = (cal.thresholds if cal else DEFAULT_THRESHOLDS)
    for name in BANDS:
        if z >= th[name]:
            return name
    return "no match"


def softmax(x, scale: float) -> np.ndarray:
    e = np.exp(scale * (np.asarray(x, np.float64) - np.max(x)))
    return e / e.sum()


def typicality(a: np.ndarray, refs: np.ndarray, k: int = 5) -> dict:
    """How close ``a`` is to its k nearest references against how close each reference is to its own k nearest
    neighbours in the set (z, percentile). z at or above -1 fits the set; below -2 is an outlier. Needs 3+ references."""
    refs = np.atleast_2d(refs)
    if len(refs) < 3:
        return {"available": False, "why": "needs at least 3 references"}
    S = refs @ refs.T
    np.fill_diagonal(S, -np.inf)
    kk = max(1, min(k, len(refs) - 1))
    own = np.sort(S, axis=1)[:, ::-1][:, :kk].mean(axis=1)
    sx = float(np.sort(refs @ a)[::-1][:kk].mean())
    sd = float(own.std()) + 1e-6
    z = (sx - float(own.mean())) / sd
    return {"available": True, "mean_cos_knn": sx, "z": float(z), "percentile": float(100 * (own <= sx).mean()), "k": kk,
            "reading": "fits the set" if z >= -1 else "somewhat unusual for the set" if z >= -2
            else "an outlier: unlike the references"}


# ----------------------------------------------------------------------------------------------------- fitting
def wilson_low(k: int, n: int, z: float = 1.96) -> float:
    """Lower end of the Wilson 95% interval for k right out of n (0 when n is 0)."""
    if n <= 0:
        return 0.0
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    m = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return float(max(0.0, (c - m) / d))


def auc(pos, neg) -> float | None:
    if not len(pos) or not len(neg):
        return None
    p, n = np.asarray(pos)[:, None], np.asarray(neg)[None, :]
    return float(((p > n).sum() + 0.5 * (p == n).sum()) / (p.size * n.size))


MIN_AUC = 0.7           # a key is "validated" when its held-out z separates its clips from the others at this AUC
MIN_AUC_FEW = 0.9       # ... or at this AUC when only one to four labelled clips exist for it


def key_evidence(held: list[dict], A: np.ndarray, cal: "Calibration", extra_negatives: dict[str, np.ndarray] | None = None) -> dict:
    """Per labelled key: held-out AUC of its z for its own clips against the others in the same domain (plus
    ``extra_negatives``: key -> embeddings of clips known not to contain it), and whether that is enough to call it validated."""
    key_idx = {k: i for i, k in enumerate(vocab.KEYS)}
    z = raw_scores(A, cal)["z"]
    out = {}
    for dom, keys in DOMAINS.items():
        sub = [(r, zr) for r, zr in zip(held, z) if r["domain"] == dom]
        for k in sorted(keys):
            pos = [zr[key_idx[k]] for r, zr in sub if r.get("truth") == k]
            neg = [zr[key_idx[k]] for r, zr in sub if r.get("truth") != k]
            if extra_negatives and k in extra_negatives:
                neg += list(raw_scores(extra_negatives[k], cal)["z"][:, key_idx[k]])
            a = auc(pos, neg)
            if a is None:
                continue
            ok = (a >= MIN_AUC and len(pos) >= 5) or (a >= MIN_AUC_FEW and len(pos) >= 1)
            out[k] = {"auc": round(a, 3), "clips_with_it": len(pos), "clips_without": len(neg), "domain": dom, "validated": bool(ok)}
    return out


def lr_table(z: np.ndarray, truth: np.ndarray, th: dict, base: float = 0.03) -> dict:
    """Per band: counts, likelihood ratio, precision when ``base`` of candidate pairs are true, and recall at or above."""
    z, truth = np.asarray(z), np.asarray(truth, bool)
    pos, neg = max(int(truth.sum()), 1), max(int((~truth).sum()), 1)
    out, lo = {}, np.inf
    edges = [(n, th[n]) for n in BANDS]
    for i, (name, t) in enumerate(edges):
        hi = lo
        sel = (z >= t) & (z < hi)
        tp, fp = int((sel & truth).sum()), int((sel & ~truth).sum())
        lr = (tp / pos) / max(fp / neg, 0.5 / neg)
        out[name] = {"z_from": t, "true": tp, "wrong": fp, "lr": round(float(lr), 1),
                     "precision_in_sample_low95": round(wilson_low(tp, tp + fp), 3),
                     "precision_at_3pct": round(float(lr * base / (lr * base + 1 - base)), 3),
                     "precision_in_sample": round(tp / max(tp + fp, 1), 3),
                     "recall_at_or_above": round(float(((z >= t) & truth).sum() / pos), 3)}
        lo = t
    sel = z < th["weak"]
    tp, fp = int((sel & truth).sum()), int((sel & ~truth).sum())
    out["no match"] = {"z_from": None, "true": tp, "wrong": fp,
                       "lr": round(float((tp / pos) / max(fp / neg, 0.5 / neg)), 2)}
    return out


def choose_thresholds(z: np.ndarray, truth: np.ndarray, targets=(0.9, 0.5, 0.25), base: float = 0.03) -> dict:
    """Smallest cut-offs (grid step 0.1) at which the cumulative precision at ``base`` reaches each target."""
    z, truth = np.asarray(z), np.asarray(truth, bool)
    pos, neg = max(int(truth.sum()), 1), max(int((~truth).sum()), 1)
    grid = np.arange(1.0, 6.01, 0.1)
    prec = []
    for t in grid:
        tp, fp = ((z >= t) & truth).sum(), ((z >= t) & ~truth).sum()
        lr = (tp / pos) / max(fp / neg, 0.5 / neg)
        prec.append(lr * base / (lr * base + 1 - base) if tp else 0.0)
    out = {}
    for name, target in zip(BANDS, targets):
        ok = [t for t, p in zip(grid, prec) if p >= target]
        out[name] = round(float(ok[0]), 1) if ok else round(float(grid[-1]), 1)
    out["plausible"] = min(out["plausible"], out["strong"])
    out["weak"] = min(out["weak"], out["plausible"])
    return out


def pairs(rows: list[dict], A: np.ndarray, cal: Calibration, domains: dict[str, set[str]]) -> dict:
    """(z, strict truth, lenient truth, domain) for every labelled (clip, key) pair, keys limited to the clip's domain."""
    key_idx = {k: i for i, k in enumerate(vocab.KEYS)}
    zs = raw_scores(A, cal)["z"]
    z, strict, lenient, dom, keys = [], [], [], [], []
    for r, zr in zip(rows, zs):
        d = r["domain"]
        for k in domains[d]:
            t = r.get("truth")
            z.append(zr[key_idx[k]])
            strict.append(t == k)
            lenient.append(t == k or (t is not None and vocab.FAMILY.get(t) is not None
                                      and vocab.FAMILY.get(t) == vocab.FAMILY.get(k)))
            dom.append(d)
            keys.append(k)
    return {"z": np.array(z), "strict": np.array(strict), "lenient": np.array(lenient), "domain": np.array(dom),
            "key": np.array(keys)}


def top1(rows: list[dict], A: np.ndarray, cal: Calibration, domains: dict[str, set[str]]) -> dict:
    """Share of labelled clips whose best-scoring key within their domain is the truth (strict and lenient)."""
    key_idx = {k: i for i, k in enumerate(vocab.KEYS)}
    zs = raw_scores(A, cal)["z"]
    out: dict = {}
    for r, zr in zip(rows, zs):
        if r.get("truth") is None:
            continue
        d = r["domain"]
        ks = sorted(domains[d])
        best = ks[int(np.argmax([zr[key_idx[k]] for k in ks]))]
        o = out.setdefault(d, {"n": 0, "strict": 0, "lenient": 0})
        o["n"] += 1
        o["strict"] += int(best == r["truth"])
        o["lenient"] += int(best == r["truth"] or (vocab.FAMILY.get(best) is not None
                                                  and vocab.FAMILY.get(best) == vocab.FAMILY.get(r["truth"])))
    for o in out.values():
        o["strict"], o["lenient"] = round(o["strict"] / o["n"], 3), round(o["lenient"] / o["n"], 3)
    return out


DOMAINS = {
    "kit": {"kick", "snare", "clap", "hihat_closed", "hihat_open", "crash", "tom", "shaker", "bongo", "conga",
            "darbuka_dum", "darbuka_tak"},
    "probe": {"clipping", "muddy_low_mids", "thin_no_bass", "harsh_highs", "dull_muffled", "pumping",
              "watery_artefacts", "filter_sweep", "echo_out", "riser", "backspin", "fader_cuts", "loop_stutter",
              "impact", "crossfade"},
    "basic": {"sine_tone", "sine_tone_low", "white_noise", "clicks"},
    "scratch": {"scratching", "scratch_baby", "scratch_chirp", "fader_cuts", "backspin", "echo_out", "filter_sweep",
                "riser", "impact", "loop_stutter", "crossfade", "hard_cut"},
}


def domain_of(row: dict) -> str | None:
    return {"kit": "kit", "probe": "probe", "basic": "basic"}.get(row["kind"]) or (
        "scratch" if row.get("truth") == "scratching" else None)


def event_texture_kind(q: np.ndarray, anchors: tuple[np.ndarray, np.ndarray], kind: dict) -> tuple[str, float]:
    """('event' | 'texture' | 'either', score): similarity to one-shot phrases minus similarity to continuous phrases."""
    d = float(q @ anchors[0] - q @ anchors[1])
    return ("event" if d >= kind["event_at"] else "texture" if d <= kind["texture_at"] else "either"), d


def fit_kind(model, cal_desc: np.ndarray) -> dict:
    """Cut-offs for reading a query as one-shot or continuous, from our own vocabulary: the lowest score among
    the one-shot drum and percussion descriptions, and the median among genre, texture and structure descriptions."""
    ev = _unit(model.embed_text(list(EVENT_ANCHORS))).mean(axis=0)
    tx = _unit(model.embed_text(list(TEXTURE_ANCHORS))).mean(axis=0)
    score = cal_desc @ ev - cal_desc @ tx
    ev_keys = [i for i, e in enumerate(vocab.ENTRIES) if e.category in ("drums", "percussion") and e.key not in
               ("breakbeat", "drum_fill", "808_drums", "ride")]
    tx_keys = [i for i, e in enumerate(vocab.ENTRIES) if e.category in ("genre", "structure", "character")]
    return {"event_at": round(float(np.percentile(score[ev_keys], 10)), 3),
            "texture_at": round(float(np.median(score[tx_keys])), 3), "n_event": len(ev_keys), "n_texture": len(tx_keys)}


def fit_all(cache_dir: Path, out_dir: Path, report: Path | None, measure_cache: Path | None = None) -> None:
    """Fit the calibration and the CLAP realness head from ``calibfit extract`` output; write the JSON files."""
    from . import calibfit, clap, realclap
    rows, emb, idx = calibfit.load_cache(cache_dir)
    A = {r["id"]: emb[idx[r["id"]]] for r in rows}
    model = clap.get_model()
    sha = model.manifest["assets"]["model.safetensors"]["sha256"]
    desc = _dec(_enc(description_embeddings(model)), (len(vocab.ENTRIES), clap.EMBED_DIM))
    ref_rows = [r for r in rows if r["split"] == "cal" and r["kind"] in ("song", "ref", "kit")]
    refs = np.vstack([A[r["id"]] for r in ref_rows])
    refs = _dec(_enc(refs), refs.shape)
    bias = (refs @ desc.T).mean(axis=0)
    cal = Calibration(desc, bias, refs, dict(DEFAULT_THRESHOLDS), sha, vocab_hash())
    for r in rows:
        r["domain"] = domain_of(r)
    tune = [r for r in rows if r["domain"] and (r["split"] == "tune" or (r["kind"] == "kit" and r["split"] == "cal"))]
    held = [r for r in rows if r["split"] == "held" and r["domain"]]
    pt = pairs(tune, np.vstack([A[r["id"]] for r in tune]), cal, DOMAINS)
    cal.thresholds = choose_thresholds(pt["z"], pt["lenient"])
    ph = pairs(held, np.vstack([A[r["id"]] for r in held]), cal, DOMAINS)
    ph_default = lr_table(ph["z"], ph["lenient"], DEFAULT_THRESHOLDS)
    ev = {"held_out": {"bands": lr_table(ph["z"], ph["lenient"], cal.thresholds),
                       "bands_strict": lr_table(ph["z"], ph["strict"], cal.thresholds),
                       "bands_at_earshot_cutoffs_3_2.5_2": ph_default, "pairs": int(len(ph["z"])),
                       "true_pairs_lenient": int(ph["lenient"].sum()), "true_pairs_strict": int(ph["strict"].sum()),
                       "top1": top1(held, np.vstack([A[r["id"]] for r in held]), cal, DOMAINS),
                       "clips": len(held)},
          "tuning": {"bands": lr_table(pt["z"], pt["lenient"], cal.thresholds), "clips": len(tune)},
          "per_domain": {d: lr_table(ph["z"][ph["domain"] == d], ph["lenient"][ph["domain"] == d], cal.thresholds)
                         for d in DOMAINS if (ph["domain"] == d).any()}}
    songs_held = [r for r in rows if r["split"] == "held" and r["kind"] == "song"]
    extra = {"scratching": np.vstack([A[r["id"]] for r in songs_held])} if songs_held else None
    ke = key_evidence(held, np.vstack([A[r["id"]] for r in held]), cal, extra)
    ev["per_key"] = ke
    ok_keys = {k for k, v in ke.items() if v["validated"]}
    mask = np.array([k in ok_keys for k in ph["key"]])
    if mask.any():
        ev["held_out"]["bands_validated_keys_only"] = lr_table(ph["z"][mask], ph["lenient"][mask], cal.thresholds)
        ev["held_out"]["bands_validated_keys_only_strict"] = lr_table(ph["z"][mask], ph["strict"][mask], cal.thresholds)
        ev["held_out"]["validated_pairs"] = int(mask.sum())
    cal.evidence = ev
    cal.kind = fit_kind(model, desc)
    snip = cache_dir / "snippets.npz"
    event_bias = None
    if snip.is_file():
        se = np.load(snip)["emb"].astype(np.float16).astype(np.float64)
        event_bias = [round(float(x), 5) for x in (se @ desc.T).mean(axis=0)]
    cal.meta = {"validated_keys": sorted(k for k, v in ke.items() if v["validated"]),
                "tested_not_detected": sorted(k for k, v in ke.items() if not v["validated"]),
                "event_bias": event_bias, "event_reference_snippets": int(len(se)) if event_bias else 0,
                "reference_windows": len(ref_rows), "reference_groups": len({r["group"] for r in ref_rows}),
                "held_out_songs": sorted(calibfit.HELD_SONGS), "vocabulary_entries": len(vocab.ENTRIES),
                "phrasings": sum(len(e.phrasings) for e in vocab.ENTRIES), "model": "laion/larger_clap_general",
                "fitted": "2026-11-16"}
    (out_dir / "calibration.json").write_text(json.dumps(cal.to_json()) + "\n", encoding="utf-8")
    rep = {"calibration": ev, "kind": cal.kind, "meta": cal.meta}
    rep["realness"] = realclap.fit(rows, A, out_dir, measure_cache, sha)
    if report:
        report.write_text(json.dumps(rep, indent=1), encoding="utf-8")
    log.info("written %s", out_dir / "calibration.json")
