#!/usr/bin/env python3
"""Tables for docs/STEM-MODELS-RESEARCH.md from the pod's numbers. usage: analyze.py card-0.json > tables.md

SDR is global SDR over each 30 s MUSDB clip (both channels), mean over clips. Judge scores are stemcheck's 0-10 on the
recipe named; on our 60 s song windows unless said. Selection rules are computed here from the MUSDB clips only, with
each held-out clip excluded from its own choice (leave one out), so a rule's number is not its own training number.
"""
import json
import sys
from pathlib import Path
from statistics import mean

from scipy.stats import spearmanr

HERE = Path(__file__).parent
STEMS = ("vocals", "drums", "bass", "other", "instrumental")


def load(p):
    card = json.loads(Path(p).read_text(encoding="utf-8"))
    return card.get("results") or card, card


def f(x, d=1):
    return "" if x is None else f"{x:.{d}f}"


def main(path):
    R, card = load(path)
    cat = {m["id"]: m for m in json.loads((HERE / "models.json").read_text(encoding="utf-8"))["models"]}
    clips = R["clips"]
    ms = [c["id"] for c in clips if c["kind"] == "musdb"]
    songs = [c for c in clips if c["kind"] == "song"]
    genre = {c["id"]: c["genre"] for c in clips}
    S, J, steps = R["sdr"], R["judge"], R["steps"]
    msdr = lambda s, k, ids=ms: mean(S[s][c][k][0] for c in ids) if s in S and all(k in S[s].get(c, {}) for c in ids) else None
    jmean = lambda key, ids: (lambda v: mean(v) if v else None)([J[key][c]["score"] for c in ids if "score" in J.get(key, {}).get(c, {})])
    jmin = lambda key, ids: (lambda v: min(v) if v else None)([J[key][c]["score"] for c in ids if "score" in J.get(key, {}).get(c, {})])
    sid = [c["id"] for c in songs]
    bd, bv = R.get("base", ["msst-bsroformer-4stem-ep17", "msst-mega53-bsroformer"])
    out = []
    p = out.append

    # ---- 1. every model side by side
    p("| Model | Vocals SDR | Drums SDR | Bass SDR | Other SDR | Instr. SDR | Judge, its drums (ours / MUSDB) | Judge, its vocals (ours / MUSDB) | min per audio min | Licence |")
    p("|---|---|---|---|---|---|---|---|---|---|")
    order = [s for s in steps if s.startswith("sep:") and ":" not in s[4:]]
    for key in order:
        mid, st = key[4:], steps[key]
        if not st.get("rc") == 0:
            why = st.get("skipped") or (st.get("error") or "").strip().splitlines()[-1:] or ["failed"]
            p(f"| {mid} | not measured: {str(why if isinstance(why, str) else why[0])[:90]} |||||||| {cat.get(mid, {}).get('licence', '')[:40]} |")
            continue
        jd, jv = f"{mid}|{bv}", f"{bd}|{mid}"
        p(f"| {mid} | " + " | ".join(f(msdr(mid, k), 2) for k in STEMS)
          + f" | {f(jmean(jd, sid))} / {f(jmean(jd, ms))} | {f(jmean(jv, sid))} / {f(jmean(jv, ms))} | {f(st.get('min_per_audio_min'), 3)} | {cat[mid]['licence'][:40]} |")

    # ---- 2. best single model per stem per genre (MUSDB)
    real = [k[4:] for k in order if steps[k].get("rc") == 0]
    genres = sorted({genre[c] for c in ms})
    p("\n| MUSDB genre (clips) | " + " | ".join(f"Best {k}, SDR" for k in STEMS[:4]) + " |")
    p("|---|---|---|---|---|")
    for g in genres:
        ids = [c for c in ms if genre[c] == g]
        cells = []
        for k in STEMS[:4]:
            r = sorted(((msdr(s, k, ids), s) for s in real if msdr(s, k, ids) is not None), reverse=True)
            cells.append((f"{r[0][1]} {r[0][0]:.2f}" if r else "") + (f" (2nd {r[1][1]} {r[1][0]:.2f})" if len(r) > 1 else ""))
        p(f"| {g} ({len(ids)}) | " + " | ".join(cells) + " |")

    # ---- 3. rules, leave one clip out
    def loo(k, pool, by_genre):
        """Mean SDR on each held-out clip of the model chosen without it (per genre, or over all clips)."""
        got = []
        for c in ms:
            train = [x for x in ms if x != c and (not by_genre or genre[x] == genre[c])] or [x for x in ms if x != c]
            best = max((s for s in pool if msdr(s, k) is not None), key=lambda s: msdr(s, k, train))
            got.append(S[best][c][k][0])
        return mean(got)
    p("\n| Stem | Best single model, all clips | Routed per genre, leave one out | One model for all, leave one out | Avg of top 2 | Avg of top 3 | Best band mix | Best cascade |")
    p("|---|---|---|---|---|---|---|---|")
    for k in STEMS[:4]:
        r = sorted(((msdr(s, k), s) for s in real if msdr(s, k) is not None), reverse=True)
        if not r:
            continue
        fam = lambda pre: max(((msdr(s, k), s) for s in S if s.startswith(pre) and msdr(s, k) is not None), default=(None, ""))
        b, c2 = fam("band"), fam("casc")
        p(f"| {k} | {r[0][1]} {r[0][0]:.2f} | {loo(k, real, True):.2f} | {loo(k, real, False):.2f} | {f(msdr(f'avg2:{k}', k), 2)} | "
          f"{f(msdr(f'avg3:{k}', k), 2)} | {b[1]} {f(b[0], 2)} | {c2[1]} {f(c2[0], 2)} |")
    p("\nCombination families were built from the top 3 by mean SDR on all MUSDB clips, so their numbers are in-sample; the routed "
      "and one-model columns are leave one out.")

    # ---- 4. judge matrix on our windows
    p("\n| Recipe (drums \\| vocals) | " + " | ".join(f"{c['genre']}" for c in songs) + " | Mean | Lowest | MUSDB judge | Drums / vocals / melody SDR |")
    p("|---|" + "---|" * (len(songs) + 4))
    rows = []
    for key in J:
        if all("score" in J[key].get(c, {}) for c in sid):
            sd = [J[key][c]["sdr"] for c in ms if "sdr" in J[key].get(c, {})]
            prod = " / ".join(f(mean(x[k] for x in sd), 2) for k in ("drums", "vocals", "melody")) if sd else ""
            rows.append((jmean(key, sid), key, prod))
    for m_, key, prod in sorted(rows, reverse=True):
        p(f"| {key} | " + " | ".join(f(J[key][c]["score"]) for c in sid) + f" | **{m_:.2f}** | {jmin(key, sid):.1f} | {f(jmean(key, ms), 2)} | {prod} |")
    best = max(rows, default=None)
    if best:
        p(f"\nTarget (every genre at least 8, mean 8.5 to 9): best mean {best[0]:.2f} with {best[1]}, lowest window {jmin(best[1], sid):.1f}.")

    # ---- 5. does the judge agree with SDR?
    p("\n| Comparison | Spearman rho | p | n |")
    p("|---|---|---|---|")
    for k, side in (("drums", 0), ("vocals", 1)):
        pairs = []
        for s in real:
            key = f"{s}|{bv}" if side == 0 else f"{bd}|{s}"
            if msdr(s, k) is not None and jmean(key, ms) is not None:
                pairs.append((msdr(s, k), jmean(key, ms), jmean(key, sid)))
        if len(pairs) > 3:
            r1 = spearmanr([a for a, _, _ in pairs], [b for _, b, _ in pairs])
            p(f"| Models: {k} SDR vs judge on the same MUSDB clips | {r1.statistic:.2f} | {r1.pvalue:.3f} | {len(pairs)} |")
            ok = [(a, c) for a, _, c in pairs if c is not None]
            r2 = spearmanr([a for a, _ in ok], [c for _, c in ok])
            p(f"| Models: {k} SDR (MUSDB) vs judge on our song windows | {r2.statistic:.2f} | {r2.pvalue:.3f} | {len(ok)} |")
    xs = [(mean(J[key][c]["sdr"].values()), J[key][c]["score"]) for key in J for c in ms if "sdr" in J[key].get(c, {})]
    if len(xs) > 3:
        r3 = spearmanr([a for a, _ in xs], [b for _, b in xs])
        p(f"| Recipe x clip: mean of drums, vocals, melody SDR vs judge score | {r3.statistic:.2f} | {r3.pvalue:.3g} | {len(xs)} |")

    # ---- 6. leak breakdown of the launch set on our windows
    key = f"{bd}|{bv}"
    if key in J:
        lk = ("vocals_in_drums", "melody_in_drums", "vocals_in_melody", "drums_in_melody", "drums_in_vocals", "melody_in_vocals")
        p("\n| Window, launch set | Score | " + " | ".join(x.replace("_", " ") for x in lk) + " | Top findings |")
        p("|---|---|" + "---|" * (len(lk) + 1))
        for c in songs:
            r = J[key].get(c["id"], {})
            if "leak" in r:
                p(f"| {c['genre']} | {r['score']} | " + " | ".join(f(r["leak"][x], 0) for x in lk) + " | "
                  + ", ".join(f"{a} {b}" for a, b in r["findings"][:3]) + " |")
    p(f"\nPod: {card.get('gpu')} at US${card.get('cost_per_hr')}/h, {card.get('billed_s_estimate')} s, about US${card.get('cost_estimate_usd')}; "
      f"state {R.get('state')}; MSST {R.get('msst')}.")
    print("\n".join(out))


if __name__ == "__main__":
    main(sys.argv[1])
