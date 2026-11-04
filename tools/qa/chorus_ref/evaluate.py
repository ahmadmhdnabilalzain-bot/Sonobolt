"""Evaluate tracks/NN/<structure file> choruses against structure_reference.json.
usage: evaluate.py [structure.json] [--post] [--types lyrics_site,chord_sheet,manual] [--quiet]"""
import os
WORK = os.environ.get("DJAI_WORK", "/home/claude/work")
import json, sys
from pathlib import Path
import numpy as np
from djai.lean.structure import align_lines, _load_words, bar_position, _bar_of_end
from djai.lean.lyrics_ref import reference_lines

W = Path(WORK) / "tracks"
REF = json.loads((Path(WORK) / "structure_reference.json").read_text())
_line_cache = {}

def song_lines(d):
    if d.name not in _line_cache:
        rec = json.loads((d / "analysis.json").read_text())
        ref = json.loads((d / "lyrics_ref.json").read_text())
        lines, _ = align_lines(reference_lines(ref), _load_words(d, rec), rec["source"].get("duration_s"))
        _line_cache[d.name] = (lines, np.asarray(rec["grid"]["bars"], float), int(rec["grid"]["beats_per_bar"]))
    return _line_cache[d.name]

def start_bar(t, bars, bpb):
    k, beats = bar_position(t, bars, bpb)
    return k + 1 if bpb - beats <= 1.5 else max(k, 0)

def runs(spans):
    out = []
    for a, b in sorted(spans):
        if out and a <= out[-1][1] + 0:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out

def ref_runs(e, post=False):
    secs = e["sections"]
    kinds = {"chorus"} | ({"postchorus"} if post else set())
    spans, cur = [], None
    for s in secs:
        if s["kind"] in kinds and not (s["kind"] == "postchorus" and cur is None):
            if cur is not None and cur[1] + 1 == s["lines"][0]:
                cur[1] = s["lines"][1]
            else:
                cur = list(s["lines"]); spans.append(cur)
        else:
            cur = None
    return spans

_bs_cache = {}

def band_strength(d):
    if d.name not in _bs_cache:
        from djai.lean.sections import boundary_strength
        f = json.loads((d / "structure_features.json").read_text())
        _bs_cache[d.name] = np.asarray(boundary_strength(f)["total"], float)
    return _bs_cache[d.name]

TRUTH = "next"          # "next": downbeat where the next section starts (lyric block / band change); "lyric": phrase covering the last word

def ref_bars(d, e, post=False, st=None):
    lines, bars, bpb = song_lines(d)
    n = len(lines)
    bp = float(np.median(np.diff(bars)))
    out = []
    for a, b in ref_runs(e, post):
        if lines[a]["onset"] is None:
            continue
        s = start_bar(lines[a]["onset"], bars, bpb)
        last = max(i for i in range(a, b + 1) if lines[i]["onset"] is not None)
        last_end = max(min(lines[i]["end"] or lines[i]["onset"], lines[i]["onset"] + 2 * bp)
                       for i in range(a, b + 1) if lines[i]["onset"] is not None)
        nxt = next((i for i in range(b + 1, n) if lines[i]["onset"] is not None), None)
        e0 = _bar_of_end(last_end - 2.0 * bp / bpb, bars)      # bar after the last sung word (a held last note may spill <= 2 beats)
        end = s + 4 * int(np.ceil(max(1, e0 - s) / 4))          # ... on the 4-bar phrase
        ns = start_bar(lines[nxt]["onset"], bars, bpb) if nxt is not None else len(bars) - 1
        if st is not None and nxt is not None:          # the next line's section start as the detector snapped it
            ns = next((x["start_bar"] for x in st["sections"] if (x.get("ref_lines") or [None])[0] == nxt
                       and x.get("split_of") is None), ns)
        if TRUTH == "lyric":
            if nxt is not None:
                fl = s + 4 * ((ns - s) // 4)            # phrase end before the next section that covers the words
                end = min(end, fl if fl >= e0 and fl > s else ns)
            kind = "lyric"
        elif ns - e0 <= 1:                             # next lyric block follows: it starts the next section
            end, kind = ns, "next_lyric"
        else:                                          # instrumental after the chorus: the band change
            bs = band_strength(d)
            cands = [c for c in range(s + 4, ns + 1, 4) if c >= e0] or [ns]
            mx = max(bs[c] for c in cands if c < len(bs)) if any(c < len(bs) for c in cands) else 0
            end = next((c for c in cands if c < len(bs) and bs[c] >= 0.5 * mx), cands[0])
            kind = "band"
        pre = None
        for sec in e["sections"]:
            if sec["kind"] == "prechorus" and sec["lines"][1] + 1 == a and lines[sec["lines"][0]]["onset"] is not None:
                pre = start_bar(lines[sec["lines"][0]]["onset"], bars, bpb)
        out.append({"lines": [a, b], "start": s, "end": max(end, s + 1), "pre": pre, "kind": kind})
    return out

def evaluate(name="structure.json", post=False, types=("lyrics_site", "chord_sheet", "manual"), quiet=False):
    tot = {"n": 0, "start": 0, "end": 0, "start1": 0, "end1": 0, "both": 0, "both1": 0, "miss": 0, "fp": 0,
           "pre_lumped": 0, "len_ok": 0}
    rows = []
    for d in sorted(W.iterdir()):
        e = REF["songs"].get(d.name)
        if not e or e["source_type"] not in types or not (d / name).exists():
            continue
        st = json.loads((d / name).read_text())
        det = []                       # chorus sections; the tail of a split chorus joins its head
        for s in st["sections"]:
            if s["label"] != "chorus":
                continue
            if det and s.get("split_of") is not None and det[-1][1] == s["start_bar"]:
                det[-1][1] = s["end_bar"]
            else:
                det.append([s["start_bar"], s["end_bar"]])
        refs = ref_bars(d, e, post, st)
        mc = st.get("mix_chorus")
        if mc:
            r = next((r for r in refs if r["start"] - 1 <= mc["start_bar"] < r["end"]), None)
            if r is not None:
                tot["mix_n"] = tot.get("mix_n", 0) + 1
                tot["mix_end"] = tot.get("mix_end", 0) + (mc["end_bar"] == r["end"])
                tot["mix_end1"] = tot.get("mix_end1", 0) + (abs(mc["end_bar"] - r["end"]) <= 1)
                tot["mix_start"] = tot.get("mix_start", 0) + (mc["start_bar"] == r["start"])
                if mc["end_bar"] != r["end"] or mc["start_bar"] != r["start"]:
                    rows.append((d.name, r, (mc["start_bar"], mc["end_bar"]), "MIX chorus"))
        used = set()
        for r in refs:
            tot["n"] += 1
            ov = [(min(r["end"], b) - max(r["start"], a), i) for i, (a, b) in enumerate(det)]
            ov = [x for x in ov if x[0] > 0]
            if not ov:
                tot["miss"] += 1
                rows.append((d.name, r, None, "MISS"))
                continue
            idx = sorted(i for _, i in ov)          # every detected chorus inside the reference chorus
            used.update(idx)
            a, b = det[idx[0]][0], det[idx[-1]][1]
            ok_s, ok_e = a == r["start"], b == r["end"]
            tot["start"] += ok_s; tot["end"] += ok_e; tot["both"] += ok_s and ok_e
            tot["start1"] += abs(a - r["start"]) <= 1; tot["end1"] += abs(b - r["end"]) <= 1
            tot["both1"] += abs(a - r["start"]) <= 1 and abs(b - r["end"]) <= 1
            tot["len_ok"] += (b - a) in (8, 16)
            why = []
            if a < r["start"]:
                lump = r["pre"] is not None and a <= r["pre"] + 1
                tot["pre_lumped"] += lump
                why.append(f"start {r['start'] - a} early" + (" (pre-chorus lumped)" if lump else ""))
            elif a > r["start"]:
                why.append(f"start {a - r['start']} late")
            if b != r["end"]:
                why.append(f"end {b - r['end']:+d}")
            if why:
                rows.append((d.name, r, (a, b), "; ".join(why)))
        tot["fp"] += sum(1 for i in range(len(det)) if i not in used)
        for i, (a, b) in enumerate(det):
            if i not in used:
                rows.append((d.name, None, (a, b), "FP chorus"))
    n = max(1, tot["n"])
    summ = (f"refs={tot['n']} start={tot['start']/n:.0%} end={tot['end']/n:.0%} both={tot['both']/n:.0%} "
            f"start±1={tot['start1']/n:.0%} end±1={tot['end1']/n:.0%} both±1={tot['both1']/n:.0%} "
            f"miss={tot['miss']} fp={tot['fp']} pre_lumped={tot['pre_lumped']} len8/16={tot['len_ok']} | "
            f"mix chorus n={tot.get('mix_n', 0)} start={tot.get('mix_start', 0)} end={tot.get('mix_end', 0)} end±1={tot.get('mix_end1', 0)}")
    if not quiet:
        for sid, r, dd, why in rows:
            rr = f"ref {r['start']}-{r['end']} L{r['lines'][0]}-{r['lines'][1]} {r['kind'][:4]}" if r else "ref -"
            print(f"  {sid} {rr:<22} det {dd[0]}-{dd[1] if dd else ''} {why}" if dd else f"  {sid} {rr:<22} det - {why}")
    print(summ)
    return tot, rows

if __name__ == "__main__":
    args = sys.argv[1:]
    name = next((a for a in args if a.endswith(".json")), "structure.json")
    if "--truth=lyric" in args:
        TRUTH = "lyric"
    types = next((a.split("=")[1].split(",") for a in args if a.startswith("--types=")), ("lyrics_site", "chord_sheet", "manual"))
    evaluate(name, post="--post" in args, types=tuple(types), quiet="--quiet" in args)
