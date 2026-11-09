#!/usr/bin/env python3
"""Stem benchmark, the GitHub-runner side: tools/qa/gpu_test/driver.py (its safety rules unchanged: Secure Cloud,
no GitHub token on the pod, throwaway SSH key, self-deletion, cleanup by name) with this run's limits and inputs.

Commands: dryrun, run (paid), cleanup. The owner's US$3 holds across dispatches as a balance floor (spend.json:
the balance before the first paid pod minus 3.00). A pod's life is cut so its worst case stays above the floor, and
no pod starts when that leaves under an hour. Nothing to update by hand. The pod fetches MUSDB18-HQ itself (pod.py).
"""
import importlib.util
import json
import os
import subprocess
import sys
import time
from pathlib import Path

_spec = importlib.util.spec_from_file_location("gpu_test_driver", Path(__file__).resolve().parents[1] / "qa/gpu_test/driver.py")
D = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(D)

D.POD_NAME = "sonobolt-stem-bench"         # cleanup touches this name only
D.MAX_PRICE = 0.50
# worst case 5 h x (0.27 + 0.02) = US$1.45, inside the US$3 cap; never past this GitHub job's own 6 h
D.POD_LIMIT_S = int(min(5 * 3600, 340 * 60 - (time.time() - int(os.environ.get("JOB_T0") or time.time())) - 15 * 60))
FLOOR = json.loads((Path(__file__).parent / "spend.json").read_text(encoding="utf-8"))["balance_floor_usd"]
D.DISK_USD_PER_HR = 0.02                    # 120 GB container disk
D.SONGS = ("05", "14", "18", "25", "26", "28", "30")
D.BOOT = D.BOOT.replace("tools/qa/gpu_test/pod.py", "tools/stemlab/pod.py")
# the A5000 the owner named, else its 20 GB Ampere sibling (out of Secure stock on 8 Nov); the card used is recorded
CARDS = ("NVIDIA RTX A5000", "NVIDIA RTX A4500")
D.plan = lambda rows: sorted((r for r in rows if r["id"] in CARDS and r["stock"] in ("High", "Medium", "Low")), key=lambda r: CARDS.index(r["id"]))
_rest, _prepare = D.rest, D.prepare


def rest(method, path, body=None):
    if method == "POST" and path == "/pods":    # room for every model's stems at once, and CPUs for the judge
        body = {**body, "containerDiskInGb": 120, "minVCPUPerGPU": 6, "minRAMPerGPU": 24}
    return _rest(method, path, body)


def prepare():
    """The gpu_test inputs plus tools/stemlab and the windows file."""
    k = _prepare()
    subprocess.run(["git", "archive", "--format=tar.gz", "-o", "code.tgz", "HEAD", "constraints-lean.txt", "tools/qa/gpu_test",
                    "tools/stemlab", "docs/stems-lab/s9/final/windows.json", "src/djai/__init__.py", "src/djai/lean"], check=True)
    return k


D.rest, D.prepare = rest, prepare
_run = D.run


def run():
    typed, opening = float(os.environ["BASELINE_BALANCE"]), D.balance()
    if abs(typed - opening) > 0.01:     # a stale baseline would hide earlier spend from the cap
        print(f"STOP: typed baseline {typed:.4f} is not the balance {opening:.4f}")
        return 1
    room = opening - FLOOR             # what may still be spent; the cap check in D.run uses it, the pod's life fits it
    D.SPEND_CAP = room
    D.POD_LIMIT_S = int(min(D.POD_LIMIT_S, room / (D.MAX_PRICE + D.DISK_USD_PER_HR) * 3600))
    if D.POD_LIMIT_S < 3600:
        print(f"STOP: only {D.POD_LIMIT_S} s of pod time fits the job and the floor {FLOOR}")
        return 1
    return _run()


if __name__ == "__main__":
    sys.exit({"dryrun": D.dryrun, "run": run, "cleanup": D.cleanup}[sys.argv[1]]())
