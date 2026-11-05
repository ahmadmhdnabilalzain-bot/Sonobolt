"""Training: checkpoint and resume for machines that vanish, a spending limit, and pass/fail gates that stop the run.

    python -m djai.lean.stems_own.train MANIFEST OUT --budget-hours 200 --gates gates.json --stop-at 54600

There is deliberately no option to load outside weights: a run starts from random numbers or from its own checkpoint.
A gate failure stops training and writes the numbers. It never restarts by itself: the next step is finding the cause.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import signal
import subprocess
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np
import torch

from . import STEMS
from .data import DataError, MixDataset, MixRecipe, audit_files, audit_mixes, audited, collate, load_manifest, manifest_hash
from .model import ModelConfig, Separator, loss_fn, parameter_count


@dataclass(frozen=True)
class TrainConfig:
    examples: int = 2_730_000      # SCNet: 130 epochs x about 21,000 segments of 11 s = 30 M audio-seconds. See the plan
    batch: int = 2                 # fits 11 s on the 24 GB card we rent, by measured memory. See the plan; SCNet used 4
    lr: float = 3e-4               # SCNet's value with data beyond MUSDB, where it reports 5e-4 risks exploding gradients
    lr_end: float = 3e-6           # cosine to 1%: a pure function of step, so resume can't change it
    clip: float = 5.0              # outlier guard only. The throughput gate requires it to act on under 1% of steps
    ema: float = 0.999             # averages about the last 1,000 steps. Hybrid Demucs +0.20 dB at no compute
    seed: int = 1
    val_every: int = 5000          # steps, about 1.4 h at the expected speed, so a bad run shows early
    val_examples: int = 32         # 6 minutes of held-out audio per reading
    ckpt_minutes: float = 10.0     # a vanished machine loses at most this. A write takes seconds
    workers: int = 4
    model: dict = field(default_factory=lambda: ModelConfig().to_dict())
    recipe: dict = field(default_factory=lambda: asdict(MixRecipe()))

    @property
    def steps(self) -> int:
        return self.examples // self.batch


def recipe_of(d: dict) -> MixRecipe:
    return MixRecipe(**{k: tuple(v) if isinstance(v, list) else v for k, v in d.items()})


def lr_at(step: int, cfg: TrainConfig) -> float:
    return cfg.lr_end + 0.5 * (cfg.lr - cfg.lr_end) * (1.0 + math.cos(math.pi * min(step / max(cfg.steps, 1), 1.0)))


def sdr_db(est: np.ndarray, ref: np.ndarray) -> float:
    """Plain SDR, no scaling allowed, as in ``tools/qa/stembench/bench.py``."""
    return float(10 * np.log10(((ref.astype(np.float64) ** 2).sum() + 1e-12)
                               / (((est.astype(np.float64) - ref) ** 2).sum() + 1e-12)))


@torch.no_grad()
def evaluate(model: Separator, ds: MixDataset, device: torch.device, count: int) -> dict:
    """Known-stem SDR per stem on held-out stems, in dB. One fixed list of mixes, so numbers are comparable across the run."""
    model.eval()
    ests, refs = [], []
    for i in range(count):
        mix, y = ds[i]
        ests.append(model(torch.from_numpy(mix)[None].to(device))[0].cpu().numpy())
        refs.append(y)
    model.train()
    e, r = np.stack(ests), np.stack(refs)
    return {s: round(sdr_db(e[:, k], r[:, k]), 2) for k, s in enumerate(STEMS)}


def save_atomic(state: dict, path: Path) -> None:
    """Write beside the target, then rename. A kill mid-write can't damage the last good file."""
    tmp = path.with_suffix(".tmp")
    torch.save(state, tmp)
    with open(tmp, "r+b") as f:
        os.fsync(f.fileno())
    if path.exists():
        os.replace(path, path.with_name("previous.pt"))
    os.replace(tmp, path)


def load_latest(out: Path) -> dict | None:
    """The newest checkpoint that reads, weights_only so a file can't run code."""
    for name in ("latest.pt", "previous.pt"):
        p = out / name
        if p.exists():
            try:
                return torch.load(p, map_location="cpu", weights_only=True)
            except Exception as exc:  # noqa: BLE001  a truncated file raises many types; the older one is the recovery
                print(f"{name} unreadable ({exc}); trying the older checkpoint", flush=True)
    return None


def code_commit() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True,
                              cwd=Path(__file__).parent).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def export_weights(ckpt: dict, path: Path) -> None:
    """The file ``infer.py`` loads: averaged weights plus the record that makes them provably ours."""
    torch.save({"state": ckpt["ema"], "model": ckpt["config"]["model"], "provenance": {
        "trained_from_scratch": True, "manifest_sha256": ckpt["manifest_sha256"], "code_commit": ckpt["commit"],
        "steps": ckpt["step"], "seed": ckpt["config"]["seed"]}}, path)


def gate_failures(gates: dict, step: int, sdrs: dict, read: set) -> list[str]:
    """Gates are {"step": {"drums": min_sdr_db, ...}} from a file written before the run. Each is read once, at its step.
    A missing or NaN reading fails, because it can't show a pass."""
    out = []
    for at, need in sorted(gates.items(), key=lambda kv: int(kv[0])):
        if int(at) <= step and at not in read:
            read.add(at)
            out += [f"step {at}: {s} {sdrs.get(s)} dB, needed {v}" for s, v in need.items() if not sdrs.get(s, float("nan")) >= v]
    return out


def same_settings(a: dict, b: dict) -> bool:
    """Everything that changes the result. Worker count doesn't, and differs between machines."""
    return {**a, "workers": 0} == {**b, "workers": 0}


def spent_seconds(out: Path) -> float:
    """Wall-clock time of every process so far. A vanished machine's stretch since its last checkpoint isn't here: at most ckpt_minutes."""
    p = out / "spend.jsonl"
    return sum(json.loads(ln)["wall_s"] for ln in p.read_text().splitlines()) if p.exists() else 0.0


def train(cfg: TrainConfig, manifest: str | Path, out: str | Path, *, device: str | None = None,
          budget_hours: float = 0.0, gates: dict | None = None, stop_after: int | None = None) -> dict:
    """Runs to the end, to a gate failure, to the budget, or to a spot notice. Returns the last record.
    ``stop_after`` saves and returns at that step, so spending goes in stages. The budget counts wall-clock time, all of it."""
    began = time.monotonic()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    marker = out / "GATE_FAILED.json"
    if marker.exists():
        raise RuntimeError(f"{marker} says this run failed a gate. Find the cause: rerunning won't. Delete it only by decision")
    dev = torch.device(device or ("cuda" if torch.cuda.is_available() else "cpu"))
    torch.manual_seed(cfg.seed)
    items = load_manifest(manifest)
    m_hash = manifest_hash(manifest)
    recipe = recipe_of(cfg.recipe)
    train_ds = MixDataset(items, "train", recipe, cfg.seed, cfg.examples)
    val_ds = MixDataset(items, "val", recipe, cfg.seed)
    model = Separator(ModelConfig.from_dict(cfg.model)).to(dev)
    ema = {k: v.clone() for k, v in model.state_dict().items()}
    opt = torch.optim.Adam(model.parameters(), lr=cfg.lr)
    step, seconds, read = 0, 0.0, set()

    ckpt = load_latest(out)
    if not ckpt:                          # before any money goes on training: the files, then what training will really see
        problems = audit_files(items, deep=False)
        problems += audit_mixes(train_ds, count=16)["problems"] + audit_mixes(val_ds, count=8)["problems"]
        if problems:
            raise DataError("audit failed:\n" + "\n".join(problems[:50]))
        if not train_ds.bpms:
            print("no tempo shared across drums, bass and other: beat-locked mixes won't happen", flush=True)
    if ckpt:
        if ckpt["manifest_sha256"] != m_hash:
            raise ValueError("this checkpoint was trained on a different manifest: start a new directory")
        if not same_settings(ckpt["config"], asdict(cfg)):
            raise ValueError("this checkpoint was trained with different settings: start a new directory")
        model.load_state_dict(ckpt["model"])
        ema = {k: v.to(dev) for k, v in ckpt["ema"].items()}
        opt.load_state_dict(ckpt["optimizer"])
        step, seconds, read = ckpt["step"], ckpt["seconds"], set(ckpt["gates_read"])
        print(f"resumed at step {step}", flush=True)

    log_path = out / "history.jsonl"
    if log_path.exists():                 # a killed run may have logged past its last checkpoint
        lines = log_path.read_text().splitlines()
        if lines and not lines[-1].endswith("}"):     # cut off mid-write
            lines.pop()
        log_path.write_text("".join(ln + "\n" for ln in lines if json.loads(ln)["step"] <= step))

    def record_spend() -> None:
        nonlocal last_spend
        now = time.monotonic()
        with open(out / "spend.jsonl", "a") as f:
            f.write(json.dumps({"step": step, "wall_s": round(now - last_spend, 1)}) + "\n")
        last_spend = now

    def checkpoint() -> None:
        record_spend()
        save_atomic({"model": model.state_dict(), "ema": ema, "optimizer": opt.state_dict(), "step": step,
                     "seconds": seconds, "gates_read": sorted(read), "config": asdict(cfg),
                     "manifest_sha256": m_hash, "commit": code_commit()}, out / "latest.pt")

    def log(rec: dict) -> None:
        with open(log_path, "a") as f:
            f.write(json.dumps(rec) + "\n")

    last_spend = began
    budget_end = began + budget_hours * 3600 - spent_seconds(out)
    term = {"seen": False}
    signal.signal(signal.SIGTERM, lambda *_: term.update(seen=True))     # spot notice: save, then leave

    loader = torch.utils.data.DataLoader(       # examples by global index: a resumed run sees the same data
        train_ds, batch_size=cfg.batch, sampler=range(step * cfg.batch, cfg.examples), drop_last=True,
        num_workers=cfg.workers, collate_fn=collate, persistent_workers=cfg.workers > 0, pin_memory=dev.type == "cuda")
    amp = dev.type == "cuda"
    model.train()
    last_save = time.monotonic()
    rec = {"step": step}
    stopped = "finished"
    try:
        for mix_np, y_np in loader:
            started = time.monotonic()
            mix, y = torch.from_numpy(mix_np).to(dev), torch.from_numpy(y_np).to(dev)
            rms = mix.pow(2).mean(dim=(1, 2), keepdim=True).sqrt().clamp_min(1e-5)[:, None]
            for g in opt.param_groups:
                g["lr"] = lr_at(step, cfg)
            opt.zero_grad(set_to_none=True)
            with torch.autocast(dev.type, dtype=torch.bfloat16, enabled=amp):
                est = model(mix)
            loss = loss_fn(est.float() / rms, y / rms)
            if not torch.isfinite(loss):
                log({"step": step, "stopped": "loss not finite"})
                raise FloatingPointError(f"loss is not finite at step {step}. Last good checkpoint kept; find the cause")
            loss.backward()
            grad = float(torch.nn.utils.clip_grad_norm_(model.parameters(), cfg.clip))
            if not math.isfinite(grad):           # stepping would poison the optimizer for good, and the checkpoint with it
                log({"step": step, "stopped": "gradient not finite"})
                raise FloatingPointError(f"gradient is not finite at step {step}. Last good checkpoint kept; find the cause")
            opt.step()
            step += 1
            seconds += time.monotonic() - started
            with torch.no_grad():
                # the short window early on keeps random starting weights out of the average: the CPU proof read them
                decay = min(cfg.ema, (1 + step) / (10 + step))
                for k, v in model.state_dict().items():
                    ema[k] = ema[k] * decay + v.detach() * (1 - decay)
            rec = {"step": step, "loss": round(loss.item(), 5), "grad": round(grad, 3), "lr": round(lr_at(step, cfg), 7),
                   "s": round(seconds, 1)}
            if step % cfg.val_every == 0:
                live = {k: v.clone() for k, v in model.state_dict().items()}
                model.load_state_dict(ema)
                rec["val_sdr"] = evaluate(model, val_ds, dev, cfg.val_examples)
                model.load_state_dict(live)
                failed = gate_failures(gates or {}, step, rec["val_sdr"], read)
                if failed:
                    rec["gate_failed"] = failed
                    stopped = "gate failed: " + "; ".join(failed)
                    marker.write_text(json.dumps(rec, indent=1))     # before the save: a kill in between can't undo the stop
            log(rec)
            over_budget = budget_hours and time.monotonic() >= budget_end
            if stopped != "finished" or term["seen"] or step == stop_after or over_budget:
                checkpoint()
                if stopped == "finished":
                    stopped = "spot notice" if term["seen"] else "budget reached" if over_budget else "stopped"
                break
            if time.monotonic() - last_save >= cfg.ckpt_minutes * 60:
                checkpoint()
                last_save = time.monotonic()
    except BaseException:                 # out of memory, a dead worker, a bad number: this stretch was still paid for
        record_spend()
        raise
    if stopped == "finished":
        checkpoint()
    # weights.pt only for a finished run. A staged stop exports too, because the judge reads it before more money is spent.
    export_weights(torch.load(out / "latest.pt", map_location="cpu", weights_only=True),
                   out / ("weights.pt" if stopped == "finished" else "weights_partial.pt"))
    rec["stopped"] = stopped
    print(json.dumps(rec), flush=True)
    return rec


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("manifest")
    ap.add_argument("out")
    ap.add_argument("--budget-hours", type=float, required=True, help="stop and save after this much training time")
    ap.add_argument("--gates", required=True, help="JSON file of pass/fail gates, written before the run")
    ap.add_argument("--stop-at", type=int, help="save, export and leave at this step: the next stage of spending is a decision. Each stage names a later step")
    ap.add_argument("--batch", type=int, default=TrainConfig.batch)
    ap.add_argument("--workers", type=int, default=TrainConfig.workers)
    a = ap.parse_args(argv)
    gates = json.loads(Path(a.gates).read_text())
    if not audited(a.manifest):
        raise SystemExit(f"run the data gate first: python -m djai.lean.stems_own.data {a.manifest}")
    cfg = TrainConfig(batch=a.batch, workers=a.workers)
    params = parameter_count(Separator(ModelConfig.from_dict(cfg.model)))
    print(f"{params / 1e6:.1f} M parameters, {cfg.steps} steps", flush=True)
    rec = train(cfg, a.manifest, a.out, budget_hours=a.budget_hours, gates=gates, stop_after=a.stop_at)
    return 3 if rec["stopped"].startswith("gate failed") else 0


if __name__ == "__main__":
    sys.exit(main())
