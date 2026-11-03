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


MVSEP_ROOT: Path | None = None   # set by --mvsep-root: DIR/<song stem>/{drums,bass,...}.mp3


def _vocal_active_db(vocals: np.ndarray, rate: int) -> float:
    """Same activity rule as the mix report: 50 ms RMS, p95 - 15 dB, >= -45 dBFS."""
    win = int(0.05 * rate)
    m = vocals.mean(axis=1).astype(np.float64)
    n = len(m) // win
    db = 10 * np.log10(np.mean(m[:n * win].reshape(n, win) ** 2, axis=1) + 1e-12)
    return float(max(np.percentile(db, 95) - 15, -45))


def _db(x: np.ndarray) -> float:
    return float(10 * np.log10(np.mean(x.astype(np.float64) ** 2) + 1e-12))


def edit_quality(deck: Deck, tl: dict, stems: dict, grid, rate: int) -> dict:
    """Objective checks on a prepared edit (advisory, not listening acceptance).

    * intro_join_db: level of intro bar 7 (before the final-bar fade) minus the
      first body bar, both without vocals where possible -> big negative = intro
      much quieter than the song it leads into.
    * outro_join_db: first outro bar minus the last body bar before the cut.
    * bed_vocal_bleed_db: vocal-stem level inside the donor bars relative to the
      song's loud vocal level (p95 of 50 ms windows); lower is cleaner.
    """
    bf = deck.bar_frames
    voc = stems["vocals"]
    win = int(0.05 * rate)
    m = voc.mean(axis=1).astype(np.float64)
    n = len(m) // win
    p95 = float(np.percentile(10 * np.log10(np.mean(m[:n * win].reshape(n, win) ** 2, axis=1)
                                            + 1e-12), 95))
    a, b = tl["donor"]["frames"][0], tl["donor"]["frames"][-1]
    q = {"grid_regular": bool(grid.regular), "bpm": float(grid.bpm),
         "intro_join_db": _db(deck.mix[bf[6]:bf[7]]) - _db(deck.mix[bf[8]:bf[9]] - deck.vocals[bf[8]:bf[9]]),
         "bed_vocal_bleed_db": _db(voc[a:b]) - p95,
         "pickup_s": tl["pickup_frames"] / rate}
    o = deck.info.get("outro")
    if o:
        c = o["cut_frame"]
        L = bf[o["cut_prepared_bar"]] - bf[o["cut_prepared_bar"] - 1]
        q["outro_join_db"] = _db(deck.mix[c:c + L]) - _db(
            deck.mix[c - L:c] - deck.vocals[c - L:c])
    return q


def build_deck(path: Path, work: Path, *, last: bool, rate: int = SAMPLE_RATE,
               save_prepared: Path | None = None, outro: bool = True,
               style: str = "chorus") -> tuple[Deck, dict]:
    rec = analyze(path, work, mvsep_dir=(MVSEP_ROOT / path.stem) if MVSEP_ROOT else None)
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
        # DJAI-054: exit exactly at the end of the 16/8-bar chorus; no sustain bar
        exit_src = occ[which - 1]["end_bar"]
        sus = {"policy": "chorus_end_exact"}
        deck.info["tempo_hold_bar"] = source_bar_to_prepared(
            tl, max(cue, occ[which - 1]["start_bar"]))   # midpoint reached at chorus start
        deck.info["exit"] = {"after_chorus": which, "source_bar": exit_src,
                             "source_s": float(grid.bars[exit_src]), "sustain": sus,
                             "style": style}
        if style == "outro":
            # DJ-edit style: chorus 2 -> 8-bar outro; the next intro plays under it
            add_outro(deck, tl, exit_src, rate)
        else:
            deck.exit_bar = source_bar_to_prepared(tl, exit_src)
    elif outro and occ:
        # DJAI-022: outro after chorus 3; fall back to the last detected chorus
        which = 3 if len(occ) >= 3 else len(occ)
        end_src, sus = sustain_exit(stems["vocals"], grid.bars, occ[which - 1]["end_bar"], rate,
                                    _vocal_active_db(stems["vocals"], rate))
        if end_src + 1 < len(grid.bars) and end_src > cue:
            add_outro(deck, tl, end_src, rate)
            deck.info["exit"] = {"after_chorus": which, "source_bar": end_src,
                                 "source_s": float(grid.bars[end_src]), "sustain": sus,
                                 "fallback": which != 3}
    deck.info["quality"] = edit_quality(deck, tl, stems, grid, rate)
    if save_prepared is not None:
        save_wav(save_prepared, deck.mix, rate)
    return deck, rec


def prepare_all(songs: list[Path], work: Path, out: Path) -> list[dict]:
    from .audio_io import encode_mp3, true_peak_dbtp

    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for s in songs:
        row = {"song": s.name}
        try:
            d, rec = build_deck(s, work / s.stem, last=True)
            wav = out / f"{s.stem}_edit.wav"
            # one uniform gain to -3 dBTP per edit (no compression/limiting)
            save_wav(wav, d.mix, SAMPLE_RATE)
            g = -3.0 - true_peak_dbtp(wav)
            save_wav(wav, d.mix * np.float32(10 ** (g / 20)), SAMPLE_RATE)
            encode_mp3(wav, out / f"{s.stem}_edit.mp3")
            wav.unlink()
            row.update(status="ok",
                       first_vocal_s=round(d.info["first_vocal_s"], 2),
                       choruses=[(o["start_bar"], o["end_bar"]) for o in d.info["choruses"]],
                       outro_after_chorus=d.info.get("exit", {}).get("after_chorus"),
                       outro_fallback=d.info.get("exit", {}).get("fallback"),
                       master_gain_db=round(g, 2),
                       **{k: (round(v, 2) if isinstance(v, float) else v)
                          for k, v in d.info["quality"].items()})
        except Exception as exc:          # every refusal stays in the denominator
            row.update(status="refused", reason=f"{type(exc).__name__}: {exc}")
        rows.append(row)
        print(json.dumps(row, ensure_ascii=False), flush=True)
    write_json(out / "prepare_report.json", rows)
    return rows


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="djai.lean")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("analyze")
    a.add_argument("songs", nargs="+", type=Path)
    a.add_argument("--work", type=Path, required=True)
    pr = sub.add_parser("prepare", help="DJ edit per song: 8-bar intro + song + 8-bar outro")
    pr.add_argument("songs", nargs="+", type=Path)
    pr.add_argument("--work", type=Path, required=True)
    pr.add_argument("--out", type=Path, required=True)
    m = sub.add_parser("mix")
    m.add_argument("songs", nargs="+", type=Path)
    m.add_argument("--work", type=Path, required=True)
    m.add_argument("--out", type=Path, required=True)
    m.add_argument("--overlap", type=int, default=8, choices=range(4, 9))
    m.add_argument("--style", choices=("chorus", "outro"), default="chorus",
                   help="chorus: next intro rides under the last bars of chorus 2 (DJAI-003); "
                        "outro: chorus 2 -> 8-bar outro, next intro plays under the outro")
    m.add_argument("--ceiling", type=float, default=-3.0)
    for sp in (a, pr, m):
        sp.add_argument("--mvsep-root", type=Path, default=None,
                        help="use provider stems from DIR/<song stem>/ instead of local HTDemucs")
    args = ap.parse_args(argv)
    global MVSEP_ROOT
    MVSEP_ROOT = args.mvsep_root
    if args.cmd == "analyze":
        for s in args.songs:
            r = analyze(s, args.work / s.stem,
                        mvsep_dir=(args.mvsep_root / s.stem) if args.mvsep_root else None)
            print(s.name, json.dumps(r["chorus"]["occurrences"]))
        return
    if args.cmd == "prepare":
        prepare_all(args.songs, args.work, args.out)
        return
    args.out.mkdir(parents=True, exist_ok=True)
    decks, recs = [], []
    for i, s in enumerate(args.songs):
        d, r = build_deck(s, args.work / s.stem, last=i == len(args.songs) - 1,
                          save_prepared=args.out / f"prepared_{i + 1}_{s.stem}.wav",
                          style=args.style)
        decks.append(d)
        recs.append(r)
    # channel trims (DJAI-057): match every song's loudness on the part that is
    # actually played (its prepared timeline up to its exit), ±6 dB cap
    import pyloudnorm
    meter = pyloudnorm.Meter(SAMPLE_RATE)
    lufs = []
    for d in decks:
        end = d.bar_frames[d.exit_bar] if d.exit_bar is not None else len(d.mix)
        lufs.append(float(meter.integrated_loudness(d.mix[:end])))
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
