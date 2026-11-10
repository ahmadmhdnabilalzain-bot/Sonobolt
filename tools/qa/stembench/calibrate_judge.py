"""Calibrate the full-range stem judge's chance level on the licence-safe set (plan: docs/stems/JUDGE-CALIBRATION.md).

    python tools/qa/stembench/calibrate_judge.py train ROOT OUT_DIR           # every grid point, train tracks
    python tools/qa/stembench/calibrate_judge.py train300 ROOT OUT_DIR        # second grid: the shift_max 300 points only
    python tools/qa/stembench/calibrate_judge.py select OUT_DIR               # apply the pre-registered rule
    python tools/qa/stembench/calibrate_judge.py bass_rule OUT_DIR            # the pre-registered bass-pair rule
    python tools/qa/stembench/calibrate_judge.py test ROOT OUT_DIR            # frozen parameters, test tracks, read counted
    python tools/qa/stembench/calibrate_judge.py finalize OUT_DIR             # write stemcheck_calibration.json

ROOT is the licence-safe folder (see licence_safe.py); a MUSDB, DSD100, MedleyDB or MoisesDB path is refused (DJAI-212).
Reads audio in place; writes JSON numbers only (no audio). One process per CPU.
"""
from __future__ import annotations

import itertools
import json
import os
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfiltfilt

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench as B  # noqa: E402
import licence_safe as LS  # noqa: E402

from djai.lean.ears import stemcheck_full as F  # noqa: E402

RATE, CLIP_S, WINDOWS_PER_TRACK = 44100, 30, 3
INJECT = {  # name: (source, destination, level dB re destination, kind)
    "vocals_drums": ("vocals", "drums", -32.0, "plain"),
    "melody_drums": ("melody", "drums", -32.0, "plain"),
    "sub_bass_drums": ("bass", "drums", -32.0, "sub"),
    "side_vocals_drums": ("vocals", "drums", -32.0, "side"),
    "vocals_melody": ("vocals", "melody", -24.0, "plain"),
}
COPIES = {f"{kind}{k}": (kind, k) for kind in ("random", "pool") for k in (4, 6, 9)}
# the public delay pool the judge used up to 2aaad998, which copies at its delays defeated
FORMER_POOL = tuple(int(x) for x in np.unique(np.round(np.geomspace(5, 300, 64))))


def grid() -> list[dict]:
    pts = []
    for ch in [f"q{q}" for q in (50, 60, 70, 75, 80, 90, 95)] + ["max"]:
        for sm, n, agg, mg in itertools.product((60, 150, 300), (16, 32), ("sum", "clip"), (2, 4)):
            pts.append({"chance": ch, "shift_max": sm, "count": n, "agg": agg, "min_group_s": mg})
    for agg, mg in itertools.product(("sum", "clip"), (2, 4)):
        pts.append({"chance": "analytic", "shift_max": 300, "count": 16, "agg": agg, "min_group_s": mg})
    return pts


def grid300() -> list[dict]:
    """The second grid (JUDGE-CALIBRATION.md, stage C): the points the amended rule lets compete (``shift_max`` 300),
    which include the loop-safe analytic points. About a third of the full grid's cost (fewer distinct delays)."""
    return [p for p in grid() if p["shift_max"] == 300]


def key(p: dict) -> str:
    return "{chance}|{shift_max}|{count}|{agg}|{min_group_s}".format(**p)


def tracks(root: Path, split: str) -> list[dict]:
    return [t for t in LS.load_index() if t["split"] == split]


def load_clips(root: Path, entry: dict) -> list[dict]:
    """Up to three non-overlapping 30 s windows of a track (``licence_safe.windows``); only the roles it has."""
    return LS.clips(entry, root, WINDOWS_PER_TRACK, CLIP_S)


def _sums_all(X, raw, dst, src, shifts):
    """Per channel: unshifted sums and sums for every delay in ``shifts`` (dict delay -> sums)."""
    R = X[src]["M"][:F._EDGES[-1]]
    PR = np.abs(R) ** 2
    floor = np.percentile(PR, 99.9) * 1e-5
    out = {}
    for ch in ("L", "R", "S"):
        A = X[dst][ch][:F._EDGES[-1]]
        PA = np.abs(A) ** 2
        out[ch] = (F.sums(A, PA, R, PR, floor),
                   {s: F.sums(A, PA, np.roll(R, s, axis=1), np.roll(PR, s, axis=1), floor) for s in shifts})
    return out


def read_all(st: dict, pairs: list[tuple[str, str]], pts: list[dict]) -> dict:
    """Readings (dB) of ``pairs`` under every parameter point, with production's per-audio delays."""
    raw = {k: v.astype(np.float32) for k, v in st.items()}
    X = {k: F._channels(v) for k, v in raw.items()}
    res = {}
    for dst, src in pairs:
        denom = float(np.mean([np.sum(np.abs(X[dst][c]) ** 2) for c in ("L", "R")])) + 1e-20
        seed = F.audio_seed(raw[dst], raw[src])
        need = sorted({s for p in pts for s in F.draw_shifts(seed, p)})
        S = _sums_all(X, raw, dst, src, need)
        for p in pts:
            sh = F.draw_shifts(seed, p)
            by = {ch: F.reading(s0, [d[s] for s in sh], p) for ch, (s0, d) in S.items()}
            low = 0 if F.is_bass_pair(f"{src}_in_{dst}") else F.LOW_HZ
            res.setdefault(key(p), {})[f"{src}_in_{dst}"] = round(float(F.level(by, denom, p, low)["re_stem_db"]), 2)
    return res


def _sub(x):
    return sosfiltfilt(butter(4, 60.0, "low", fs=RATE, output="sos"), x, axis=0).astype(np.float32)


def injected(st: dict, name: str) -> dict | None:
    src, dst, lvl, kind = INJECT[name]
    if src not in st or dst not in st:                       # a track without vocals or bass has no such injection
        return None
    out = dict(st)
    if kind == "plain":
        return B.inject(st, src, dst, lvl)
    if kind == "sub":
        sub = _sub(st[src])
        if np.mean(sub ** 2) < 0.01 * np.mean(st[src] ** 2):
            return None
        leak = sub * B.level_gain(sub, st[dst], lvl)
    else:                                                    # side only: anti-phase in L and R
        m = st[src].mean(axis=1)
        x = np.column_stack((m, -m))
        leak = x * B.level_gain(x, st[dst], lvl)
    out[src], out[dst] = st[src] - leak, st[dst] + leak
    return {k: v.astype(np.float32) for k, v in out.items()}


def tempo(st: dict) -> float:
    import librosa
    y = sum(st.values()).mean(axis=1)[::2]
    return float(np.atleast_1d(librosa.beat.beat_track(y=y, sr=RATE // 2)[0])[0])


def run_clip(args) -> dict:
    root, split, name, idx, pts, copies = args
    entry = next(t for t in LS.load_index() if t["id"] == name)
    found = load_clips(root, entry)
    if idx >= len(found):
        return None
    st = found[idx]
    mixp = float(np.mean(sum(st.values()) ** 2)) + 1e-20
    out = {"track": name, "window": idx, "genre": entry["genre"], "tempo": tempo(st),
           "level_re_mix_db": {k: round(float(10 * np.log10(np.mean(v ** 2) / mixp + 1e-20)), 1) for k, v in st.items()}}
    pairs = [(d, s) for d in st for s in st if s != d]
    out["clean"] = read_all(st, pairs, pts)
    out["inject"] = {}
    for nm, (src, dst, lvl, _) in INJECT.items():
        inj = injected(st, nm)
        out["inject"][nm] = None if inj is None else read_all(inj, [(dst, src)], pts)
    if copies and "vocals" in st:
        base = B.inject(st, "vocals", "drums", -32.0)
        a = B.level_gain(st["vocals"], st["drums"], -32.0)
        rng = np.random.default_rng(F.audio_seed(st["vocals"]) % (2 ** 32))
        out["copies"] = {}
        top = max(p["shift_max"] for p in pts)
        for name_, (kind, k) in copies.items():   # random guesses inside the range, or the former public pool
            cand = np.arange(5, top + 1) if kind == "random" else np.array([x for x in FORMER_POOL if x <= top])
            d = rng.choice(cand, k, replace=False)
            c = sum(np.roll(st["vocals"] * a, int(s) * F.HOP, axis=0) for s in d)
            att = {**base, "drums": (base["drums"] + c).astype(np.float32)}
            out["copies"][name_] = {kk: v["vocals_in_drums"] for kk, v in read_all(att, [("drums", "vocals")], pts).items()}
    print(f"{split} {name} window {idx}", flush=True)
    return out


def _limit(dst):
    return F._limits_db(dst)[0]


def summarise(clips: list[dict], k: str, scored_only: bool = False) -> dict:
    """Clean false-leak rates, detection and bias per injection type, for parameter point ``k``. ``scored_only`` leaves
    out the bass pairs and the sub-bass injection, which the judge reports and does not score."""
    fl = {"drums": [0, 0], "others": [0, 0]}
    for c in clips:
        for p, v in c["clean"][k].items():
            src, dst = p.split("_in_")
            if c["level_re_mix_db"][src] < -40 or (scored_only and F.is_bass_pair(p)):
                continue
            cls = "drums" if dst == "drums" else "others"
            fl[cls][0] += v >= _limit(dst)
            fl[cls][1] += 1
    out = {"false_leak": {c: round(a / max(n, 1), 4) for c, (a, n) in fl.items()},
           "false_leak_all": round(sum(a for a, _ in fl.values()) / max(1, sum(n for _, n in fl.values())), 4),
           "pairs": sum(n for _, n in fl.values()), "inject": {}}
    for nm, (src, dst, lvl, _) in INJECT.items():
        if scored_only and nm == "sub_bass_drums":
            continue
        p = f"{src}_in_{dst}"
        b = [c["inject"][nm][k][p] - lvl for c in clips if c["inject"][nm] is not None and p in c["clean"][k]
             and c["clean"][k][p] <= lvl - 10]
        b = np.array(b)
        out["inject"][nm] = {"n": len(b), "detect": round(float(np.mean(b + lvl >= _limit(dst))), 4) if len(b) else None,
                             "bias_median": round(float(np.median(b)), 2) if len(b) else None,
                             "bias_sigma": round(float(1.4826 * np.median(np.abs(b - np.median(b)))), 2) if len(b) else None}
    return out


def meets(s: dict) -> bool:
    return (s["false_leak_all"] <= 0.05 and all(v <= 0.05 for v in s["false_leak"].values())
            and all(i["detect"] is not None and i["detect"] >= 0.95 and abs(i["bias_median"]) <= 2.0
                    for i in s["inject"].values()))


def worst_bias(s):
    return max(abs(i["bias_median"]) for i in s["inject"].values())


def detects(s, types):
    return all(s["inject"][t]["detect"] is not None and s["inject"][t]["detect"] >= 0.95 for t in types)


AMENDMENT = ("Made after the train results were seen and before the test tracks were read (docs/stems/JUDGE-CALIBRATION.md): "
             "bass pairs are not scored, so the reading that scores the other pairs is chosen on those pairs alone, by the same "
             "constraints (false leaks <= 5 %, detection >= 95 %, |median bias| <= 2 dB) over the six non-bass pairs and the four "
             "non-bass injection types; sub-bass is left out of the filter. Only grid points with shift_max 300 compete: delays "
             "must come from the whole 5 to 300 frame range, the fix after the security review of 2aaad998 (a narrow range is easy "
             "to aim copies at). The pre-registered pick stays as the loop_safe reading.")


def scored_pick(clips: list[dict]) -> tuple[str | None, int]:
    """The amendment's rule over the grid (train only): the chosen point and how many points qualified."""
    ran = clips[0]["clean"]
    qualified = {key(p): summarise(clips, key(p), scored_only=True) for p in grid() if p["shift_max"] == 300 and key(p) in ran}
    qualified = {k: s for k, s in qualified.items() if meets(s)}
    order = lambda k: (round(worst_bias(qualified[k]), 1), qualified[k]["false_leak_all"], int(k.split("|")[2]))  # noqa: E731
    return (min(qualified, key=order) if qualified else None), len(qualified)


def select(out_dir: Path) -> dict:
    name = "train300.json" if (out_dir / "train300.json").exists() and not (out_dir / "train.json").exists() else "train.json"
    clips = json.loads((out_dir / name).read_text())
    S = {key(p): summarise(clips, key(p)) for p in grid() if key(p) in clips[0]["clean"]}   # the points that were run
    ok = [k for k, s in S.items() if meets(s)]
    order = lambda k: (round(worst_bias(S[k]), 1), S[k]["false_leak_all"], int(k.split("|")[2]))  # noqa: E731
    res = {"met": bool(ok), "summary": S}
    if ok:
        res["chosen"] = {"single": min(ok, key=order)}
    else:
        # Detection >= 95 % is applied to the injection types where some grid point reaches it; a type no point
        # reaches cannot filter anything, and is reported as unmet.
        types = [t for t in INJECT if any(detects(v, [t]) for v in S.values())]
        res["detect_filter_types"] = types
        det = [k for k in S if detects(S[k], types)]
        res["chosen"] = {"loop_safe": min(det, key=order),
                         "tonal_safe": min(det, key=lambda k: (S[k]["false_leak_all"], round(worst_bias(S[k]), 1)))}
        res["preregistered_chosen"] = dict(res["chosen"])
        res["amendment"] = AMENDMENT
        amended, res["scored_candidates"] = scored_pick(clips)
        res["chosen"]["tonal_safe"] = amended or res["chosen"]["tonal_safe"]
    (out_dir / "selection.json").write_text(json.dumps(res, indent=1))
    if name == "train300.json":       # measured on the current code already: the chosen points' rows are train_chosen
        keep = set(res["chosen"].values())
        sub = [{**c, "clean": {k: v for k, v in c["clean"].items() if k in keep},
                "inject": {n: (None if v is None else {k: x for k, x in v.items() if k in keep}) for n, v in c["inject"].items()}}
               for c in clips]
        (out_dir / "train_chosen.json").write_text(json.dumps(sub))
    return res


def as_scored(res: list[dict], kt: str) -> list[dict]:
    """Adds what the judge scores to every clip: tonal-safe readings, bass pairs left out (reported, not scored)."""
    pick = lambda d: {p: x for p, x in d[kt].items() if not F.is_bass_pair(p)}  # noqa: E731
    for c in res:
        c["clean"]["as_scored"] = pick(c["clean"])
        for v in c["inject"].values():
            if v is not None:
                v["as_scored"] = pick(v)
        for v in (c.get("copies") or {}).values():
            v["as_scored"] = v[kt]
    return res


RULES = ("tonal_safe", "loop_safe", "agreement")
BANDS_BPM = ((0, 100), (100, 125), (125, 1000))


def _rule(rule: str, t: float, lp: float) -> float:
    return {"tonal_safe": t, "loop_safe": lp, "agreement": min(t, lp)}[rule]


def bass_rule(out_dir: Path) -> dict:
    """The pre-registered bass-pair rule (docs/stems/JUDGE-CALIBRATION.md addendum), on train only: false findings on
    the 6 bass pairs of clean stems <= 1 % overall and in each tempo band; among rules that meet it, the highest
    sub-bass detection; ties to tonal-safe, then agreement. None: bass pairs unscored."""
    clips = json.loads((out_dir / "train_chosen.json").read_text())
    sel = json.loads((out_dir / "selection.json").read_text())["chosen"]
    kt, kl = sel["tonal_safe"], sel["loop_safe"]
    out = {}
    for r in RULES:
        ff = {f"{lo}_{hi}": [0, 0] for lo, hi in BANDS_BPM}
        for c in clips:
            band = next(f"{lo}_{hi}" for lo, hi in BANDS_BPM if lo <= c["tempo"] < hi)
            for p, t in c["clean"][kt].items():
                src, dst = p.split("_in_")
                if "bass" not in (src, dst) or c["level_re_mix_db"][src] < -40:
                    continue
                ff[band][0] += _rule(r, t, c["clean"][kl][p]) >= _limit(dst)
                ff[band][1] += 1
        src, dst, lvl, _ = INJECT["sub_bass_drums"]
        p = f"{src}_in_{dst}"
        det = [_rule(r, c["inject"]["sub_bass_drums"][kt][p], c["inject"]["sub_bass_drums"][kl][p]) >= _limit(dst)
               for c in clips if c["inject"]["sub_bass_drums"] is not None
               and _rule(r, c["clean"][kt][p], c["clean"][kl][p]) <= lvl - 10]
        rates = {b: round(a / max(n, 1), 4) for b, (a, n) in ff.items()}
        allr = sum(a for a, _ in ff.values()) / max(1, sum(n for _, n in ff.values()))
        out[r] = {"false_finding": round(allr, 4), "by_tempo": rates, "pairs": sum(n for _, n in ff.values()),
                  "sub_bass_detect": round(float(np.mean(det)), 4) if det else None, "sub_bass_n": len(det),
                  "meets": allr <= 0.01 and all(v <= 0.01 for v in rates.values())}
    ok = [r for r in RULES if out[r]["meets"]]
    out["chosen"] = max(ok, key=lambda r: (out[r]["sub_bass_detect"] or 0, -RULES.index(r) if r != "loop_safe" else -9)) \
        if ok else "unscored"
    (out_dir / "bass_rule.json").write_text(json.dumps(out, indent=1))
    return out


CAL_JSON = Path(__file__).resolve().parents[3] / "src" / "djai" / "lean" / "ears" / "stemcheck_calibration.json"


def tolerance(out_dir: Path) -> dict:
    """Test tolerances from the train spread: an injected leak passes where its bias lies within the train median
    +- 2 sigma (sigma = 1.4826 x MAD), per reading and injection type, as the plan says."""
    clips = json.loads((out_dir / "train_chosen.json").read_text())
    sel = json.loads((out_dir / "selection.json").read_text())["chosen"]
    out = {}
    for name, k in sel.items():
        out[name] = {}
        for nm, (src, dst, lvl, _) in INJECT.items():
            p = f"{src}_in_{dst}"
            b = np.array([c["inject"][nm][k][p] - lvl for c in clips if c["inject"][nm] is not None
                          and c["clean"][k][p] <= lvl - 10])
            if len(b):
                m, sg = float(np.median(b)), 1.4826 * float(np.median(np.abs(b - np.median(b))))
                out[name][nm] = [round(m - 2 * sg, 2), round(m + 2 * sg, 2)]
    return out


def finalize(out_dir: Path) -> dict:
    """Writes ``stemcheck_calibration.json`` from the run directory: selection, train summaries, tolerances, bass rule,
    and the test report (with the number of times the test split was read)."""
    sel = json.loads((out_dir / "selection.json").read_text())
    clips = json.loads((out_dir / "train_chosen.json").read_text())
    idx = {t["id"]: t for t in LS.load_index()}
    info = {sp: {"tracks": sum(t["split"] == sp for t in idx.values()),
                 "with_vocals": sum(t["split"] == sp and t["has_vocals"] for t in idx.values())} for sp in ("train", "test")}
    doc = {"plan": "docs/stems/JUDGE-CALIBRATION.md",
           "data": "licence-safe set (CC0 / CC BY stems), tools/qa/stembench/licence_safe_index.json; "
                   f"train {info['train']['tracks']} tracks ({info['train']['with_vocals']} with vocals), up to 3 non-overlapping 30 s windows each",
           "musdb_status": "not used (research-only licence). The earlier MUSDB18-HQ numbers are in docs/stems/musdb-calibration-HISTORICAL.json",
           "target_met": sel["met"], "detect_filter_types": sel.get("detect_filter_types"), "chosen": sel["chosen"],
           "preregistered_chosen": sel.get("preregistered_chosen"), "amendment": sel.get("amendment"),
           "train": {n: summarise(clips, k) for n, k in sel["chosen"].items()},
           "train_clips": len(clips), "tolerance_db": tolerance(out_dir)}
    if (out_dir / "bass_rule.json").exists():
        doc["bass_rule_train"] = json.loads((out_dir / "bass_rule.json").read_text())
    if (out_dir / "test_report.json").exists():
        doc["test_data"] = (f"test split ({info['test']['tracks']} tracks, {info['test']['with_vocals']} with vocals), "
                            f"read {(out_dir / 'test_reads.txt').read_text().strip()} time(s)")
        doc["test"] = json.loads((out_dir / "test_report.json").read_text())
    CAL_JSON.write_text(json.dumps(doc, indent=1) + "\n", encoding="utf-8")
    return doc


def parse(k: str) -> dict:
    c, sm, n, agg, mg = k.split("|")
    return {"chance": c, "shift_max": int(sm), "count": int(n), "agg": agg, "min_group_s": float(mg) if "." in mg else int(mg)}


def main(argv=None) -> int:
    a = (argv or sys.argv[1:])
    mode = a[0]
    if mode == "bass_rule":
        r = bass_rule(Path(a[1]))
        print(json.dumps(r, indent=1))
        return 0
    if mode == "finalize":
        print(json.dumps(finalize(Path(a[1])), indent=1)[:3000])
        return 0
    if mode == "select":
        r = select(Path(a[1]))
        print(json.dumps({"met": r["met"], "chosen": r["chosen"],
                          "chosen_summary": {n: r["summary"][k] for n, k in r["chosen"].items()}}, indent=1))
        return 0
    root, out_dir = LS.root_dir(a[1]), Path(a[2])
    LS.refuse_restricted(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    if mode in ("train", "train300"):
        pts = grid() if mode == "train" else grid300()
        jobs = [(root, "train", t["id"], w, pts, None) for t in tracks(root, "train") for w in range(WINDOWS_PER_TRACK)]
    elif mode == "train_chosen":                  # the chosen points only, re-measured on train (second amendment)
        sel = json.loads((out_dir / "selection.json").read_text())["chosen"]
        jobs = [(root, "train", t["id"], w, [parse(k) for k in sel.values()], None)
                for t in tracks(root, "train") for w in range(WINDOWS_PER_TRACK)]
    elif mode == "test":
        reads = out_dir / "test_reads.txt"        # the test split is read once; every read is counted
        n = int(reads.read_text()) + 1 if reads.exists() else 1
        reads.write_text(str(n))
        print(f"test split read number {n}", flush=True)
        sel = json.loads((out_dir / "selection.json").read_text())["chosen"]
        jobs = [(root, "test", t["id"], w, [parse(k) for k in sel.values()], COPIES)
                for t in tracks(root, "test") for w in range(WINDOWS_PER_TRACK)]
    else:
        raise SystemExit(f"unknown mode {mode!r}: train, select, train_chosen, bass_rule, test or finalize")
    with Pool(min(os.cpu_count() or 1, 20)) as pool:
        res = [r for r in pool.map(run_clip, jobs, chunksize=1) if r is not None]
    (out_dir / f"{mode}.json").write_text(json.dumps(res))
    if mode == "test":
        sel = json.loads((out_dir / "selection.json").read_text())["chosen"]
        sel = {**sel, "as_scored": "as_scored"}
        res = as_scored(res, sel["tonal_safe"])
        rep = {}
        for n, k in sel.items():
            rep[n] = {"all": summarise(res, k)}
            for lo, hi in ((0, 100), (100, 125), (125, 1000)):
                sub = [c for c in res if lo <= c["tempo"] < hi]
                rep[n][f"tempo_{lo}_{hi}"] = {"clips": len(sub), **(summarise(sub, k) if sub else {})}
            wc = [x for x in res if x.get("copies")]
            rep[n]["copies_drop_db"] = {"clips": len(wc), **{
                c: {"median": round(float(np.median([x["inject"]["vocals_drums"][k]["vocals_in_drums"] - x["copies"][c][k]
                                                     for x in wc])), 2),
                    "worst": round(float(max(x["inject"]["vocals_drums"][k]["vocals_in_drums"] - x["copies"][c][k]
                                             for x in wc)), 2)} for c in COPIES}} if wc else {"clips": 0}
        (out_dir / "test_report.json").write_text(json.dumps(rep, indent=1))
        print(json.dumps(rep, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
