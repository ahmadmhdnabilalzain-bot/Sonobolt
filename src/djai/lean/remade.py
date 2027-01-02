"""The song at its one tempo as the first build made it, kept for the repairs of the same song (DJAI-660).

Every repair used to put the song on its tempo again from the same beats. On two real songs (28 December 2026) that gave other bars than the first time: hits far from the
repair changed, so a repair could not be judged by comparing the two files. Now a repair starts from the very samples of the first build, which is also faster.

One song is five stereo float files of its length, about 85 MB each for four minutes; ``drop`` removes them when the round is over. The report comes back as JSON gives it.
"""
from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

import numpy as np

from .groove_types import Song

NOTE = "song.json"


def _plain(value):
    return value.item() if isinstance(value, np.generic) else value.tolist() if isinstance(value, np.ndarray) else str(value)


def save(folder: Path, song: Song) -> None:
    """The note is written last: a folder without it is not finished and is not read."""
    drop(folder)
    folder.mkdir(parents=True)
    np.save(folder / "mix.npy", song.mix)
    for name, x in song.stems.items():
        np.save(folder / f"stem_{name}.npy", x)
    part = folder / f"{NOTE}.part"
    part.write_text(json.dumps({"bpm": song.bpm, "beat0": int(song.beat0), "bars": int(song.bars), "rate": song.rate, "stems": list(song.stems), "report": song.report},
                               default=_plain), encoding="utf-8")
    os.replace(part, folder / NOTE)


def holds(folder: Path) -> bool:
    """Whether a song was kept there whole, without reading it."""
    return (folder / NOTE).is_file()


def load(folder: Path) -> Song | None:
    try:
        said = json.loads((folder / NOTE).read_text(encoding="utf-8"))
        return Song(np.load(folder / "mix.npy"), {name: np.load(folder / f"stem_{name}.npy") for name in said["stems"]}, said["bpm"], said["beat0"], said["bars"],
                    said["rate"], said["report"])
    except (OSError, ValueError, KeyError):
        return None


def drop(folder: Path) -> None:
    shutil.rmtree(folder, ignore_errors=True)
