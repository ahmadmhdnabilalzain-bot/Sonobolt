"""Score ep_17 (and a fine-tuned drums model) on the pre-registered windows of ``gates.py``. CPU or GPU, nothing paid,
no audio leaves the machine; clips and stems stay in OUT and are never committed.

usage: PYTHONPATH=src python tools/stemtrain/evaluate.py OUT [--arms cascade direct ft] [--sets edm metal world launch]
           [--ft CKPT --ft-yaml YAML] [--root LICENCE_SAFE_DIR] [--launch-dir DIR]
       PYTHONPATH=src python tools/stemtrain/evaluate.py OUT --summary

Arms run through the product's own ``stems_local.separate`` (clean-up on, bass off): ``cascade`` is today's recipe
(SYH vocals, ep_17 drums on the mix minus them), ``direct`` is ep_17 drums and vocals on the plain mix (FINETUNE-PLAN
2.1's "ep_17 | ep_17" row), ``ft`` is ``cascade`` with the fine-tuned drums model. Scores: ``check_full`` with
Mega53 references and, on licence-safe windows, truth mode. Rows go to OUT/results.jsonl; a rerun skips done rows.

A window whose track is incomplete on disk (a pack the fetch could not get) or whose audio cannot be read is skipped,
counted and its reason written to OUT/skipped.json; the run goes on with the others. Exit code 1 when no window was
scored at all, so a run that scored nothing never looks like success.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "qa"))
sys.path.insert(0, str(HERE.parent / "qa" / "stembench"))
import gates  # noqa: E402
import licence_safe as LS  # noqa: E402
from stems_heldout import Cached  # noqa: E402

from djai.lean import stems_local as L  # noqa: E402
from djai.lean.ears.stemcheck_full import check_full  # noqa: E402

DEFAULT_LAUNCH = Path(r"C:\Users\Opera\Projects\DJAI-lean\stemlab\s9\final")
SECONDS = 30
PAIRS = ("vocals_in_drums", "melody_in_drums", "vocals_in_melody", "drums_in_melody", "drums_in_vocals",
         "melody_in_vocals")
L.MODELS["mega_ref"] = {**L.MODELS["mega"], "heads": ("vocal", "drums")}     # independent references
ARMS = {"cascade": {**L.RECIPES["cascade"]},
        "direct": {"passes": (("bsr4", None),), "vocals": {"bsr4.vocals": 1.0}, "drums": "bsr4.drums",
                   "bass": "mega.bass"},
        "ft": {**L.RECIPES["cascade"], "passes": (("syh", None), ("ft", "syh.vocals"), ("mega", None)),
               "drums": "ft.drums"}}


def register_ft(ckpt: Path, yaml_path: Path) -> None:
    """The fine-tuned one-head drums model as a ``stems_local`` model, pinned to the hash of the local files."""
    from djai.lean.filehash import sha256_file
    L.MODELS["ft"] = {"heads": ("drums",), "chunk": L.MODELS["bsr4"]["chunk"],
                      "ckpt": (Path(ckpt).resolve().as_uri(), sha256_file(ckpt)),
                      "yaml": (Path(yaml_path).resolve().as_uri(), sha256_file(yaml_path))}


def windows(sets: list[str], root: Path, launch_dir: Path) -> list[dict]:
    """Each window as {id, group, track}; the audio is cut on first use."""
    groups = {"edm": gates.EDM, "metal": gates.METAL, "world": gates.WORLD_FUNK}
    out = [{"id": t, "group": g, "kind": "licence"} for g in sets if g in groups for t in groups[g]]
    if "launch" in sets:
        out += [{"id": f"s{n}", "group": "launch", "kind": "launch", "path": launch_dir / f"w{n}.wav"}
                for n in gates.LAUNCH]
    return out


def cut(w: dict, root: Path, out: Path) -> tuple[Path, dict | None]:
    """The window's mix as a WAV, and its true stems (drums, vocals, melody = the rest) for licence-safe tracks."""
    d = out / "clips" / w["id"]
    mix_path = d / "mixture.wav"
    if w["kind"] == "launch":
        return w["path"], None
    if not mix_path.exists():
        entry = next(t for t in LS.load_index() if t["id"] == w["id"])
        st = LS.read_track(entry, root)
        a = (LS.windows(st, SECONDS, count=1) or [0])[0]
        st = {k: v[a:a + SECONDS * LS.RATE] for k, v in st.items()}
        silent = np.zeros_like(st["drums"])
        truth = {"drums": st["drums"], "vocals": st.get("vocals", silent),
                 "melody": st["melody"] + st.get("bass", silent)}
        d.mkdir(parents=True, exist_ok=True)
        for k, x in {**truth, "mixture": sum(st.values())}.items():
            sf.write(str(d / f"{k}.wav"), x, LS.RATE, subtype="FLOAT")
    truth = {k: sf.read(str(d / f"{k}.wav"), dtype="float32")[0] for k in ("drums", "vocals", "melody")}
    return mix_path, truth


def missing_files(w: dict, root: Path) -> list[str]:
    """The index files of a licence-safe window's track that are not on disk (empty for a launch window)."""
    if w["kind"] != "licence":
        return [] if Path(w["path"]).exists() else [str(w["path"])]
    entry = next((t for t in LS.load_index() if t["id"] == w["id"]), None)
    if entry is None:
        return [f"{w['id']}: not in the index"]
    return [f["path"] for f in entry["files"] if not (Path(root) / f["path"]).is_file()]


def references(mix: np.ndarray, loader) -> dict:
    """Mega53's drums and vocal heads on the mix; melody is the rest."""
    spec = L.MODELS["mega_ref"]
    y = L.overlap_add(loader("mega_ref", L.SETTINGS), mix.T, spec["chunk"], L.SETTINGS["overlap"], 2)
    vocals, drums = y[0].T, y[1].T
    return {"drums": drums, "vocals": vocals, "melody": mix - drums - vocals}


def slim(rep: dict) -> dict:
    """The parts of a ``check_full`` report the gates read."""
    row = {"score_full": rep["score_full"], "score_old": rep["score"],
           "leak": {p: {k: rep["leak"][p][k] for k in ("re_stem_db", "loop_safe_db")} for p in PAIRS}}
    if "truth" in rep:
        t = rep["truth"]["drums"]
        row.update(truth_drums_sdr=t["sdr_db"], truth_melody_in_drums_db=t["interference_db"]["melody"],
                   truth_vocals_in_drums_db=t["interference_db"]["vocals"], truth_bleedless=t["bleedless"])
    return row


def done_keys(path: Path) -> set:
    if not path.exists():
        return set()
    return {(r["window"], r["arm"]) for r in map(json.loads, path.read_text(encoding="utf-8").splitlines())}


def run(out: Path, arms: list[str], sets: list[str], root: Path, launch_dir: Path, only: list[str] | None = None) -> dict:
    """Scores every window it can. Returns {"windows", "scored", "skipped": [{"window", "reason"}]}, also written to
    OUT/skipped.json."""
    os.environ.setdefault("DJAI_STEM_CPU_RATE", "1000")     # a shared CPU must not trip the per-song time limit
    L.RECIPES.update(ARMS)
    results = out / "results.jsonl"
    done = done_keys(results)
    todo_windows = [w for w in windows(sets, root, launch_dir) if not only or w["id"] in only]
    skipped, scored = [], 0
    for w in todo_windows:
        todo = [a for a in arms if (w["id"], a) not in done]
        if not todo:
            scored += 1
            continue
        gone = missing_files(w, root)
        if gone:
            skipped.append({"window": w["id"], "group": w["group"], "reason": f"{len(gone)} file(s) not on disk, e.g. {gone[0]}"})
            print(f"skip {w['id']}: {skipped[-1]['reason']}", flush=True)
            continue
        try:
            mix_path, truth = cut(w, root, out)
            mix = sf.read(str(mix_path), dtype="float32", always_2d=True)[0]
        except (OSError, RuntimeError, ValueError) as e:      # soundfile's LibsndfileError is a RuntimeError
            skipped.append({"window": w["id"], "group": w["group"], "reason": f"unreadable: {type(e).__name__}: {e}"[:300]})
            print(f"skip {w['id']}: {skipped[-1]['reason']}", flush=True)
            continue
        loader = Cached()                                    # model outputs shared between arms of one window
        refs = references(mix, loader)
        for arm in todo:
            r = L.separate(mix_path, out / "stems" / w["id"] / arm, {"recipe": arm, "bass": False}, model_loader=loader)
            stems = {k: sf.read(str(r[k]), dtype="float32")[0] for k in ("drums", "vocals", "melody")}
            row = {"window": w["id"], "group": w["group"], "arm": arm,
                   **slim(check_full(mix, stems, L.SAMPLE_RATE, refs=refs, truth=truth))}
            with results.open("a", encoding="utf-8") as f:
                f.write(json.dumps(row) + "\n")
            print(json.dumps({k: row[k] for k in ("window", "arm", "score_full", "score_old")}), flush=True)
        scored += 1
    rep = {"windows": len(todo_windows), "scored": scored, "skipped": skipped}
    out.mkdir(parents=True, exist_ok=True)
    (out / "skipped.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
    print(f"{scored} of {len(todo_windows)} windows scored, {len(skipped)} skipped", flush=True)
    return rep


def rows_of(out: Path) -> list[dict]:
    return [json.loads(x) for x in (out / "results.jsonl").read_text(encoding="utf-8").splitlines()]


def gate0_summary(out: Path) -> dict:
    """Gate 0 from the ``cascade`` arm on the EDM windows. gilliaan was not run (licence), so the anchor is None. The
    windows skipped by ``run`` are listed with it, so n is never read without them."""
    rows = rows_of(out) if (out / "results.jsonl").exists() else []
    edm = [r for r in rows if r["group"] == "edm" and r["arm"] == "cascade"]
    sk = out / "skipped.json"
    skipped = json.loads(sk.read_text())["skipped"] if sk.exists() else []
    if not edm:
        return {"n": 0, "train": False, "why": "no EDM window was scored", "skipped": skipped}
    return {**gates.gate0_should_train(edm, None), "skipped": skipped}


PILOT_DROP_DB = 3.0      # DJAI-268: the first train-drums dispatch must cut the median melody-in-drums leak this much


def pilot_summary(out: Path) -> dict:
    """The drums pilot test (DJAI-268): on the EDM windows scored by both ``cascade`` (ep_17) and ``ft``, the median of
    (ep_17's melody-in-drums leak minus the fine-tuned one's), on the tonal-safe (re_stem_db) and loop-safe readings.
    Passes only when both medians are at least PILOT_DROP_DB. A measurement on these windows, not a probability."""
    rows = rows_of(out) if (out / "results.jsonl").exists() else []
    base = {r["window"]: r for r in rows if r["group"] == "edm" and r["arm"] == "cascade"}
    ft = {r["window"]: r for r in rows if r["group"] == "edm" and r["arm"] == "ft"}
    both = sorted(set(base) & set(ft))
    if not both:
        return {"n": 0, "pass": False, "why": "no EDM window scored by both arms"}
    drop = {rd: [base[w]["leak"]["melody_in_drums"][rd] - ft[w]["leak"]["melody_in_drums"][rd] for w in both]
            for rd in ("re_stem_db", "loop_safe_db")}
    med = {rd: round(float(np.median(v)), 2) for rd, v in drop.items()}
    return {"n": len(both), "windows": both, "median_drop_db": med, "bar_db": PILOT_DROP_DB,
            "drop_db": {rd: [round(x, 2) for x in v] for rd, v in drop.items()},
            "median_score_full": {"ep17": round(float(np.median([base[w]["score_full"] for w in both])), 2),
                                  "ft": round(float(np.median([ft[w]["score_full"] for w in both])), 2)},
            "pass": all(v >= PILOT_DROP_DB for v in med.values())}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--arms", nargs="+", default=["cascade"], choices=list(ARMS))
    ap.add_argument("--sets", nargs="+", default=["edm"], choices=["edm", "metal", "world", "launch"])
    ap.add_argument("--ft", type=Path)
    ap.add_argument("--ft-yaml", type=Path)
    ap.add_argument("--root")
    ap.add_argument("--launch-dir", type=Path, default=DEFAULT_LAUNCH)
    ap.add_argument("--only", nargs="+", help="window ids, e.g. s30")
    ap.add_argument("--summary", action="store_true")
    ap.add_argument("--pilot", action="store_true", help="the DJAI-268 drums pilot test from OUT's rows")
    a = ap.parse_args(argv)
    out = Path(a.out)
    LS.refuse_restricted(out, a.root or "", a.ft or "")
    if a.summary:
        print(json.dumps(gate0_summary(out), indent=1))
        return 0
    if a.pilot:
        print(json.dumps(pilot_summary(out), indent=1))
        return 0
    if "ft" in a.arms:
        register_ft(a.ft, a.ft_yaml)
    out.mkdir(parents=True, exist_ok=True)
    rep = run(out, a.arms, a.sets, LS.root_dir(a.root), a.launch_dir, a.only)
    return 0 if rep["scored"] else 1


if __name__ == "__main__":
    sys.exit(main())
