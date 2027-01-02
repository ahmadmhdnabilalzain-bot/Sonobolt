"""Private: the stretches behind a built file's two drift lines, one by one, and what the present ``song_drift`` says of
the same map. Numbers only: no file name is printed.

    PYTHONPATH=src python tools/grid/stretches.py BUILD_FOLDER [STEMS_FOLDER]

BUILD_FOLDER holds the finished MP3 and its ``*_qa.json``; STEMS_FOLDER is the song's separated parts. Each stretch is
16 bars, printed as ``start bar:offset ms``, or ``start bar:-`` where it cannot be timed.

``grid_drift`` is read on the finished MP3, as the build reads it (bars of the FILE). ``song_drift`` needs the remade
song's drums, which a build does not keep: the recording's drums are laid on the build's own map (``source_map``, one
point a bar), which is exact for one resampling and good to the bar lines for a stretched map (bars of the SONG). Both
lines end with the value worked out here beside the one in the qa file. Where they differ: a ``grid_drift`` of a build from
before the floor at the cap was mended may, and that is the mend; anything else, do not use the stretches. A file with
two tempos is read on its first tempo only, as the build reads it, and gets no verdict: the new rules do not apply to it.

``verdict``: the qa file's own ``song_drift`` line (the build's engine) beside this checkout's ``song_drift`` run on the
recording's drums, bass and melody laid on that map, with the recording's drums to answer for what is its own. It is a
reading on parts laid here, not a build.
"""
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from djai.lean import audio_io, grid_view, groove_build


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


def told(passed, judged, value, limit) -> str:
    state = "NOT READ" if not judged else "ok" if passed else "FAULT"
    return f"{state} {value} (limit {None if limit is None else round(limit, 1)})"


def verdict(report: dict, stems: Path, bpm: float, rate: int) -> str:
    source_map = report["one_tempo"]["source_map"]
    record = audio_io.load(next(stems.glob("drums.*")), rate)
    laid = {name: on_map(audio_io.load(next(stems.glob(f"{file}.*")), rate), source_map, rate)
            for name, file in (("drums", "drums"), ("bass", "bass"), ("other", "melody"))}
    song = SimpleNamespace(report={"source_map": source_map}, stems=laid, rate=rate, bpm=bpm, beat0=int(round(source_map[0][0] * rate)))
    old = next((c for c in report.get("checks", []) if c["name"] == "song_drift"), None)
    new = groove_build.song_drift(song, record=record)
    was = "no line" if old is None else told(old["passed"], old["judged"], old["value"], old.get("limit"))
    return f"verdict | build {was} | now {told(new.passed, new.judged, new.value, new.limit)} | {new.why}"


def first_tempo_ends(source_map, bpm: float) -> float | None:
    """The second of the song where its bars stop being ``bpm``'s; None where they never do."""
    song = np.asarray(source_map, float)[:, 0]
    off = np.flatnonzero(np.abs(np.diff(song) / (4 * 60.0 / bpm) - 1) > 0.005)
    return float(song[off[0]]) if len(off) else None


def main(folder: Path, stems: Path | None = None) -> None:
    report = json.loads(next(folder.glob("*_qa.json")).read_text())
    recorded = {c["name"]: c["value"] for c in report.get("checks", [])}
    anchors = report.get("tempo_grid", {}).get("anchors", [])
    two = len(anchors) > 1
    rate, bpm = audio_io.SAMPLE_RATE, float(anchors[0]["bpm"] if two else report["bpm"])
    finished = next(folder.glob("*.mp3"))
    if two:
        finished = audio_io.load(finished, rate)[: int(float(anchors[1]["at_s"]) * rate)]
    line, value = stretches(finished, bpm=bpm, beat1_s=float(report["beat1_s"]), intro_bars=int(report["intro_bars"]), rate=rate)
    part = " (first tempo only)" if two else ""
    print(f"grid_drift{part} | here {value} | qa {recorded.get('grid_drift')} | {line}")
    source_map = (report.get("one_tempo") or {}).get("source_map")
    if stems is None or not source_map:
        print("song_drift | not read: " + ("no parts given" if stems is None else "the qa file holds no map"))
        return
    drums = on_map(audio_io.load(next(stems.glob("drums.*")), rate), source_map, rate)
    if two and (end := first_tempo_ends(source_map, bpm)) is not None:
        drums = drums[: int(end * rate)]
    beat1 = float(source_map[0][0])
    line, value = stretches(drums, bpm=bpm, beat1_s=beat1, intro_bars=0, drums=drums, rate=rate)
    print(f"song_drift{part} | here {value} | qa {recorded.get('song_drift')} | {line}")
    print("verdict | two tempos: the new rules do not apply" if two else verdict(report, stems, bpm, rate))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]) if len(sys.argv) > 2 else None)
