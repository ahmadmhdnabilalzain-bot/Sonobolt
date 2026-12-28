"""A stretch of a song with its own timing: live players drift and slow down on purpose (an intro, a mawwal, an ending),
and the song folder has been put on one tempo. This cuts the stretch from the recording and its parts as they were and
keeps it as a folder of its own, declared at the mix's tempo, so that the booth plays it without any stretching; the next
play comes back on the grid at a bar line.

    python -m djai.lean.booth.owntime RECORDING STEMS_DIR FROM_S TO_S SONGS NAME --bpm 100

``FROM_S``, ``TO_S``: seconds of the recording. ``--bpm``: the tempo the mix has where the stretch is played; at another
tempo the booth stretches it like any song. Give ``--key`` moves to it like to any play. Its bars are the mix's bars, not
the song's: its own beats fall where the players put them.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from .. import SAMPLE_RATE, groove_build
from . import sheet, song as deck_song
from .deck import SCALE
from .song import BEATS

MAX_S = 180.0


def own_timing(recording: str | Path, stems_dir: str | Path, from_s: float, to_s: float, songs_dir: str | Path, no: str,
               *, bpm: float) -> Path:
    folder = Path(songs_dir) / no
    if folder.exists():
        raise ValueError(f"{no} is taken: a stretch gets a folder of its own")
    if not (0 <= from_s < to_s and to_s - from_s <= MAX_S and 40 <= bpm <= 220):
        raise ValueError(f"a stretch is up to {MAX_S:g} s of the recording, at 40 to 220 BPM")
    files = groove_build.find_stems(Path(stems_dir))
    if files is None:
        raise ValueError("drums, bass, vocals and other (or melody) stems are needed")
    mix, stems = groove_build.load_audio(Path(recording), files)
    a, b = int(from_s * SAMPLE_RATE), int(to_s * SAMPLE_RATE)
    if b > len(mix):
        raise ValueError(f"the recording is {len(mix) / SAMPLE_RATE:.1f} s long")
    bar = BEATS * 60.0 / bpm * SAMPLE_RATE
    bars = int(np.ceil((b - a) / bar - 1e-6))
    edge = int(0.005 * SAMPLE_RATE)
    ramp = np.clip(np.minimum(np.arange(b - a), np.arange(b - a)[::-1]) / edge, 0, 1)[:, None]
    folder.mkdir(parents=True)
    for name, x in (("mix", mix), *stems.items()):
        piece = np.zeros((int(round(bars * bar)), 2))
        piece[:b - a] = (x[a:b] if x.ndim == 2 else x[a:b, None]) * ramp
        np.save(folder / f"{name}.npy", np.round(np.clip(piece / SCALE, -32767, 32767)).astype(np.int16))
    record = {"no": no, "bpm": float(bpm), "beat0": 0, "bars": bars, "scale": SCALE, "sections": [], "key": {}}
    (folder / "made.json").write_text(json.dumps({"own_timing_of": Path(recording).name, "from_s": from_s, "to_s": to_s}),
                                      encoding="utf-8")
    (folder / "song.json").write_text(json.dumps(record), encoding="utf-8")
    (folder / "sheet.json").write_text(json.dumps(sheet.measure(deck_song.load(folder))), encoding="utf-8")
    return folder


def main(argv=None) -> None:
    import argparse
    import sys

    ap = argparse.ArgumentParser(prog="djai.lean.booth.owntime")
    ap.add_argument("recording")
    ap.add_argument("stems")
    ap.add_argument("from_s", type=float)
    ap.add_argument("to_s", type=float)
    ap.add_argument("songs")
    ap.add_argument("name")
    ap.add_argument("--bpm", type=float, required=True)
    a = ap.parse_args(argv)
    try:
        folder = own_timing(a.recording, a.stems, a.from_s, a.to_s, a.songs, a.name, bpm=a.bpm)
    except ValueError as exc:
        ap.error(str(exc))
    sys.stdout.write(f"written: {folder}\n")


if __name__ == "__main__":
    main()
