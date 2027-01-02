"""Private: the stretches behind a built file's two drift lines, one by one. Numbers only: no file name is printed.

    PYTHONPATH=src python tools/grid/stretches.py BUILD_FOLDER [STEMS_FOLDER]

BUILD_FOLDER holds the finished MP3 and its ``*_qa.json``; STEMS_FOLDER is the song's separated parts. Each stretch is
16 bars, printed as ``start bar:offset ms``, or ``start bar:-`` where it cannot be timed.

``grid_drift`` is read on the finished MP3, as the build reads it (bars of the FILE). ``song_drift`` needs the remade
song's drums, which a build does not keep: the recording's drums are laid on the build's own map (``source_map``, one
point a bar), which is exact for one resampling and good to the bar lines for a stretched map (bars of the SONG). Both
lines end with the value worked out here beside the one in the qa file: where the two differ, do not use the stretches.
"""
import json
import sys
from pathlib import Path

import numpy as np

from djai.lean import audio_io, grid_view


def on_map(drums: np.ndarray, source_map, rate: int) -> np.ndarray:
    """``drums`` laid on ``source_map``: ``[second of the song, second of the recording]`` of every bar line."""
    song, recording = np.asarray(source_map, float).T
    slope = lambda i, j: (recording[j] - recording[i]) / (song[j] - song[i])        # noqa: E731
    end = song[-1] + (song[-1] - song[-2])                                           # one bar past the last line
    song = np.concatenate([[0.0], song, [end]])
    recording = np.concatenate([[recording[0] - song[1] * slope(0, 1)], recording, [recording[-1] + (end - song[-2]) * slope(-2, -1)]])
    at = np.interp(np.arange(int(round(end * rate))) / rate, song, recording) * rate
    have = np.arange(len(drums), dtype=float)
    return np.stack([np.interp(at, have, drums[:, c], left=0.0, right=0.0) for c in range(drums.shape[1])], 1).astype(np.float32)


def stretches(sound, **where) -> tuple[str, float | None]:
    measured = grid_view.measure(sound, **where)
    found = next(c for c in grid_view.verdict(measured) if c.name == "grid_drift")
    told = " ".join(f"{w['bar']}:{'-' if w['offset_ms'] is None else round(w['offset_ms'], 1)}" for w in measured["windows"])
    return told, found.value


def main(folder: Path, stems: Path | None = None) -> None:
    report = json.loads(next(folder.glob("*_qa.json")).read_text())
    recorded = {c["name"]: c["value"] for c in report.get("checks", [])}
    if len(report.get("tempo_grid", {}).get("anchors", [])) > 1:
        raise SystemExit("two tempos: not handled here")
    rate, bpm = audio_io.SAMPLE_RATE, float(report["bpm"])
    finished = next(folder.glob("*.mp3"))
    told, value = stretches(finished, bpm=bpm, beat1_s=float(report["beat1_s"]), intro_bars=int(report["intro_bars"]), rate=rate)
    print(f"grid_drift | here {value} | qa {recorded.get('grid_drift')} | {told}")
    source_map = (report.get("one_tempo") or {}).get("source_map")
    if stems is None or not source_map:
        print("song_drift | not read: " + ("no parts given" if stems is None else "the qa file holds no map"))
        return
    drums = on_map(audio_io.load(next(stems.glob("drums.*")), rate), source_map, rate)
    beat1 = float(source_map[0][0])
    told, value = stretches(drums, bpm=bpm, beat1_s=beat1, intro_bars=0, drums=drums, rate=rate)
    print(f"song_drift | here {value} | qa {recorded.get('song_drift')} | {told}")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]) if len(sys.argv) > 2 else None)
