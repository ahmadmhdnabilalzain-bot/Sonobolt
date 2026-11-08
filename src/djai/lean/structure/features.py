"""Per-bar boundary evidence for phrase snapping, cached next to the track."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from .. import SAMPLE_RATE
from ..grid import Grid
from ..sections import FEATURE_VERSION, boundary_features

FEATURES_FILE = "structure_features.json"


def _resolve(p: str | Path, work_dir: Path) -> Path:
    p = Path(p)
    for c in (p, work_dir / p, *[parent / p for parent in work_dir.parents]):
        if c.exists():
            return c
    raise FileNotFoundError(p)


def _stem_paths(v1: dict, work_dir: Path) -> dict[str, Path]:
    out = {}
    for k, p in v1["stems"]["paths"].items():
        try:
            out[k] = _resolve(p, work_dir)
        except FileNotFoundError:
            cand = work_dir / "stems" / "mvsep" / f"{k}.wav"
            if not cand.exists():
                raise
            out[k] = cand
    return out


def load_or_compute_features(track_dir: str | Path, record: dict | None = None, *,
                             write: bool = True) -> dict | None:
    """Per-bar boundary evidence (``sections.boundary_features``) on the record's
    grid, cached in ``structure_features.json`` (recomputed when the grid's bars
    changed). None when the audio/stems cannot be found."""
    track_dir = Path(track_dir)
    record = record or json.loads((track_dir / "analysis.json").read_text())
    try:
        grid = Grid.from_json(record["grid"])
    except (KeyError, TypeError):                     # partial record (tests, old caches)
        return None
    bars = grid.bars
    cache = track_dir / FEATURES_FILE
    if cache.exists():
        f = json.loads(cache.read_text())
        if (f.get("version") == FEATURE_VERSION and f.get("nbars") == len(bars) - 1
                and abs(f.get("bars_first_s", -1) - bars[0]) < 0.002
                and abs(f.get("bars_last_s", -1) - bars[-1]) < 0.002):
            return f
    try:
        from ..audio_io import load  # deferred: audio_io imports soundfile; the structure package is otherwise numpy-only

        mix = load(_resolve(record["source"]["path"], track_dir))
        stems = {}
        for k, path in _stem_paths(record, track_dir).items():
            x = load(path)
            if len(x) < len(mix):
                x = np.concatenate((x, np.zeros((len(mix) - len(x), 2), np.float32)))
            stems[k] = x[:len(mix)]
    except (FileNotFoundError, KeyError, OSError, RuntimeError, TypeError, ValueError):
        return None
    f = boundary_features(mix, stems, grid, SAMPLE_RATE)
    if write:
        cache.write_text(json.dumps(f, separators=(",", ":")))
    return f
