"""Rebuild structure (write=False) into tracks/NN/<out>. usage: rebuild.py OUT ids|all|new|old [--asr-only]"""
import os
WORK = os.environ.get("DJAI_WORK", "/home/claude/work")
import json, sys, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
W = Path(WORK) / "tracks"
OUT = sys.argv[1]
SEL = sys.argv[2] if len(sys.argv) > 2 else "all"
ASR = "--asr-only" in sys.argv

def one(d):
    from djai.lean.structure import run_track
    t = time.time()
    st = run_track(d, offline=True, write=False, section_labels="--no-labels" not in sys.argv, use_reference=not ASR)
    (d / OUT).write_text(json.dumps(st, indent=1, ensure_ascii=False))
    return d.name, round(time.time() - t, 1)

if __name__ == "__main__":
    ds = [d for d in sorted(W.iterdir()) if d.name.isdigit() and (d / "analysis.json").exists()]
    if SEL == "new": ds = [d for d in ds if int(d.name) > 30]
    elif SEL == "old": ds = [d for d in ds if int(d.name) <= 30]
    elif SEL != "all": ds = [d for d in ds if d.name in SEL.split(",")]
    with ProcessPoolExecutor(2) as ex:
        res = list(ex.map(one, ds))
    print(" ".join(f"{a}:{b}" for a, b in res))
