"""Fitting the taste model on the owner's verdicts: feature extraction over a private manifest, then evaluation.

    python -m djai.lean.hear.tastefit extract MANIFEST.json CACHE.jsonl     # learned + measured features per window
    python -m djai.lean.hear.tastefit fit MANIFEST.json CACHE.jsonl --out taste_weights.json --report REPORT.json

The manifest and the cache name local files and stay outside Git (research data; audio never leaves the machine).
A manifest item is ``{"path", "label": good|bad|unjudged|aux, "group", "kind", "verdict", "windows", "joins"}``:
``windows`` is "even6" (six evenly spaced 10 s windows), "hop10" (10 s windows every 10 s) or a list of [start, end]
regions (10 s windows every 5 s inside each); ``joins`` lists {"t", "region", "a_ctx", "b_ctx"} in seconds.
Only ``fit`` writes the committed weights file, and that file holds numbers, counts and anonymous group names only.
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from pathlib import Path

import numpy as np

from . import perceive as pc
from .audio import load_clip

log = logging.getLogger(__name__)

REGION_HOP_S = 5.0


def spans_of(item: dict) -> dict:
    """{'windows': [...], 'joins': [{'region': [...], 'a': span, 'b': span}]} for one manifest item."""
    d = float(item["duration"])
    w = item.get("windows")
    if w == "even6":
        win = pc.window_spans(d, 6)
    elif w == "hop10":
        win = pc.window_spans(d, None, hop=10.0)
    elif isinstance(w, list):
        win = [s for a, b in w for s in pc.window_spans(d, None, hop=REGION_HOP_S, start=a, end=b)]
    else:
        win = []
    joins = []
    for j in item.get("joins", []):
        region = pc.window_spans(d, None, hop=REGION_HOP_S, start=j["region"][0], end=j["region"][1])
        a0, a1 = j["a_ctx"]
        b0, b1 = j["b_ctx"]
        joins.append({"t": j["t"], "region": region, "a": (max(0.0, a0), min(d, a1, a0 + pc.WINDOW_S)),
                      "b": (max(0.0, b0), min(d, b1, b0 + pc.WINDOW_S))})
    return {"windows": win, "joins": joins}


def _key(path: str, span) -> str:
    return f"{path}|{span[0]:.2f}|{span[1]:.2f}"


def load_cache(path: Path) -> dict:
    out = {}
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                if row.get("emb") is not None:
                    row["emb"] = np.asarray(row["emb"], np.float64)
                out[row["key"]] = row
    return out


def extract(manifest: Path, cache: Path) -> None:
    """Features of every window the fit needs; resumes from ``cache`` (one JSON row per window, appended)."""
    items = json.loads(manifest.read_text(encoding="utf-8"))["items"]
    done = load_cache(cache)
    avail = pc.availability()
    aes = pc.get_aesthetics() if avail["aesthetics"][0] else None
    cnn = pc.get_cnn() if avail["cnn14"][0] else None
    log.info(f"aesthetics: {avail['aesthetics']}, cnn14: {avail['cnn14']}")
    t0 = time.time()
    with cache.open("a", encoding="utf-8") as fh:
        for k, item in enumerate(items):
            sp = spans_of(item)
            need = list(sp["windows"])
            for j in sp["joins"]:
                need += j["region"] + [j["a"], j["b"]]
            need = [s for s in dict.fromkeys(tuple(round(x, 2) for x in s) for s in need)
                    if _key(item["path"], s) not in done]
            if not need:
                continue
            clip = load_clip(item["path"])
            for s in need:
                if s[1] - s[0] < pc.MIN_WINDOW_S:
                    continue
                row = pc.window_features(clip, s, aes=aes, cnn=cnn)
                row["key"] = _key(item["path"], s)
                done[row["key"]] = row
                rec = dict(row)
                rec["emb"] = None if row["emb"] is None else [round(float(v), 5) for v in row["emb"]]
                fh.write(json.dumps(rec) + "\n")
                fh.flush()
            log.info(f"{k + 1}/{len(items)} {item['kind']} {item['label']} {len(need)} windows "
                  f"{time.time() - t0:.0f} s")


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    p = argparse.ArgumentParser(prog="python -m djai.lean.hear.tastefit")
    sub = p.add_subparsers(dest="op", required=True)
    e = sub.add_parser("extract")
    e.add_argument("manifest", type=Path)
    e.add_argument("cache", type=Path)
    f = sub.add_parser("fit")
    f.add_argument("manifest", type=Path)
    f.add_argument("cache", type=Path)
    f.add_argument("--out", type=Path, default=Path(__file__).with_name("taste_weights.json"))
    f.add_argument("--report", type=Path, required=True)
    a = p.parse_args(argv)
    if a.op == "extract":
        extract(a.manifest, a.cache)
        return 0
    from . import tastefit_eval        # deferred: evaluation code is only needed when fitting
    tastefit_eval.run(a.manifest, a.cache, a.out, a.report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
