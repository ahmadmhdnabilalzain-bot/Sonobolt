"""The booth's independent check (``djai.lean.booth.check``, DJAI-556) on the planted-fault set.

    PYTHONPATH=src python -m tools.dj_ear.booth_run --voice V.parquet --truth DIR/truth.json --out DIR/booth.json

The checker compares two decks, so every file, faulty or clean, is declared as two: deck 1 plays it all with its four
channels, deck 2 is declared over the whole song (so the plan does not say where the fault is) and holds the added layer,
silent unless the file has a second bass line or a second chord. The channels are the exact layers, not a separator's
output: the best case for the checker. ``word_cut`` only looks where a deck leaves, and the planted cut is in the middle
of a song, so it is reported twice: as planted, and with a deck exit declared where the cut phrase ends (the fault's
place given to the checker, a best case that says nothing about finding it).

Every check runs on each file as it is (the two work-arounds of the first run went with the checker's fix).

The checker's thresholds of 27 December 2026 were set on the odd-numbered files of seed 537, so that set no longer tests
it; ``build --seed`` makes a fresh one that nobody has tuned on.
"""
from __future__ import annotations

import argparse
import collections
import json
import subprocess
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from djai.lean.booth import check

from . import build, planted
from .planted import RATE


def plan_and_channels(spec: planted.Spec, got: dict, gain: float) -> tuple[dict, dict]:
    """What an engine that meant to play this file would declare: the nominal grid, two decks, their channels."""
    n = len(got["layers"]["drums"])
    bar = got["bar_s"] * RATE
    bars = [int(round(planted.LEAD_S * RATE + i * bar)) for i in range(spec.intro_bars + planted.BODY_BARS + 1)]
    bars = [b for b in bars if b <= n]
    last = len(bars)
    silent = np.zeros(n, np.float32)
    part = {k: v * gain for k, v in got["layers"].items()}
    extra_bass = part["extra"] if spec.fault == "double_bass" else silent
    extra_chord = part["extra"] if spec.fault == "key_clash" else silent
    channels = {"1.vocals": part["voice"], "1.bass": part["bass"], "1.drums": part["drums"], "1.other": part["chords"],
                "2.vocals": silent, "2.bass": extra_bass, "2.drums": silent, "2.other": extra_chord}
    pattern = [1, 0, 0, 0] * 4
    plan = {"bars": bars, "bpm": [spec.bpm] * (last - 1), "joins": [],
            "decks": [{"song": "a", "from_bar": 1, "to_bar": last, "channel": 1, "pattern": pattern},
                      {"song": "b", "from_bar": spec.intro_bars + 1, "to_bar": last, "channel": 2}]}
    return plan, channels


def run_one(spec: planted.Spec, got: dict, gain: float, exit_s: float | None = None,
            own: np.ndarray | None = None) -> list[str]:
    """``own``: the song's voice laid dry where deck 1 plays it, for the checker's ``own_voice``."""
    plan, channels = plan_and_channels(spec, got, gain)
    if own is not None:
        plan["own_voice"] = {"1": own, "2": np.zeros(len(own), np.float32)}
    if exit_s is not None:
        plan["decks"][0]["to_bar"] = float(np.interp(exit_s * RATE, plan["bars"], np.arange(1, len(plan["bars"]) + 1)))
    x = build.master(planted.mix(got), gain)[0]
    checks = check.check_mix(x, RATE, plan, channels)
    if exit_s is not None:
        return ["word_cut"] if any(c.name == "word_cut" and c.judged and not c.passed for c in checks) else []
    return sorted(c.name for c in checks if c.judged and not c.passed)


HELD_STRETCH, HELD_SHIFT_S = 0.06, 0.020     # chosen here: the booth's own numbers for a play are not fixed ones


def held(voice: np.ndarray, seed: int) -> np.ndarray:
    """The dry voice as a booth would hold it: stretched by up to ``HELD_STRETCH`` with Rubber Band and back to the same
    length (so it carries the stretcher's marks), then off by up to ``HELD_SHIFT_S``."""
    rng = np.random.default_rng(seed)
    ratio = 1.0 + rng.choice((-1, 1)) * rng.uniform(0.02, HELD_STRETCH)
    done = subprocess.run(["ffmpeg", "-v", "error", "-f", "f32le", "-ac", "1", "-ar", str(RATE), "-i", "-", "-af",
                           f"rubberband=tempo={ratio:.5f},rubberband=tempo={1 / ratio:.5f}", "-f", "f32le", "-"],
                          input=voice.astype(np.float32).tobytes(), capture_output=True, check=True)
    out = np.frombuffer(done.stdout, np.float32)[:len(voice)]
    out = np.pad(out, (0, len(voice) - len(out)))
    shift = int(rng.uniform(-HELD_SHIFT_S, HELD_SHIFT_S) * RATE)
    return np.roll(out, shift).astype(np.float32)


def one(job) -> dict:
    row, voice = job
    spec = planted.Spec(*(row[k] for k in ("name", "seed", "fault", "strength", "bpm", "intro_bars")))
    got, twin = planted.render(spec, voice), planted.render(spec, voice, faulty=False)
    gain = build.master(planted.mix(got))[1]
    out = {"name": spec.name, "fault": spec.fault, "strength": spec.strength, "fails": run_one(spec, got, gain)}
    if spec.fault:
        out["twin_fails"] = run_one(spec, twin, gain)
    # the twin's voice is the song's own only where the twin lies at the same times (not off beat or wrong bar)
    source = twin if spec.fault == "cut_word" else got
    out["fails_own"] = run_one(spec, got, gain, own=source["layers"]["voice"] * gain)
    if spec.fault:
        out["twin_fails_own"] = run_one(spec, twin, gain, own=twin["layers"]["voice"] * gain)
    out["fails_held"] = run_one(spec, got, gain, own=held(source["layers"]["voice"] * gain, spec.seed))
    if spec.fault:
        out["twin_fails_held"] = run_one(spec, twin, gain, own=held(twin["layers"]["voice"] * gain, spec.seed))
    if spec.fault == "cut_word":
        ends = [r["phrase"][0] + r["phrase"][1] for r in (got, twin)]
        out["at_exit"] = run_one(spec, got, gain, ends[0])
        out["at_exit_twin"] = run_one(spec, twin, gain, ends[1])
    return out


def main() -> None:
    parser = argparse.ArgumentParser(prog="dj_ear.booth_run")
    for name in ("voice", "truth", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    voice = build.load_voice(args.voice)
    truth = json.loads(args.truth.read_text())
    with ProcessPoolExecutor(4) as pool:
        rows = list(pool.map(one, [(r, voice) for r in truth]))
    cells: dict = collections.defaultdict(collections.Counter)
    left = []
    for r, t in zip(rows, truth):
        if not r["fault"]:
            continue
        new = set(r["fails"]) - set(r["twin_fails"])
        cell = cells[f"{r['fault']} {r['strength']}"]
        cell["files"] += 1
        cell["booth"] += bool(new)
        cell.update({f"by {n}": 1 for n in new})
        cell["at_exit"] += bool(set(r.get("at_exit", ())) - set(r.get("at_exit_twin", ())))
        if not new and not set(t["fails"]) - set(t["twin_fails"]):
            left.append(r["name"])
    clean = [r for r in rows if not r["fault"]]
    cut: dict = {}
    for way, fails, twins in (("as_before", "fails", "twin_fails"), ("own_voice", "fails_own", "twin_fails_own"),
                             ("own_voice_held", "fails_held", "twin_fails_held")):
        by = {s: sum("word_cut" in set(r[fails]) - set(r[twins]) for r in rows
                     if r["fault"] == "cut_word" and r["strength"] == s) for s in planted.STRENGTHS}
        cut[way] = by | {"clean_flagged": sum(bool(r[fails]) for r in clean), "clean": len(clean),
                         "word_cut_on_files_without_one": sum("word_cut" in r[fails] for r in rows if r["fault"] != "cut_word")}
    result = {"cut_word": cut, "cells": {k: dict(v) for k, v in sorted(cells.items())}, "found_by_no_check": len(left),
              "clean": {"files": len(clean), "false_alarms": sum(bool(r["fails"]) for r in clean),
                        "by": dict(collections.Counter(n for r in clean for n in r["fails"]))}}
    args.out.write_text(json.dumps(result | {"left": left, "rows": rows}, indent=1))
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
