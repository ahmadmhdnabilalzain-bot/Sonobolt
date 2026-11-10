"""Fine-tune ep_17's drums head on synthetic EDM (docs/stems/FINETUNE-PLAN.md 3.4). Our own loop; the model is the
vendored MIT BS-RoFormer (``djai.lean.bs_roformer``, notices in third_party/bs-roformer) with its own loss (L1 plus
multi-resolution STFT, as both parents used).

usage:
  python tools/stemtrain/train.py render CONFIG SOURCES DATA [--workers N] [--train N --val N --seconds S] [--synthetic-only]
  python tools/stemtrain/train.py preflight CONFIG WEIGHTS
  python tools/stemtrain/train.py train CONFIG WEIGHTS DATA OUT [--max-steps N] [--chunk N] [--batch N] [--val-songs N]
                                        [--lr X] [--fixed-batch] [--spent USD] [--resume DIR] [--deadline-at EPOCH_S]

``render`` writes DATA/train and DATA/val (synth.py with sources.json's files). ``preflight`` proves the one-head
model's output is ep_17's drums head. ``train`` stops at the pre-declared rules (run_a.yaml) or when the pod's money
runs out, and writes the EMA weights per epoch as plain tensors (``weights_only`` loads), with a config that
``stems_local.load_model`` reads, plus log.jsonl and summary.json.

One pod's life is capped (tools/runpod/runner.py), so a run continues across dispatches: before ``--deadline-at`` the
loop stops and writes ``resume-state.pt`` (model, EMA, scaler, position, history, spend) and ``resume-adam.pt`` (the
optimiser), each under GitHub's 2 GiB asset limit; ``--resume DIR`` continues from them bit for bit in the model and
optimiser (the data order continues from the saved step). The head and architecture come from the config
(``base.head``, ``base.arch``: ``bs`` BS-RoFormer or ``mel`` Mel-Band RoFormer), so one loop serves drums, bass and vocals.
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


def arch_of(cfg: dict):
    from djai.lean.bs_roformer.mel_band_roformer import MelBandRoformer
    return MelBandRoformer if cfg["base"].get("arch") == "mel" else BSRoformer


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
    model = arch_of(cfg)(**{**conf["model"], "use_torch_checkpoint": torch_checkpoint})
    state = torch.load(ckpt, map_location="cpu", weights_only=True)
    names = [base["training"]["target_instrument"]] if base["training"].get("target_instrument") else base["training"]["instruments"]
    model.load_state_dict(head_state(state, names.index(head)), strict=True)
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


def _init_synthetic() -> None:
    global _POOL, _GROOVES
    _POOL, _GROOVES = None, None


def render_set(src: Path, folder: Path, count: int, seed0: int, split: str, seconds: float, workers: int,
               synthetic_only: bool = False) -> None:
    """``count`` songs with seeds ``seed0 + i``; a song already on disk is kept (a rerun resumes). ``synthetic_only``:
    our DSP renderer alone, no third-party file (the CPU smoke test and the pod rehearsal)."""
    LS.refuse_restricted(src, folder)
    jobs = [(seed0 + i, str(folder), seconds) for i in range(count) if not (folder / f"{seed0 + i:07d}" / "vocals.wav").exists()]
    init, args = (_init_synthetic, ()) if synthetic_only else (_init_worker, (str(src), split))
    with mp.Pool(workers, init, args) as p:
        p.map(_render_one, jobs, chunksize=1)


def read_song(folder: Path, start: int = 0, frames: int = -1) -> dict[str, np.ndarray]:
    stems = {k: sf.read(str(folder / f"{k}.wav"), start=start, frames=frames, dtype="float32", always_2d=True)[0]
             for k in synth.STEMS}
    return {**stems, "mixture": sum(stems.values())}


class Songs(Dataset):
    """Random aligned chunks of rendered songs: (mixture, target stem), each (2, chunk). Each stem's loudness is scaled
    by 0.5 to 1.5 (MSST's built-in loudness augmentation); no stems are swapped between songs, which would break the
    sidechain timing the data teaches. ``fixed``: every item is the same chunk (the smoke test's overfit check).
    ``start``: item i draws what item ``start + i`` would (a resumed run continues the data order)."""

    def __init__(self, folder: Path, chunk: int, length: int, seed: int, fixed: bool = False, head: str = "drums",
                 start: int = 0):
        self.dirs = sorted(d for d in Path(folder).iterdir() if d.is_dir())
        LS.refuse_restricted(folder, *self.dirs)        # MUSDB and other research-only sets never train (DJAI-212)
        self.frames = [sf.info(str(d / "drums.wav")).frames for d in self.dirs]
        self.chunk, self.length, self.seed, self.fixed, self.head, self.start = chunk, length, seed, fixed, head, start

    def __len__(self) -> int:
        return self.length

    def __getitem__(self, i: int):
        rng = np.random.default_rng((self.seed, 0 if self.fixed else self.start + i))
        j = rng.integers(len(self.dirs))
        start = int(rng.integers(0, max(1, self.frames[j] - self.chunk)))
        song = read_song(self.dirs[j], start, self.chunk)
        gains = {k: 1.0 if self.fixed else rng.uniform(0.5, 1.5) for k in synth.STEMS}
        target = song[self.head] * gains[self.head]
        mix = sum(song[k] * g for k, g in gains.items())
        return torch.from_numpy(mix.T.copy()), torch.from_numpy(target.T.copy())


# --------------------------------------------------------------------------- training
def sdr(ref: np.ndarray, est: np.ndarray) -> float:
    return float(10 * np.log10(np.sum(ref ** 2) / (np.sum((ref - est) ** 2) + 1e-12) + 1e-12))


def validate(model: torch.nn.Module, songs: list[Path], device: str, chunk: int, head: str = "drums") -> dict:
    """Mean SDR and bleedless of the trained stem over full held-out songs (overlap 2, as the product)."""
    model.eval()
    fn, scores = as_batch_fn(model, device), []
    for d in songs:
        s = read_song(d)
        est = L.overlap_add(fn, s["mixture"].T, chunk, 2.0, 1, batch=4)[0].T
        scores.append((sdr(s[head], est), bleed_full(est, s[head])["bleedless"]))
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


RESUME_STATE, RESUME_ADAM = "resume-state.pt", "resume-adam.pt"


def save_resume(out: Path, model, ema, opt, scaler, pos: dict) -> None:
    """Two files, so each stays under GitHub's 2 GiB release-asset limit; written to a temporary name, then renamed."""
    rng = {"cpu": torch.get_rng_state(), **({"cuda": torch.cuda.get_rng_state()} if torch.cuda.is_available() else {})}
    for name, obj in ((RESUME_STATE, {"model": model.state_dict(), "ema": ema.state_dict(), "scaler": scaler.state_dict(),
                                      "pos": pos, "rng": rng}),
                      (RESUME_ADAM, opt.state_dict())):
        torch.save(obj, out / (name + ".tmp"))
        (out / (name + ".tmp")).replace(out / name)


def set_rng(rng: dict) -> None:
    if "cpu" in rng:
        torch.set_rng_state(rng["cpu"])
    if "cuda" in rng and torch.cuda.is_available():
        torch.cuda.set_rng_state(rng["cuda"])


def load_resume(folder: Path, model, ema, opt, scaler, rng_now: bool = True) -> dict:
    """Restores the four objects and returns the position. The random state goes back now, or with ``rng_now=False``
    comes back in ``pos["_rng"]`` for the caller to set once its data iterator exists (making one draws a seed)."""
    st = torch.load(Path(folder) / RESUME_STATE, map_location="cpu", weights_only=True)
    model.load_state_dict(st["model"])
    ema.load_state_dict(st["ema"])
    if st["scaler"]:                 # a disabled scaler (CPU) saves an empty state, which torch refuses to load
        scaler.load_state_dict(st["scaler"])
    opt.load_state_dict(torch.load(Path(folder) / RESUME_ADAM, map_location="cpu", weights_only=True))
    rng = st.get("rng") or {}
    if rng_now:
        set_rng(rng)
        return st["pos"]
    return {**st["pos"], "_rng": rng}


def train(cfg: dict, weights: Path, data: Path, out: Path, max_steps: int | None = None, chunk: int | None = None,
          val_songs: int | None = None, lr: float | None = None, fixed: bool = False, spent_usd: float = 0.0,
          resume: Path | None = None, deadline_at: float | None = None) -> dict:
    """``deadline_at`` (epoch seconds): stop the loop there and write the resume files (the pod's life ends soon
    after). ``spent_usd``: pod money already spent on this run before this process (earlier dispatches add theirs
    from the resume files)."""
    t = cfg["training"]
    head = cfg["base"]["head"]
    started = time.monotonic()
    torch.manual_seed(t["seed"])
    device = "cuda" if torch.cuda.is_available() else "cpu"
    amp = t["amp"] and device == "cuda"
    chunk = chunk or t["chunk"]
    val_chunk = t.get("val_chunk") or t["chunk"]          # the product's inference chunk, whatever the training chunk
    model, conf = build_model(cfg, weights, t["torch_checkpoint"])
    model.to(device).train()
    ema = AveragedModel(model, multi_avg_fn=get_ema_multi_avg_fn(t["ema"]))
    opt = torch.optim.Adam(model.parameters(), lr=lr or t["lr"])
    scaler = torch.amp.GradScaler(device, enabled=amp)
    pos = {"epoch": 0, "step": 0, "history": None, "losses": 0, "first_loss": None, "train_s": 0.0,
           "spent_usd": 0.0, "dispatches": 0}
    if resume and (Path(resume) / RESUME_STATE).exists():
        pos = load_resume(Path(resume), model, ema, opt, scaler, rng_now=False)
        model.to(device)
        ema.to(device)
    pos["dispatches"] += 1
    spent_before = pos["spent_usd"] + spent_usd
    steps = max_steps or t["steps_per_epoch"]
    val = sorted(d for d in (data / "val").iterdir() if d.is_dir())[:val_songs]
    out.mkdir(parents=True, exist_ok=True)
    (out / f"config_{head}.yaml").write_text(yaml.safe_dump(json.loads(json.dumps(conf))), encoding="utf-8")
    logf = (out / "log.jsonl").open("a", encoding="utf-8")
    log = lambda **kw: (logf.write(json.dumps({"s": round(time.monotonic() - started, 1), **kw}) + "\n"), logf.flush())  # noqa: E731
    history = pos["history"]
    if history is None:
        history = [validate(ema.module, val, device, val_chunk, head)] if val else []
        log(epoch=-1, **(history[0] if history else {}))
    budget, reason, losses = budget_seconds(cfg, spent_before), None, []
    first = pos["first_loss"]
    for epoch in range(pos["epoch"], t["max_epochs"]):
        skip = pos["step"] if epoch == pos["epoch"] else 0
        loader = DataLoader(Songs(data / "train", chunk, (steps - skip) * t["batch_size"], t["seed"] + 1000 * epoch, fixed, head,
                                  skip * t["batch_size"]), t["batch_size"],
                            num_workers=0 if fixed else t["workers"], pin_memory=device == "cuda")
        done, it = skip, iter(loader)
        if pos.get("_rng") is not None:              # after the iterator's own seed draw, as in a straight run
            set_rng(pos.pop("_rng"))
        for i, (mix, target) in enumerate(it, start=skip):
            losses.append(train_step(model, opt, scaler, mix.to(device), target.to(device), amp, t["grad_clip"]))
            first = losses[0] if first is None else first
            ema.update_parameters(model)
            done = i + 1
            if i % 50 == 0 or max_steps:
                log(epoch=epoch, step=i, loss=losses[-1])
            elapsed = time.monotonic() - started
            if elapsed > budget:
                reason = "budget"
                break
            if deadline_at and time.time() > deadline_at:
                reason = "deadline"
                break
        if reason == "deadline" and done < steps:      # mid-epoch: save the position and end this dispatch
            pos.update(epoch=epoch, step=done)
            break
        torch.save(ema.module.state_dict(), out / f"{head}_ep{epoch}.ckpt")
        if val:
            history.append(validate(ema.module, val, device, val_chunk, head))
            log(epoch=epoch, **history[-1])
        pos.update(epoch=epoch + 1, step=0)
        rule = should_stop(history, t["patience"], t["bleedless_max_drop"]) if val and not max_steps else None
        reason = rule or reason or ("max steps" if max_steps else None)
        if reason:
            break
    secs = time.monotonic() - started
    rate = cfg["budget"]["usd_per_hour"]
    pos.update(history=history, losses=pos["losses"] + len(losses), first_loss=first, train_s=pos["train_s"] + secs,
               spent_usd=round(spent_before + secs / 3600 * rate, 4))
    finished = reason not in ("deadline",) and (reason is not None or pos["epoch"] >= t["max_epochs"])
    if not finished and not fixed:
        save_resume(out, model, ema, opt, scaler, pos)
    best = max(range(len(history)), key=lambda i: history[i]["sdr"]) - 1 if history else None
    summary = {"stopped": reason or "max epochs", "finished": finished, "head": head, "best_epoch": best,
               "history": history, "steps_this_dispatch": len(losses), "steps_total": pos["losses"],
               "position": {"epoch": pos["epoch"], "step": pos["step"]}, "dispatches": pos["dispatches"],
               "first_loss": first, "last_loss": losses[-1] if losses else None,
               "seconds": round(secs, 1), "train_s_total": round(pos["train_s"], 1),
               "spent_usd_estimate": pos["spent_usd"], "device": device}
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
    ap.add_argument("--batch", type=int, help="override training.batch_size (the CPU smoke test)")
    ap.add_argument("--val-songs", type=int)
    ap.add_argument("--lr", type=float)
    ap.add_argument("--fixed-batch", action="store_true")
    ap.add_argument("--spent", type=float, default=0.0, help="US$ of pod time spent before training started")
    ap.add_argument("--resume", type=Path, help="folder holding resume-state.pt and resume-adam.pt")
    ap.add_argument("--deadline-at", type=float, help="epoch second: stop and write the resume files")
    ap.add_argument("--synthetic-only", action="store_true", help="render: our DSP renderer only, no sources")
    ap.add_argument("--loader-workers", type=int, help="override training.workers (data loader processes; a forked "
                    "worker can copy the parent's memory, which on a small CPU machine is the out-of-memory risk)")
    a = ap.parse_args(argv)
    cfg = read_yaml(a.config)
    if a.batch:
        cfg["training"]["batch_size"] = a.batch
    if a.loader_workers is not None:
        cfg["training"]["workers"] = a.loader_workers
    if a.cmd == "render":
        src, data = a.paths
        d = cfg["data"]
        sec = a.seconds or d["seconds"]
        render_set(src, data / "train", a.train or d["train_songs"], d["train_seed0"], d["groove_split_train"], sec, a.workers,
                   a.synthetic_only)
        render_set(src, data / "val", a.val or d["val_songs"], d["val_seed0"], d["groove_split_val"], sec, a.workers,
                   a.synthetic_only)
    elif a.cmd == "preflight":
        print(json.dumps({"max_abs_diff": preflight(cfg, a.paths[0])}))
    else:
        weights, data, out = a.paths
        print(json.dumps(train(cfg, weights, data, out, a.max_steps, a.chunk, a.val_songs, a.lr, a.fixed_batch, a.spent,
                               a.resume, a.deadline_at), indent=1))


if __name__ == "__main__":
    main()
