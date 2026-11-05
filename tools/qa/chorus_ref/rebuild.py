"""Rebuild structure for all tracks (write=False) into tracks/NN/<out>; parallel."""
import os
WORK = os.environ.get("DJAI_WORK", "/home/claude/work")
import json, sys, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
W = Path(WORK) / "tracks"
OUT = sys.argv[1] if len(sys.argv) > 1 else "structure_exp.json"
IDS = sys.argv[2].split(",") if len(sys.argv) > 2 else None

def one(d):
    import os
    from djai.lean.structure import run_track
    for k, v in json.loads(os.environ.get("DJ_EXP", "{}")).items():
        for name, mod in list(sys.modules.items()):      # a rule constant lives in a submodule, some are imported
            if name.startswith("djai.lean.structure") and hasattr(mod, k):
                setattr(mod, k, v)
    t = time.time()
    st = run_track(d, offline=True, write=False, section_labels=os.environ.get("DJ_LABELS") == "1")
    (d / OUT).write_text(json.dumps(st, indent=1, ensure_ascii=False))
    return d.name, round(time.time() - t, 1)

if __name__ == "__main__":
    dirs = [d for d in sorted(W.iterdir()) if d.name.isdigit() and int(d.name) <= 30 and (IDS is None or d.name in IDS)]
    with ProcessPoolExecutor(3) as ex:
        res = list(ex.map(one, dirs))
    print(" ".join(f"{a}:{b}" for a, b in res))
