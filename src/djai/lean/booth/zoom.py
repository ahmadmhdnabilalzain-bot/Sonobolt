"""A close look at a few bars: every part in sixteenths, 0 to 9, where the song sheet has one number a bar.

    python -m djai.lean.booth.zoom SONG_FOLDER 17 20        # bars 17 to 20, from 1

9 is the loudest sixteenth that part has in the whole song, each step down is 3 dB, ``.`` is silent.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

from . import song as deck_song
from .song import BEATS, PARTS

STEPS = 4 * BEATS           # sixteenths a bar
SILENT_DB = -65.0


def _levels(song, stem: str) -> np.ndarray:
    """``(bars, 16)`` RMS in dB."""
    edges = np.array([int(round(song.at(1 + k / STEPS))) for k in range(song.bars * STEPS + 1)])
    x = song.read(stem, edges[0], edges[-1])
    power = np.add.reduceat((x.astype(np.float64) ** 2).mean(1), edges[:-1] - edges[0]) / np.diff(edges)
    return 10 * np.log10(power + 1e-12).reshape(song.bars, STEPS)


def text(folder: str | Path, first: int, last: int | None = None) -> str:
    song = deck_song.load(folder)
    last = first if last is None else last
    if not 1 <= first <= last <= song.bars:
        raise ValueError(f"the song has bars 1 to {song.bars}")
    shown = {}
    for part, stem in PARTS.items():
        db = _levels(song, stem)
        step = np.clip(np.ceil(9 - (db.max() - db) / 3), 1, 9).astype(int)
        shown[part] = ["".join("." if d < SILENT_DB else str(v) for d, v in zip(db[k], step[k])) for k in range(first - 1, last)]
    head = f"SONG {Path(folder).name}, sixteenths (one group a beat)\nbar | " + " | ".join(PARTS)
    rows = [" | ".join([str(first + k), *(" ".join(shown[p][k][i:i + 4] for i in range(0, STEPS, 4)) for p in PARTS)])
            for k in range(last - first + 1)]
    return "\n".join([head, *rows])


def main(argv=None) -> None:
    import argparse
    import sys

    ap = argparse.ArgumentParser(prog="djai.lean.booth.zoom")
    ap.add_argument("folder")
    ap.add_argument("first", type=int)
    ap.add_argument("last", type=int, nargs="?")
    a = ap.parse_args(argv)
    sys.stdout.write(text(a.folder, a.first, a.last) + "\n")


if __name__ == "__main__":
    main()
