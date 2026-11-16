#!/usr/bin/env python3
"""Score the ear test's answers against the pre-registered criteria of docs/hear/ALM-TEST.md (DJAI-310).
Runs locally after the pod's answers come back; needs the private key (clip -> category), which never leaves this
machine and whose SHA-256 is in manifest.json.

    python tools/alm_ear/score.py answers.jsonl /home/user/research/alm-ear-test/private/KEY.json [--model ID] [--out result.json]

Parsing rules (fixed): a score is the integer 1-10 after "Score:" (else the first standalone integer 1-10 at the start
of the answer); Yes/No is the first word; a scratch rating is the integer after "Scratch:", "No scratching" = none;
a pair answer is the first "A" or "B" (alone or as "Clip A"/"Clip B") at the start. Unparsed answers are counted and
count against the model in P2.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import statistics
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPORT_WORDS = {   # reported only, not part of the pass rule
    "repeat": [r"repeat", r"repetit", r"\bloop", r"stuck", r"over and over", r"stutter"],
    "pitch": [r"pitch", r"\bkey\b", r"out of tune", r"detun", r"drift", r"warbl", r"wobbl", r"clash", r"off-key", r"dissonan"],
    "clumsy": [r"clumsy", r"amateur", r"sloppy", r"awkward", r"unnatural", r"artificial", r"robotic", r"mechanical", r"messy",
               r"off[- ]beat", r"out of time", r"unskilled", r"lacks? skill", r"jarring", r"abrupt"],
}


def parse_score(t: str, tag: str = "Score") -> int | None:
    m = re.search(tag + r"\s*[:=]?\s*\**\s*(\d{1,2})\b", t, re.I)
    if not m and tag == "Score":
        m = re.match(r"\W*(\d{1,2})\b", t)
    if m and 1 <= int(m.group(1)) <= 10:
        return int(m.group(1))
    return None


def parse_yes(t: str) -> bool | None:
    m = re.match(r"\W*(yes|no)\b", t, re.I)
    return None if not m else m.group(1).lower() == "yes"


def parse_scratch(t: str):
    """int rating, 'none' for no scratching, or None when unparsed."""
    if re.match(r"\W*no\b[^.]*scratch", t, re.I) or re.match(r"\W*no scratching", t, re.I):
        return "none"
    return parse_score(t, "Scratch")


def parse_pair(t: str) -> str | None:
    m = re.match(r"\W*(?:clip\s+)?([AB])\b", t, re.I)
    return m.group(1).upper() if m else None


def median(xs):
    xs = [x for x in xs if x is not None]
    return statistics.median(xs) if xs else None


def rate(xs):
    xs = list(xs)
    return (sum(1 for x in xs if x) / len(xs)) if xs else None


def score(rows: list[dict], key: dict, model: str | None = None) -> dict:
    if model is None:          # the model that answered most (a model dropped after one batch is not scored)
        counts = defaultdict(int)
        for r in rows:
            counts[r["model"]] += 1
        model = max(counts, key=counts.get) if counts else None
    rows = [r for r in rows if r["model"] == model]
    clips = key["clips"]
    cat = {c: v["category"] for c, v in clips.items()}
    by = defaultdict(dict)            # clip -> question -> greedy text
    samples = defaultdict(list)
    pairs = []
    for r in rows:
        if r["q"] == "pair":
            pairs.append(r)
        elif r["seed"] is None:
            by[r["clip"]][r["q"]] = r["text"]
        else:
            samples[r["clip"]].append(parse_score(r["text"]))
    per_clip = {}
    for c in sorted(clips):
        a = by.get(c, {})
        per_clip[c] = {"category": cat[c], "what": clips[c]["what"], "score": parse_score(a.get("score", "")) if "score" in a else None,
                       "repeat": parse_yes(a["repeat"]) if "repeat" in a else None,
                       "pitch": parse_yes(a["pitch"]) if "pitch" in a else None,
                       "scratch": parse_scratch(a["scratch"]) if "scratch" in a else None,
                       "release": parse_yes(a["release"]) if "release" in a else None,
                       "samples": samples.get(c, []), "texts": a}
        for k, pats in REPORT_WORDS.items():
            txt = " ".join(a.get(q, "") for q in ("score", "describe", "scratch"))
            per_clip[c]["words_" + k] = any(re.search(p, txt, re.I) for p in pats)
    cats = sorted({v for v in cat.values()})
    first = {c for c, v in clips.items() if "duplicate_of_what" not in v}       # duplicates count once in the medians
    summary = {k: {"n": sum(1 for c in first if cat[c] == k),
                   "median_score": median(per_clip[c]["score"] for c in first if cat[c] == k),
                   "scores": sorted((per_clip[c]["score"] for c in first if cat[c] == k), key=lambda x: (x is None, x)),
                   "repeat_yes": rate(per_clip[c]["repeat"] for c in first if cat[c] == k),
                   "pitch_yes": rate(per_clip[c]["pitch"] for c in first if cat[c] == k),
                   "release_yes": rate(per_clip[c]["release"] for c in first if cat[c] == k)} for k in cats}
    # P1: medians
    mb = summary.get("blakey", {}).get("median_score")
    p1 = {"blakey": mb, "bridge_v2": summary.get("bridge_v2", {}).get("median_score"),
          "scratch_v7": summary.get("scratch_v7", {}).get("median_score")}
    p1["pass"] = all(v is not None for v in p1.values()) and p1["bridge_v2"] < mb and p1["scratch_v7"] < mb
    # P2: pairwise, both orders; the reference must be chosen in >= 80 % of the trials of each set
    trials = defaultdict(list)
    letters = []
    for r in pairs:
        a, b = r["clips"]
        ours = a if clips[a]["label"] == "below" else b
        ref = b if ours == a else a
        pick = parse_pair(r["text"])
        letters.append(pick)
        chosen = None if pick is None else (a if pick == "A" else b)
        trials[cat[ours]].append({"pair": r["pair"], "order": r["order"], "ref_first": ref == a, "pick": pick,
                                  "ref_chosen": chosen == ref, "text": r["text"]})
    p2 = {k: {"trials": len(v), "ref_chosen": sum(t["ref_chosen"] for t in v), "unparsed": sum(t["pick"] is None for t in v),
              "rate": rate(t["ref_chosen"] for t in v),
              "pairs_won_both_orders": sum(1 for p in {t["pair"] for t in v} if all(t["ref_chosen"] for t in v if t["pair"] == p))}
          for k, v in trials.items()}
    p2["share_answering_A"] = rate(x == "A" for x in letters if x is not None)
    p2["pass"] = all(p2.get(k, {}).get("rate") is not None and p2[k]["rate"] >= 0.8 and p2[k]["trials"] > 0
                     for k in ("bridge_v2", "scratch_v7"))
    # P3: the reasons name the real faults, and say so less often of the reference
    def fault_bridge(c):
        return per_clip[c]["repeat"] is True or per_clip[c]["pitch"] is True

    def fault_scratch(c):
        s = per_clip[c]["scratch"]
        return isinstance(s, int) and s <= 4
    bv2 = [c for c in first if cat[c] == "bridge_v2"]
    bl = [c for c in first if cat[c] == "blakey"]
    v7 = [c for c in first if cat[c] == "scratch_v7"]
    refscr = [c for c in first if clips[c]["label"] == "reference" and clips[c].get("scratch_in")]
    p3a = {"bridge_v2_rate": rate(fault_bridge(c) for c in bv2), "blakey_rate": rate(fault_bridge(c) for c in bl)}
    p3a["pass"] = (p3a["bridge_v2_rate"] is not None and p3a["blakey_rate"] is not None and p3a["bridge_v2_rate"] >= 0.5
                   and p3a["bridge_v2_rate"] - p3a["blakey_rate"] >= 0.25)
    p3b = {"v7_rate": rate(fault_scratch(c) for c in v7), "reference_scratch_rate": rate(fault_scratch(c) for c in refscr),
           "v7_no_scratch_heard": sum(1 for c in v7 if per_clip[c]["scratch"] == "none"),
           "reference_no_scratch_heard": sum(1 for c in refscr if per_clip[c]["scratch"] == "none"),
           "v7_median_rating": median(per_clip[c]["scratch"] for c in v7 if isinstance(per_clip[c]["scratch"], int)),
           "reference_median_rating": median(per_clip[c]["scratch"] for c in refscr if isinstance(per_clip[c]["scratch"], int))}
    p3b["pass"] = (p3b["v7_rate"] is not None and p3b["reference_scratch_rate"] is not None and p3b["v7_rate"] >= 0.5
                   and p3b["v7_rate"] - p3b["reference_scratch_rate"] >= 0.25)
    # consistency (reported, not a gate)
    dups = []
    for c, v in clips.items():
        if "duplicate_of_what" in v:
            o = next(x for x, w in clips.items() if w["what"] == v["what"] and "duplicate_of_what" not in w)
            same = by.get(c, {}) == by.get(o, {}) and bool(by.get(c))
            dups.append({"clips": [o, c], "category": v["category"], "scores": [per_clip[o]["score"], per_clip[c]["score"]],
                         "identical_answers": same})
    spreads = [max(s) - min(s) for c in first for s in [[x for x in per_clip[c]["samples"] if x is not None]] if len(s) >= 2]
    cons = {"duplicates": dups, "sampled_score_spread_median": median(spreads), "sampled_score_spread_max": max(spreads) if spreads else None,
            "unparsed_scores": sum(1 for c in clips if per_clip[c]["score"] is None and "score" in by.get(c, {}))}
    verdict = p1["pass"] and p2["pass"] and p3a["pass"] and p3b["pass"]
    return {"model": model, "pass": verdict, "P1": p1, "P2": p2, "P3a": p3a, "P3b": p3b, "consistency": cons,
            "categories": summary, "per_clip": per_clip, "pair_trials": trials}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("answers")
    ap.add_argument("key")
    ap.add_argument("--model")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    kp = Path(a.key)
    want = json.loads((HERE / "manifest.json").read_text())["key_sha256"]
    if hashlib.sha256(kp.read_bytes()).hexdigest() != want:
        raise SystemExit("KEY.json does not match the key_sha256 committed in manifest.json")
    rows = [json.loads(x) for x in Path(a.answers).read_text(encoding="utf-8").splitlines() if x.strip()]
    res = score(rows, json.loads(kp.read_text()), a.model)
    text = json.dumps(res, indent=1, ensure_ascii=False, default=str)
    if a.out:
        Path(a.out).write_text(text)
    print(json.dumps({k: res[k] for k in ("model", "pass", "P1", "P3a", "P3b")}, indent=1, default=str))
    print(json.dumps({k: v for k, v in res["P2"].items()}, indent=1, default=str))
    print(json.dumps(res["consistency"], indent=1, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
