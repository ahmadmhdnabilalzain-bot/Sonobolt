"""A held-out sections set from the hand-annotated SongFormBench-HarmonixSet (``docs/LYRICS-EXAM.md``).

    python -m tools.lyrics_exam.public_sections --labels SongFormBench.jsonl --out DIR --seed N [--songs 30]

Writes ``DIR/truth.json`` (the form ``score`` reads, without words), ``manifest.json`` and the audio. ``DIR`` and the
seed stay outside the repository, so that the taker's author does not know which songs are in it.

Labels: intro, verse, chorus and outro as annotated, inst as break, bridge and pre-chorus as other (not judged by label,
their borders are). Borders are kept as annotated, also between two sections of one name. Limits: the recordings are
commercial songs the benchmark hands out for research (some rebuilt by a vocoder): for measuring only, never shared.
"""
from __future__ import annotations

import argparse
import json
import random
import urllib.request
from pathlib import Path

import numpy as np

BASE = "https://huggingface.co/datasets/ASLP-lab/SongFormBench/resolve/main/"
NAMES = {"intro": "intro", "verse": "verse", "chorus": "chorus", "outro": "outro", "inst": "break"}


def sections_of(labels: list[dict], seconds: float) -> list[list]:
    """``[start, end, name]``; the trailing "end" mark closes the last section."""
    marks = sorted(labels, key=lambda m: m["start"])
    ends = [m["start"] for m in marks[1:]] + [seconds]
    return [[m["start"], e, NAMES.get(m["label"], "other")] for m, e in zip(marks, ends)
            if m["label"] != "end" and e > m["start"]]


def pick(rows: list[dict], seed: int, count: int) -> list[dict]:
    pool = sorted((r for r in rows if r["subset"] == "HarmonixSet"), key=lambda r: r["id"])
    return random.Random(seed).sample(pool, count)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="lyrics_exam.public_sections")
    ap.add_argument("--labels", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--songs", type=int, default=30)
    a = ap.parse_args(argv)

    from beat_this.inference import File2Beats

    beats = File2Beats(checkpoint_path="final0", device="cpu", dbn=False)
    rows = [json.loads(line) for line in a.labels.read_text(encoding="utf-8").splitlines() if line.strip()]
    (a.out / "files").mkdir(parents=True, exist_ok=True)
    truth, manifest = [], []
    for i, row in enumerate(pick(rows, a.seed, a.songs), 1):
        ident = f"S{i:03d}"
        audio = a.out / "files" / f"{ident}.wav"
        if not audio.is_file():
            urllib.request.urlretrieve(BASE + row["audio_path"], audio)
        beat = float(np.median(np.diff(beats(str(audio))[0])))
        truth.append({"id": ident, "song": ident, "edition": "original", "language": row["language"], "wrong": False,
                      "seconds": row["duration"], "beat_s": beat, "bar_s": 4 * beat, "words": [],
                      "sections": sections_of(row["labels"], row["duration"]), "source": row["id"]})
        manifest.append({"id": ident, "audio": f"files/{ident}.wav"})
    (a.out / "truth.json").write_text(json.dumps(truth), encoding="utf-8")
    (a.out / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    print(f"{len(truth)} songs, {sum(len(t['sections']) - 1 for t in truth)} borders")


if __name__ == "__main__":
    main()
