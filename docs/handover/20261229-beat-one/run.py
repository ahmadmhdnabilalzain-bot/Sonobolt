"""Fetch songs and build them with a given code tree. Prints numbers only, never a name or title."""
import hashlib, json, os, shutil, sys, time
from pathlib import Path

W = Path(__file__).resolve().parent
os.environ.setdefault("OMP_NUM_THREADS", "2")
os.environ.setdefault("HF_HUB_OFFLINE", "1")


def sha(p):
    with open(p, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def fetch(numbers):
    sys.path.insert(0, str(W))
    import final_run
    sys.path[:0] = [str(W / "base/src"), str(W / "base/tools/stemtrain"), str(W / "base/tools/stemtrain/jobs")]
    store = final_run.Store()
    for n in numbers:
        work = W / "songs" / f"{n:02d}"
        if (work / "ok").is_file():
            continue
        shutil.rmtree(work, ignore_errors=True)
        work.mkdir(parents=True)
        recording, parts = store.fetch(n, work)
        (work / "ok").write_text(json.dumps({"recording": str(recording), "parts": str(parts)}))
        print(n, "fetched", flush=True)


def build(tree, n, out):
    tree, out = Path(tree).resolve(), Path(out)
    sys.path[:0] = [str(tree / "src"), str(tree / "tools/stemtrain"), str(tree / "tools/stemtrain/jobs")]
    from djai.lean.song_check import engine
    found = json.loads((W / "songs" / f"{n:02d}" / "ok").read_text())
    started = time.time()
    builder = engine.Builder(Path(found["recording"]), Path(found["parts"]), out)
    report = builder.build([])
    builder.close()
    path = (report.get("output") or {}).get("path")
    one = report.get("one_tempo") or {}
    summary = {"song": n, "status": report.get("status"), "minutes": round((time.time() - started) / 60, 1),
               "sha256": sha(path) if path and Path(path).is_file() else None,
               "beat_one": one.get("beat_one"), "count_place": {k: (one.get("count_place") or {}).get(k) for k in ("state", "sixteenths", "chooses", "why")},
               "count_chosen": (one.get("count_chosen") or {}).get("sixteenths"), "one_move": one.get("one_move"), "bar_half": one.get("bar_half"), "deliver": report.get("deliver"), "deliver_reason": report.get("deliver_reason")}
    (out / "summary.json").write_text(json.dumps(summary, indent=1, default=float))
    print(json.dumps(summary, default=float))


if sys.argv[1] == "fetch":
    fetch([int(x) for x in sys.argv[2:]])
else:
    build(sys.argv[2], int(sys.argv[3]), sys.argv[4])
