"""stems.check on every cached song record that lacks one."""
import json, os, time
from pathlib import Path
from djai.lean.analyze import ensure_stem_check
W = Path(os.environ["DJ"].replace("/c/", "C:/")) / "work"
for d in sorted((W / "tracks").iterdir()):
    p, src = d / "analysis.json", W / "inputs" / f"{d.name}.mp3"
    if not (p.exists() and src.exists()):
        continue
    r = json.loads(p.read_text(encoding="utf-8")); t = time.time()
    if "check" in (r.get("stems") or {}):
        print(d.name, "already", r["stems"]["check"]["verdict"], flush=True); continue
    out = ensure_stem_check(r, src, d); c = out.get("stems", {}).get("check")
    print(d.name, c and (c["verdict"], c.get("score")), round(time.time() - t), "s", flush=True)
