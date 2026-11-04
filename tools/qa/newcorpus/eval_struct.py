"""DJAI-078b: structure.json choruses + section starts vs JamendoLyrics ground truth.
usage: eval_struct.py [structure_file.json] [NN ...] [-v]
Reference chorus: gt_chorus.json (most repeated multi-line block per song, from the annotation).
Bars: ref start = bar of the first word (pickup <= 1.5 beats -> next bar); ref end e0 = first bar
after the last word (2-beat spill); end ok when e0-1 <= det end <= max(e0+1, start bar of the next
sung GT line). Section first-word error = first_word_s - nearest GT line start (signed)."""
import os
WORK = os.environ.get("DJAI_WORK", "/home/claude/work")
import csv, json, sys
from pathlib import Path
import numpy as np

W = Path(WORK); NC = W / "newcorpus"; A = NC / "annotations"
GT = json.loads((NC / "tools" / "gt_chorus.json").read_text())
MAP = json.loads((NC / "map.json").read_text())


def bar_pos(t, bars, bpb):
    k = int(np.searchsorted(bars, t, side="right")) - 1
    k = max(0, min(k, len(bars) - 2))
    return k, (t - bars[k]) / ((bars[k + 1] - bars[k]) / bpb)


def start_bar(t, bars, bpb):
    k, x = bar_pos(t, bars, bpb)
    return k + 1 if bpb - x <= 1.5 else k


def end_bar(t, bars, bpb):
    bp = float(np.median(np.diff(bars)))
    return int(np.searchsorted(bars, t - 2.0 * bp / bpb - 1e-6, side="right"))


def runs(spans, gap):
    out = []
    for a, b in sorted(spans):
        if out and a - out[-1][1] < gap:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def gt_lines(nn):
    stem = Path(MAP[nn]["file"]).stem
    rows = list(csv.DictReader(open(A / "lines" / f"{stem}.csv")))
    return np.array([float(r["start_time"]) for r in rows]), np.array([float(r["end_time"]) for r in rows])


def evaluate(nn, name="structure.json", verbose=False):
    d = W / "tracks" / nn
    rec = json.loads((d / "analysis.json").read_text())
    st = json.loads((d / name).read_text())
    bars = np.asarray(rec["grid"]["bars"], float)
    bpb = int(rec["grid"]["beats_per_bar"])
    bp = float(np.median(np.diff(bars)))
    ls, le = gt_lines(nn)
    g = GT[nn]
    refs = runs(g["chorus"], 2 * bp)
    opt = g["optional"]
    det = []
    for s in st["sections"]:
        if s["label"] != "chorus":
            continue
        if det and det[-1][1] == s["start_bar"]:
            det[-1][1] = s["end_bar"]
        else:
            det.append([s["start_bar"], s["end_bar"]])
    res = {"nn": nn, "source": st.get("source"), "refs": len(refs), "hit": 0, "start0": 0, "start1": 0,
           "end_ok": 0, "both": 0, "fp": 0, "rows": []}
    used = set()
    for a_s, b_s in refs:
        rs, e0 = start_bar(a_s, bars, bpb), end_bar(b_s, bars, bpb)
        nxt = ls[ls > b_s + 0.5]
        ns = start_bar(float(nxt[0]), bars, bpb) if len(nxt) else len(bars) - 1
        ov = [i for i, (a, b) in enumerate(det) if min(b, e0) - max(a, rs) >= 2]
        if not ov:
            res["rows"].append(f"MISS ref {rs}-{e0} ({a_s:.0f}-{b_s:.0f}s)")
            continue
        used.update(ov)
        a, b = det[ov[0]][0], det[ov[-1]][1]
        res["hit"] += 1
        ok_s = a == rs
        ok_e = e0 - 1 <= b <= max(e0 + 1, ns)
        res["start0"] += ok_s
        res["start1"] += abs(a - rs) <= 1
        res["end_ok"] += ok_e
        res["both"] += ok_s and ok_e
        if not (ok_s and ok_e):
            res["rows"].append(f"ref {rs}-{e0}(next {ns}) det {a}-{b}" + ("" if ok_s else f" start{a - rs:+d}")
                               + ("" if ok_e else " END"))
    for i, (a, b) in enumerate(det):
        if i in used:
            continue
        t0, t1 = bars[min(a, len(bars) - 1)], bars[min(b, len(bars) - 1)]
        if any(min(t1, y) - max(t0, x) >= 0.5 * (t1 - t0) for x, y in opt):
            continue
        res["fp"] += 1
        res["rows"].append(f"FP det {a}-{b} ({t0:.0f}-{t1:.0f}s)")
    mc = st.get("mix_chorus")
    res["mix_ok"] = bool(mc) and any(start_bar(x, bars, bpb) == mc["start_bar"] for x, _ in g["chorus"])
    errs = []
    for s in st["sections"]:
        fw = s.get("first_word_s")
        if fw is None:
            continue
        k = int(np.argmin(np.abs(ls - fw)))
        if abs(ls[k] - fw) <= 3.0:
            errs.append(fw - ls[k])
    errs = np.array(errs)
    res["fw_n"] = len(errs)
    res["fw_signed_med"] = round(float(np.median(errs)), 3) if len(errs) else None
    res["fw_abs_med"] = round(float(np.median(np.abs(errs))), 3) if len(errs) else None
    res["fw_within_0p3"] = round(float(np.mean(np.abs(errs) <= 0.3)), 2) if len(errs) else None
    return res


if __name__ == "__main__":
    args = sys.argv[1:]
    name = next((a for a in args if a.endswith(".json")), "structure.json")
    ids = [a for a in args if a.isdigit()] or sorted(GT.keys() - {"_doc"})
    verbose = "-v" in args
    tot = {k: 0 for k in ("refs", "hit", "start0", "start1", "end_ok", "both", "fp", "mix_ok")}
    allerr = []
    for nn in ids:
        r = evaluate(nn, name, verbose)
        for k in tot:
            tot[k] += int(r[k])
        print(f"{nn} {r['source']:<17} refs={r['refs']} hit={r['hit']} start={r['start0']} start±1={r['start1']} "
              f"end_ok={r['end_ok']} both={r['both']} fp={r['fp']} mix_ok={int(r['mix_ok'])} "
              f"fw_med={r['fw_signed_med']} |fw|={r['fw_abs_med']} <=0.3s={r['fw_within_0p3']}")
        if verbose:
            for row in r["rows"]:
                print("    ", row)
    n = max(1, tot["refs"])
    print(f"TOTAL refs={tot['refs']} hit={tot['hit']} start={tot['start0']} start±1={tot['start1']} "
          f"end_ok={tot['end_ok']} both={tot['both']} fp={tot['fp']} mix_ok={tot['mix_ok']}/{len(ids)}")
