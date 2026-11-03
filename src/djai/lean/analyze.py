"""One connected analysis record per track (DJAI-046), cached in a work dir."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

from . import SAMPLE_RATE
from .audio_io import load, write_json
from .grid import Grid, build_grid, estimate_beats
from .lyrics import bar_tokens, transcribe
from .sections import bar_features, find_choruses, first_vocal_bar, refine_boundaries

STEMS = ("drums", "bass", "other", "vocals")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def separate(path: Path, work: Path) -> dict[str, Path]:
    out = work / "stems"
    found = {s: next(iter(out.glob(f"htdemucs/*/{s}.wav")), None) for s in STEMS}
    if not all(found.values()):
        subprocess.run([sys.executable, "-m", "demucs", "-n", "htdemucs", "-j", "2",
                        "-o", str(out), str(path)], check=True)
        found = {s: next(iter(out.glob(f"htdemucs/*/{s}.wav"))) for s in STEMS}
    return found


def load_stems(paths: dict[str, Path], frames: int) -> dict[str, np.ndarray]:
    stems = {}
    for s, p in paths.items():
        x = load(p)
        if len(x) < frames:
            x = np.concatenate((x, np.zeros((frames - len(x), 2), np.float32)))
        stems[s] = x[:frames]
    return stems


def analyze(path: str | Path, work: str | Path, *, asr_model: str = "large-v3-turbo",
            language: str | None = None, force: bool = False) -> dict:
    path, work = Path(path), Path(work)
    work.mkdir(parents=True, exist_ok=True)
    record_path = work / "analysis.json"
    if record_path.exists() and not force:
        return json.loads(record_path.read_text())
    rate = SAMPLE_RATE
    mix = load(path)
    duration = len(mix) / rate
    stem_paths = separate(path, work)
    stems = load_stems(stem_paths, len(mix))

    beats_path = work / "beats.json"
    if beats_path.exists():
        raw = json.loads(beats_path.read_text())
    else:
        b, d = estimate_beats(str(path))
        raw = {"model": "beat_this final0 (no DBN)", "beats": b.tolist(), "downbeats": d.tolist()}
        write_json(beats_path, raw)
    grid = build_grid(np.array(raw["beats"]), np.array(raw["downbeats"]), duration)

    asr_path = work / "asr.json"
    if asr_path.exists():
        asr = json.loads(asr_path.read_text())
    else:
        asr = transcribe(str(stem_paths["vocals"]), model_size=asr_model, language=language)
        write_json(asr_path, asr)

    harmonic = stems["vocals"] + stems["other"] + stems["bass"]
    feat = bar_features(mix, harmonic, stems["vocals"], grid, rate)
    tokens = bar_tokens(asr["words"], grid.bars, vocal_active=feat["vocal_active"])
    cue = first_vocal_bar(feat)
    chorus = refine_boundaries(find_choruses(feat, tokens), feat, tokens, phrase_anchor=cue)
    record = {
        "source": {"path": str(path), "sha256": sha256(path), "frames": len(mix),
                   "sample_rate": rate, "duration_s": duration},
        "stems": {"model": "htdemucs", "paths": {k: str(v) for k, v in stem_paths.items()}},
        "grid": grid.to_json(),
        "lyrics": {"model": asr["model"], "language": asr["language"],
                   "language_probability": asr["language_probability"],
                   "words": len(asr["words"])},
        "bars": {"mix_db": feat["mix_db"].round(2).tolist(),
                 "vocal_db": feat["vocal_db"].round(2).tolist(),
                 "vocal_active": feat["vocal_active"].astype(int).tolist(),
                 "tokens": [" ".join(t) for t in tokens]},
        "chorus": chorus,
        "first_vocal_bar": cue,
        "limits": [
            "Chorus occurrences are a repetition heuristic (chroma + ASR word overlap + loudness),"
            " not labelled-lyric truth.",
            "Grid assumes one meter; constant-tempo fit used only when residual < 25 ms.",
            "Vocal activity is a stem-level threshold (95th percentile - 15 dB), not phonation truth.",
        ],
    }
    write_json(record_path, record)
    return record


def grid_of(record: dict) -> Grid:
    return Grid.from_json(record["grid"])
