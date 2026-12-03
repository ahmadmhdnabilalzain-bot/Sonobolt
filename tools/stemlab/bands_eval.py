"""Band rules on a directory of stems: per-stem SDR, band-wise SDR, leaks, removed-energy audit, with and without each rule.

    python tools/stemlab/bands_eval.py EST_DIR TRUTH_DIR [--out report.json] [--seconds 30]

``EST_DIR/<track>/{drums,bass,vocals,melody}.wav`` is one system's stems (R0 cascade, R0c, a Sonobolt checkpoint's;
``own3_eval``'s directory contract), ``TRUTH_DIR/<track>/{drums,bass,vocals,melody}.wav`` the true stems (mix = their sum;
a stem the track lacks may be left out). CPU only, no model, no network, no spend: the rules are applied offline in seconds.
Design, acceptance rule and limits: docs/stems/BANDPASS-STUDY.md section 6 (implemented, not run on real stems yet).

Arms (all from the same saved stems): ``base``; each static rule alone; B1 at 1000 / 1200 / 1500 Hz; V1 at 60 / 80 / 100 Hz; M1 at 50 / 80 / 100 / 150 Hz; every edge at 12 vs
24 dB/oct (``-s1``); ``all`` (static); ``adaptive`` (static + D2, B2, V3).

Per track and arm: SDR (dB, plain, as ``own3_eval.sdr``) for drums, bass, vocals, melody, rhythm; SDR on five bands
(<60, 60-250, 250-2k, 2-8k, >8k Hz, zero-phase Butterworth band-pass of both reference and estimate); zero-lag projection
leak of each other true stem into the estimate, 10 log10(|P_j e|^2 / |P_i e|^2) with P the scalar projection onto the true
stem (a simplified BSS-eval SIR: level only, no filtering); the bass stem's energy above 3 kHz in dB relative to the stem
(the owner's anchor) and the true bass stem's own fraction there; the rule's removed energy in dB relative to its stem and
the fraction of the TRUE stem's energy the same edge would delete (``edge(truth)``): above ~0.1 % the rule cuts real content.
The melody-in-rhythm leak from ``ears.stemcheck_full`` is added when that module loads. Acceptance (section 6, step 3) is
computed per rule from paired per-track differences against ``base`` with a percentile bootstrap (2000 resamples, seed
20261203, as ``own3_eval``): see ``accept``. 15 tracks give a wide interval; a difference is called only when it excludes 0.
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfiltfilt

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent.parent / "src")]
from djai.lean import stems_bands as B   # noqa: E402

RATE = 44100
PARTS = B.STEMS
BANDS = ((0, 60), (60, 250), (250, 2000), (2000, 8000), (8000, 22050))
BOOT, SEED = 2000, 20261203
SDR_MAX_LOSS_DB, SDR_MAX_LOSS_TRACK_DB = 0.2, 1.0          # acceptance, section 6 step 3
LEAK_MIN_FALL_DB, REMOVED_TRUE_MAX = 1.0, 1e-3
MELODY_LEAK_MAX_WORSE_DB = 2.0
DISCARD_MAX, DISCARD_FLAG = 0.005, 0.02          # discarded share of the vocal energy: mean limit, per-track flag (coordinator, 3 Dec)


def sdr(ref: np.ndarray, est: np.ndarray) -> float:
    ref, est = np.asarray(ref, np.float64), np.asarray(est, np.float64)
    return float(10 * np.log10(((ref ** 2).sum() + 1e-12) / (((ref - est) ** 2).sum() + 1e-12)))


def band(x: np.ndarray, lo: float, hi: float, rate: int = RATE) -> np.ndarray:
    x = np.asarray(x, np.float64)
    if lo > 0:
        x = sosfiltfilt(butter(2, lo, "high", fs=rate, output="sos"), x, axis=0)
    if hi < rate / 2:
        x = sosfiltfilt(butter(2, hi, "low", fs=rate, output="sos"), x, axis=0)
    return x


def project_leak(est: np.ndarray, truth: dict, own: str) -> dict:
    """10 log10(|P_j e|^2 / |P_own e|^2) for each other true stem j (lower is cleaner)."""
    def pj(t):
        t = np.asarray(t, np.float64)
        return float((est * t).sum() / ((t * t).sum() + 1e-12)) ** 2 * float((t * t).sum())
    base = pj(truth[own]) + 1e-12
    return {j: float(10 * np.log10((pj(t) + 1e-12) / base)) for j, t in truth.items() if j != own}


def hf_db(x: np.ndarray, hz: float = B.BASS_CEILING_HZ, rate: int = RATE) -> float:
    """Energy above ``hz`` relative to the whole signal, dB."""
    hp = band(x, hz, rate / 2, rate)
    return float(10 * np.log10(((hp ** 2).sum() + 1e-20) / ((np.asarray(x, np.float64) ** 2).sum() + 1e-20)))


def arms() -> dict:
    out = {"base": ((), ())}
    for rid in B.STATIC:
        out[rid] = ((rid,), ())
    for fc in (1000.0, 1200.0, 1500.0):
        out[f"B1-fc{int(fc)}"] = ((replace(B.B1, fc=fc),), ())
    for fc in (60.0, 80.0, 100.0):      # the owner's corners and gentler/steeper neighbours, to see what the vocal discard costs
        out[f"V1-fc{int(fc)}"] = ((replace(B.V1, fc=fc),), ())
    for fc in (50.0, 80.0, 100.0, 150.0):
        out[f"M1-fc{int(fc)}"] = ((replace(B.M1, fc=fc),), ())
    for rid in B.STATIC:
        out[f"{rid}-s1"] = ((replace(B.RULES[rid], order=1),), ())
    out["all"] = (B.STATIC, ())
    out["adaptive"] = (B.STATIC, B.ADAPTIVE)
    return out


def load_track(root: Path, track: str, seconds: float | None) -> dict:
    d = {}
    for k in PARTS:
        p = root / track / f"{k}.wav"
        if p.exists():
            x, sr = sf.read(str(p), dtype="float64", always_2d=True)
            if sr != RATE:
                raise SystemExit(f"{p}: {sr} Hz, expected {RATE}")
            d[k] = x[: int(seconds * RATE)] if seconds else x
    return d


def melody_leak(mix, st) -> dict | None:
    try:
        from djai.lean.ears.stemcheck_full import check_full
        lk = check_full(mix, {"drums": st["drums"] + st["bass"], "vocals": st["vocals"], "melody": st["melody"]})["leak"]["melody_in_drums"]
        return {k: lk.get(k) for k in ("re_stem_db", "loop_safe_db")}
    except Exception as exc:      # the ears module or its tables may be absent: the metric is then simply not reported
        return {"error": f"{type(exc).__name__}: {exc}"}


def evaluate_track(est: dict, truth: dict, arm: tuple, with_leak: bool = True) -> dict:
    rules, adaptive = arm
    n = min(min(len(v) for v in est.values()), min(len(v) for v in truth.values()))
    est = {k: v[:n] for k, v in est.items()}
    truth = {k: v[:n] for k, v in truth.items()}
    mix = sum(truth.values())
    new, rep = B.apply_rules(est, RATE, rules, adaptive) if (rules or adaptive) else (dict(est), {"rules": {}, "sum_error": 0.0})
    new = {k: np.asarray(new[k], np.float64) for k in PARTS if k in new}
    row = {"sdr": {k: sdr(truth[k], new[k]) for k in PARTS if k in truth and k in new}}
    if "drums" in truth and "bass" in truth:
        row["sdr"]["rhythm"] = sdr(truth["drums"] + truth["bass"], new["drums"] + new["bass"])
    row["band_sdr"] = {f"{lo}-{hi}": {k: sdr(band(truth[k], lo, hi), band(new[k], lo, hi)) for k in PARTS if k in truth}
                       for lo, hi in BANDS}
    row["leak_db"] = {k: project_leak(new[k], truth, k) for k in PARTS if k in truth}
    if "bass" in new:
        row["bass_hf_db"] = hf_db(new["bass"])
        row["bass_hf_db_truth"] = hf_db(truth["bass"]) if "bass" in truth else None
    disc = rep.get("discarded")
    row["sum_error"] = float(np.abs(sum(new.values()) + (0.0 if disc is None else disc) - sum(est.values())).max() / (np.abs(mix).max() + 1e-12))
    row["discarded"] = None if disc is None else {
        "vocal_fraction": float((disc ** 2).sum() / ((np.asarray(est["vocals"], np.float64) ** 2).sum() + 1e-20)),
        "mix_fraction": float((disc ** 2).sum() / ((mix ** 2).sum() + 1e-20))}
    row["removed"] = {}
    for rid, r in rep["rules"].items():
        src = r["from"]
        rule = next((x for x in (B.RULES.get(rid), *(x for x in rules if not isinstance(x, str))) if x is not None and x.id == rid), None)
        frac = None
        if rule is not None and src in truth:
            _, rem = B.edge(truth[src], RATE, rule.kind, r.get("fc", rule.fc), rule.order)
            frac = float((rem ** 2).sum() / ((truth[src] ** 2).sum() + 1e-20))
        row["removed"][rid] = {"to": r["to"], "db_re_stem": r["removed_db_re_stem"], "true_stem_fraction": frac}
    if with_leak:
        row["melody_in_rhythm"] = melody_leak(mix, new)
    return row


def bootstrap(diffs, boot: int = BOOT, seed: int = SEED) -> dict:
    d = np.asarray([x for x in diffs if x is not None], float)
    if len(d) == 0:
        return {"n": 0, "mean": None, "lo": None, "hi": None}
    rng = np.random.default_rng(seed)
    m = np.sort(d[rng.integers(0, len(d), (boot, len(d)))].mean(1))
    return {"n": int(len(d)), "mean": float(d.mean()), "lo": float(m[int(0.025 * boot)]), "hi": float(m[int(0.975 * boot) - 1])}


TARGET = {"D1": ("leak_db", "drums"), "V1": ("leak_db", "vocals"), "M1": ("leak_db", "melody"), "B1": ("bass_hf_db", None)}
# V1-fc60 etc. share their id's target; M1's removed part goes to bass, so its cost shows in the bass SDR and leak rows


def accept(rows: dict, arm: str, base: str = "base") -> dict:
    """Section 6 step 3 for one arm against ``base`` (``rows[arm][track]`` as ``evaluate_track``): every stem's mean paired
    SDR change >= -0.2 dB and no track worse than -1.0 dB; the melody-in-rhythm leak not worse by more than 2 dB; the
    rule's removed true-stem fraction < 0.1 % on average; sum error <= 1e-6. The targeted leak must fall (bass: the bass
    energy above 3 kHz; else the summed leak of the other stems into the stem the rule cleans) with its bootstrap upper bound
    below 0, or by >= 1 dB on at least 10 of 15 tracks. Returns the booleans and the numbers; ``accepted`` needs all of them."""
    tracks = sorted(set(rows[arm]) & set(rows[base]))
    out = {"tracks": len(tracks), "sdr": {}, "ok": {}}
    for k in (*PARTS, "rhythm"):
        d = [rows[arm][t]["sdr"][k] - rows[base][t]["sdr"][k] for t in tracks if k in rows[arm][t]["sdr"] and k in rows[base][t]["sdr"]]
        out["sdr"][k] = bootstrap(d) | {"worst": min(d) if d else None}
    out["ok"]["sdr"] = all(v["mean"] is None or (v["mean"] >= -SDR_MAX_LOSS_DB and v["worst"] >= -SDR_MAX_LOSS_TRACK_DB) for v in out["sdr"].values())
    rid = arm.split("-")[0]
    if rid in TARGET:
        key, stem = TARGET[rid]
        def leak(r):
            return r["bass_hf_db"] if key == "bass_hf_db" else sum(r["leak_db"][stem].values())
        d = [leak(rows[arm][t]) - leak(rows[base][t]) for t in tracks if (stem is None or stem in rows[arm][t]["leak_db"])]
        b = bootstrap(d)
        out["target_leak_diff_db"] = b | {"tracks_falling_ge_1db": sum(x <= -LEAK_MIN_FALL_DB for x in d)}
        out["ok"]["target_leak_falls"] = b["n"] > 0 and (b["hi"] < 0 or out["target_leak_diff_db"]["tracks_falling_ge_1db"] >= 10)
    ml = [(rows[arm][t].get("melody_in_rhythm") or {}).get("re_stem_db") for t in tracks]
    mb = [(rows[base][t].get("melody_in_rhythm") or {}).get("re_stem_db") for t in tracks]
    dm = [a - b for a, b in zip(ml, mb) if a is not None and b is not None]
    out["melody_in_rhythm_re_stem_db"] = bootstrap(dm)
    out["ok"]["melody_leak"] = not dm or float(np.mean(dm)) <= MELODY_LEAK_MAX_WORSE_DB
    fr = [v["true_stem_fraction"] for t in tracks for v in rows[arm][t]["removed"].values() if v["true_stem_fraction"] is not None]
    out["removed_true_fraction_mean"] = float(np.mean(fr)) if fr else None
    out["ok"]["removes_no_real_content"] = not fr or float(np.mean(fr)) < REMOVED_TRUE_MAX
    out["ok"]["sum"] = all(rows[arm][t]["sum_error"] <= 1e-6 for t in tracks)
    dv = {t: (rows[arm][t].get("discarded") or {}).get("vocal_fraction") for t in tracks}
    dv = {t: v for t, v in dv.items() if v is not None}
    if dv:      # owner: vocals below 80 Hz are thrown away; acceptance < 0.5 % of the vocal energy on average, flag > 2 % per track
        out["discarded_vocal_fraction_mean"] = float(np.mean(list(dv.values())))
        out["discarded_vocal_flagged_over_2pct"] = sorted(t for t, v in dv.items() if v > DISCARD_FLAG)
        out["discarded_mix_fraction_mean"] = float(np.mean([rows[arm][t]["discarded"]["mix_fraction"] for t in dv]))
        out["ok"]["discard"] = out["discarded_vocal_fraction_mean"] < DISCARD_MAX
    out["accepted"] = all(out["ok"].values()) and arm != base
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("est_dir")
    ap.add_argument("truth_dir")
    ap.add_argument("--out", default="bands_eval.json")
    ap.add_argument("--seconds", type=float, default=30.0, help="analysis window from the start of each file (0: whole)")
    ap.add_argument("--tracks", help="comma list; default every track in both directories")
    ap.add_argument("--no-leak", action="store_true", help="skip the ears.stemcheck_full melody-in-rhythm leak")
    a = ap.parse_args(argv)
    est_root, truth_root = Path(a.est_dir), Path(a.truth_dir)
    names = a.tracks.split(",") if a.tracks else sorted(p.name for p in est_root.iterdir() if p.is_dir() and (truth_root / p.name).is_dir())
    rows = {arm: {} for arm in arms()}
    for tr in names:
        est, truth = load_track(est_root, tr, a.seconds or None), load_track(truth_root, tr, a.seconds or None)
        if not all(k in est for k in PARTS):
            print(f"{tr}: estimate lacks {sorted(set(PARTS) - set(est))}: skipped", file=sys.stderr)
            continue
        for arm, spec in arms().items():
            rows[arm][tr] = evaluate_track(est, truth, spec, not a.no_leak)
        print(f"{tr}: done", file=sys.stderr)
    report = {"arms": rows, "accept": {arm: accept(rows, arm) for arm in rows if arm != "base" and rows[arm]},
              "method": __doc__.split("\n\n")[0]}
    Path(a.out).write_text(json.dumps(report, indent=1), encoding="utf-8")
    for arm, r in report["accept"].items():
        print(f"{arm:12s} accepted={r['accepted']}  " + " ".join(f"{k}={v}" for k, v in r["ok"].items()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
