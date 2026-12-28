"""Fit and check ``structure/naming``'s weights on labelled songs, leaving one song out in turn.

    python tools/lyrics/fit_names.py DATA.json [--write]

``DATA.json`` is private and never enters Git: ``{song: {"parts": [[keys, start_bar, end_bar, level_db, voice], ...],
"labels": [[name or null, ...] per labelling], "weight": [seconds per part]}}``. Prints shares only.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from djai.lean.analysis.section_model import fit_softmax
from djai.lean.structure import naming

PENALTY = 4.0


def rows(song: dict, returns: bool = False) -> tuple[np.ndarray, list, list]:
    parts = [naming.Heard(tuple(k), a, b, lv, v) for k, a, b, lv, v in song["parts"]]
    x = naming.features(parts)
    return np.hstack([x, naming.spread(parts)]) if returns else x, song["labels"], song["weight"]


def fit(songs: list[dict], returns: bool = False) -> dict:
    x, y, w = [], [], []
    for song in songs:
        feats, labellings, seconds = rows(song, returns)
        for names in labellings:
            for row, name, s in zip(feats, names, seconds):
                if name in naming.KINDS:
                    x.append(row)
                    y.append(naming.KINDS.index(name))
                    w.append(s / 15)
    weights, bias = fit_softmax(np.array(x), np.array(y), np.array(w), len(naming.KINDS), PENALTY)
    return {"weights": [[round(float(v), 4) for v in row] for row in weights], "bias": [round(float(v), 4) for v in bias]}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("data", type=Path)
    ap.add_argument("--write", action="store_true", help="fit on every song and write the weights")
    ap.add_argument("--returns", action="store_true", help="the weights behind DJAI_LYRICS_NAMES=return")
    a = ap.parse_args(argv)
    data = json.loads(a.data.read_text(encoding="utf-8"))
    right = total = sure_n = sure_wrong = 0.0
    for held in data:
        weights = fit([v for k, v in data.items() if k != held], a.returns)
        parts = [naming.Heard(tuple(k), s, e, lv, v) for k, s, e, lv, v in data[held]["parts"]]
        for i, row in enumerate(naming.chances(parts, weights, returns=a.returns)):
            name, chance, seconds = naming.KINDS[int(row.argmax())], float(row.max()), data[held]["weight"][i]
            for labels in data[held]["labels"]:
                if labels[i]:
                    total += seconds
                    right += seconds * (labels[i] == name)
                    if chance >= naming.SURE:
                        sure_n += 1
                        sure_wrong += labels[i] != name
    print(f"songs {len(data)}: names right (share of time, left out) {right / total:.3f}; "
          f"parts at chance >= {naming.SURE}: {int(sure_n)}, wrong {sure_wrong / max(sure_n, 1):.3f}")
    if a.write:
        out = naming.RETURN_WEIGHTS_FILE if a.returns else naming.WEIGHTS_FILE
        out.write_text(json.dumps(fit(list(data.values()), a.returns)), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
