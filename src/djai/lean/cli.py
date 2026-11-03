"""``python -m djai.lean.cli mix SONG1 SONG2 SONG3 --work DIR --out DIR``

Analyzes each song (cached), prepares 8-bar intros, switches after each 2nd
chorus and renders WAV + MP3 with a JSON report.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from . import SAMPLE_RATE
from .analyze import analyze, grid_of, load_stems
from .audio_io import integrated_lufs, load, save_wav, write_json
from .intro import prepare_track, source_bar_to_prepared
from .mix import Deck, add_outro, plan, render
from .sections import sustain_exit


def _vocal_active_db(vocals: np.ndarray, rate: int) -> float:
    """Same activity rule as the mix report: 50 ms RMS, p95 - 15 dB, >= -45 dBFS."""
    win = int(0.05 * rate)
    m = vocals.mean(axis=1).astype(np.float64)
    n = len(m) // win
    db = 10 * np.log10(np.mean(m[:n * win].reshape(n, win) ** 2, axis=1) + 1e-12)
    return float(max(np.percentile(db, 95) - 15, -45))


def build_deck(path: Path, work: Path, *, last: bool, rate: int = SAMPLE_RATE,
               save_prepared: Path | None = None) -> tuple[Deck, dict]:
    rec = analyze(path, work)
    grid = grid_of(rec)
    mix = load(path)
    stems = load_stems({k: Path(v) for k, v in rec["stems"]["paths"].items()}, len(mix))
    cue = rec["first_vocal_bar"]
    pcm, tl = prepare_track(mix, stems, grid, cue, rate, donor_phase_bar=cue)
    bars = list(tl["bar_frames"])
    bar_len = int(round(grid.bar_period * rate))
    if bars[-1] + bar_len <= len(pcm["mix"]):
        bars.append(bars[-1] + bar_len)
    if last and bars[-1] < len(pcm["mix"]):
        bars.append(len(pcm["mix"]))      # keep the song's real ending (partial bar)
    occ = rec["chorus"]["occurrences"]
    deck = Deck(name=path.stem, mix=pcm["mix"], vocals=pcm["vocals"], bar_frames=bars,
                bpm=float(grid.bpm), beats_per_bar=grid.beats_per_bar,
                info={"pickup_frames": tl["pickup_frames"], "cue_bar": cue,
                      "donor_bar": tl["donor"]["bar"], "donor_metrics": tl["donor"]["metrics"],
                      "choruses": occ, "first_vocal_s": float(grid.bars[cue])})
    if not last:
        if not occ:
            raise ValueError(f"{path.name}: no chorus detected; cannot choose an exit")
        which = 2 if len(occ) >= 2 else 1     # fallback: exit after the only chorus found
        exit_src, sus = sustain_exit(stems["vocals"], grid.bars, occ[which - 1]["end_bar"], rate,
                                     _vocal_active_db(stems["vocals"], rate))
        deck.exit_bar = source_bar_to_prepared(tl, exit_src)
        deck.info["exit"] = {"after_chorus": which, "source_bar": exit_src,
                             "source_s": float(grid.bars[exit_src]), "sustain": sus}
    elif len(occ) >= 3 and occ[2]["end_bar"] + 1 < len(grid.bars):
        add_outro(deck, tl, occ[2]["end_bar"], rate)
        deck.info["exit"] = {"after_chorus": 3, "source_bar": occ[2]["end_bar"],
                             "source_s": float(grid.bars[occ[2]["end_bar"]])}
    if save_prepared is not None:
        save_wav(save_prepared, deck.mix, rate)
    return deck, rec


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="djai.lean")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("analyze")
    a.add_argument("songs", nargs="+", type=Path)
    a.add_argument("--work", type=Path, required=True)
    m = sub.add_parser("mix")
    m.add_argument("songs", nargs="+", type=Path)
    m.add_argument("--work", type=Path, required=True)
    m.add_argument("--out", type=Path, required=True)
    m.add_argument("--overlap", type=int, default=8, choices=range(4, 9))
    m.add_argument("--ceiling", type=float, default=-3.0)
    args = ap.parse_args(argv)
    if args.cmd == "analyze":
        for s in args.songs:
            r = analyze(s, args.work / s.stem)
            print(s.name, json.dumps(r["chorus"]["occurrences"]))
        return
    args.out.mkdir(parents=True, exist_ok=True)
    decks, recs = [], []
    for i, s in enumerate(args.songs):
        d, r = build_deck(s, args.work / s.stem, last=i == len(args.songs) - 1,
                          save_prepared=args.out / f"prepared_{i + 1}_{s.stem}.wav")
        decks.append(d)
        recs.append(r)
    # channel trims: match every song to the median integrated loudness (±6 dB cap)
    lufs = [integrated_lufs(s) for s in args.songs]
    target = float(np.median(lufs))
    for d, l in zip(decks, lufs):
        d.trim_db = float(np.clip(target - l, -6.0, 6.0))
        d.info["source_lufs"] = l
        d.info["trim_db"] = d.trim_db
    p = plan(decks, overlap=args.overlap)
    rep = render(decks, p, args.out)
    rep["tracks"] = [{"name": d.name, "bpm": d.bpm, **d.info} for d in decks]
    write_json(args.out / "mix_report.json", rep)
    print(json.dumps({k: rep[k] for k in ("duration_s", "master", "vocal_overlap", "events")},
                     indent=1))


if __name__ == "__main__":
    main()
