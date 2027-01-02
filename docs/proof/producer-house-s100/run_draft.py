"""Song 100 in house from the draft tool, the mix engineer and the checks. The one hand step: the build proposer is given a
song bar that leaves room for its 8 bars (as drafted it read past the song's end and gave no build)."""
import json
import sys

import numpy as np
import soundfile as sf

from djai.lean.producer import agent, buildups_fit, checks, draft, engineer, material, voice_plan

S = sys.argv[1] if len(sys.argv) > 1 else "."      # a work folder outside Git holding songs/100
m = material.load(S + "/songs/100")
clamped = []


def offers(mat, first, bar, second=0, **kw):
    last = mat.bars - 16
    b1, b2 = min(bar, last), min(kw.get("second_music_bar") or bar, last)
    if (b1, b2) != (bar, kw.get("second_music_bar") or bar):
        clamped.append((bar, kw.get("second_music_bar"), b1, b2))
    return buildups_fit.offers(mat, first, b1, second, **{**kw, "second_music_bar": b2})


got = draft.draft(m, "house", variant="piano", offers=offers)
json.dump(got, open(S + "/draft100.json", "w"))
print("clamped:", clamped)
print("NOT KNOWN:", [(x["what"], x["why"][:200]) for x in got["not_known"]])
print([(c["what"], c["answer"][:200]) for c in got["choices"] if c["what"].startswith("build")])
full = agent.written_out(got["score"], m)
best = engineer.improve(full, m)
json.dump(best["score"], open(S + "/draft100-engineered.json", "w"))
print(best["report"], flush=True)
made = best["rendered"]
sf.write(S + "/mixd.flac", np.clip(made.mix, -1, 1), made.rate)
lines = checks.check(made, best["score"], m)
json.dump([x.__dict__ for x in lines], open(S + "/checksd.json", "w"), indent=1)
print("master", made.report["master"]["lufs"], "bars", got["score"]["bars"], "bpm", got["score"]["bpm"])
print({state: sum(x.state == state for x in lines) for state in ("ok", "unsure", "fault", "not measured")})
for x in lines:
    if x.state == "fault":
        print(f"[fault] {x.name} (bar {x.bar}): {x.text[:400]}")
takes = [tuple(c["take"]) for t in got["score"]["tracks"] if t.get("part") == "voice" for c in t["play"]]
takes += [(v["from"], v["from"] + v["beats"] / 4) for v in (got["score"].get("chops") or {}).values() if v.get("part") == "voice"]
print("share of the distinct lines kept:", round(voice_plan.share(m.song, takes), 3))
print("drops at s:", " ".join(str(round((x["from"] - 1) * 240 / got["score"]["bpm"], 2)) for x in got["score"]["sections"] if x["kind"] == "drop"))
