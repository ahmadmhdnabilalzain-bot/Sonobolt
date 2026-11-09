"""Calibrate the full-range stem judge's chance level on MUSDB18-HQ (plan: docs/stems/JUDGE-CALIBRATION.md).

    python tools/qa/stembench/calibrate_judge.py train ZIP OUT_DIR      # every grid point, train split
    python tools/qa/stembench/calibrate_judge.py select OUT_DIR         # apply the pre-registered rule
    python tools/qa/stembench/calibrate_judge.py test ZIP OUT_DIR       # frozen parameters, test split

Reads the zip in place; writes JSON numbers only (no audio). One process per CPU.
"""
from __future__ import annotations

import io
import itertools
import json
import os
import sys
import zipfile
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfiltfilt

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench as B  # noqa: E402

from djai.lean.ears import stemcheck_full as F  # noqa: E402

RATE, CLIP_S, STEP_S = 44100, 30, 5
STEMS = {"drums": "drums", "bass": "bass", "vocals": "vocals", "melody": "other"}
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


def key(p: dict) -> str:
    return "{chance}|{shift_max}|{count}|{agg}|{min_group_s}".format(**p)


def tracks(zpath: str, split: str) -> list[str]:
    with zipfile.ZipFile(zpath) as z:
        return sorted({n.split("/")[1] for n in z.namelist() if n.startswith(f"{split}/") and n.count("/") == 2
                       and n.endswith("mixture.wav")})


def load_clip(zpath: str, split: str, name: str) -> dict:
    """The 30 s window (5 s grid) that maximises the quietest stem's RMS."""
    with zipfile.ZipFile(zpath) as z:
        full = {k: sf.read(io.BytesIO(z.read(f"{split}/{name}/{f}.wav")), dtype="float32", always_2d=True)[0][:, :2]
                for k, f in STEMS.items()}
    n = min(len(v) for v in full.values())
    w, step = CLIP_S * RATE, STEP_S * RATE
    starts = list(range(0, max(1, n - w + 1), step))
    cum = {k: np.concatenate(([0.0], np.cumsum(np.sum(v[:n].astype(np.float64) ** 2, axis=1)))) for k, v in full.items()}
    best = max(starts, key=lambda a: min(cum[k][min(a + w, n)] - cum[k][a] for k in full))
    return {k: v[best:best + w].copy() for k, v in full.items()}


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
            res.setdefault(key(p), {})[f"{src}_in_{dst}"] = round(float(F.level(by, denom, p)["re_stem_db"]), 2)
    return res


def _sub(x):
    return sosfiltfilt(butter(4, 60.0, "low", fs=RATE, output="sos"), x, axis=0).astype(np.float32)


def injected(st: dict, name: str) -> dict | None:
    src, dst, lvl, kind = INJECT[name]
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
    zpath, split, name, pts, copies = args
    st = load_clip(zpath, split, name)
    mixp = float(np.mean(sum(st.values()) ** 2)) + 1e-20
    out = {"track": name, "tempo": tempo(st),
           "level_re_mix_db": {k: round(float(10 * np.log10(np.mean(v ** 2) / mixp + 1e-20)), 1) for k, v in st.items()}}
    pairs = [(d, s) for d in st for s in st if s != d]
    out["clean"] = read_all(st, pairs, pts)
    out["inject"] = {}
    for nm, (src, dst, lvl, _) in INJECT.items():
        inj = injected(st, nm)
        out["inject"][nm] = None if inj is None else read_all(inj, [(dst, src)], pts)
    if copies:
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
    print(f"{split} {name}", flush=True)
    return out


def _limit(dst):
    return F._limits_db(dst)[0]


def summarise(clips: list[dict], k: str) -> dict:
    """Clean false-leak rates, detection and bias per injection type, for parameter point ``k``."""
    fl = {"drums": [0, 0], "others": [0, 0]}
    for c in clips:
        for p, v in c["clean"][k].items():
            src, dst = p.split("_in_")
            if c["level_re_mix_db"][src] < -40:
                continue
            cls = "drums" if dst == "drums" else "others"
            fl[cls][0] += v >= _limit(dst)
            fl[cls][1] += 1
    out = {"false_leak": {c: round(a / max(n, 1), 4) for c, (a, n) in fl.items()},
           "false_leak_all": round(sum(a for a, _ in fl.values()) / max(1, sum(n for _, n in fl.values())), 4),
           "pairs": sum(n for _, n in fl.values()), "inject": {}}
    for nm, (src, dst, lvl, _) in INJECT.items():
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


def select(out_dir: Path) -> dict:
    clips = json.loads((out_dir / "train.json").read_text())
    S = {key(p): summarise(clips, key(p)) for p in grid()}
    ok = [k for k, s in S.items() if meets(s)]
    order = lambda k: (round(worst_bias(S[k]), 1), S[k]["false_leak_all"], int(k.split("|")[2]))  # noqa: E731
    res = {"met": bool(ok), "summary": S}
    if ok:
        res["chosen"] = {"single": min(ok, key=order)}
    else:
        # Detection >= 95 % is applied to the injection types where some grid point reaches it; a type no point
        # reaches (sub-bass on the train split) cannot filter anything, and is reported as unmet.
        types = [t for t in INJECT if any(detects(v, [t]) for v in S.values())]
        res["detect_filter_types"] = types
        det = [k for k in S if detects(S[k], types)]
        res["chosen"] = {"loop_safe": min(det, key=order),
                         "tonal_safe": min(det, key=lambda k: (S[k]["false_leak_all"], round(worst_bias(S[k]), 1)))}
    (out_dir / "selection.json").write_text(json.dumps(res, indent=1))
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
    clips = json.loads((out_dir / "train_selected.json").read_text())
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
    if mode == "select":
        r = select(Path(a[1]))
        print(json.dumps({"met": r["met"], "chosen": r["chosen"],
                          "chosen_summary": {n: r["summary"][k] for n, k in r["chosen"].items()}}, indent=1))
        return 0
    zpath, out_dir = a[1], Path(a[2])
    out_dir.mkdir(parents=True, exist_ok=True)
    if mode == "train":
        jobs = [(zpath, "train", t, grid(), None) for t in tracks(zpath, "train")][:int(os.environ.get("CAL_LIMIT", 10 ** 6))]
    elif mode == "train_selected":             # the chosen readings on train, with the current delay draw
        sel = json.loads((out_dir / "selection.json").read_text())["chosen"]
        jobs = [(zpath, "train", t, [parse(k) for k in sel.values()], None) for t in tracks(zpath, "train")]
    else:
        sel = json.loads((out_dir / "selection.json").read_text())["chosen"]
        jobs = [(zpath, "test", t, [parse(k) for k in sel.values()], COPIES) for t in tracks(zpath, "test")]
    with Pool(os.cpu_count()) as pool:
        res = pool.map(run_clip, jobs, chunksize=1)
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
            rep[n]["copies_drop_db"] = {
                c: {"median": round(float(np.median([x["inject"]["vocals_drums"][k]["vocals_in_drums"] - x["copies"][c][k]
                                                     for x in res])), 2),
                    "worst": round(float(max(x["inject"]["vocals_drums"][k]["vocals_in_drums"] - x["copies"][c][k]
                                             for x in res)), 2)} for c in COPIES}
        (out_dir / "test_report.json").write_text(json.dumps(rep, indent=1))
        print(json.dumps(rep, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
