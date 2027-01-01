"""One song built from zero at any commit, with its sha256 and the fault and "not known" lines of its intro-only sheet.
A build that did not finish is "not built": no sheet, no sha256.

    python tools/ops/gate.py WORK COMMIT NUMBER [NUMBER ...]

The byte gate of the songs the owner approved (docs/handover/2026-12-29.md). The engine is a separate worktree of COMMIT under
WORK, so the checkout may change meanwhile. Recording and parts come from the private releases; the recording is named
``S<number>.mp3`` because its name seeds the build. One build at a time: each takes about 7 GB. WORK lies outside the
repository. Only numbers are printed; audio and sheets stay in WORK.
"""
from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/ops"))
import final_run  # noqa: E402 - beside this file; it also names the release folders

APPROVED = {123: "867a439f6eac07f4c547f33c34624d70839b92aafb5deec065c40d0328dcbf02",
            69: "3f30cf755cda2b4684f8371562289b02b29cd332fd69b1737350c49fe6ea6037"}
BUILD = ("import sys; from djai.lean import groove_build as g; "
         "r = g.build_song(sys.argv[1], sys.argv[2], sys.argv[3], deck=True, sections=True, listen=False); print('status', r.get('status'))")


def inputs(work: Path, number: int) -> tuple[Path, Path]:
    """``S<number>.mp3`` and the folder with its six parts, fetched once."""
    song, stems = work / "in" / f"S{number}.mp3", work / "stems" / f"S{number}"
    if not (song.is_file() and stems.is_dir()):
        into = work / "fetch" / str(number)
        shutil.rmtree(into, ignore_errors=True)
        into.mkdir(parents=True)
        recording, measuring = final_run.Store().fetch(number, into)
        song.parent.mkdir(exist_ok=True)
        shutil.rmtree(stems, ignore_errors=True)
        stems.mkdir(parents=True)
        for part in [*measuring.iterdir(), *(p for p in measuring.parent.iterdir() if p.is_file())]:
            shutil.copyfile(part, stems / part.name)
        shutil.copyfile(recording, song)
        shutil.rmtree(into)
    return song, stems


def engine(work: Path, commit: str) -> Path:
    full = subprocess.run(["git", "-C", str(ROOT), "rev-parse", f"{commit}^{{commit}}"], capture_output=True, text=True, check=True).stdout.strip()
    tree = work / "engine" / full[:8]
    if not tree.is_dir():
        subprocess.run(["git", "-C", str(ROOT), "worktree", "add", "-q", "--detach", str(tree), full], check=True)
    return tree


def main(argv: list[str]) -> int:
    if len(argv) < 3:
        print(__doc__)
        return 2
    work = Path(argv[0]).resolve()
    if work == ROOT or ROOT in work.parents:
        print("WORK must lie outside the repository")
        return 2
    work.mkdir(parents=True, exist_ok=True)
    tree, wrong = engine(work, argv[1]), 0
    env = {**os.environ, "PYTHONPATH": str(tree / "src"), "OMP_NUM_THREADS": "2", "HF_HUB_OFFLINE": "1"}
    for number in map(int, argv[2:]):
        song, stems = inputs(work, number)
        out = work / tree.name / f"S{number}"
        shutil.rmtree(out, ignore_errors=True)
        out.parent.mkdir(exist_ok=True)
        started = time.monotonic()
        said = out.parent / f"S{number}.log"
        with open(said, "w") as log:
            ended = subprocess.run([sys.executable, "-W", "ignore", "-c", BUILD, song, stems, out], cwd=tree, env=env, stdout=log, stderr=log,
                                   check=False).returncode
        # killed or crashed: a file it left is an earlier try, not what this engine makes
        if ended or not any(line.startswith("status ") for line in said.read_text(errors="replace").splitlines()):
            print(f"{tree.name}  {number}  not built (the build ended with {ended})  {(time.monotonic() - started) / 60:.1f} min", flush=True)
            wrong += 1
            continue
        with open(said, "a") as log:
            subprocess.run([sys.executable, "-W", "ignore", "-m", "djai.lean.song_check", out, "--intro-only", "--out", f"{out}-sheet"],
                           cwd=tree, env=env, stdout=log, stderr=log, check=False)
        files = sorted(out.glob("*.mp3"))
        digest = hashlib.sha256(files[0].read_bytes()).hexdigest() if files else None
        same = "" if number not in APPROVED else "  APPROVED BYTES" if digest == APPROVED[number] else "  NOT THE APPROVED BYTES"
        wrong += number in APPROVED and digest != APPROVED[number] or digest is None
        print(f"{tree.name}  {number}  {(digest or 'no file')[:12]}{same}  {(time.monotonic() - started) / 60:.1f} min", flush=True)
        for sheet in sorted(Path(f"{out}-sheet").glob("*.txt")):
            for line in sheet.read_text(encoding="utf-8").splitlines():
                if "[fault]" in line or "not known:" in line:
                    print("   ", line.strip()[:220], flush=True)
    return int(wrong > 0)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
