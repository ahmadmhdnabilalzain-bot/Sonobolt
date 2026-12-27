"""A finished groove file against ONE straight grid, by a beat tracker the builder's own grid check does not use (DJAI-523).

    PYTHONPATH=src python tools/qa/grid_proof.py BUILD_DIR [BUILD_DIR ...] [--originals DIR]

``BUILD_DIR`` holds the MP3 and ``<NN>_qa.json`` of ``groove_build.build_song``. The grid is what a DJ program would draw
from the file's facts: beat 1 at ``beat1_s``, one beat every 60 / bpm. beat_this hears every beat of the whole file; reported
are the share of beats within 35 ms of a line, the median offset per sixth of the file (drift shows as a slope), and the bar
starts that do not fall on a "1" with their places. One line per file, numbers only, no titles. ``--originals`` reads
``DIR/<NN>.mp3`` too, on the whole-number grid that fits it best.

Limits: beat_this answers in steps of 20 ms, so single beats scatter by about 10 ms and only medians are finer. It also helped
to build the file (as the first reading of the song), so it is another method than ``grid_view``, not another witness of the
song. A tracker can miss a "1" in a break: read the places. This is not rekordbox, which was not run.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

NEAR_MS, SIXTHS = 35.0, 6
MIN_NEAR, MAX_SPREAD_MS, MAX_OFFSET_MS = 0.97, 15.0, 15.0     # judgement, set on two songs and synthetic beats


def against_grid(beats, downbeats, bpm: float, beat1_s: float) -> dict:
    """Offsets of heard ``beats`` from the grid, in ms, and the ``downbeats`` that are not on a bar line."""
    beats, downbeats, per = np.asarray(beats, float), np.asarray(downbeats, float), 60.0 / bpm
    place = (beats - beat1_s) / per
    off = (place - np.round(place)) * per * 1000
    parts = [float(np.median(x)) for x in np.array_split(off, SIXTHS)]
    bars = np.round((downbeats - beat1_s) / per).astype(int)
    wrong = [(int(b // 4) + 1, int(b % 4) + 1) for b in bars if b % 4]
    near = float(np.mean(np.abs(off) <= NEAR_MS))
    spread, centre = max(parts) - min(parts), float(np.median(off))
    return {"beats": len(beats), "near": near, "offset_ms": centre, "parts_ms": parts, "spread_ms": spread,
            "bars_on_1": 1 - len(wrong) / max(len(bars), 1), "wrong_bars": wrong,
            "ok": near >= MIN_NEAR and spread <= MAX_SPREAD_MS and abs(centre) <= MAX_OFFSET_MS}


def best_grid(beats) -> tuple[float, float]:
    """``(bpm, beat1_s)`` of the whole-number tempo the beats fit best."""
    beats = np.asarray(beats, float)
    near = 60 / np.median(np.diff(beats))
    turn = lambda t: np.mean(np.exp(2j * np.pi * beats * t / 60))
    bpm = max(range(int(near * .93), int(near * 1.07) + 2), key=lambda t: abs(turn(t)))
    return float(bpm), float(np.angle(turn(bpm)) / (2 * np.pi) * 60 / bpm)


def line(name: str, bpm: float, m: dict) -> str:
    return (f"{name} {'GRID OK' if m['ok'] else 'GRID OFF'} {bpm:g} BPM, {m['beats']} beats, {m['near']:.1%} within {NEAR_MS:g} ms, "
            f"offset {m['offset_ms']:+.1f} ms, per sixth {[round(p, 1) for p in m['parts_ms']]}, bars on 1 {m['bars_on_1']:.0%}"
            + (f", others (bar, beat) {m['wrong_bars'][:12]}" if m["wrong_bars"] else ""))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("builds", nargs="+", type=Path)
    ap.add_argument("--originals", type=Path)
    args = ap.parse_args()
    from beat_this.inference import File2Beats      # deferred: torch
    hear = File2Beats(checkpoint_path="final0", device="cpu", dbn=False)
    for d in args.builds:
        rep = json.loads(next(d.glob("*_qa.json")).read_text(encoding="utf-8"))
        name = d.name
        if rep["status"] == "refused":
            print(name, "REFUSED", rep["reason"])
            continue
        m = against_grid(*hear(str(next(d.glob("*.mp3")))), rep["bpm"], rep["beat1_s"])
        failed = [c["name"] for c in rep["checks"] if not c.get("passed")]
        print(line(name, rep["bpm"], m) + f" | failed checks {failed}", flush=True)
        if args.originals:
            beats, downs = hear(str(args.originals / f"{name}.mp3"))
            bpm, first = best_grid(beats)
            o = against_grid(beats, downs, bpm, first)
            print(f"   original: {bpm:g} BPM, {o['near']:.1%} within {NEAR_MS:g} ms, per sixth {[round(p, 1) for p in o['parts_ms']]}", flush=True)


if __name__ == "__main__":
    main()
