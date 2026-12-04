#!/usr/bin/env python3
"""Genre measurement on open data and synthetic drums (PR-7). Rhythm and tempo only: no Cnn14 here.

Two sources, both weak tests (said again in docs/analysis/measurements/genre.md):

* ``groove``: Groove MIDI v1.0.0 (CC BY 4.0, magenta). Human drummer performances with a style label. The
  MIDI is rendered with a toy synth (sine kick, noise snare, noise hats), so only the rhythm is tested, on
  drums alone, not on a mix. The split is the dataset's own: train + validation tune, test is held out.
* ``synth``: bars built from each family's own rhythm template with jittered timing, ghost notes, level
  changes and tempo. It tests that the matcher separates the templates, including dnb and dubstep.
  Truth is by construction, so a high score proves little.

Usage: python tools/analysis/genre_eval.py --groove DIR [--json OUT]   (DIR holds groove/info.csv and the .mid files)
"""
from __future__ import annotations

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from djai.lean import genre

RATE = 22050
# Groove style -> the families whose label we accept. Styles with no family in the table are skipped,
# never forced. A wide accepted set makes the test easier, so the sets are kept narrow.
STYLE_FAMILIES = {
    "hiphop": {"hip_hop", "trap"}, "rock": {"rock", "metal"}, "punk": {"rock", "metal"},
    "latin": {"latin"}, "afrocuban": {"latin"}, "afrobeat": {"afrobeats"}, "highlife": {"afrobeats"},
    "dance": {"house", "techno", "edm"}, "pop": {"pop"}, "soul": {"rnb"},
}
KICK, SNARE, HAT = {35, 36}, {37, 38, 39, 40}, {42, 44, 46, 49, 51, 52, 53, 55, 57, 59}


def _hit(band: str, rng) -> np.ndarray:
    if band == "low":
        n = int(0.18 * RATE)
        t = np.arange(n) / RATE
        return np.sin(2 * np.pi * 60 * t) * np.exp(-t * 18)
    n = int(0.09 * RATE)
    t = np.arange(n) / RATE
    if band == "mid":
        return np.sin(2 * np.pi * 700 * t) * np.exp(-t * 40) + 0.3 * rng.standard_normal(n) * np.exp(-t * 40)
    return 0.4 * np.diff(rng.standard_normal(n + 1)) * np.exp(-t * 90)


def render(events: list[tuple[float, str, float]], seconds: float, seed: int = 0) -> np.ndarray:
    """``(time_s, band, level)`` hits into a drum-only waveform."""
    rng = np.random.default_rng(seed)
    y = np.zeros(int(seconds * RATE) + RATE)
    for t, band, level in events:
        h = _hit(band, rng) * level
        a = max(0, int(t * RATE))
        y[a:a + len(h)] += h[:len(y) - a]
    return y / max(float(np.abs(y).max()), 1e-9)


def midi_events(path: Path) -> tuple[list[tuple[float, str, float]], float]:
    """Drum hits and the length in seconds."""
    import mido
    mid = mido.MidiFile(str(path))
    tempo = 500000
    for msg in mido.merge_tracks(mid.tracks):
        if msg.type == "set_tempo":
            tempo = msg.tempo
            break
    events, t = [], 0.0
    for msg in mido.merge_tracks(mid.tracks):
        t += mido.tick2second(msg.time, mid.ticks_per_beat, tempo)
        if msg.type == "set_tempo":
            tempo = msg.tempo
        if msg.type == "note_on" and msg.velocity > 0:
            band = "low" if msg.note in KICK else "mid" if msg.note in SNARE else "high" if msg.note in HAT else None
            if band:
                events.append((t, band, msg.velocity / 127.0))
    return events, t


def features_of(y: np.ndarray, bpm: float, seconds: float) -> dict:
    bar = 240.0 / bpm
    downbeats = np.arange(0.0, seconds - bar * 0.5, bar)
    f = genre.rhythm_features(y, RATE, downbeats)
    f["bpm"] = round(float(bpm), 2)
    f["language"] = None
    return f


def run_groove(root: Path, table: dict | None = None) -> dict:
    rows = list(csv.DictReader((root / "info.csv").open()))
    out = {"tune": [], "heldout": []}
    for r in rows:
        fams = STYLE_FAMILIES.get(r["style"].split("/")[0])
        if not fams or r["time_signature"] != "4-4" or r["beat_type"] != "beat":
            continue
        events, length = midi_events(root / r["midi_filename"])
        if length < 8 or len(events) < 16:
            continue
        bpm = float(r["bpm"])
        y = render(events, length)
        f = features_of(y, bpm, length)
        got = genre.classify(f, None, table)
        ranked = sorted(got["scores"], key=got["scores"].get, reverse=True)
        out["heldout" if r["split"] == "test" else "tune"].append(
            {"style": r["style"].split("/")[0], "accept": sorted(fams), "top": ranked[0], "top3": ranked[:3],
             "pattern": got["rhythm"]["pattern"], "margin": got["margin"], "level": got["certainty"]["level"],
             "bpm": bpm})
    return out


def summarize(rows: list[dict]) -> dict:
    n = len(rows)
    if not n:
        return {"n": 0}
    top1 = sum(r["top"] in r["accept"] for r in rows)
    top3 = sum(bool(set(r["top3"]) & set(r["accept"])) for r in rows)
    per = defaultdict(lambda: [0, 0, 0])
    for r in rows:
        p = per[r["style"]]
        p[0] += 1
        p[1] += r["top"] in r["accept"]
        p[2] += bool(set(r["top3"]) & set(r["accept"]))
    conf = Counter((r["style"], r["top"]) for r in rows)
    by_level = {}
    for lv in ("clear", "likely", "unsure"):
        sel = [r for r in rows if r["level"] == lv]
        by_level[lv] = {"n": len(sel), "top1_right": sum(r["top"] in r["accept"] for r in sel)}
    return {"n": n, "top1": round(top1 / n, 3), "top3": round(top3 / n, 3), "by_certainty": by_level,
            "per_style": {k: {"n": v[0], "top1": round(v[1] / v[0], 3), "top3": round(v[2] / v[0], 3)}
                          for k, v in sorted(per.items())},
            "confusion": {f"{a}->{b}": c for (a, b), c in sorted(conf.items(), key=lambda kv: -kv[1])}}


# ---- synthetic family renders -------------------------------------------------------------------------------

SYNTH = {  # family -> (template, bpm range)  : template names are rows of genre_rules.json "rhythms"
    "house": ("four_on_floor", (120, 130)), "techno": ("four_on_floor", (130, 148)),
    "hip_hop": ("backbeat", (80, 100)), "pop": ("backbeat", (95, 125)), "rock": ("backbeat", (100, 170)),
    "trap": ("half_time_trap", (136, 160)), "dubstep": ("half_time_dubstep", (138, 146)),
    "dnb": ("breakbeat_dnb", (168, 176)), "reggaeton": ("dembow", (90, 100)), "arabic": ("maqsoum", (90, 110)),
    "afrobeats": ("afro_tresillo", (100, 112)), "amapiano": ("amapiano_log", (108, 116)),
}


def synth_song(family: str, seed: int, bars: int = 16) -> tuple[np.ndarray, float, float]:
    """One drum-only song for ``family``: its template with timing jitter, dropped and ghost notes, level changes."""
    rng = np.random.default_rng(seed)
    name, (lo, hi) = SYNTH[family]
    row = genre.rules()["rhythms"][name]
    bpm = float(rng.uniform(lo, hi))
    bar = 240.0 / bpm
    level = {"x": 1.0, "o": 0.5, ".": 0.0}
    ev = []
    for b in range(bars):
        for band in genre.BANDS_HZ:
            for i, c in enumerate(row[band]):
                lv = level[c]
                if lv and rng.random() < 0.06:
                    continue                                   # a missed hit
                if not lv and band != "high" and rng.random() < 0.04:
                    lv = 0.25                                  # a ghost note
                if lv:
                    ev.append(((b + i / 16) * bar + rng.normal(0, 0.008), band, lv * rng.uniform(0.7, 1.0)))
    length = (bars + 1) * bar
    return render(ev, length, seed), bpm, length


def run_synth(n_per_family: int = 12, table: dict | None = None) -> list[dict]:
    rows = []
    for fam in SYNTH:
        for k in range(n_per_family):
            y, bpm, length = synth_song(fam, 1000 + k)
            got = genre.classify(features_of(y, bpm, length), None, table)
            ranked = sorted(got["scores"], key=got["scores"].get, reverse=True)
            rows.append({"style": fam, "accept": [fam], "top": ranked[0], "top3": ranked[:3],
                         "pattern": got["rhythm"]["pattern"], "margin": got["margin"], "level": got["certainty"]["level"],
                         "bpm": bpm})
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--groove", type=Path, help="folder with info.csv and the MIDI files (Groove MIDI only zip)")
    ap.add_argument("--json", type=Path)
    a = ap.parse_args()
    result = {"synth": summarize(run_synth())}
    if a.groove:
        g = run_groove(a.groove)
        result["groove_tune"], result["groove_heldout"] = summarize(g["tune"]), summarize(g["heldout"])
    text = json.dumps(result, indent=1)
    print(text)
    if a.json:
        a.json.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
