"""DJAI-078: engine analysis vs JamendoLyrics ground truth (word/line timings, repeated lyrics)."""
import os
WORK = os.environ.get("DJAI_WORK", "/home/claude/work")
import csv, json, re, sys, unicodedata, difflib
from pathlib import Path
import numpy as np

W = Path(WORK); NC = W / "newcorpus"; A = NC / "annotations"

def norm(t):
    t = unicodedata.normalize("NFKD", t.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "", t)

def gt(stem):
    lines = [l.strip() for l in open(A / "lyrics" / f"{stem}.txt", encoding="utf-8") if l.strip()]
    toks = [(li, w) for li, l in enumerate(lines) for w in l.split()]
    rows = list(csv.DictReader(open(A / "words" / f"{stem}.csv")))
    assert len(rows) == len(toks), (stem, len(rows), len(toks))
    words = [dict(line=li, tok=norm(w), start=float(r["word_start"]), end=float(r["word_end"]))
             for (li, w), r in zip(toks, rows)]
    lrows = list(csv.DictReader(open(A / "lines" / f"{stem}.csv")))
    gl = [dict(text=lines[i], key=" ".join(norm(w) for w in lines[i].split()),
               start=float(r["start_time"]), end=float(r["end_time"])) for i, r in enumerate(lrows)]
    return words, gl

def asr_words(tdir):
    for n in ("asr.json", "asr_htdemucs.json", "asr_mvsep.json"):
        if (tdir / n).exists():
            ws = json.loads((tdir / n).read_text())["words"]
            out = []
            for w in ws:                      # split multi-token whisper words
                for p in w["word"].split():
                    if norm(p):
                        out.append(dict(tok=norm(p), start=w["start"], end=w["end"], p=w.get("p", 1)))
            return out, n
    return [], None

def sim(a, b):
    if a == b: return 1.0
    r = difflib.SequenceMatcher(None, a, b).ratio()
    return r if r >= 0.75 else -1.0

def align(g, h):
    """semi-global NW on tokens (free end gaps), returns {gt_idx: asr_idx}"""
    n, m = len(g), len(h); gap = -0.4
    S = np.zeros((n + 1, m + 1)); P = np.zeros((n + 1, m + 1), dtype=np.int8)
    S[1:, 0] = gap * np.arange(1, n + 1); P[1:, 0] = 1; P[0, 1:] = 2   # asr leading gaps free
    gt_ = [x["tok"] for x in g]; ht = [x["tok"] for x in h]
    for i in range(1, n + 1):
        gi = gt_[i - 1]
        for j in range(1, m + 1):
            d = S[i - 1, j - 1] + sim(gi, ht[j - 1]); u = S[i - 1, j] + gap
            l = S[i, j - 1] + (0 if i == n else gap)
            if d >= u and d >= l: S[i, j], P[i, j] = d, 0
            elif u >= l: S[i, j], P[i, j] = u, 1
            else: S[i, j], P[i, j] = l, 2
    i, j = n, m; mp = {}
    while i > 0 and j > 0:
        if P[i, j] == 0:
            if sim(gt_[i - 1], ht[j - 1]) > 0: mp[i - 1] = j - 1
            i -= 1; j -= 1
        elif P[i, j] == 1: i -= 1
        else: j -= 1
    return mp

def gt_blocks(gl):
    """repeated-lyric blocks: maximal runs of lines whose text occurs >= 2x (>=2 lines, or 1 line >=3x)"""
    from collections import Counter
    c = Counter(l["key"] for l in gl)
    blocks, cur = [], []
    for i, l in enumerate(gl):
        if c[l["key"]] >= 2: cur.append(i)
        else:
            if cur: blocks.append(cur)
            cur = []
    if cur: blocks.append(cur)
    blocks = [b for b in blocks if len(b) >= 2 or c[gl[b[0]]["key"]] >= 3]
    return [dict(start=gl[b[0]]["start"], end=gl[b[-1]]["end"], n=len(b), first=gl[b[0]]["text"]) for b in blocks]

def q(x, p): return None if not len(x) else round(float(np.percentile(np.abs(x), p)), 3)

def evaluate(nn, stem):
    tdir = W / "tracks" / nn
    words, gl = gt(stem)
    hw, src = asr_words(tdir)
    mp = align(words, hw)
    werr = np.array([hw[j]["start"] - words[i]["start"] for i, j in mp.items()])
    lerr, lfound = [], 0
    for li, l in enumerate(gl):
        idx = [i for i, w in enumerate(words) if w["line"] == li]
        first = next((i for i in idx[:3] if i in mp), None)
        if first is not None:
            lfound += 1
            lerr.append(hw[mp[first]]["start"] - words[first]["start"])
    lerr = np.array(lerr)
    rec = json.loads((tdir / "analysis.json").read_text())
    st = json.loads((tdir / "structure.json").read_text()) if (tdir / "structure.json").exists() else {}
    bars = rec["grid"]["bars"]
    bt = lambda b: float(bars[min(int(b), len(bars) - 1)])
    blocks = gt_blocks(gl)
    gls = np.array([l["start"] for l in gl])
    secs = []
    for s in st.get("sections", []):
        fw = s.get("first_word_s")
        near = None if fw is None else round(float(np.min(np.abs(gls - fw))), 2)
        secs.append(dict(label=s["label"], bars=[s["start_bar"], s["end_bar"]], t=[round(bt(s["start_bar"]), 1), round(bt(s["end_bar"]), 1)],
                         first_word_s=fw, gt_line_dist=near))
    ch = [s for s in secs if s["label"] == "chorus"]
    def ovl(a0, a1):
        return sum(max(0, min(a1, b["end"]) - max(a0, b["start"])) for b in blocks)
    ch_in = [ovl(*c["t"]) / max(1e-6, c["t"][1] - c["t"][0]) for c in ch]
    hit_blocks = sum(1 for b in blocks if any(c["t"][0] - 4 <= b["start"] <= c["t"][1] for c in ch))
    sec_d = [s["gt_line_dist"] for s in secs if s["gt_line_dist"] is not None]
    g2 = rec.get("grid_v2", {})
    return dict(nn=nn, asr_src=src, lang=rec.get("lyrics", {}).get("language"),
                gt_words=len(words), asr_words=len(hw), word_recall=round(len(mp) / len(words), 3),
                word_err_med=q(werr, 50), word_err_p95=q(werr, 95),
                gt_lines=len(gl), lines_found=lfound, line_err_med=q(lerr, 50), line_err_signed_med=round(float(np.median(lerr)), 3) if len(lerr) else None, line_err_p95=q(lerr, 95),
                line_within_0p3=round(float(np.mean(np.abs(lerr) <= 0.3)), 3) if len(lerr) else None,
                line_within_1=round(float(np.mean(np.abs(lerr) <= 1.0)), 3) if len(lerr) else None,
                struct_source=st.get("source"), struct_ref=(st.get("reference") or {}).get("provider"),
                struct_qa=(st.get("qa") or {}).get("status"), struct_conf=(st.get("qa") or {}).get("confidence"),
                warnings=st.get("warnings"),
                sec_start_to_gt_line_med=q(np.array(sec_d), 50), sec_start_to_gt_line_max=q(np.array(sec_d), 100),
                gt_repeat_blocks=[(round(b["start"], 1), round(b["end"], 1), b["n"], b["first"][:30]) for b in blocks],
                choruses=[(c["bars"], c["t"]) for c in ch], chorus_in_repeated_frac=[round(x, 2) for x in ch_in],
                gt_blocks_hit=f"{hit_blocks}/{len(blocks)}",
                verse1=(st.get("verse1") or {}).get("start_bar"), mix_chorus=[(st.get("mix_chorus") or {}).get(k) for k in ("start_bar", "end_bar")],
                bpm=rec["grid"].get("bpm"), bpb=rec["grid"].get("beats_per_bar"), n_bars=len(bars) - 1,
                grid_method=g2.get("method"), phase_margin=(g2.get("phase_vote") or {}).get("margin"),
                qa_flags=[f.get("code") for f in (rec.get("qa") or {}).get("flags", [])],
                first_vocal_bar=rec.get("first_vocal_bar"), gt_first_word=round(words[0]["start"], 2))

if __name__ == "__main__":
    mp = json.load(open(Path(__file__).resolve().parent / "map.json"))
    res = []
    for nn in (sys.argv[1:] or sorted(mp)):
        if not (W / "tracks" / nn / "analysis.json").exists(): continue
        r = evaluate(nn, Path(mp[nn]["file"]).stem); res.append(r)
        print(json.dumps(r, ensure_ascii=False))
    json.dump(res, open(NC / "eval_gt.json", "w"), indent=1, ensure_ascii=False)
