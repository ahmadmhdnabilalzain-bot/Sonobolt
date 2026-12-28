"""The lyrics agent's ``djai.lean.structure.folder`` as a taker of the exam.

    PYTHONPATH=<its checkout>/src:. python -m tools.lyrics_exam.structure_adapter --exam DIR --out ANSWERS --work DIR
        [--only IDS.json]

For each file: htdemucs parts into a song folder on the exam's own audio (not remade to one tempo, so every time stays
on that audio), tempo and first bar from ``beat_this``, then the same functions its command runs, with the file's
reference text and models loaded once. Nothing is looked up. Files already answered are skipped.

Its form becomes the exam's: ``instrumental`` is ``break``; any label the exam has not is ``other``; "sure" only where
certainty is "sure" (a word takes its line's); ``match`` = the text was used; a stretch before the first section is an
unsure intro, as for the present code.

Limits: the booth would remake a song to one tempo first; here the grid is a straight line through the tracked beats, and
``grid_off_s`` in each answer says how far the beats stray from it.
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

RATE = 44100
LABELS = {"intro", "verse", "chorus", "break", "outro"}


def grid_of(beats_s: np.ndarray, downbeats_s: np.ndarray, seconds: float) -> tuple[float, float, int, float]:
    """``(bpm, first bar line in s, bars, largest stray of a beat from the straight grid in s)``."""
    step = np.median(np.diff(beats_s))                       # a beat the tracker missed still counts as one
    n = np.concatenate([[0], np.cumsum(np.round(np.diff(beats_s) / step))])
    period, offset = np.polyfit(n, beats_s, 1)
    first = float(downbeats_s[0]) if len(downbeats_s) else float(offset)
    while first - 4 * period >= 0:
        first -= 4 * period
    stray = float(np.abs(beats_s - (period * n + offset)).max())
    return 60.0 / period, first, max(1, int((seconds - first) / (4 * period))), stray


def convert(record: dict) -> dict:
    """The exam's answer form from a ``structure.json`` record."""
    sections, words = [], []
    for s in record["sections"]:
        label = "break" if s["label"] == "instrumental" else s["label"]
        sections.append({"label": label if label in LABELS else "other", "start_s": s["start_s"], "end_s": s["end_s"],
                         "sure": s["certainty"] == "sure"})
        words += [{"start_s": w["start_s"], "text": w["w"], "sure": line["certainty"] == "sure"}
                  for line in s["lines"] for w in line["words"]]
    if sections and sections[0]["start_s"] > 0:
        sections.insert(0, {"label": "intro", "start_s": 0.0, "end_s": sections[0]["start_s"], "sure": False})
    return {"match": record["song"] is not None, "sections": sections, "words": sorted(words, key=lambda w: w["start_s"]),
            "warnings": record.get("warnings", [])}


def folder_of(audio: Path, beats, work: Path) -> tuple[Path, float]:
    """A booth song folder holding the exam file as it is."""
    import soundfile as sf

    times, downs = (np.asarray(x, float) for x in beats(str(audio)))
    info = sf.info(str(audio))
    bpm, first, bars, stray = grid_of(times, downs, info.duration)
    work.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / "x.wav"
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(audio), "-ar", str(RATE), "-ac", "2", str(wav)],
                       check=True)
        subprocess.run([sys.executable, "-m", "demucs", "-n", "htdemucs", "--float32", "-o", tmp, str(wav)],
                       check=True, capture_output=True)
        for name in ("drums", "bass", "vocals", "other"):
            x = sf.read(str(Path(tmp) / "htdemucs" / "x" / f"{name}.wav"), dtype="float32")[0]
            np.save(work / f"{name}.npy", np.round(np.clip(x, -1.5, 1.5) / (1.5 / 32767)).astype(np.int16))
    (work / "song.json").write_text(json.dumps({"bpm": bpm, "beat0": int(round(first * RATE)), "bars": bars,
                                                "scale": 1.5 / 32767}), encoding="utf-8")
    return work, stray


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="lyrics_exam.structure_adapter")
    for name in ("exam", "out", "work"):
        ap.add_argument(f"--{name}", type=Path, required=True)
    ap.add_argument("--only", type=Path, help="a JSON list of file ids")
    a = ap.parse_args(argv)

    import soundfile as sf
    from beat_this.inference import File2Beats

    from djai.lean.lyrics import detect_language, load_model, transcribe
    from djai.lean.structure import folder as structure

    beats = File2Beats(checkpoint_path="final0", device="cpu", dbn=False)
    whisper = load_model("large-v3-turbo")
    hear = structure.models(lambda voice: detect_language(whisper, voice))

    def words_of(voice: np.ndarray) -> list[dict]:
        with tempfile.TemporaryDirectory() as tmp:
            sf.write(Path(tmp) / "voice.wav", voice, structure.RATE)
            return transcribe(str(Path(tmp) / "voice.wav"), language=None)["words"]

    rows = json.loads((a.exam / "manifest.json").read_text())
    if a.only:
        keep = set(json.loads(a.only.read_text()))
        rows = [r for r in rows if r["id"] in keep]
    a.out.mkdir(parents=True, exist_ok=True)
    for row in rows:
        target = a.out / f"{row['id']}.json"
        if target.exists():
            continue
        start = time.monotonic()
        try:
            song_folder, stray = folder_of(a.exam / row["audio"], beats, a.work / row["id"])
            voice, grid, levels = structure.load_folder(song_folder)
            text = structure.text_of(json.loads((a.exam / row["reference"]).read_text()), "given with the song")
            got = convert(structure.analyse(voice, grid, levels, [text] if text else [], hear, words_of))
            got["grid_off_s"] = round(stray, 3)
        except Exception as exc:  # noqa: BLE001 - a file that breaks the code is its result, not the run's end
            got = {"match": False, "sections": [], "words": [], "error": f"{type(exc).__name__}: {exc}"[:200]}
        shutil.rmtree(a.work / row["id"], ignore_errors=True)
        target.write_text(json.dumps(got, ensure_ascii=False))
        print(row["id"], f"{time.monotonic() - start:.0f}s", got.get("error", ""), flush=True)


if __name__ == "__main__":
    main()
