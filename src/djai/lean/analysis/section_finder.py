"""Our own finder of song sections (``docs/research/SECTIONS-OWN.md``).

    python -m djai.lean.analysis.section_finder SONG [SONG ...] [--words DIR] [--booth DIR] [--cache DIR] > answers.csv

Steps, on the song's bar grid (a prepared song's known one, else ``grid.estimate_beats``):

1. per-bar measurements (``section_features``): levels, rhythm, harmony, colour; with stems also who plays and sings;
2. witnesses for a boundary at every bar line (``section_witnesses``): pauses between sung lines, pickups, blocks of
   lines that return, stems coming and going, change in the music over 1 to 16 bars, and the same at the lines 4, 8 and
   16 bars away;
3. boundaries chosen together by dynamic programming with a mild preference for 4, 8 and 16 bars (``section_model``);
4. a likeliest kind for each part from how it returns (words and music), singing, levels, place, and the plain word
   rules (``section_witnesses.rule_features``), or ``drop`` where ``phrases.find_drops`` finds one. That is the guess.
   Only ``intro`` is claimed as a label; every other part is ``not_sure:<letter>`` (same letter, same guess). The
   guess is printed in a column of its own, ``guess_not_claimed``, which the scorer does not read.

``--booth DIR``: ``DIR/<song stem>/`` as a prepared booth song (``song.json`` with the grid, stems as ``.npy``, and
``words.json`` if ``--words`` gives none). Without it the finder hears only the mix.

``words``: ``[{"start", "end", "word"}]`` in seconds; a transcription is fine.

Limits. The weights and naming thresholds were fitted on 16 songs, two labellings each, and on no others; the
figures, dev and held-out, are in ``docs/research/SECTIONS-OWN.md``. On 14 held-out songs the boundaries passed the
mark and the grouping did not. Verse, chorus and every other kind but intro did not reach the precision asked, so none
of them is claimed. The labellers placed their boundaries with the booth grid in view, so figures with that grid flatter
the finder where the grid matters, and they heard the stems the finder uses. An answer is a claim, not a probability.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

from . import section_features, section_model, section_witnesses
from .section_features import closed_bars
from .section_weights import WEIGHTS

NOT_SURE = "not_sure"


def label(feat: dict, bars: np.ndarray, words: list[dict] | None = None, *, beats_per_bar: int = 4,
          weights: dict | None = None) -> list[dict]:
    """``[{"start_s", "end_s", "label", "guess"}]`` covering the bars, from per-bar features and, if given, word times.
    ``guess`` is no claim (None where there is nothing to judge)."""
    bars = np.asarray(bars, float)
    if len(bars) < 3:
        return [{"start_s": 0.0, "end_s": float(bars[-1]) if len(bars) else 0.0, "label": NOT_SURE, "guess": None}]
    weights = weights or WEIGHTS["stems" if feat.get("voice_db") is not None else "mix"]
    seen = section_witnesses.look(feat, bars, words, beats_per_bar)
    bounds, names, guesses = section_model.decide(seen, weights)
    out = [{"start_s": float(bars[a]), "end_s": float(bars[b]), "label": name, "guess": guess}
           for a, b, name, guess in zip(bounds, bounds[1:], names, guesses)]
    out[0]["start_s"] = 0.0
    return out


def find(x: np.ndarray, rate: int, downbeats, words: list[dict] | None = None, *, beats_per_bar: int = 4,
         stems: dict | None = None) -> list[dict]:
    """``label`` for audio and its downbeat times (seconds); the last part runs to the end of the audio. ``stems``:
    name -> mono audio at ``rate`` (``vocals``, ``drums``, ``bass``, ``other``)."""
    duration = len(x) / rate
    bars = closed_bars(downbeats, duration)
    if len(bars) < 3:
        return [{"start_s": 0.0, "end_s": duration, "label": NOT_SURE, "guess": None}]
    feat = section_features.measure(x, rate, bars, beats_per_bar=beats_per_bar, stems=stems)
    return label(feat, bars, words, beats_per_bar=beats_per_bar)


def find_file(path: str | Path, words: list[dict] | None = None, *, booth: Path | None = None,
              cache: Path | None = None) -> list[dict]:
    """``find`` for a file. ``booth``: the song's prepared folder (known grid, stems); ``cache``: keep measurements."""
    feat, bars, per_bar, seconds = section_features.measure_file(path, booth=booth, cache=cache)
    if len(bars) < 3:
        return [{"start_s": 0.0, "end_s": seconds, "label": NOT_SURE, "guess": None}]
    return label(feat, bars, words, beats_per_bar=per_bar)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("songs", nargs="+", type=Path)
    ap.add_argument("--words", type=Path, help="folder with <song stem>.json: word times")
    ap.add_argument("--booth", type=Path, help="folder with <song stem>/ of prepared songs: grid, stems, words")
    ap.add_argument("--cache", type=Path, help="folder to keep the per-bar measurements in")
    args = ap.parse_args(argv)
    print("track_id,start_s,label,guess_not_claimed")
    for song in args.songs:
        booth = args.booth / song.stem if args.booth else None
        if booth is not None and not (booth / "song.json").is_file():
            print(f"{song.stem}: no prepared song in {args.booth}; the mix only", file=sys.stderr)
            booth = None
        places = ([args.words / f"{song.stem}.json"] if args.words else []) + ([booth / "words.json"] if booth else [])
        words = None
        for path in places:
            if path.is_file():
                data = json.loads(path.read_text(encoding="utf-8"))
                words = data["words"] if isinstance(data, dict) else data
                break
        found = find_file(song, words, **({"booth": booth, "cache": args.cache} if booth or args.cache else {}))
        for part in found:
            print(f"{song.stem},{part['start_s']:.2f},{part['label']},{part['guess'] or ''}")
        print(f"{song.stem},{found[-1]['end_s']:.2f},end,")
    return 0


if __name__ == "__main__":
    sys.exit(main())
