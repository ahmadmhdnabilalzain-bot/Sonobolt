"""Does a run that stops at a pod's deadline and continues in the next dispatch train the same as one straight run?

usage: PYTHONPATH=src python tools/stemtrain/resume_check.py CONFIG WEIGHTS DATA OUT [--steps 4] [--chunk 44100] [--batch 1]

Runs ``train.train`` for ``--steps`` steps straight, then the same with a deadline already past (it stops after one
step and writes the resume files) followed by ``--resume``. Writes OUT/resume_check.json: both loss sequences, the
largest loss difference, the largest weight difference of the final models and the resume files' sizes (each must stay
under GitHub's 2 GiB release-asset limit). Validation is off (no validation songs are read). CPU or GPU.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import train as T  # noqa: E402


def losses(out: Path) -> list[float]:
    return [r["loss"] for r in map(json.loads, (out / "log.jsonl").read_text().splitlines()) if "loss" in r]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("config", type=Path)
    ap.add_argument("weights", type=Path)
    ap.add_argument("data", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--steps", type=int, default=4)
    ap.add_argument("--chunk", type=int, default=44100)
    ap.add_argument("--batch", type=int, default=1)
    a = ap.parse_args(argv)
    cfg = T.read_yaml(a.config)
    cfg["training"]["batch_size"] = a.batch
    cfg["training"]["workers"] = 0
    straight, split = a.out / "straight", a.out / "split"
    T.train(cfg, a.weights, a.data, straight, a.steps, a.chunk, val_songs=0)
    first = T.train(cfg, a.weights, a.data, split, a.steps, a.chunk, val_songs=0, deadline_at=time.time() - 1)
    sizes = {f.name: f.stat().st_size for f in split.glob("resume-*.pt")}
    second = T.train(cfg, a.weights, a.data, split, a.steps, a.chunk, val_songs=0, resume=split)
    la, lb = losses(straight), losses(split)
    ea = torch.load(straight / f"{cfg['base']['head']}_ep0.ckpt", weights_only=True)
    eb = torch.load(split / f"{cfg['base']['head']}_ep0.ckpt", weights_only=True)
    rep = {"steps": a.steps, "chunk": a.chunk, "batch": a.batch, "first_dispatch": first["position"],
           "first_stopped": first["stopped"], "second_stopped": second["stopped"], "dispatches": second["dispatches"],
           "losses_straight": la, "losses_split": lb,
           "max_loss_diff": max(abs(x - y) for x, y in zip(la, lb)) if len(la) == len(lb) else None,
           "max_ema_weight_diff": max(float((ea[k].float() - eb[k].float()).abs().max()) for k in ea),
           "resume_bytes": sizes, "under_2gib": all(v < 2 ** 31 for v in sizes.values())}
    (a.out / "resume_check.json").write_text(json.dumps(rep, indent=1))
    print(json.dumps(rep, indent=1))
    return 0 if rep["max_loss_diff"] is not None and rep["under_2gib"] else 1


if __name__ == "__main__":
    sys.exit(main())
