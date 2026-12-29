"""The splitter's files that are played (the instrumental, the beat with bass), read one way by every build (DJAI-538, 626).

The grid's per-bar readings hear these cuts where they are given, so a build without them can choose another map than one
with them. Every caller of ``bar_mend.remake_mended`` takes them from here, so that the two cannot drift apart.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np

from . import audio_io

NAMES = ("instrumental", "beat_bass")
TYPES = (".flac", ".wav", ".mp3", ".m4a", ".ogg")


def _level(mix: np.ndarray, whole: np.ndarray) -> float:
    """The one gain that puts the instrumental and the voice together at the recording's level (least squares)."""
    total = whole.mean(axis=1, dtype=np.float64)
    power = float(np.dot(total, total))
    return float(np.clip(np.dot(mix.mean(axis=1, dtype=np.float64), total) / power, 0.25, 4.0)) if power > 0 else 1.0


def digests(recording: str | Path, stems_dir: str | Path) -> dict[str, str]:
    """``{file name: sha256, first 16}`` of the recording and every audio file a build reads, so that two builds can be told
    apart by their inputs."""
    folder = Path(stems_dir)
    folders = [folder, folder.parent] if folder.name == "measuring" else [folder]
    files = [Path(recording), *(p for place in folders for p in sorted(place.glob("*")) if p.suffix.lower() in TYPES)]
    out = {}
    for n, path in enumerate(files):
        if path.is_file():
            with open(path, "rb") as fh:
                out["recording" if n == 0 else path.relative_to(folders[-1]).as_posix()] = hashlib.file_digest(fh, "sha256").hexdigest()[:16]
    return out


def read(stems_dir: str | Path, mix: np.ndarray, vocals: np.ndarray) -> dict[str, np.ndarray] | None:
    """``{name: audio}`` cut or padded to the mix's length and at its level, from ``stems_dir`` or, where that is its
    ``measuring`` folder, from the folder above. None where either file is missing."""
    folder = Path(stems_dir)
    folders = [folder, folder.parent] if folder.name == "measuring" else [folder]
    for place in folders:
        found = {name: next((p for p in sorted(place.glob(f"{name}.*")) if p.suffix.lower() in TYPES), None) for name in NAMES}
        if all(found.values()):
            break
    else:
        return None
    cuts = {}
    for name, path in found.items():
        x = audio_io.load(path)[: len(mix)]
        cuts[name] = np.pad(x, ((0, len(mix) - len(x)), (0, 0))).astype(np.float32)
    gain = np.float32(_level(mix, cuts["instrumental"] + vocals))          # the splitter writes its files a little lower
    return {name: x * gain for name, x in cuts.items()}
