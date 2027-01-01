"""How full the room just before each kick is (DJAI-713): the gate's attack, and what that reading leaves out.

    python -m djai.lean.producer.devices_room FILE [FILE ...] [--bpm B] [--json OUT]

The gate's attack is the level of 10 ms from a kick over the 10 ms before it, so a large figure can be a hard kick or an
empty place before it. This reads the place: the level of the ``BEFORE_S`` before each kick of a drop against the drop's
own average, under 120 Hz, from 120 to 2000 Hz and over 2000 Hz, with the drop's loudness and peak over average. The drops
and the kicks are the gate's. Files are numbered in the output, not named.

Limits: 100 ms is most of a sixteenth at 125 bpm and holds the tail of whatever came before; the bands are split without
phase shift; recordings that were released are compressed files. Numbers, not listening.
"""
from __future__ import annotations

import argparse
import json

import numpy as np
from scipy.signal import butter, sosfiltfilt

from .devices_master import attack_db

RATE = 44100
BEFORE_S = 0.1
BANDS = (("under_120", 0, 120), ("120_to_2000", 120, 2000), ("over_2000", 2000, 0), ("all", 0, 0))


def _band(x: np.ndarray, low: float, high: float, rate: int) -> np.ndarray:
    if not low and not high:
        return x
    kind, edge = ("lowpass", high) if not low else ("highpass", low) if not high else ("bandpass", (low, high))
    return sosfiltfilt(butter(4, edge, kind, fs=rate, output="sos"), x)


def before_kicks(x: np.ndarray, spans: list, kicks: np.ndarray, rate: int = RATE) -> dict:
    """``x``: (frames, 2). ``spans``: ``(first frame, frame after)`` of every drop. ``kicks``: the frames the kicks start.
    Per band, dB of the ``BEFORE_S`` before the kicks against the drops' own average in that band (0: as full as usual,
    far under 0: a hole before the kick); and the gate's attack there."""
    mono = np.asarray(x, np.float64).mean(axis=1)
    long = int(BEFORE_S * rate)
    inside = np.zeros(len(mono), bool)
    for a, b in spans:
        inside[max(a, 0):b] = True
    at = np.array([k for k in np.asarray(kicks, int) if long <= k < len(mono) and inside[k] and inside[k - long]], int)
    if not len(at):
        raise ValueError("no kick lies inside a drop")
    got = {"kicks": int(len(at)), "attack_db": round(attack_db(np.asarray(x, np.float64), at, rate), 2)}
    for name, low, high in BANDS:
        power = np.square(_band(mono, low, high, rate))
        before = np.mean([power[k - long:k].mean() for k in at])
        got[name] = round(float(10 * np.log10(before / (power[inside].mean() + 1e-20) + 1e-12)), 2)
    drops = np.asarray(x, np.float64)[inside]
    got["peak_over_average_db"] = round(float(20 * np.log10(np.abs(drops).max() / np.sqrt(np.mean(drops ** 2)))), 2)
    return got


def read_file(path: str, bpm: float | None = None) -> dict:
    """``before_kicks`` of a finished recording, with the drops and kicks the gate finds, and the loudest 8 bars in LUFS."""
    from . import gate

    song = gate.Song(gate.read(path), bpm, None, path)
    drops = song.drops(None)
    if not drops:
        raise ValueError("the gate finds no drop")
    spans = [(song.span(a, b).start, song.span(a, b).stop) for a, b in drops]
    got = before_kicks(song.x, spans, (song.kicks * RATE).astype(int))
    got["lufs"] = round(float(max(song.loud(k, k + 8) for k in range(max(song.bars - 7, 1)))), 2)
    return {"bpm": round(song.bpm, 1), "drops": len(drops), **got}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("files", nargs="+")
    ap.add_argument("--bpm", type=float, help="the tempo, for all the files; without it the beats are found")
    ap.add_argument("--json", help="write the rows here as well")
    args = ap.parse_args(argv)
    rows = []
    for number, path in enumerate(args.files, 1):
        try:
            row = {"file": number, **read_file(path, args.bpm)}
        except (ValueError, OSError, RuntimeError) as e:
            row = {"file": number, "not_read": type(e).__name__}
        rows.append(row)
        print(json.dumps(row), flush=True)
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(rows, f, indent=1)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
