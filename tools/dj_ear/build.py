"""Build the set, verify it, run the engine's own checks on it.

    PYTHONPATH=src python -m tools.dj_ear.build --voice librispeech.parquet --out DIR

``DIR`` is outside Git: it gets the audio, ``truth.json`` (the answers) and ``report.json``.
"""
from __future__ import annotations

import argparse
import collections
import io
import json
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from pathlib import Path

import numpy as np
import pyloudnorm
import soundfile as sf

from djai.lean import file_check, grid_view

from . import planted, verify
from .planted import RATE

REPO = Path(__file__).resolve().parents[2]


def load_voice(path: Path) -> list[np.ndarray]:
    import pyarrow.parquet as pq

    rows = pq.read_table(path, columns=["audio"]).to_pylist()
    return planted.phrases([sf.read(io.BytesIO(r["audio"]["bytes"])) for r in rows])


def master(x: np.ndarray, gain: float | None = None) -> tuple[np.ndarray, float]:
    """Stereo at about -14 LUFS with the peak under -1 dBFS; the twin takes the gain of its pair."""
    if gain is None:
        loud = pyloudnorm.Meter(RATE).integrated_loudness(x.astype(np.float64))
        gain = min(10 ** ((-14.0 - loud) / 20), 0.85 / float(np.abs(x).max()))
    return np.repeat((x * gain).astype(np.float32)[:, None], 2, axis=1), gain


def engine_fails(x: np.ndarray, song: np.ndarray, spec: planted.Spec) -> list[str]:
    """The names of the engine's checks that fail: the file gate and the grid view, advisory ones left out."""
    checks = file_check.check(x, bpm=spec.bpm, intro_bars=spec.intro_bars, source=song)
    checks += grid_view.verdict(grid_view.measure(x, bpm=spec.bpm, intro_bars=spec.intro_bars))
    return sorted({c.name for c in checks if c.judged and not c.passed and not c.advisory})


def one(job) -> dict:
    spec, voice, out = job
    facts = verify.measure(spec, voice)
    got, twin = planted.render(spec, voice), planted.render(spec, voice, faulty=False)
    x, gain = master(planted.mix(got))
    sf.write(out / f"{spec.name}.wav", x, RATE, subtype="PCM_16")
    song = master(planted.song_of(twin), gain)[0]
    row = asdict(spec) | {"fault_bar": got["fault_bar"], "seconds": round(len(x) / RATE, 1), "measured": facts,
                          "fails": engine_fails(x, song, spec)}
    if spec.fault:
        row["twin_fails"] = engine_fails(master(planted.mix(twin), gain)[0], song, spec)
    return row


def report(rows: list[dict]) -> dict:
    """Per fault and strength: a fault is found when a check fails on the file that does not fail on its twin."""
    cells = collections.defaultdict(lambda: {"files": 0, "found": 0, "missed": 0, "by": collections.Counter()})
    for r in rows:
        if r["fault"]:
            cell = cells[f"{r['fault']} {r['strength']}"]
            new = set(r["fails"]) - set(r["twin_fails"])
            cell["files"] += 1
            cell["found" if new else "missed"] += 1
            cell["by"].update(new)
    clean = [r for r in rows if not r["fault"]]
    return {"cells": {k: v | {"by": dict(v["by"])} for k, v in sorted(cells.items())},
            "clean": {"files": len(clean), "false_alarms": sum(bool(r["fails"]) for r in clean),
                      "by": dict(collections.Counter(n for r in clean for n in r["fails"]))},
            "not_verified": [r["name"] for r in rows if not r["measured"]["ok"]]}


def main() -> None:
    parser = argparse.ArgumentParser(prog="dj_ear.build")
    parser.add_argument("--voice", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--seed", type=int, default=537, help="another seed is a set nobody has seen; keep it private")
    parser.add_argument("--subtle-cut", type=int, help="how many subtle cut words (default: as every other cell)")
    args = parser.parse_args()
    if args.out.resolve().is_relative_to(REPO):
        parser.error("--out must be outside the repository (DJAI-037)")
    args.out.mkdir(parents=True, exist_ok=True)
    voice = load_voice(args.voice)
    jobs = [(s, voice, args.out) for s in planted.specs(args.seed, subtle_cut=args.subtle_cut)]
    with ProcessPoolExecutor(args.workers) as pool:
        rows = list(pool.map(one, jobs))
    (args.out / "truth.json").write_text(json.dumps(rows, indent=1))
    result = report(rows) | {"phrases": len(voice)}
    (args.out / "report.json").write_text(json.dumps(result, indent=1))
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
