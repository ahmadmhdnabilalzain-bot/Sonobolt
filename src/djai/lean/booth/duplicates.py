"""The same recording under two numbers, when the files are not the same bytes (SONOBOLT-VS-PRO: duplicate files).

Method: each song is read as how loud 32 bands of its spectrum are, ten times a second; two songs are compared by the
correlation of how those change, at the best shift of one against the other (a longer lead-in, a cut start). ``SAME`` and
more is the same recording: another file format, another level, a cut or padded end.

Limits: a re-master with another arrangement, a live take, a cover or a remix is another song here. A copy played faster or
slower by more than ``STRETCH`` is missed. The threshold rests on few cases: 66 pairs of different real songs read 0.11 at
most and six re-encoded, quieter, cut copies 0.995 and more; two made songs on one identical beat read 0.89, so two real
songs on one drum loop may come near it. A pair it names is for a human to decide on, and nothing is removed.

    python -m djai.lean.booth.duplicates SONGS
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from scipy.signal import correlate, resample

from .song import load

FPS, BANDS, LOW_HZ, HIGH_HZ = 10, 32, 60.0, 8000.0
SAME, STRETCH = 0.93, 0.03
RANGE_DB = 45.0             # quieter than the loud bands by more than this reads as silent
LEAST_S = 30.0              # this much of both must lie over one another
KEPT = "fingerprint.npy"


def bands(x: np.ndarray, rate: int) -> np.ndarray:
    """``(frames, BANDS)`` in dB of mono ``x``, ``FPS`` frames a second."""
    hop, size = rate // FPS, 4096
    edges = np.searchsorted(np.fft.rfftfreq(size, 1 / rate), np.geomspace(LOW_HZ, HIGH_HZ, BANDS + 1))
    edges = np.maximum.accumulate(np.maximum(edges, np.arange(len(edges)) + 1))
    window, out = np.hanning(size), []
    for a in range(0, max(len(x) - size, 0) + 1, hop):
        piece = x[a:a + size]
        power = np.abs(np.fft.rfft(piece * window[:len(piece)], size)) ** 2
        out.append([power[i:j].mean() for i, j in zip(edges[:-1], edges[1:])])
    db = 10 * np.log10(np.asarray(out) + 1e-9)
    return np.maximum(db, np.percentile(db, 99) - RANGE_DB).astype(np.float32)        # noise under the music is not it


def fingerprint(folder: str | Path) -> np.ndarray:
    """``bands`` of a song folder's mix, kept in the folder until its audio changes."""
    folder = Path(folder)
    kept, mix = folder / KEPT, folder / "mix.npy"
    if kept.is_file() and kept.stat().st_mtime_ns >= mix.stat().st_mtime_ns:
        return np.load(kept)
    song = load(folder)
    out = bands(song.read("mix", 0, len(song.audio["mix"])).mean(axis=1), song.rate)
    np.save(kept, out)
    return out


def alike(a: np.ndarray, b: np.ndarray) -> float:
    """-1 to 1: how alike the changes of two fingerprints are at the best shift; 0 when too short to tell."""
    a, b = (np.diff(x, axis=0) for x in (a, b))
    least = min(int(LEAST_S * FPS), len(a), len(b))
    if least < 5 * FPS:
        return 0.0
    ones = np.ones(len(a)), np.ones(len(b))
    both = sum(correlate(a[:, k], b[:, k], method="fft") for k in range(a.shape[1]))
    power_a = correlate((a ** 2).sum(axis=1), ones[1], method="fft")
    power_b = correlate(ones[0], (b ** 2).sum(axis=1), method="fft")
    overlap = np.rint(correlate(*ones, method="fft"))
    score = both / np.sqrt(np.maximum(power_a * power_b, 1e-9))
    return float(np.clip(score[overlap >= least].max(initial=0.0), -1.0, 1.0))


def _bpm(folder: Path) -> float:
    return float(json.loads((folder / "song.json").read_text(encoding="utf-8"))["bpm"])


def pairs(songs_dir: str | Path, only: str | None = None) -> list[tuple[str, str, float]]:
    """``[(song, song, score)]`` of the same recording, the surest first; ``only``: the pairs of that song."""
    folders = sorted(p.parent for p in Path(songs_dir).glob("*/song.json") if (p.parent / "mix.npy").is_file()
                     and not (p.parent / "made.json").is_file() and (p.parent / "instrumental.npy").is_file())
    prints = {f.name: (fingerprint(f), _bpm(f)) for f in folders}
    out = []
    names = sorted(prints)
    for i, x in enumerate(names):
        for y in names[i + 1:]:
            if only and only not in (x, y):
                continue
            (a, bpm_a), (b, bpm_b) = prints[x], prints[y]
            ratio = bpm_b / bpm_a                   # the same recording put on another whole tempo
            if 1e-3 < abs(ratio - 1) <= STRETCH:
                b = resample(b, int(round(len(b) * ratio)), axis=0)
            if (score := alike(a, b)) >= SAME:
                out.append((x, y, round(score, 3)))
    return sorted(out, key=lambda p: -p[2])


def main(argv=None) -> None:
    import argparse
    import sys

    ap = argparse.ArgumentParser(prog="djai.lean.booth.duplicates")
    ap.add_argument("songs")
    found = pairs(ap.parse_args(argv).songs)
    for a, b, score in found:
        sys.stdout.write(f"{a} and {b} are the same recording ({score:g})\n")
    sys.stdout.write(f"{len(found)} pairs\n")


if __name__ == "__main__":
    main()
