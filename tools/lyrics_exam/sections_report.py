"""Partial or final figures of the held-out sections run; numbers only."""
import json
import os
from pathlib import Path

import numpy as np

from tools.lyrics_exam import score

S = Path(os.environ["DJAI_SECTIONS_DIR"])
rows = [r for r in json.loads((S / "set" / "truth.json").read_text())
        if all((S / d / f"{r['id']}.json").is_file() for d in ("ans_heard", "ans_look", "ans_on"))]
got = {d: {r["id"]: json.loads((S / d / f"{r['id']}.json").read_text()) for r in rows} for d in ("ans_heard", "ans_look", "ans_on")}
print("songs", len(rows), "borders", sum(len(r["sections"]) - 1 for r in rows))
for d in got:
    a = score.total(rows, got[d])["all"]
    parts = [s for x in got[d].values() for s in x["sections"]]
    print(d, {k: a[k] for k in ("label_share", "borders_in_beat", "borders_in_bar", "borders_claimed_right",
                                "sure_sections_wrong")},
          "parts", len(parts), "sure", sum(s["sure"] for s in parts), "matches", sum(x["match"] for x in got[d].values()))
on = got["ans_on"]
called = [r for r in rows if on[r["id"]]["called"]]
print("dj calls", len(called), "unnamed", sum(any("DJ did not name" in w for w in on[r["id"]]["warnings"]) for r in called),
      "lost", sum(on[r["id"]]["lost"] for r in rows))
for label, group in (("all", rows), ("called", called)):
    kinds: dict = {}
    agree = wrong = 0.0
    for r in group:
        for t in np.arange(0, r["seconds"], 0.1):
            true = score._label_at(r["sections"], t)
            if not true or true == "other":
                continue
            said = [score._label_at([(s["start_s"], s["end_s"], s["label"]) for s in got[d][r["id"]]["sections"]], t)
                    for d in ("ans_look", "ans_on")]
            k = kinds.setdefault(true, [0, 0, 0])
            k[0] += 1
            k[1] += said[0] == true
            k[2] += said[1] == true
            if said[0] == said[1] and on[r["id"]]["called"]:
                agree += 1
                wrong += said[0] != true
    n = sum(k[0] for k in kinds.values()) or 1
    print(label, "songs", len(group), "names right off/on",
          [round(sum(k[i] for k in kinds.values()) / n, 3) for i in (1, 2)],
          {name: (round(k[0] / 10), round(k[1] / k[0], 2), round(k[2] / k[0], 2)) for name, k in kinds.items()},
          "agree-time wrong", round(wrong / agree, 3) if agree else None, "agree share", round(agree / n, 3))
