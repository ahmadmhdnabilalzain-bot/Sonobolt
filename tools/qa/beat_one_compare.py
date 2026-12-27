"""``file_check.check_start`` old against new on built files, each also started half a beat late. Numbers only.

    PYTHONPATH=src python tools/qa/beat_one_compare.py BUILD_DIR [BUILD_DIR ...] [--old REV]

``BUILD_DIR`` holds the MP3 and ``<NN>_qa.json`` of ``groove_build.build_song``; ``--old`` is the git revision whose
``file_check.py`` is "old". Exit 1 if a half-late copy passes that did not pass before, or a file that did not fail now does.
A file going from "not judged" to "FAIL" is listed too. Limit: the half-late copy is the file with its first half beat cut
off, not a file built half a beat off.

Result, 27 December 2026 (DJAI-523): a ``beat_one`` of three votes (low drum, whole-file backbeat, bass), commit 1f342b66,
was DROPPED. It passed nine development builds; on 19 others it helped none and weakened some, one half-late copy going
from FAIL to "not judged" with no vote for "on". The weak cue is the backbeat read from the full mix's mid band: it read
half a beat off on good files where the drum stem's snare did not. Do not retry such a rule without a better cue (the
backbeat from the drum stem is the candidate).
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

from djai.lean import file_check as new

ROOT = Path(__file__).resolve().parents[2]


def old_module(rev: str):
    source = subprocess.run(["git", "-C", str(ROOT), "show", f"{rev}:src/djai/lean/file_check.py"],
                            capture_output=True, check=True).stdout
    with tempfile.NamedTemporaryFile(suffix=".py", delete=False) as f:
        f.write(source)
    spec = importlib.util.spec_from_file_location("djai.lean._file_check_old", f.name)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    Path(f.name).unlink()
    return module


def word(check) -> str:
    return "pass" if check.passed else "FAIL" if check.judged else "not judged"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("builds", nargs="+", type=Path)
    ap.add_argument("--old", default="ab37da67")
    args = ap.parse_args()
    old = old_module(args.old)
    shifted_now_pass, now_fail = [], []
    start_votes = getattr(new, "start_votes", None)       # only a version that votes has it
    for d in args.builds:
        rep = json.loads(next(d.glob("*_qa.json")).read_text(encoding="utf-8"))
        if rep["status"] == "refused":
            print(d.name, "REFUSED")
            continue
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(next(d.glob("*.mp3"))), "-ac", "1", "-ar", str(new.ASR),
                              "-f", "f32le", "-"], capture_output=True, check=True).stdout
        x, bpm = np.frombuffer(raw, np.float32), rep["bpm"]
        parts = []
        for label, y in (("as built", x), ("half late", x[int(30 / bpm * new.ASR):])):
            before = old.check_start(y, bpm)
            after, votes = start_votes(y, bpm) if start_votes else (new.check_start(y, bpm), {})
            said = " ".join(f"{k} {v or '-'}" for k, v in votes.items()) or after.why
            parts.append(f"{label}: old {word(before)}, new {word(after)} ({said})")
            if label == "half late" and after.passed and not before.passed:
                shifted_now_pass.append(d.name)
            if label == "as built" and word(after) == "FAIL" and word(before) != "FAIL":
                now_fail.append(d.name)
        print(d.name, " | ".join(parts), flush=True)
    print(f"half-late copies that pass and did not before: {shifted_now_pass}; files that now FAIL as built: {now_fail}")
    sys.exit(1 if shifted_now_pass or now_fail else 0)


if __name__ == "__main__":
    main()
