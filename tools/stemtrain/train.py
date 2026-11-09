"""Fine-tune ep_17's drums head on synthetic EDM (docs/stems/FINETUNE-PLAN.md 3.4). Our own loop; the model is the
vendored MIT BS-RoFormer (``djai.lean.bs_roformer``, notices in third_party/bs-roformer) with its own loss (L1 plus
multi-resolution STFT, as both parents used).

usage:
  python tools/stemtrain/train.py render CONFIG SOURCES DATA [--workers N] [--train N --val N --seconds S]
  python tools/stemtrain/train.py preflight CONFIG WEIGHTS
  python tools/stemtrain/train.py train CONFIG WEIGHTS DATA OUT [--max-steps N] [--chunk N] [--val-songs N]
                                        [--lr X] [--fixed-batch] [--spent USD]

``render`` writes DATA/train and DATA/val (synth.py with sources.json's files). ``preflight`` proves the one-head
model's output is ep_17's drums head. ``train`` stops at the pre-declared rules (run_a.yaml) or when the pod's money
runs out, and writes the EMA weights per epoch as plain tensors (``weights_only`` loads), with a config that
``stems_local.load_model`` reads, plus log.jsonl and summary.json.
"""
from __future__ import annotations

import argparse
import json
import multiprocessing as mp
import sys
import time
from pathlib import Path

import numpy as np
import soundfile as sf
import torch
import yaml
from torch.optim.swa_utils import AveragedModel, get_ema_multi_avg_fn
from torch.utils.data import DataLoader, Dataset

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "qa" / "stembench"))
import licence_safe as LS  # noqa: E402
import sources  # noqa: E402
import synth  # noqa: E402

from djai.lean import stems_local as L  # noqa: E402
from djai.lean.bs_roformer.bs_roformer import BSRoformer  # noqa: E402
from djai.lean.ears.stemcheck_full import bleed_full  # noqa: E402
from djai.lean.filehash import sha256_file  # noqa: E402


class _Loader(yaml.SafeLoader):
    """MSST configs write band tuples as ``!!python/tuple``; nothing else non-safe is accepted."""


_Loader.add_constructor("tag:yaml.org,2002:python/tuple", lambda ld, n: tuple(ld.construct_sequence(n)))


def read_yaml(path: Path) -> dict:
    return yaml.load(Path(path).read_text(encoding="utf-8"), Loader=_Loader)  # noqa: S506 -- SafeLoader subclass


# --------------------------------------------------------------------------- model
def base_files(cfg: dict, weights: Path) -> tuple[Path, Path]:
    """ep_17's checkpoint and config, refused unless they hash to the pinned values (train loads only these)."""
    b = cfg["base"]
    pairs = ((Path(weights) / b["ckpt"], b["ckpt_sha256"]), (Path(weights) / b["yaml"], b["yaml_sha256"]))
    for path, want in pairs:
        if sha256_file(path) != want:
            raise SystemExit(f"{path.name}: sha256 is not the pinned ep_17 value")
    return pairs[0][0], pairs[1][0]


def one_head_config(base: dict, head: str) -> dict:
    """ep_17's config with one output: ``head``. ``stems_local.load_model`` reads ``target_instrument``."""
    conf = json.loads(json.dumps(base))
    conf["model"] = {**base["model"], "num_stems": 1}
    conf["training"] = {**base["training"], "instruments": [head, "other"], "target_instrument": head}
    return conf


def head_state(state: dict, index: int) -> dict:
    """Shared weights plus mask estimator ``index`` renamed to estimator 0."""
    src = f"mask_estimators.{index}."
    return {k.replace(src, "mask_estimators.0."): v for k, v in state.items()
            if not k.startswith("mask_estimators.") or k.startswith(src)}


def build_model(cfg: dict, weights: Path, torch_checkpoint: bool = False) -> tuple[BSRoformer, dict]:
    ckpt, cfg_path = base_files(cfg, weights)
    base = read_yaml(cfg_path)
    head = cfg["base"]["head"]
    conf = one_head_config(base, head)
    model = BSRoformer(**{**conf["model"], "use_torch_checkpoint": torch_checkpoint})
    state = torch.load(ckpt, map_location="cpu", weights_only=True)
    model.load_state_dict(head_state(state, base["training"]["instruments"].index(head)), strict=True)
    return model, conf


def as_batch_fn(model: torch.nn.Module, device: str):
    """``stems_local`` model interface: chunks (b, 2, t) -> stems (b, 1, 2, t)."""
    @torch.no_grad()
    def run(chunks: np.ndarray) -> np.ndarray:
        y = model(torch.from_numpy(chunks).to(device)).float().cpu().numpy()
        return y[:, None] if y.ndim == 3 else y
    return run


# --------------------------------------------------------------------------- data
_POOL, _GROOVES = None, None


def _init_worker(src: str, split: str) -> None:
    global _POOL, _GROOVES
    _POOL = sources.load_pool(Path(src))
    _GROOVES = sources.load_grooves(Path(src) / sources.GROOVE["file"], split)


def _render_one(job: tuple[int, str, float]) -> None:
    seed, folder, seconds = job
    synth.write(synth.render(seed, seconds, _POOL, _GROOVES), Path(folder) / f"{seed:07d}")


def render_set(src: Path, folder: Path, count: int, seed0: int, split: str, seconds: float, workers: int) -> None:
    """``count`` songs with seeds ``seed0 + i``; a song already on disk is kept (a rerun resumes)."""
    LS.refuse_restricted(src, folder)
    jobs = [(seed0 + i, str(folder), seconds) for i in range(count) if not (folder / f"{seed0 + i:07d}" / "vocals.wav").exists()]
    with mp.Pool(workers, _init_worker, (str(src), split)) as p:
        p.map(_render_one, jobs, chunksize=1)


def read_song(folder: Path, start: int = 0, frames: int = -1) -> dict[str, np.ndarray]:
    stems = {k: sf.read(str(folder / f"{k}.wav"), start=start, frames=frames, dtype="float32", always_2d=True)[0]
             for k in synth.STEMS}
    return {**stems, "mixture": sum(stems.values())}


class Songs(Dataset):
    """Random aligned chunks of rendered songs: (mixture, drums), each (2, chunk). Each stem's loudness is scaled by
    0.5 to 1.5 (MSST's built-in loudness augmentation); no stems are swapped between songs, which would break the
    sidechain timing the data teaches. ``fixed``: every item is the same chunk (the smoke test's overfit check)."""

    def __init__(self, folder: Path, chunk: int, length: int, seed: int, fixed: bool = False):
        self.dirs = sorted(d for d in Path(folder).iterdir() if d.is_dir())
        LS.refuse_restricted(folder, *self.dirs)        # MUSDB and other research-only sets never train (DJAI-212)
        self.frames = [sf.info(str(d / "drums.wav")).frames for d in self.dirs]
        self.chunk, self.length, self.seed, self.fixed = chunk, length, seed, fixed

    def __len__(self) -> int:
        return self.length

    def __getitem__(self, i: int):
        rng = np.random.default_rng((self.seed, 0 if self.fixed else i))
        j = rng.integers(len(self.dirs))
        start = int(rng.integers(0, max(1, self.frames[j] - self.chunk)))
        song = read_song(self.dirs[j], start, self.chunk)
        gains = {k: 1.0 if self.fixed else rng.uniform(0.5, 1.5) for k in synth.STEMS}
        drums = song["drums"] * gains["drums"]
        mix = sum(song[k] * g for k, g in gains.items())
        return torch.from_numpy(mix.T.copy()), torch.from_numpy(drums.T.copy())


# --------------------------------------------------------------------------- training
def sdr(ref: np.ndarray, est: np.ndarray) -> float:
    return float(10 * np.log10(np.sum(ref ** 2) / (np.sum((ref - est) ** 2) + 1e-12) + 1e-12))


def validate(model: torch.nn.Module, songs: list[Path], device: str, chunk: int) -> dict:
    """Mean drums SDR and bleedless over full held-out songs (overlap 2, as the product)."""
    model.eval()
    fn, scores = as_batch_fn(model, device), []
    for d in songs:
        s = read_song(d)
        est = L.overlap_add(fn, s["mixture"].T, chunk, 2.0, 1, batch=4)[0].T
        scores.append((sdr(s["drums"], est), bleed_full(est, s["drums"])["bleedless"]))
    model.train()
    a = np.array(scores)
    return {"sdr": float(a[:, 0].mean()), "bleedless": float(a[:, 1].mean()), "n": len(songs)}


def train_step(model, opt, scaler, mix, drums, amp: bool, clip: float) -> float:
    """One optimiser step on the model's own loss. fp16 autocast with a scaler on CUDA; plain fp32 elsewhere."""
    with torch.autocast(mix.device.type, dtype=torch.float16, enabled=amp):
        loss = model(mix, target=drums[:, None])          # (b, 2, t) -> (b, 1 stem, 2, t)
    scaler.scale(loss).backward()
    if clip:
        scaler.unscale_(opt)
        torch.nn.utils.clip_grad_norm_(model.parameters(), clip)
    scaler.step(opt)
    scaler.update()
    opt.zero_grad(set_to_none=True)
    return float(loss.detach())


def budget_seconds(cfg: dict, spent_usd: float) -> float:
    """Training time left before the run's ceiling, less the margin for validation, upload and stopping."""
    b = cfg["budget"]
    return (b["ceiling_usd"] - b["margin_usd"] - spent_usd) / b["usd_per_hour"] * 3600


def should_stop(history: list[dict], patience: int, bleed_drop: float) -> str | None:
    """The pre-declared stop rule on validation: no SDR rise for ``patience`` epochs, or bleedless down too far."""
    best = max(range(len(history)), key=lambda i: history[i]["sdr"])
    if len(history) - 1 - best >= patience:
        return f"no SDR rise for {patience} epochs"
    if history[0]["bleedless"] - history[-1]["bleedless"] > bleed_drop:
        return f"bleedless fell more than {bleed_drop}"
    return None


def train(cfg: dict, weights: Path, data: Path, out: Path, max_steps: int | None = None, chunk: int | None = None,
          val_songs: int | None = None, lr: float | None = None, fixed: bool = False, spent_usd: float = 0.0) -> dict:
    t = cfg["training"]
    started = time.monotonic()
    torch.manual_seed(t["seed"])
    device = "cuda" if torch.cuda.is_available() else "cpu"
    amp = t["amp"] and device == "cuda"
    chunk = chunk or t["chunk"]
    model, conf = build_model(cfg, weights, t["torch_checkpoint"])
    model.to(device).train()
    ema = AveragedModel(model, multi_avg_fn=get_ema_multi_avg_fn(t["ema"]))
    opt = torch.optim.Adam(model.parameters(), lr=lr or t["lr"])
    scaler = torch.amp.GradScaler(device, enabled=amp)
    steps = max_steps or t["steps_per_epoch"]
    loader = DataLoader(Songs(data / "train", chunk, steps * t["batch_size"], t["seed"], fixed), t["batch_size"],
                        num_workers=0 if fixed else t["workers"], pin_memory=device == "cuda")
    val = sorted(d for d in (data / "val").iterdir() if d.is_dir())[:val_songs]
    out.mkdir(parents=True, exist_ok=True)
    (out / "config_drums.yaml").write_text(yaml.safe_dump(json.loads(json.dumps(conf))), encoding="utf-8")
    logf = (out / "log.jsonl").open("a", encoding="utf-8")
    log = lambda **kw: (logf.write(json.dumps({"s": round(time.monotonic() - started, 1), **kw}) + "\n"), logf.flush())  # noqa: E731
    history = [validate(ema.module, val, device, chunk)] if val else []
    log(epoch=-1, **(history[0] if history else {}))
    budget, reason, losses = budget_seconds(cfg, spent_usd), None, []
    for epoch in range(t["max_epochs"]):
        for i, (mix, drums) in enumerate(loader):
            losses.append(train_step(model, opt, scaler, mix.to(device), drums.to(device), amp, t["grad_clip"]))
            ema.update_parameters(model)
            if i % 50 == 0 or max_steps:
                log(epoch=epoch, step=i, loss=losses[-1])
            if time.monotonic() - started > budget:
                reason = "budget"
                break
        torch.save(ema.module.state_dict(), out / f"drums_ep{epoch}.ckpt")
        if val:
            history.append(validate(ema.module, val, device, chunk))
            log(epoch=epoch, **history[-1])
        reason = reason or ("max steps" if max_steps else (should_stop(history, t["patience"], t["bleedless_max_drop"]) if val else None))
        if reason:
            break
    best = max(range(len(history)), key=lambda i: history[i]["sdr"]) - 1 if history else None
    summary = {"stopped": reason or "max epochs", "best_epoch": best, "history": history, "steps": len(losses),
               "first_loss": losses[0] if losses else None, "last_loss": losses[-1] if losses else None,
               "seconds": round(time.monotonic() - started, 1), "device": device}
    (out / "summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    logf.close()
    return summary


def preflight(cfg: dict, weights: Path, seconds: float = 4.0) -> float:
    """Max absolute difference between the one-head model and ep_17's 4-stem drums head on a synthetic song: it must
    be float noise, which proves the head we train is ep_17's drums head."""
    one, _ = build_model(cfg, weights)
    four = L.load_model("bsr4", {**L.SETTINGS, "weights_dir": str(weights)})
    mix = synth.render(7, seconds)["mixture"].T[None].copy()
    a = as_batch_fn(one.eval(), "cpu")(mix)[:, 0]
    b = four(mix)[:, L.MODELS["bsr4"]["heads"].index("drums")]
    return float(np.max(np.abs(a - b)))


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["render", "preflight", "train"])
    ap.add_argument("config", type=Path)
    ap.add_argument("paths", nargs="+", type=Path)
    ap.add_argument("--workers", type=int, default=max(1, mp.cpu_count() - 2))
    ap.add_argument("--train", type=int)
    ap.add_argument("--val", type=int)
    ap.add_argument("--seconds", type=float)
    ap.add_argument("--max-steps", type=int)
    ap.add_argument("--chunk", type=int)
    ap.add_argument("--val-songs", type=int)
    ap.add_argument("--lr", type=float)
    ap.add_argument("--fixed-batch", action="store_true")
    ap.add_argument("--spent", type=float, default=0.0, help="US$ of pod time spent before training started")
    a = ap.parse_args(argv)
    cfg = read_yaml(a.config)
    if a.cmd == "render":
        src, data = a.paths
        d = cfg["data"]
        sec = a.seconds or d["seconds"]
        render_set(src, data / "train", a.train or d["train_songs"], d["train_seed0"], d["groove_split_train"], sec, a.workers)
        render_set(src, data / "val", a.val or d["val_songs"], d["val_seed0"], d["groove_split_val"], sec, a.workers)
    elif a.cmd == "preflight":
        print(json.dumps({"max_abs_diff": preflight(cfg, a.paths[0])}))
    else:
        weights, data, out = a.paths
        print(json.dumps(train(cfg, weights, data, out, a.max_steps, a.chunk, a.val_songs, a.lr, a.fixed_batch, a.spent), indent=1))


if __name__ == "__main__":
    main()
