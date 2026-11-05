"""CPU proof that the pipeline learns. It proves the code works and says nothing about quality on music.

    python tools/qa/ownstems/proof.py OUT_DIR

Audio: every stem is made by code here. Vocals are the bench's formant synth, the rest our renderer. No training or test
audio leaves this directory, and none is committed.

Expected values, written before the first run. A miss means finding the cause. It doesn't mean running again with new numbers.

A. One fixed 3 s mix, the tiny model, 1500 steps at the release learning rate. Overfitting is the point.
   Expect: loss falls by at least 70%. Mean known-stem SDR rises by at least 15 dB from the equal-share start. Sum stays exact.
B. The real training code on a small pool, with the full mix recipe, 400 steps, killed and resumed at step 200.
   Expect: mean held-out SDR rises by at least 2 dB. Resume repeats exactly. Every audit clean.
"""
from __future__ import annotations

import json
import sys
import time
from dataclasses import asdict
from pathlib import Path

import numpy as np
import soundfile as sf
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "stembench"))
import bench as B  # noqa: E402

from djai.lean.stems_own import SAMPLE_RATE as SR  # noqa: E402
from djai.lean.stems_own import STEMS  # noqa: E402
from djai.lean.stems_own import data as D  # noqa: E402
from djai.lean.stems_own import render as R  # noqa: E402
from djai.lean.stems_own import train as T  # noqa: E402
from djai.lean.stems_own.model import TINY, Separator, loss_fn, parameter_count  # noqa: E402


def vocal(rng, seconds, bpm=120.0):
    n = int(seconds * SR)
    v, _ = B.vocal_track(rng, n, bpm, float(rng.uniform(45, 60)), float(rng.uniform(0.8, 1.6)), lambda b: True)
    return B._reverb(v.astype(np.float32), rng, 1.2, 0.3)


def pool(root: Path, split: str, songs: int, seed: int) -> list[dict]:
    items = R.build_pool(root, songs, seed, split)
    for i in range(songs):
        rng = np.random.default_rng((seed, 1000 + i))
        x = vocal(rng, 20.0)
        x = x / (np.abs(x).max() + 1e-9) * 0.9
        name = f"{split}_{seed}_{i:04d}_vocals.flac"
        sf.write(root / name, x, SR, subtype="PCM_24")
        items.append({"path": name, "stem": "vocals", "group": f"voice-{split}-{seed}-{i}", "split": split, "licence": "own-code",
                      "frames": len(x), "sha256": D._sha256(str(root / name))})
    return items


def run_a(root: Path) -> dict:
    """Single-mix overfit. One 3 s mix, all four stems present."""
    rng = np.random.default_rng(11)
    s = R.random_song(rng, bars=8)
    n = 3 * SR
    stems = np.stack([s["drums"][:n], s["bass"][:n], s["other"][:n], vocal(rng, 4.0)[:n]])
    stems = stems / np.sqrt((stems ** 2).mean(axis=(1, 2), keepdims=True)) * 0.1
    y = torch.from_numpy(stems.transpose(0, 2, 1).astype(np.float32))[None]
    mix = y.sum(dim=1)
    torch.manual_seed(1)
    model = Separator(TINY)
    opt = torch.optim.Adam(model.parameters(), lr=T.TrainConfig.lr)
    curve, started = [], time.time()
    rms = mix.pow(2).mean().sqrt()
    for step in range(1501):
        est = model(mix)
        loss = loss_fn(est / rms, y / rms)
        if step % 100 == 0:
            sdr = {k: round(T.sdr_db(est[0, i].detach().numpy(), y[0, i].numpy()), 2) for i, k in enumerate(STEMS)}
            curve.append({"step": step, "loss": round(loss.item(), 4), "sdr": sdr, "mean_sdr": round(float(np.mean(list(sdr.values()))), 2)})
            print(curve[-1], flush=True)
        if step < 1500:
            opt.zero_grad()
            loss.backward()
            opt.step()
    first, last = curve[0], curve[-1]
    resid = 10 * np.log10(((est.sum(dim=1) - mix) ** 2).mean().item() / (mix ** 2).mean().item())
    return {"params": parameter_count(model), "seconds": round(time.time() - started), "curve": curve,
            "loss_drop": round(1 - last["loss"] / first["loss"], 3), "sdr_rise": round(last["mean_sdr"] - first["mean_sdr"], 2),
            "sum_residual_db": round(float(resid), 1),
            "passed": bool(1 - last["loss"] / first["loss"] >= 0.70 and last["mean_sdr"] - first["mean_sdr"] >= 15.0 and resid < -60)}


def run_b(root: Path) -> dict:
    data = root / "pool"
    data.mkdir(parents=True, exist_ok=True)
    items = pool(data, "train", 4, 21) + pool(data, "val", 2, 22)
    (data / "manifest.json").write_text(json.dumps(items))
    loaded = D.load_manifest(data / "manifest.json")
    file_problems = D.audit_files(loaded)
    recipe = D.MixRecipe(chunk_s=3.0)
    mixes = D.audit_mixes(D.MixDataset(loaded, "train", recipe, seed=1), count=32)
    cfg = T.TrainConfig(examples=800, batch=2, workers=0, val_every=100, val_examples=8, ckpt_minutes=1e9,
                        model=TINY.to_dict(), recipe=asdict(recipe))
    run = root / "run"
    start = T.evaluate(Separator(TINY), D.MixDataset(loaded, "val", recipe, seed=1), torch.device("cpu"), cfg.val_examples)
    started = time.time()
    T.train(cfg, data / "manifest.json", run, device="cpu", stop_after=200)
    rec = T.train(cfg, data / "manifest.json", run, device="cpu")
    hist = [json.loads(x) for x in (run / "history.jsonl").read_text().splitlines()]
    vals = [{"step": h["step"], **h["val_sdr"]} for h in hist if "val_sdr" in h]
    mean = lambda d: float(np.mean([d[s] for s in STEMS]))                     # noqa: E731
    return {"seconds": round(time.time() - started), "audit_files": file_problems, "audit_mixes": mixes, "val_at_start": start, "vals": vals,
            "first_loss": hist[0]["loss"], "last_loss": hist[-1]["loss"], "stopped": rec["stopped"], "weights_written": (run / "weights.pt").exists(),
            "sdr_rise": round(mean(vals[-1]) - mean(start), 2), "grad_median": float(np.median([h["grad"] for h in hist])),
            "clip_share": float(np.mean([h["grad"] > cfg.clip for h in hist])),
            "passed": bool(not file_problems and not mixes["problems"] and mean(vals[-1]) - mean(start) >= 2.0)}


if __name__ == "__main__":
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    result = {"torch": torch.__version__, "threads": torch.get_num_threads(), "A": run_a(out), "B": run_b(out)}
    (out / "proof.json").write_text(json.dumps(result, indent=1))
    print(json.dumps({k: {x: result[k][x] for x in ("loss_drop", "sdr_rise", "sum_residual_db", "passed")} for k in ("A",)}))
    print(json.dumps({x: result["B"][x] for x in ("val_at_start", "vals", "first_loss", "last_loss", "sdr_rise", "passed", "grad_median", "clip_share")}))
