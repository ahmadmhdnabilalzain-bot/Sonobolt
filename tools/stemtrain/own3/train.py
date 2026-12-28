"""Train the Sonobolt 3-stem student: stages F1 (frozen trunk, heads), F2 (last layers + heads), D1 (distillation).
Design: docs/stems/OWN-3STEM-MODEL.md section 4 and 7. Never run paid from here: a pod runs this (session T1c's workflow).

  python -m tools.stemtrain.own3.train --stage F1|F2|D1 --init CKPT --data DIR --out DIR --max-usd N --max-steps N --seed N
        [--usd-per-hour 0.27] [--max-seconds S] [--config YAML] [--batch N] [--chunk-s S] [--workers N] [--val tune-holdout|none]

``--init`` is a Sonobolt checkpoint (``djai.lean.stems_sonobolt.load_checkpoint``), or ``tiny`` / ``tiny:SEED`` for the
CPU test model. ``--data`` holds ``licence-safe/`` (the index's file paths), ``drums/`` (StemGMD/E-GMD) and ``teacher/``.
Writes ``metrics.jsonl``, ``last.pt`` (EMA weights, plain tensors), ``step<N>.pt`` every ``save_every``, ``resume-state.pt`` +
``resume-adam.pt`` (an existing one in ``--out`` is resumed automatically), and ``summary.json``. The loop stops itself at
``--max-usd`` (elapsed time x ``--usd-per-hour``, counted across resumes), ``--max-seconds``, ``--max-steps`` or a stop rule.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import torch
import yaml
from torch.optim.swa_utils import AveragedModel, get_ema_multi_avg_fn
from torch.utils.data import DataLoader

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))
from tools.stemtrain.own3 import data as D  # noqa: E402
from tools.stemtrain.own3 import losses as LO  # noqa: E402

CONFIGS = Path(__file__).resolve().parent / "configs"
RATE = 44100
STATE, ADAM = "resume-state.pt", "resume-adam.pt"


# --------------------------------------------------------------------------- model
HEADS = ("drums", "bass", "vocals")       # model output order (meta["heads"]); losses.py relies on it
FORMAT = "sonobolt-splitter-1"
TINY_CFG = dict(dim=16, depth=3, stereo=True, time_transformer_depth=1, freq_transformer_depth=1, freqs_per_bands=(513, 512),
                dim_head=8, heads=2, flash_attn=False, mask_estimator_depth=1, mlp_expansion_factor=2, stft_n_fft=2048,
                stft_hop_length=512, stft_win_length=2048)


def tiny_meta() -> dict:
    return {"name": "Sonobolt audio splitter (tiny test model)", "heads": list(HEADS), "sources": ["drums", "bass", "vocal"],
            "chunk": 8192, "rate": RATE, "model": {k: list(v) if isinstance(v, tuple) else v for k, v in TINY_CFG.items()}}


def tiny_model(seed: int = 0):
    """A ~100 k-parameter 3-head model for the CPU tests: ``stems_sonobolt.build`` when present, else the BS-RoFormer it extends."""
    torch.manual_seed(seed)
    try:
        from djai.lean import stems_sonobolt as S
        m = S.build(TINY_CFG, len(HEADS))
    except ImportError:
        from djai.lean.bs_roformer.bs_roformer import BSRoformer
        m = BSRoformer(num_stems=len(HEADS), **TINY_CFG)
    m._own3_meta = tiny_meta()
    return m


def build_model(init: str) -> torch.nn.Module:
    """``tiny`` / ``tiny:SEED``, or a ``sonobolt-splitter-1`` checkpoint (T1a's surgery output or a ``last.pt``/``best.pt`` of
    this script): the model is built as ``S.build(meta["model"], len(meta["heads"]))`` and loaded strictly; the head order
    must be drums, bass, vocals (what the losses assume).
    ``model._own3_meta`` keeps the checkpoint's metadata for the files we write."""
    if init == "tiny" or init.startswith("tiny:"):
        return tiny_model(int(init.split(":")[1]) if ":" in init else 0)
    try:
        from djai.lean import stems_sonobolt as S
    except ImportError as e:
        raise SystemExit(f"djai.lean.stems_sonobolt is not available ({e}); it comes with PR #329") from e
    obj = torch.load(init, map_location="cpu", weights_only=True)
    if not isinstance(obj, dict) or obj.get("format") != S.FORMAT:
        raise SystemExit(f"{init}: not a {S.FORMAT} checkpoint")
    meta = obj["meta"]
    if tuple(meta["heads"]) != HEADS:
        raise SystemExit(f"{init}: heads {meta['heads']} are not {list(HEADS)}")
    model = S.build(meta["model"], len(meta["heads"]))
    model.load_state_dict({k: v.float() if v.is_floating_point() else v for k, v in obj["state_dict"].items()}, strict=True)
    model._own3_meta = meta
    return model


def set_trainable(model: torch.nn.Module, unfreeze_layers: int) -> tuple[list, list]:
    """Heads (every ``mask_estimators.<i>``: drums, bass, vocals) always train; the last ``unfreeze_layers`` trunk layers and the final norm train when > 0.
    Returns (head params, trunk params). Everything else is frozen."""
    depth = len(getattr(model, "layers", []))
    if unfreeze_layers < 0:                       # from scratch (tools/stemtrain/scratch): every weight trains
        for p in model.parameters():
            p.requires_grad_(True)
        return ([p for n, p in model.named_parameters() if "mask_estimators" in n],
                [p for n, p in model.named_parameters() if "mask_estimators" not in n])
    keep_layers = tuple(f"layers.{i}." for i in range(max(0, depth - unfreeze_layers), depth)) if unfreeze_layers else ()
    heads, trunk = [], []
    for name, p in model.named_parameters():
        if "mask_estimators" in name:
            p.requires_grad_(True); heads.append(p)
        elif unfreeze_layers and (name.startswith(keep_layers) or name.startswith("final_norm")):
            p.requires_grad_(True); trunk.append(p)
        else:
            p.requires_grad_(False)
    return heads, trunk


def set_checkpointing(model: torch.nn.Module, on: bool) -> None:
    for m in model.modules():
        if hasattr(m, "use_torch_checkpoint"):
            m.use_torch_checkpoint = on


# --------------------------------------------------------------------------- validation (read only)
def val_clips_for(entries: list[dict], root: Path, seconds: int = 30) -> list[dict]:
    """One window per entry: dict(id, mix, drums, bass, vocals, melody) arrays (t, 2); an absent role is silence.
    Used only to measure, never to train."""
    out = []
    for e in entries:
        c = D.LS.clips(e, root, count=1, seconds=seconds)
        if not c:
            continue
        s = c[0]
        n = max(len(v) for v in s.values())
        st = {k: np.pad(s[k], ((0, n - len(s[k])), (0, 0))) if k in s else np.zeros((n, 2), np.float32) for k in D.ROLES}
        out.append({"id": e["id"], "mix": sum(st.values()), **st})
    return out


def score_of(v: dict) -> float:
    """The number the stop rule and best.pt follow: mean of rhythm-sum SDR and melody SDR (design amendment, 3 Dec)."""
    return float(np.mean([v["sdr_rhythm"], v["sdr_melody"]]))


@torch.no_grad()
def validate(model: torch.nn.Module, clips: list[dict], device: str, chunk: int, batch: int = 4) -> dict:
    """Mean SDR (dB) over the clips of drums, bass, vocals, melody and the rhythm sum (drums+bass), plus ``sdr_score`` =
    mean(rhythm, melody). A stem silent in a clip is skipped for that clip. Non-overlapping chunks, last one zero-padded."""
    was = model.training
    model.eval()
    sc = {k: [] for k in (*LO.STEMS, "rhythm")}
    for c in clips:
        x = torch.from_numpy(c["mix"].T.copy())
        n = x.shape[-1]
        pad = (-n) % chunk
        xs = torch.nn.functional.pad(x, (0, pad)).reshape(2, -1, chunk).permute(1, 0, 2)
        outs = [model(xs[i:i + batch].to(device)).float().cpu() for i in range(0, len(xs), batch)]
        out = torch.cat(outs)                                                  # (k, n_heads, 2, chunk)
        out = out.permute(1, 2, 0, 3).reshape(out.shape[1], 2, -1)[..., :n]
        est = LO.split_outputs(out[None], x[None])[0]
        ref = {k: torch.from_numpy(c[k].T.copy()) for k in LO.STEMS}
        pairs = [(k, ref[k], est[j]) for j, k in enumerate(LO.STEMS)] + [("rhythm", ref["drums"] + ref["bass"], est[0] + est[1])]
        for k, r, e in pairs:
            v = LO.sdr(r, e)
            if v is not None:
                sc[k].append(v)
    model.train(was)
    res = {f"sdr_{k}": float(np.mean(v)) if v else float("nan") for k, v in sc.items()} | {"n": len(clips)}
    res["sdr_score"] = score_of(res)
    return res


# --------------------------------------------------------------------------- budget
class Budget:
    """Stops the loop at a US$ or wall-clock ceiling. ``spent_usd``/``elapsed_s`` carry over from earlier runs of the same
    ``--out`` (resume). ``clock`` is injectable for tests."""

    def __init__(self, max_usd: float, usd_per_hour: float, max_seconds: float | None = None, spent_usd: float = 0.0,
                 elapsed_s: float = 0.0, clock=time.monotonic):
        self.max_usd, self.rate, self.max_s, self.clock = max_usd, usd_per_hour, max_seconds, clock
        self.spent0, self.elapsed0, self.t0 = spent_usd, elapsed_s, clock()

    def elapsed(self) -> float:
        return self.elapsed0 + self.clock() - self.t0

    def spent(self) -> float:
        return self.spent0 + (self.clock() - self.t0) / 3600 * self.rate

    def exhausted(self) -> str | None:
        if self.spent() >= self.max_usd:
            return f"budget US${self.max_usd:.2f} reached"
        if self.max_s is not None and self.elapsed() >= self.max_s:
            return f"wall-clock {self.max_s:.0f}s reached"
        return None


def stop_rule(vals: list[dict], patience: int, drop_db: float) -> str | None:
    """Pre-declared (design section 7, amended): no rise in sdr_score = mean(rhythm-sum SDR, melody SDR) for ``patience``
    validations, or vocals SDR down more than drop_db from the first validation. Bass SDR is logged, not a stop criterion."""
    if not vals:
        return None
    best = max(range(len(vals)), key=lambda i: vals[i]["sdr_score"])
    if len(vals) - 1 - best >= patience:
        return f"no rise in (rhythm+melody)/2 SDR for {patience} validations"
    if vals[0]["sdr_vocals"] - vals[-1]["sdr_vocals"] > drop_db:
        return f"vocals SDR fell more than {drop_db} dB"
    return None


# --------------------------------------------------------------------------- state
def save_state(out: Path, model, ema, opt, pos: dict) -> None:
    for name, obj in ((STATE, {"model": model.state_dict(), "ema": ema.state_dict(), "pos": pos}), (ADAM, opt.state_dict())):
        torch.save(obj, out / (name + ".tmp"))
        (out / (name + ".tmp")).replace(out / name)




def save_weights(out: Path, ema, name: str, meta: dict) -> None:
    """EMA weights as a ``sonobolt-splitter-1`` checkpoint (what ``stems_sonobolt.load_splitter`` and own3_eval read), float32,
    ``meta.stage`` = F1/F2/D1. Uses ``stems_sonobolt.save_checkpoint(model, meta, path)`` when T1a has added it."""
    path = out / name
    try:
        from djai.lean.stems_sonobolt import save_checkpoint
    except ImportError:
        save_checkpoint = None
    if save_checkpoint is not None:
        save_checkpoint(ema.module, meta, path)
        return
    torch.save({"format": FORMAT, "meta": meta, "state_dict": ema.module.state_dict()}, path.with_name(name + ".tmp"))
    path.with_name(name + ".tmp").replace(path)


def load_weights(path: Path) -> dict:
    """A plain-tensor checkpoint written by this script (or a bare state_dict)."""
    st = torch.load(path, map_location="cpu", weights_only=True)
    return st.get("state_dict", st)


# --------------------------------------------------------------------------- loop
def run(cfg: dict, model: torch.nn.Module, data_root: Path, out: Path, *, max_usd: float, usd_per_hour: float = 0.27,
        max_steps: int | None = None, max_seconds: float | None = None, seed: int = 0, workers: int = 2,
        val_clips: list[dict] | None = None, clock=time.monotonic, device: str | None = None, dataset_fn=None) -> dict:
    device = device or ("cuda" if torch.cuda.is_available() else "cpu")
    out.mkdir(parents=True, exist_ok=True)
    torch.manual_seed(seed)
    set_checkpointing(model, bool(cfg["torch_checkpoint"]))
    heads, trunk = set_trainable(model, int(cfg["unfreeze_layers"]))
    model.to(device).train()
    ema = AveragedModel(model, multi_avg_fn=get_ema_multi_avg_fn(cfg["ema"]))
    groups = [{"params": heads, "lr": cfg["lr_head"]}] + ([{"params": trunk, "lr": cfg["lr_trunk"]}] if trunk else [])
    opt = torch.optim.Adam(groups)
    pos = {"step": 0, "spent_usd": 0.0, "elapsed_s": 0.0, "vals": [], "dispatches": 0, "first_loss": None}
    if (out / STATE).exists():
        st = torch.load(out / STATE, map_location="cpu", weights_only=True)
        model.load_state_dict(st["model"]); ema.load_state_dict(st["ema"]); pos = st["pos"]
        opt.load_state_dict(torch.load(out / ADAM, map_location="cpu", weights_only=True))
        model.to(device); ema.to(device)
    pos["dispatches"] += 1
    resumed_at = pos["step"]
    budget = Budget(max_usd, usd_per_hour, max_seconds, pos["spent_usd"], pos["elapsed_s"], clock)
    chunk = int(round(cfg["chunk_s"] * RATE))
    total = int(cfg["steps"])
    start_item, n_items = pos["step"] * cfg["batch"], (total - pos["step"]) * cfg["batch"]
    if dataset_fn is not None:                      # tests: dataset_fn(start, length, seed)
        dataset = dataset_fn(start_item, n_items, seed)
    else:
        tracks = D.Tracks(data_root / "licence-safe" if (data_root / "licence-safe").exists() else D.LS.root_dir(), preload=True)
        dataset = D.Own3Data(tracks, data_root / "drums", data_root / "teacher", chunk, n_items, seed,
                             cfg["mix_probs"], cfg["teacher_weight"], start=start_item)
    loader = DataLoader(dataset, cfg["batch"], num_workers=workers if device == "cuda" else 0, pin_memory=device == "cuda",
                        drop_last=True)
    log = (out / "metrics.jsonl").open("a", encoding="utf-8")
    emit = lambda **kw: (log.write(json.dumps({"t": round(budget.elapsed(), 1), "usd": round(budget.spent(), 4), **kw}) + "\n"), log.flush())  # noqa: E731
    meta = {**getattr(model, "_own3_meta", {}), "stage": cfg["stage"], "seed": seed, "trained_by": "tools/stemtrain/own3"}
    vals = pos["vals"]
    if val_clips and not vals:
        vals.append(validate(model, val_clips, device, chunk)); emit(step=pos["step"], val=vals[-1])
    reason = None
    losses: list[float] = []
    amp = device == "cuda"
    for mix, ref, w, mask in loader:
        if reason := budget.exhausted():
            break
        if max_steps is not None and pos["step"] - resumed_at >= max_steps or pos["step"] >= total:
            reason = "max steps" if pos["step"] < total else "stage steps done"
            break
        mix, ref, w, mask = mix.to(device), ref.to(device), w.to(device), mask.to(device)
        with torch.autocast(device, dtype=torch.bfloat16, enabled=amp):
            outp = model(mix)
        loss, parts = LO.total_loss(outp, mix, ref, w, mask, rhythm_weight=cfg.get("rhythm_weight", 1.0), sum_weight=cfg.get("sum_weight", 0.1))
        loss.backward()
        if warm := cfg.get("warmup_steps"):
            for g, key in zip(opt.param_groups, ("lr_head", "lr_trunk")):
                g["lr"] = cfg[key] * min(1.0, (pos["step"] + 1) / warm)
        torch.nn.utils.clip_grad_norm_([p for g in groups for p in g["params"]], cfg["grad_clip"])
        opt.step(); opt.zero_grad(set_to_none=True)
        ema.update_parameters(model)
        pos["step"] += 1
        losses.append(float(loss.detach()))
        pos["first_loss"] = losses[0] if pos["first_loss"] is None else pos["first_loss"]
        if pos["step"] % 10 == 0 or max_steps:
            emit(step=pos["step"], loss=losses[-1], **parts)
        if val_clips and cfg["val_every"] and pos["step"] % cfg["val_every"] == 0:
            vals.append(validate(ema.module, val_clips, device, chunk)); emit(step=pos["step"], val=vals[-1])
            if vals[-1]["sdr_score"] >= max(v["sdr_score"] for v in vals):
                save_weights(out, ema, "best.pt", meta | {"step": pos["step"], "val": vals[-1]})
            if reason := stop_rule(vals, cfg["patience"], cfg["val_drop_db"]):
                break
        if cfg["save_every"] and pos["step"] % cfg["save_every"] == 0:
            save_weights(out, ema, "last.pt", meta | {"step": pos["step"]})
            pos.update(spent_usd=budget.spent(), elapsed_s=budget.elapsed(), vals=vals)
            save_state(out, model, ema, opt, pos)
    else:
        reason = reason or "stage steps done"
    pos.update(spent_usd=budget.spent(), elapsed_s=budget.elapsed(), vals=vals)
    save_weights(out, ema, "last.pt", meta | {"step": pos["step"]})
    if not (out / "best.pt").exists():            # no validation ran: the last EMA weights are the only candidate
        save_weights(out, ema, "best.pt", meta | {"step": pos["step"], "val": None})
    save_state(out, model, ema, opt, pos)
    summary = {"stage": cfg["stage"], "stopped": reason, "step": pos["step"], "steps_this_run": len(losses),
               "first_loss": pos["first_loss"], "last_loss": losses[-1] if losses else None,
               "mean_first5": float(np.mean(losses[:5])) if losses else None, "mean_last5": float(np.mean(losses[-5:])) if losses else None,
               "spent_usd_estimate": round(pos["spent_usd"], 4), "usd_per_hour": usd_per_hour, "elapsed_s": round(pos["elapsed_s"], 1),
               "dispatches": pos["dispatches"], "validations": vals, "device": device, "seed": seed,
               "val_set": [c["id"] for c in val_clips or []], "trainable_params": sum(p.numel() for p in heads + trunk)}
    (out / "summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    log.close()
    return summary


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--stage", required=True, choices=["F1", "F2", "D1"])
    ap.add_argument("--init", required=True, help="sonobolt-splitter-1 checkpoint (T1a's, or an earlier stage's best.pt/last.pt), or 'tiny'")
    ap.add_argument("--base", help="optional: build the model from this checkpoint's meta and load --init's weights into it (not needed)")
    ap.add_argument("--data", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--max-usd", required=True, type=float)
    ap.add_argument("--max-steps", type=int)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--usd-per-hour", type=float, default=0.27, help="pod price; RTX A5000 on RunPod community was 0.27")
    ap.add_argument("--max-seconds", type=float)
    ap.add_argument("--config", type=Path)
    ap.add_argument("--batch", type=int)
    ap.add_argument("--chunk-s", type=float)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--val", choices=["tune-holdout", "none", "held-out"], default="tune-holdout",
                    help="tune-holdout: 3 fixed tune tracks never trained on pick best.pt and the stop rule (default); "
                         "held-out: the G1/G2 test tracks (refused without --i-know-this-biases-g2)")
    ap.add_argument("--i-know-this-biases-g2", action="store_true")
    a = ap.parse_args(argv)
    cfg = yaml.safe_load((a.config or CONFIGS / f"{a.stage.lower()}.yaml").read_text(encoding="utf-8"))
    if cfg["stage"] != a.stage:
        raise SystemExit(f"config is for stage {cfg['stage']}, not {a.stage}")
    if a.batch:
        cfg["batch"] = a.batch
    if a.chunk_s:
        cfg["chunk_s"] = a.chunk_s
    if a.stage == "D1" and not D.teacher_dirs(a.data / "teacher"):
        raise SystemExit("stage D1 needs teacher mixes in <data>/teacher/<id>/{mix,rhythm,vocals}.wav")
    # checkpoints carry their own model kwargs (meta), so --init alone is enough; --base only overrides the architecture source
    model = build_model(a.base if a.base else a.init)
    if a.base and not (a.out / STATE).exists():
        model.load_state_dict(load_weights(Path(a.init)), strict=True)
    clips = None
    if a.val == "held-out" and not a.i_know_this_biases_g2:
        raise SystemExit("--val held-out would select checkpoints on the G1/G2 test tracks and bias G2; "
                         "use --val tune-holdout, or add --i-know-this-biases-g2")
    if a.val != "none":
        root = a.data / "licence-safe" if (a.data / "licence-safe").exists() else D.LS.root_dir()
        idx = D.LS.load_index()
        ents = D.val_split(idx)[1] if a.val == "tune-holdout" else [e for e in idx if e["id"] in D.heldout_ids(idx)]
        clips = val_clips_for(ents, root)
    s = run(cfg, model, a.data, a.out, max_usd=a.max_usd, usd_per_hour=a.usd_per_hour, max_steps=a.max_steps,
            max_seconds=a.max_seconds, seed=a.seed, workers=a.workers, val_clips=clips)
    print(json.dumps(s, indent=1))


if __name__ == "__main__":
    main()
