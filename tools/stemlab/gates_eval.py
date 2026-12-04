"""The separator selection benchmark (docs/stems/COMMERCIAL-SEPARATORS.md section 7): gate A with museval, gates B and
proxies C from ``djai.lean.stem_gates``, on the licence-safe clips of ``own3_eval`` and the split of ``stems_split``.

    python tools/stemlab/gates_eval.py calibrate --root DIR --out lines.json       # C pass lines, tune half, TRUE stems
    python tools/stemlab/gates_eval.py run --system r0 --lines lines.json --out out/ # held-out half
    python tools/stemlab/gates_eval.py rank out/gates_r0.json out/gates_r0c.json     # the automated order

Gate A (the owner's numbers, 4 Dec 2026), museval BSS-eval v4, per-frame median over 1 s windows:
  drums SDR > 6.5 dB and SIR > 12 dB; bass SDR > 5.5 dB; every stem SAR > 7 dB; any stem under 4.5 dB SDR is unusable.
Gate B: ``stem_gates.check_b`` on the separator's raw outputs. Proxies C: ``stem_gates.proxies_c``, judged against pass
lines calibrated on the true stems of the **tune** half (``calibrate``), fixed before any held-out number is read.
Acceptance is automated only: nothing here asks anyone to listen. SDR, SIR, SAR and the proxies are measurements on these
clips; they are not probabilities and not listening.

museval (MIT) is an evaluation-time dependency only (``pip install museval``; it pulls musdb and stempeg, and ffmpeg-python
for the latter), never imported by the product. Its SDR here is museval's own, not the repo's global SDR in own3_eval.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "qa"))
sys.path.insert(0, str(HERE.parent / "qa" / "stembench"))
sys.path.insert(0, str(HERE.parents[1] / "src"))
import own3_eval as O  # noqa: E402
from djai.lean import stem_gates as G  # noqa: E402

RATE = O.RATE
PARTS = O.PARTS
DRUMS_SDR_MIN, DRUMS_SIR_MIN = 6.5, 12.0
BASS_SDR_MIN = 5.5
SAR_MIN = 7.0
UNUSABLE_SDR = 4.5
BSS_WINDOW_S = 1.0


# ------------------------------------------------------------------ A: museval
def bss(truth: dict, est: dict, rate: int = RATE) -> dict:
    """{stem: {sdr, sir, sar}} (dB, median over 1 s frames, NaN frames ignored) for the stems that have truth and an
    estimate, scored jointly (each is the others' interference). Needs museval."""
    import museval.metrics as M
    keys = [k for k in PARTS if truth.get(k) is not None and est.get(k) is not None]
    if len(keys) < 2:
        return {k: {"sdr": None, "sir": None, "sar": None} for k in keys}
    n = min(min(len(truth[k]), len(est[k])) for k in keys)

    def st(x):
        x = np.asarray(x, dtype=np.float64)[:n]
        return x if x.ndim == 2 else np.stack([x, x], axis=1)
    ref = np.stack([st(truth[k]) for k in keys])
    hat = np.stack([st(est[k]) for k in keys])
    win = int(BSS_WINDOW_S * rate)
    sdr, _isr, sir, sar, _perm = M.bss_eval(ref, hat, window=win, hop=win)
    out = {}
    for i, k in enumerate(keys):
        out[k] = {m: (None if np.all(np.isnan(v[i])) else float(np.nanmedian(v[i]))) for m, v in (("sdr", sdr), ("sir", sir), ("sar", sar))}
    return out


def gate_a(scores: dict) -> dict:
    """Per stem: {pass, unusable, why}. A stem with no truth or no number is None (not scored)."""
    out = {}
    for k, s in scores.items():
        if not s or s.get("sdr") is None:
            out[k] = None
            continue
        why = []
        if s["sdr"] < UNUSABLE_SDR:
            why.append(f"SDR {s['sdr']:.2f} < {UNUSABLE_SDR} (unusable)")
        if k == "drums":
            if not s["sdr"] > DRUMS_SDR_MIN:
                why.append(f"SDR {s['sdr']:.2f} <= {DRUMS_SDR_MIN}")
            if s.get("sir") is None or not s["sir"] > DRUMS_SIR_MIN:
                why.append(f"SIR {s.get('sir')} <= {DRUMS_SIR_MIN}")
        if k == "bass" and not s["sdr"] > BASS_SDR_MIN:
            why.append(f"SDR {s['sdr']:.2f} <= {BASS_SDR_MIN}")
        if s.get("sar") is None or not s["sar"] > SAR_MIN:
            why.append(f"SAR {s.get('sar')} <= {SAR_MIN}")
        out[k] = {"pass": not why, "unusable": s["sdr"] < UNUSABLE_SDR, "why": why}
    return out


# ------------------------------------------------------------------ clips -> proxies
def raw_parts(est: dict) -> dict:
    return {k: np.asarray(est[k], dtype=np.float64) for k in PARTS if est.get(k) is not None}


def truth_parts(truth: dict) -> dict:
    return {k: np.asarray(truth[k], dtype=np.float64) for k in PARTS if truth.get(k) is not None}


def true_stem_proxies(clip: dict) -> dict:
    """The C proxies of the *true* stems of one clip, as if they were a separator's output (the calibration input)."""
    t = truth_parts(clip["truth"])
    return G.proxies_c(clip["mix"], t, RATE, reference=t)


def calibrate(clip_list: list[dict], quantile: float = G.LINE_QUANTILE) -> dict:
    vals = {k: [] for k in G.C_PROXY_KEYS}
    used = []
    for c in clip_list:
        if "error" in c:
            continue
        used.append(c["track"])
        p = true_stem_proxies(c)
        for k, key in G.C_PROXY_KEYS.items():
            vals[k].append((p.get(k) or {}).get(key))
    return {"lines": G.calibrate_lines(vals, quantile), "tracks": used, "half": "tune", "rate": RATE,
            "method": "per-proxy line = the quantile of the proxy on the TRUE stems of these tune-half tracks; a separated stem "
                      "passes when its value is not higher. Fixed before any held-out number."}


# ------------------------------------------------------------------ run
def evaluate(system, clip_list: list[dict], name: str, lines: dict | None = None, with_bss: bool = True) -> dict:
    tracks, skipped = {}, []
    for c in clip_list:
        if "error" in c:
            skipped.append({"track": c["track"], "why": c["error"]})
            continue
        est = raw_parts(system(c["mix"], c["track"]))
        row = {"B": G.check_b(c["mix"], est, RATE), "C": G.proxies_c(c["mix"], est, RATE, reference=truth_parts(c["truth"]))}
        row["C_pass"] = G.passes_c(row["C"], lines or {})
        if with_bss:
            row["bss"] = bss(truth_parts(c["truth"]), est)
            row["A"] = gate_a(row["bss"])
        tracks[c["track"]] = row
    return {"system": name, "tracks": tracks, "skipped": skipped, "lines_used": bool(lines),
            "method": "museval v4 per-frame median (1 s) on one 30 s window per held-out track; B and C on raw outputs; "
                      "measurements on these tracks only, not listening"}


def summary(doc: dict) -> dict:
    """The numbers `rank` reads: gate A clips passed, mean drum SIR, B passes, C passes."""
    a_pass = a_n = b_pass = b_n = c_pass = c_n = 0
    sirs, sdrs = [], []
    for row in doc["tracks"].values():
        stems = [v for v in (row.get("A") or {}).values() if v is not None]
        if stems:
            a_n += 1
            a_pass += all(v["pass"] for v in stems)
        d = (row.get("bss") or {}).get("drums")
        if d and d.get("sir") is not None:
            sirs.append(d["sir"])
            sdrs.append(d["sdr"])
        for g in (row["B"]["sum"]["pass"], (row["B"]["vocal_in_drums"] or {}).get("pass"), (row["B"]["kick_808"] or {}).get("pass")):
            if g is not None:
                b_n += 1
                b_pass += bool(g)
        for g in row["C_pass"].values():
            if g is not None:
                c_n += 1
                c_pass += bool(g)
    return {"system": doc["system"], "clips": len(doc["tracks"]), "A_clips_passed": a_pass, "A_clips_scored": a_n,
            "drum_sir_mean": float(np.mean(sirs)) if sirs else None, "drum_sdr_mean": float(np.mean(sdrs)) if sdrs else None,
            "B_passed": b_pass, "B_scored": b_n, "C_passed": c_pass, "C_scored": c_n}


def rank(docs: list[dict]) -> list[dict]:
    """The automated order (section 7.6): gate A clips passed, then mean drum SIR, then B passes, then C passes. Cost per
    song, the last tie-break there, is not measured here. A system with no drum SIR sorts last."""
    rows = [summary(d) for d in docs]
    rows.sort(key=lambda r: (-r["A_clips_passed"], -(r["drum_sir_mean"] if r["drum_sir_mean"] is not None else -1e9), -r["B_passed"], -r["C_passed"]))
    for i, r in enumerate(rows, 1):
        r["rank"] = i
    return rows


def markdown(rows: list[dict]) -> str:
    f = lambda x: "n/a" if x is None else f"{x:.2f}"  # noqa: E731
    out = ["| rank | system | A clips passed | drum SIR (dB) | drum SDR (dB) | B passed | C passed |", "|---|---|---|---|---|---|---|"]
    for r in rows:
        out.append(f"| {r['rank']} | {r['system']} | {r['A_clips_passed']}/{r['A_clips_scored']} | {f(r['drum_sir_mean'])} | "
                   f"{f(r['drum_sdr_mean'])} | {r['B_passed']}/{r['B_scored']} | {r['C_passed']}/{r['C_scored']} |")
    return "\n".join(out) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=["calibrate", "run", "rank"])
    ap.add_argument("paths", nargs="*", type=Path, help="rank: the gates_*.json files")
    ap.add_argument("--system", default="r0")
    ap.add_argument("--root", default=None, help="licence-safe folder (default $DJAI_LICENCE_SAFE)")
    ap.add_argument("--lines", type=Path, default=None, help="run: the lines.json that `calibrate` wrote")
    ap.add_argument("--out", type=Path, default=Path("gates-out"))
    ap.add_argument("--no-bss", action="store_true")
    ap.add_argument("--min-tracks", type=int, default=O.MIN_TRACKS)
    a = ap.parse_args(argv)
    if a.cmd == "rank":
        rows = rank([json.loads(p.read_text()) for p in a.paths])
        print(markdown(rows))
        return 0
    import licence_safe as LS
    root = LS.root_dir(a.root)
    if a.cmd == "calibrate":
        doc = calibrate(O.clips(root, O.ids_of("tune")))
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(json.dumps(doc, indent=1))
        print(json.dumps(doc["lines"], indent=1))
        return 0 if len(doc["tracks"]) >= 5 else 1
    lines = json.loads(a.lines.read_text())["lines"] if a.lines else None
    doc = evaluate(O.make_system(a.system), O.clips(root, O.held_out_ids()), Path(a.system).name if Path(a.system).exists() else a.system,
                   lines, not a.no_bss)
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / f"gates_{doc['system']}.json").write_text(json.dumps(doc, indent=1))
    print(markdown(rank([doc])))
    return 0 if len(doc["tracks"]) >= a.min_tracks else 1


if __name__ == "__main__":
    sys.exit(main())
