"""Tune the cascade's free parameters on the tune half of the scoreboard's clips; report the held-out half only (DJAI-297).

usage: PYTHONPATH=src python tools/stemtrain/tune.py STEMLAB_WORK STEMLAB_RESULTS.json --out PREFIX [--workers N]

Runs on the pod right after tools/stemlab/pod.py, on its cached separations (STEMLAB_WORK/o/<source>/<clip>/<stem>.npy)
and true stems (STEMLAB_WORK/clips/<clip>/*.npy): no model runs again, no audio leaves the pod, only numbers.

What is tuned (on the tune half only, tools/qa/stems_split.py; pod.py wrote each clip's half in results["split"]):
- per stem (vocals, drums, bass), the candidates are the sources whose weights' licence allows a commercial product
  (``pod.eligible``: the models themselves, their cascades on the mix minus the best vocals, and their overlap and chunk
  variants); the K best on the tune half are combined;
- the combination: a single source, a weighted average (weights on a 0.1 grid, summing to 1), a band split (low bands
  from one source, high bands from another, crossover at 150, 300, 600 or 2000 Hz), or per-band weights (each of the 5
  bands its own 0.1-grid weights); every one is scored exactly from inner products (SDR of any linear combination is a
  function of the Gram matrix of the truth and the parts), and the one with the highest mean tune SDR is chosen;
- melody is the remainder, mix - vocals - drums - bass, so the four stems sum to the mix as in the product
  (``stems_local``); its clean-up strength is the drums clean-up that moves energy into it (``tonal_cut`` beta off/1/2/4,
  ``deecho`` attenuation off/6/12 dB), chosen by the mean of drums and melody SDR on the tune half.

What is reported: every number of the tuned configuration on the held-out half only (PREFIX_rows.jsonl, model "tuned",
rows as tools/qa/stems_scoreboard.py reads them), plus the tune-half means for the record (PREFIX.json) and the Gram
statistics for re-analysis off the pod (PREFIX_gram.json). The many configurations compared on the tune half make its
best mean optimistic; that is why only the held-out numbers are reported as results. SDR is MDX global SDR in dB.
"""
from __future__ import annotations

import argparse
import itertools
import json
import os
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SR = 44100
STEMS = ("vocals", "drums", "bass")            # tuned directly; melody is the remainder
EDGES = (150.0, 300.0, 600.0, 2000.0)          # band edges in Hz: 5 bands
NBANDS = len(EDGES) + 1
K = 4                                          # candidates combined per stem
STEP = 0.1                                     # weight grid
CLEAN = [(beta, atten) for beta in (None, 1.0, 2.0, 4.0) for atten in (None, 6.0, 12.0)]
TONAL = {"lo_hz": 250.0, "hi_hz": 2000.0, "frames": 31}        # stems_local.SETTINGS["tonal"] without beta
DEECHO = {"hz": 3000.0, "pre_ms": 30.0}                         # stems_local.SETTINGS["deecho"] without atten_db
TUNE, HELD_OUT = "tune", "held-out"


# --------------------------------------------------------------------------- arithmetic (tested)
def sdr(ref: np.ndarray, est: np.ndarray) -> float:
    return float(10 * np.log10((np.sum(ref.astype(np.float64) ** 2) + 1e-9) / (np.sum((ref.astype(np.float64) - est) ** 2) + 1e-9)))


def si_sdr(ref: np.ndarray, est: np.ndarray) -> float:
    out = []
    for r, e in zip(ref.T.astype(np.float64), est.T.astype(np.float64)):
        a = (e @ r) / (r @ r + 1e-9)
        out.append(10 * np.log10(np.sum((a * r) ** 2) + 1e-9) - 10 * np.log10(np.sum((a * r - e) ** 2) + 1e-9))
    return float(np.mean(out))


def gram_sdr(rr: float, b: np.ndarray, A: np.ndarray, w: np.ndarray) -> float:
    """SDR of sum_i w_i c_i against r from rr = <r, r>, b_i = <c_i, r>, A_ij = <c_i, c_j>."""
    err = rr - 2 * float(w @ b) + float(w @ A @ w)
    return float(10 * np.log10((rr + 1e-9) / (max(err, 0.0) + 1e-9)))


def bands(x: np.ndarray, edges=EDGES) -> np.ndarray:
    """(bands, frames, 2): complementary STFT masks with a one-bin ramp at each edge (as pod.band_mix), so the bands
    sum back to ``x`` to float rounding."""
    from scipy.signal import istft, stft
    n = 4096
    f, _, Z = stft(x.T, SR, nperseg=n)
    out = []
    lo = np.zeros_like(f)
    for hz in [*edges, None]:
        hi = np.ones_like(f) if hz is None else np.clip((hz + SR / n - f) / (SR / n), 0, 1)
        m = (hi - lo)[:, None]
        y = istft(Z * m, SR, nperseg=n)[1].T[:len(x)]
        out.append(np.pad(y, ((0, len(x) - len(y)), (0, 0))).astype(np.float32))
        lo = hi
    return np.stack(out)


def simplex(k: int, step: float = STEP) -> np.ndarray:
    """Every weight vector of length k on a ``step`` grid with non-negative entries summing to 1."""
    n = int(round(1 / step))
    rows = [c for c in itertools.product(range(n + 1), repeat=k) if sum(c) == n]
    return np.array(rows, float) / n


def configs(k: int) -> list[tuple[str, np.ndarray]]:
    """Every combination tried for k candidates, as (name, weights of shape (k, NBANDS)). Per-band weights are not
    listed here (their search is per band, ``per_band``)."""
    out = [(f"single:{j}", np.outer(np.eye(k)[j], np.ones(NBANDS))) for j in range(k)]
    out += [("avg:" + ",".join(f"{x:.1f}" for x in w), np.outer(w, np.ones(NBANDS))) for w in simplex(k) if (w > 0).sum() > 1]
    for e in range(1, NBANDS):
        for a, b in itertools.permutations(range(k), 2):
            w = np.zeros((k, NBANDS))
            w[a, :e], w[b, e:] = 1, 1
            out.append((f"band{int(EDGES[e - 1])}:{a}<{b}", w))
    return out


def mean_tune(G: list[dict], w: np.ndarray) -> float:
    return float(np.mean([gram_sdr(g["rr"], g["b"], g["A"], w.reshape(-1)) for g in G]))


def per_band(G: list[dict], k: int) -> np.ndarray:
    """Per band, the 0.1-grid weights that minimise the mean normalised error of that band over the tune clips (bands
    barely overlap in frequency, so the full error is close to the sum of the bands'). Returns (k, NBANDS)."""
    S = simplex(k)
    W = np.zeros((k, NBANDS))
    idx = lambda j, b: j * NBANDS + b           # noqa: E731 -- component order: source-major, band-minor
    for b in range(NBANDS):
        cols = [idx(j, b) for j in range(k)]
        err = np.zeros(len(S))
        for g in G:
            bb, AA = g["b"][cols], g["A"][np.ix_(cols, cols)]
            err += (g["rb"][b] - 2 * S @ bb + np.einsum("ij,jk,ik->i", S, AA, S)) / (g["rr"] + 1e-9)
        W[:, b] = S[int(np.argmin(err))]
    return W


def choose(G: list[dict], k: int) -> dict:
    """The best combination on the tune clips' Gram statistics."""
    tried = [(mean_tune(G, w), name, w) for name, w in configs(k)]
    W = per_band(G, k)
    tried.append((mean_tune(G, W), "per-band", W))
    tried.sort(key=lambda t: -t[0])
    best = tried[0]
    return {"name": best[1], "weights": best[2].round(3).tolist(), "tune_mean_sdr": round(best[0], 3), "tried": len(tried),
            "top": [{"name": n, "tune_mean_sdr": round(m, 3)} for m, n, _ in tried[:10]]}


# --------------------------------------------------------------------------- the pod's cache
def base_model(src: str) -> str:
    """'casc:X', 'casc2:X', 'var-ov8:X' -> X; a plain model id is itself; combinations (avg, band, post) -> ''."""
    if ":" not in src:
        return src
    kind, rest = src.split(":", 1)
    return rest if kind in ("casc", "casc2") or kind.startswith("var-") else ""


def candidates(res: dict, cat: dict, eligible, k: str, tune: list[str]) -> list[str]:
    """Eligible sources with stem ``k`` on every clip that has a true ``k``, best first by mean SDR on the tune half."""
    have = [c for c in res["split"] if any(k in v.get(c, {}) for v in res["sdr"].values())]
    tun = [c for c in tune if c in have]
    out = []
    for src, per in res["sdr"].items():
        m = base_model(src)
        if m in cat and eligible(cat[m]) and all(k in per.get(c, {}) for c in have) and tun:
            out.append((float(np.mean([per[c][k][0] for c in tun])), src))
    return [s for _, s in sorted(out, reverse=True)]


def _src_dir(work: Path, src: str, cid: str) -> Path:
    return work / "o" / re.sub(r"[^\w.-]", "_", src) / cid


def _load(work: Path, src: str, cid: str, stem: str) -> np.ndarray:
    if src == "truth":
        return np.load(work / "clips" / cid / f"{stem}.npy").astype(np.float32)
    return np.load(_src_dir(work, src, cid) / f"{stem}.npy").astype(np.float32)


def gram_job(work: str, cid: str, cands: dict) -> dict:
    """Per stem: rr, b, A over the band parts of the candidates, rb (truth energy per band) for one clip."""
    work = Path(work)
    out = {}
    for k, srcs in cands.items():
        r = _load(work, "truth", cid, k).astype(np.float64)
        if not r.any():
            continue
        C = np.concatenate([bands(_load(work, s, cid, k)) for s in srcs]).reshape(len(srcs) * NBANDS, -1).astype(np.float64)
        rb = bands(r.astype(np.float32)).reshape(NBANDS, -1).astype(np.float64)
        rf = r.reshape(-1)
        out[k] = {"rr": float(rf @ rf), "b": (C @ rf).tolist(), "A": (C @ C.T).tolist(),
                  "rb": [float(x @ x) for x in rb]}
    return out


def clip_job(work: str, cid: str, chosen: dict) -> dict:
    """The tuned stems of one clip and every clean-up level: SDR and SI-SDR per stem against the truth."""
    sys.path.insert(0, str(ROOT / "src"))
    from djai.lean import stems_local as L
    work = Path(work)
    X = _load(work, "truth", cid, "mix")
    est = {}
    for k, c in chosen.items():
        W = np.array(c["weights"])
        est[k] = sum(np.tensordot(W[j], bands(_load(work, s, cid, k)), axes=(0, 0)) for j, s in enumerate(c["sources"]))
    T = {k: _load(work, "truth", cid, k) for k in ("vocals", "drums", "bass", "other")}
    rows = {}
    for beta, atten in CLEAN:
        d = est["drums"]
        if beta is not None:
            d = L.tonal_cut(d, X - d - est["vocals"], SR, beta=beta, **TONAL)
        if atten is not None:
            d = L.deecho(d, SR, atten_db=atten, **DEECHO)
        stems = {"vocals": est["vocals"], "drums": d, "bass": est["bass"], "melody": X - est["vocals"] - d - est["bass"]}
        key = f"{beta}|{atten}"
        rows[key] = {s: [round(sdr(T[t], stems[s]), 3), round(si_sdr(T[t], stems[s]), 3)]
                     for s, t in (("vocals", "vocals"), ("drums", "drums"), ("bass", "bass"), ("melody", "other")) if T[t].any()}
    return rows


# --------------------------------------------------------------------------- the run
def run(work: Path, res: dict, cat: dict, eligible, workers: int = 4) -> dict:
    clips = {c["id"]: c for c in res["clips"] if c["kind"] in ("musdb", "ref")}
    split = {cid: s for cid, s in res["split"].items() if cid in clips}
    tune = [c for c in clips if split.get(c) == TUNE]
    held = [c for c in clips if split.get(c) == HELD_OUT]
    cands = {k: candidates(res, cat, eligible, k, tune)[:K] for k in STEMS}
    if not all(cands.values()):
        raise SystemExit(f"no eligible candidate for {[k for k, v in cands.items() if not v]}")
    with ProcessPoolExecutor(workers) as pool:
        grams = dict(zip(clips, pool.map(gram_job, [str(work)] * len(clips), clips, [cands] * len(clips))))
    chosen = {}
    for k in STEMS:
        G = [{**{x: np.array(v) if x in ("b", "A", "rb") else v for x, v in grams[c][k].items()}} for c in tune if k in grams[c]]
        c = choose(G, len(cands[k]))
        chosen[k] = {**c, "sources": cands[k]}
    with ProcessPoolExecutor(workers) as pool:
        per_clip = dict(zip(clips, pool.map(clip_job, [str(work)] * len(clips), clips, [chosen] * len(clips))))
    # self-check: the signal SDR with clean-up off equals the Gram SDR of the chosen weights
    check = []
    for cid in clips:
        for k in STEMS:
            if k in grams[cid] and k in per_clip[cid]["None|None"]:
                g = grams[cid][k]
                w = np.array(chosen[k]["weights"]).reshape(-1)
                check.append(abs(gram_sdr(g["rr"], np.array(g["b"]), np.array(g["A"]), w) - per_clip[cid]["None|None"][k][0]))
    score = {key: float(np.mean([np.mean([per_clip[c][key][s][0] for s in ("drums", "melody") if s in per_clip[c][key]])
                                 for c in tune])) for key, _ in [(f"{b}|{a}", 0) for b, a in CLEAN]}
    best_clean = max(score, key=score.get)
    rows = []
    for cid in held:
        c = clips[cid]
        for s, (v, vs) in per_clip[cid][best_clean].items():
            base = {"model": "tuned", "clip": cid, "track": c.get("track", cid), "genre": c.get("genre", ""),
                    "set": {"ref": "licence-safe"}.get(c["kind"], c["kind"]), "stem": s, "split": HELD_OUT}
            rows += [{**base, "metric": "sdr", "value": v}, {**base, "metric": "si_sdr", "value": vs}]
    held_mean = {s: round(float(np.mean([r["value"] for r in rows if r["stem"] == s and r["metric"] == "sdr"])), 3)
                 for s in ("vocals", "drums", "bass", "melody") if any(r["stem"] == s for r in rows)}
    return {"split": split, "n_tune": len(tune), "n_held_out": len(held), "candidates": cands, "chosen": chosen,
            "cleanup": {"chosen": best_clean, "tune_mean_drums_melody_sdr": {k: round(v, 3) for k, v in score.items()},
                        "grid": [f"tonal beta {b}, deecho {a} dB" for b, a in CLEAN]},
            "held_out_mean_sdr": held_mean, "selfcheck_max_abs_db": round(max(check), 4) if check else None,
            "rows": rows, "grams": grams}


def markdown(t: dict) -> str:
    out = ["# Tuned configuration (DJAI-297)", "",
           f"Chosen on the tune half ({t['n_tune']} clips); reported on the held-out half ({t['n_held_out']} clips) only. "
           "Candidates: sources whose weights' licence allows a commercial product. SDR in dB (MDX global).", "",
           "| Stem | Chosen | Sources (best first on the tune half) | Tune mean SDR | Held-out mean SDR |", "|---|---|---|---|---|"]
    for k, c in t["chosen"].items():
        out.append(f"| {k} | {c['name']} | {', '.join(c['sources'])} | {c['tune_mean_sdr']} | {t['held_out_mean_sdr'].get(k, '')} |")
    out += [f"| melody | remainder, clean-up {t['cleanup']['chosen']} | mix - vocals - drums - bass | "
            f"{t['cleanup']['tune_mean_drums_melody_sdr'][t['cleanup']['chosen']]} (drums+melody mean) | {t['held_out_mean_sdr'].get('melody', '')} |",
            "", f"Self-check, Gram SDR vs signal SDR: largest difference {t['selfcheck_max_abs_db']} dB.", ""]
    return "\n".join(out) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("work", type=Path)
    ap.add_argument("results", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--workers", type=int, default=max(1, min(8, (os.cpu_count() or 2) - 1)))
    a = ap.parse_args(argv)
    sys.path.insert(0, str(ROOT / "tools" / "stemlab"))
    import pod
    res = json.loads(a.results.read_text(encoding="utf-8"))
    cat = {m["id"]: m for m in json.loads((ROOT / "tools/stemlab/models.json").read_text(encoding="utf-8"))["models"]}
    t = run(a.work, res, cat, pod.eligible, a.workers)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    Path(f"{a.out}_rows.jsonl").write_text("".join(json.dumps(r) + "\n" for r in t.pop("rows")), encoding="utf-8")
    Path(f"{a.out}_gram.json").write_text(json.dumps(t.pop("grams")), encoding="utf-8")
    Path(f"{a.out}.json").write_text(json.dumps(t, indent=1), encoding="utf-8")
    Path(f"{a.out}.md").write_text(markdown(t), encoding="utf-8")
    print(markdown(t))
    return 0


if __name__ == "__main__":
    sys.exit(main())
