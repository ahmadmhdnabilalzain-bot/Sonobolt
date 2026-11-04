"""Numbers from ``learned_ear_eval.py``: python tools/qa/learned_ear_stats.py OUT.json

AUC = chance that a random window of A outscores a random window of B (0.5 = no separation).
Windows of one song or one mix are not independent, so the bootstrap resamples songs/seams, and a
CI is an indication on a very small sample, not a test.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from scipy.stats import rankdata, spearmanr

AXES = ("CE", "CU", "PC", "PQ")


def auc(a, b) -> float:
    a, b = np.asarray(a, float), np.asarray(b, float)
    ranks = rankdata(np.r_[a, b])
    return float((ranks[: len(a)].sum() - len(a) * (len(a) + 1) / 2) / (len(a) * len(b)))


def boot_diff(a, b, seed=7, n=4000) -> tuple[float, float]:
    rng = np.random.default_rng(seed)
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = [rng.choice(a, len(a)).mean() - rng.choice(b, len(b)).mean() for _ in range(n)]
    return float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))


def line(name, rows) -> None:
    print(f"{name:<30} n={len(rows):<3} " + " ".join(
        f"{ax} {np.mean([r[ax] for r in rows]):.2f}+-{np.std([r[ax] for r in rows]):.2f}" for ax in AXES))


def main() -> None:
    res = json.loads(Path(sys.argv[1]).read_text())
    controls = res["controls"]
    kinds = {k: [r for r in controls if r["kind"] == k] for k in ("master", "clipped", "lowpass", "clash")}
    for k, rows in kinds.items():
        line(k, rows)
    for name, m in res["mixes"].items():
        w = m["learned"]["windows"]
        m["solo"] = [r for r in w if r["what"].startswith("solo")]
        m["trans"] = [r for r in w if r["what"].startswith("transition")]
        print(f"-- {name}: critic {m['score']} ({m['verdict']}), learned {m['timing_s']['learned']} s for "
              f"{len(w)} windows, {m['duration_s']:.0f} s mix, findings {len(m['learned_findings'])}")
        line("  solo", m["solo"])
        line("  transitions", m["trans"])
        seams = {t["seam"]: t["score"] for t in m["transitions"]}
        if len(m["trans"]) == len(seams) and len(set(seams.values())) > 1:
            critic = [seams[i] for i in sorted(seams)]
            for ax in ("CE", "PQ"):
                s = spearmanr(critic, [r[ax] for r in m["trans"]])
                print(f"  spearman(critic seam score, {ax}) = {s.statistic:.2f} (p {s.pvalue:.2f}, n {len(critic)})")
    for ax in AXES:
        print(f"{ax}: AUC master vs " + ", ".join(
            f"{k} {auc([r[ax] for r in kinds['master']], [r[ax] for r in rows]):.2f}"
            for k, rows in kinds.items() if k != "master"))
        for name, m in res["mixes"].items():
            print(f"  {name}: master vs transition {auc([r[ax] for r in kinds['master']], [r[ax] for r in m['trans']]):.2f}, "
                  f"master vs solo {auc([r[ax] for r in kinds['master']], [r[ax] for r in m['solo']]):.2f}, "
                  f"solo vs transition {auc([r[ax] for r in m['solo']], [r[ax] for r in m['trans']]):.2f}")
    names = list(res["mixes"])
    for name in names[1:]:
        a, b = res["mixes"][name], res["mixes"][names[0]]
        for ax in AXES:
            x, y = [r[ax] for r in a["trans"]], [r[ax] for r in b["trans"]]
            lo, hi = boot_diff(x, y)
            print(f"{name} - {names[0]} transitions {ax}: {np.mean(x) - np.mean(y):+.2f} CI [{lo:+.2f}, {hi:+.2f}], AUC {auc(x, y):.2f}")


if __name__ == "__main__":
    main()
