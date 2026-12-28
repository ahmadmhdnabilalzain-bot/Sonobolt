"""The present code as a taker (words are those heard; "sure" is a word probability of 0.8 or a section level "high"): htdemucs vocals, ``beat_this`` downbeats, faster-whisper words, ``song_map``.

    PYTHONPATH=src python -m tools.lyrics_exam.baseline --exam DIR --out ANSWERS [--songs-truth truth.json --songs N]

Files already answered are skipped, so it can be run in pieces. ``--songs N`` answers only the files of N songs (the
truth is read for the names alone). No network lookup: each file's reference record is given to ``song_map``.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

from djai.lean import song_map
from djai.lean.lyrics import transcribe


def answer(audio: Path, reference: dict, beats) -> dict:
    with tempfile.TemporaryDirectory() as folder:
        subprocess.run([sys.executable, "-m", "demucs", "-n", "htdemucs", "--two-stems", "vocals", "-o", folder,
                        str(audio)], check=True, capture_output=True)
        vocals = next(Path(folder).glob("htdemucs/*/vocals.wav"))
        words = transcribe(str(vocals))["words"]
        downbeats = np.asarray(beats(str(audio))[1], float)
        got = song_map.song_map(audio, vocals, downbeats, words=words, lyrics=reference,
                                title=reference.get("trackName", ""), artist=reference.get("artistName", ""))
    edges = np.append(downbeats, downbeats[-1] + np.median(np.diff(downbeats)))
    at = lambda bar: float(edges[min(max(int(bar), 0), len(edges) - 1)])
    sections = [{"label": s["label"].split()[0].rstrip("0123456789").lower(), "start_s": at(s["start_bar"]),
                 "end_s": at(s["end_bar"]), "sure": s.get("level") == "high"} for s in got["sections"]]
    if sections and sections[0]["start_s"] > 0:
        sections.insert(0, {"label": "intro", "start_s": 0.0, "end_s": sections[0]["start_s"], "sure": False})
    return {"match": got["lyrics"]["status"] == "matched", "sections": sections,
            "words": [{"start_s": float(w["start"]), "text": w["word"], "sure": float(w.get("p", 0)) >= 0.8}
                      for w in words],
            "status": got["lyrics"]["status"], "warnings": got["warnings"]}


def main() -> None:
    parser = argparse.ArgumentParser(prog="lyrics_exam.baseline")
    for name in ("exam", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--songs", type=int)
    parser.add_argument("--only", type=Path, help="a JSON list of file ids")
    args = parser.parse_args()
    from beat_this.inference import File2Beats

    beats = File2Beats(checkpoint_path="final0", device="cpu", dbn=False)
    rows = json.loads((args.exam / "manifest.json").read_text())
    if args.songs:
        truth = json.loads((args.exam / "truth.json").read_text())
        keep = sorted({r["song"] for r in truth})[:args.songs]
        ids = {r["id"] for r in truth if r["song"] in keep}
        rows = [r for r in rows if r["id"] in ids]
    if args.only:
        ids = set(json.loads(args.only.read_text()))
        rows = [r for r in rows if r["id"] in ids]
    args.out.mkdir(parents=True, exist_ok=True)
    assert shutil.which("ffmpeg")
    for row in rows:
        target = args.out / f"{row['id']}.json"
        if target.exists():
            continue
        start = time.monotonic()
        try:
            got = answer(args.exam / row["audio"], json.loads((args.exam / row["reference"]).read_text()), beats)
        except Exception as exc:  # noqa: BLE001 - a file that breaks the code is its result, not the run's end
            got = {"match": False, "sections": [], "words": [], "error": type(exc).__name__}
        target.write_text(json.dumps(got, ensure_ascii=False))
        print(row["id"], f"{time.monotonic() - start:.0f}s", got.get("error", ""), flush=True)


if __name__ == "__main__":
    main()
