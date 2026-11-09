"""Pre-registered evaluation sets and gates for the drums fine-tune (docs/stems/FINETUNE-PLAN.md section 3.0 and 3.6).

Committed on 10 November 2026 before any training number existed (docs/stems/FINETUNE-RUN.md, "Pre-registration").
Change nothing here after a training number exists; a change is a new, dated amendment in FINETUNE-RUN.md.

Every score is ``stemcheck_full.check_full(...)["score_full"]``: a heuristic 0-10 scale, not a probability. Leaks are
dB re the stem (``re_stem_db`` tonal-safe, ``loop_safe_db``), read with independent references (Mega53's drums and
vocal heads, a model outside the product path for those stems).
"""
from __future__ import annotations

from math import comb
from statistics import median

# Licence-safe tracks (tools/qa/stembench/licence_safe_index.json) by the source's own genre words. One 30 s window
# each, chosen by ``licence_safe.windows(count=1)`` (quietest present stem loudest). None is used for training.
EDM = ("opticalnoise-mirage", "deadrobot-orion", "deadrobot-web-crawler", "pascoe-file-bomb",
       "wainwright-under-the-over", "wainwright-hardcore-1", "wainwright-death-of-ase", "wainwright-trance-17",
       "wainwright-zopiclone", "wainwright-sizzle", "wainwright-fdt-y", "arteshtorm-out-of-control",
       "arteshtorm-baussea")
METAL = ("arteshtorm-welcome-to-paradtise", "arteshtorm-dull-jungle", "arteshtorm-mirage-or-quantum")
WORLD_FUNK = ("vasas-living-room-floor",)
# The owner's launch-set windows (stemlab/s9/final/wNN.wav, 60 s, no true stems). s30 is the EDM window of
# FINETUNE-PLAN section 2.1; s26 is metal, s25 funk/world; the rest are guardrails.
LAUNCH = ("05", "07", "14", "18", "25", "26", "28", "30")

# Gate 0 (FINETUNE-PLAN 3.0): whether to train at all.
GATE0 = {"anchor_min_gain_db": 6.0,          # step 0: gilliaan must beat ep_17 by this on both boundary leaks
         "no_train_median": 8.0,             # step 3: ep_17 median EDM score at or above this ...
         "no_train_low": 7.5, "no_train_max_low": 1,   # ... with at most this many EDM windows below 7.5
         "leak_db": -28.0, "leak_min_windows": 4}      # step 4: the targeted leak at or above -28 dB on >= 4 windows

# Gate 2 (FINETUNE-PLAN 3.6, scaled from 8 to 13 EDM windows): all must hold to promote, and for run B.
GATE2 = {"median_gain": 0.5,                 # median of (fine-tuned - ep_17) score_full over EDM
         "min_better": 10,                   # of 13 windows strictly better; one-sided sign test p = 0.046
         "leak_gain_db": 6.0,                # median melody-in-drums drop, on BOTH readings
         "guardrail_drop": 0.2,              # no metal, world/funk or launch window falls by more than this
         "synthetic_sdr_drop_db": 0.0,       # drums SDR on the 40 held-out synthetic songs: no lower than ep_17
         "truth_sdr_drop_db": 0.0}           # median true drums SDR on the EDM windows: no lower than ep_17
TARGET_LEAKS = ("melody_in_drums", "drums_in_melody")


def sign_test_p(better: int, n: int) -> float:
    """One-sided sign test: P(at least ``better`` of ``n`` improve) when each is a coin flip."""
    return sum(comb(n, k) for k in range(better, n + 1)) / 2 ** n


def gate0_should_train(edm: list[dict], anchor_gain_db: dict | None) -> dict:
    """``edm``: one row per EDM window for ep_17 (``score_full``, ``leak`` as in check_full). ``anchor_gain_db``:
    gilliaan's gain over ep_17 per target leak and reading, or None when it was not measured (then the anchor is
    void: the plan requires it to be shown)."""
    scores = [r["score_full"] for r in edm]
    low = sum(s < GATE0["no_train_low"] for s in scores)
    leaky = sum(max(r["leak"][p]["re_stem_db"] for p in TARGET_LEAKS) >= GATE0["leak_db"] for r in edm)
    anchor = anchor_gain_db is not None and all(v >= GATE0["anchor_min_gain_db"] for v in anchor_gain_db.values())
    already_good = median(scores) >= GATE0["no_train_median"] and low <= GATE0["no_train_max_low"]
    target_present = leaky >= GATE0["leak_min_windows"]
    return {"n": len(edm), "median": median(scores), "below_7_5": low, "leaky_windows": leaky,
            "anchor_confirmed": anchor, "already_good": already_good, "target_leak_present": target_present,
            "train": anchor and not already_good and target_present}


def gate2_passes(base: dict[str, dict], tuned: dict[str, dict], guard_base: dict[str, float],
                 guard_tuned: dict[str, float], synthetic_sdr: tuple[float, float], owner_approved: bool) -> dict:
    """``base``/``tuned``: EDM window id -> row (``score_full``, ``leak``, ``truth_drums_sdr``). ``guard_*``: window
    id -> score_full. ``synthetic_sdr``: (ep_17, fine-tuned) drums SDR on the held-out synthetic songs."""
    ids = sorted(base)
    gain = [tuned[i]["score_full"] - base[i]["score_full"] for i in ids]
    better = sum(g > 0 for g in gain)
    drop = {rd: median(base[i]["leak"]["melody_in_drums"][rd] - tuned[i]["leak"]["melody_in_drums"][rd] for i in ids)
            for rd in ("re_stem_db", "loop_safe_db")}
    truth = median(tuned[i]["truth_drums_sdr"] - base[i]["truth_drums_sdr"] for i in ids)
    worst_guard = min((guard_tuned[k] - guard_base[k] for k in guard_base), default=0.0)
    checks = {"median_gain": median(gain) >= GATE2["median_gain"],
              "min_better": better >= GATE2["min_better"] * len(ids) / 13,
              "leak_gain": all(v >= GATE2["leak_gain_db"] for v in drop.values()),
              "guardrails": worst_guard >= -GATE2["guardrail_drop"],
              "synthetic_sdr": synthetic_sdr[1] - synthetic_sdr[0] >= -GATE2["synthetic_sdr_drop_db"],
              "truth_sdr": truth >= -GATE2["truth_sdr_drop_db"],
              "owner_listened": owner_approved}
    return {"n": len(ids), "median_gain": median(gain), "better": better, "sign_p": sign_test_p(better, len(ids)),
            "leak_drop_db": drop, "truth_sdr_change_db": truth, "worst_guardrail": worst_guard,
            "checks": checks, "pass": all(checks.values())}
