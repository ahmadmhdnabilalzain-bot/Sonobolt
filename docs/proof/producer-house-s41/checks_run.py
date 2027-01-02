"""Renders a score, runs the checks on it, and prints the faults, the kept lines and the drop times, as one JSON file. (``play`` runs the checks too.)

    python checks_run.py SONG_FOLDER SCORE.json
"""
import json, sys
from djai.lean.producer import checks, material, render, voice_plan
m = material.load(sys.argv[1])
score = json.load(open(sys.argv[2]))
made = render.render(score, m)
lines = checks.check(made, score, m)
json.dump([x.__dict__ for x in lines], open("checks.json", "w"), indent=1)
print({state: sum(x.state == state for x in lines) for state in ("ok", "unsure", "fault", "not measured")})
for x in lines:
    if x.state == "fault":
        print(f"[fault] {x.name} (bar {x.bar}): {x.text[:600]}")
takes = [tuple(c["take"]) for t in score["tracks"] if t.get("part") == "voice" for c in t["play"] if "take" in c]
takes += [(v["from"], v["from"] + v["beats"] / 4) for v in (score.get("chops") or {}).values() if v.get("part") == "voice"]
print("share of the distinct lines kept:", round(voice_plan.share(m.song, takes), 3))
print("sections:", " | ".join(f"{s['name']} {s['from']}-{s['to']}" for s in score["sections"]))
print("drops at s:", " ".join(str(round((s["from"] - 1) * 240 / score["bpm"], 2)) for s in score["sections"] if s["kind"] == "drop"))
