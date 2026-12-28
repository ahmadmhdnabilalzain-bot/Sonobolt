"""Train the from-scratch splitter. Nothing paid is started from here; a rented card runs this command.

    python -m tools.stemtrain.scratch.train --manifest DATA/manifest.jsonl --out RUN --max-usd N --usd-per-hour P
          [--max-steps N] [--max-seconds S] [--size compact] [--batch N] [--chunk-s S] [--workers N] [--seed N]

Re-running with the same --out resumes. Validation and best.pt use fixed mixes of the manifest's ``val`` rows (never the
held-out test tracks: the manifest gate refuses them). The loop, budget, EMA, losses and checkpoint format are own3's."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import torch
import yaml

from . import manifest as M
from .mixer import MixData, read_full
from tools.stemtrain.own3 import train as T
from . import model as MD

STEMS = ("drums", "bass", "vocals", "melody")
CONFIG = Path(__file__).resolve().parent / "config.yaml"


def val_clips(rows: list[dict], n: int = 12, chunk: int = 264600, seed: int = 991, seconds: int = 30) -> list[dict]:
    """Real songs first: a val group with parts in two or more targets is mixed as it was recorded (aligned window of
    ``seconds``). Without such a song, ``n`` fixed random mixes of the val parts (a weaker signal)."""
    songs: dict[tuple, list] = {}
    for r in rows:
        songs.setdefault((r["source"], r["group"]), []).append(r)
    real = []
    for (source, group), parts in sorted(songs.items()):
        if len({M.TARGET_OF[r["category"]] for r in parts}) < 2:
            continue
        loaded = [(M.TARGET_OF[r["category"]], read_full(r["file"])) for r in parts]
        total, width = max(len(x) for _, x in loaded), seconds * T.RATE
        st = np.zeros((4, total, 2), np.float32)
        for t, x in loaded:
            st[t, :len(x)] += x
        # the window in which the most targets play, then the loudest
        a = max(range(0, max(1, total - width + 1), 5 * T.RATE),
                key=lambda a: (sum(float(np.abs(s[a:a + width]).max()) > 1e-3 for s in st), float(np.square(st[:, a:a + width]).sum())))
        st = st[:, a:a + width]
        real.append({"id": f"{source}/{group}", "mix": st.sum(0)} | {k: st[j] for j, k in enumerate(STEMS)})
    if real:
        return real
    data = MixData(rows, chunk, n, seed, effects=False)
    out = []
    for i in range(n):
        mix, st, _, _ = data[i]
        out.append({"id": f"valmix-{i}", "mix": mix.T.numpy()} | {k: st[j].T.numpy() for j, k in enumerate(STEMS)})
    return out


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--max-usd", required=True, type=float)
    ap.add_argument("--usd-per-hour", required=True, type=float)
    ap.add_argument("--max-steps", type=int)
    ap.add_argument("--max-seconds", type=float)
    ap.add_argument("--size", choices=sorted(MD.SIZES))
    ap.add_argument("--batch", type=int)
    ap.add_argument("--chunk-s", type=float)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args(argv)
    cfg = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    for k, v in (("size", a.size), ("batch", a.batch), ("chunk_s", a.chunk_s)):
        if v:
            cfg[k] = v
    rows = M.load(a.manifest, "train")
    chunk = int(round(cfg["chunk_s"] * T.RATE))
    try:
        clips = val_clips(M.load(a.manifest, "val"), chunk=chunk)
    except SystemExit as e:
        if "no val rows" not in str(e):
            raise
        clips = None
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "ATTRIBUTION.md").write_text(M.attribution(rows), encoding="utf-8")
    model = MD.build(cfg["size"], chunk, a.seed)
    torch.backends.cudnn.benchmark = True
    s = T.run(cfg, model, a.manifest.parent, a.out, max_usd=a.max_usd, usd_per_hour=a.usd_per_hour, max_steps=a.max_steps,
              max_seconds=a.max_seconds, seed=a.seed, workers=a.workers, val_clips=clips,
              dataset_fn=lambda start, n, seed: MixData(rows, chunk, n, seed, start=start))
    print(json.dumps(s, indent=1))


if __name__ == "__main__":
    main()
