"""CPU proof that the compact splitter learns: train it on a handful of fixed mixes until it reproduces their parts.

This shows only that data, model and losses are wired right. It says NOTHING about quality on unheard music.

    python -m tools.stemtrain.scratch.overfit --manifest M.jsonl --steps 300"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import torch

from . import manifest as M
from . import model as MD
from .mixer import MixData
from tools.stemtrain.own3 import losses as LO

STEMS = LO.STEMS


def scores(est: torch.Tensor, ref: torch.Tensor) -> dict:
    """Mean SDR (dB) per stem over the clips where that stem plays."""
    out = {}
    for j, k in enumerate(STEMS):
        v = [s for s in (LO.sdr(ref[i, j], est[i, j]) for i in range(len(ref))) if s is not None]
        if v:
            out[k] = round(sum(v) / len(v), 2)
    return out


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True, type=Path)
    ap.add_argument("--steps", type=int, default=300)
    ap.add_argument("--clips", type=int, default=4)
    ap.add_argument("--seconds", type=float, default=2.0)
    ap.add_argument("--size", default="compact")
    ap.add_argument("--lr", type=float, default=1e-3)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args(argv)
    torch.manual_seed(a.seed)
    data = MixData(M.load(a.manifest), int(a.seconds * 44100), a.clips, a.seed, effects=False, gain_db=3.0)
    items = [data[i] for i in range(a.clips)]
    mix, ref = torch.stack([x[0] for x in items]), torch.stack([x[1] for x in items])
    model = MD.build(a.size, mix.shape[-1], a.seed)
    opt = torch.optim.Adam(model.parameters(), lr=a.lr)
    print(json.dumps({"params_M": round(sum(p.numel() for p in model.parameters()) / 1e6, 2),
                      "do_nothing_sdr (mix given as every stem)": scores(mix[:, None].expand_as(ref), ref)}), flush=True)
    t0 = time.time()
    for step in range(a.steps + 1):
        i = [(step * 2) % a.clips, (step * 2 + 1) % a.clips]                # batch 2
        if step % 50 == 0:
            model.eval()
            with torch.no_grad():
                est = torch.cat([LO.split_outputs(model(mix[k:k + 2]), mix[k:k + 2]) for k in range(0, a.clips, 2)])
            model.train()
            print(json.dumps({"step": step, "minutes": round((time.time() - t0) / 60, 1), "sdr": scores(est, ref)}), flush=True)
        if step == a.steps:
            break
        loss, _ = LO.total_loss(model(mix[i]), mix[i], ref[i], sum_weight=0.0, rhythm_weight=0.0)
        opt.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 5.0)
        opt.step()


if __name__ == "__main__":
    main()
