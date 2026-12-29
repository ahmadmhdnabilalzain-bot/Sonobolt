"""Record bars of a mix that was rendered and keep them as a sound to use again (a loop recorder): they become a sample
bank folder, so a score takes them as a shot, a play or a scratch.

    python -m djai.lean.booth.record SCORE mix.mp3 FIRST_BAR BARS SONGS NAME

Bars are mix bars from 1. Layering is done in the score (two shots on one bar). A recording is up to 30 seconds.
"""
from __future__ import annotations

import json
from pathlib import Path

from .. import audio_io
from . import bank
from . import score as booth_score


def record(score: dict, mix: str | Path, first: float, bars: float, songs_dir: str | Path, no: str) -> Path:
    if first < 1 or bars <= 0 or first + bars > score["bars"] + 1:
        raise ValueError(f"the mix has bars 1 to {score['bars']:g}")
    if (Path(songs_dir) / no).exists():
        raise ValueError(f"{no} is taken: a recording gets a folder of its own")
    x = audio_io.load(mix)
    tempo = booth_score.tempo_map(score, audio_io.SAMPLE_RATE)
    a, b = booth_score.frame(tempo, first), booth_score.frame(tempo, first + bars)
    if (b - a) / audio_io.SAMPLE_RATE > bank.MAX_SOUND_S:
        raise ValueError(f"a recording is up to {bank.MAX_SOUND_S:g} seconds")
    piece = x[a:b] if x.ndim == 2 else x[a:b, None].repeat(2, 1)
    bpm = bars * 4 * 60.0 / ((b - a) / audio_io.SAMPLE_RATE)
    return bank.bank(songs_dir, no, [(no, piece)], bpm=bpm, part="instrumental")


def main(argv=None) -> None:
    import argparse
    import sys

    ap = argparse.ArgumentParser(prog="djai.lean.booth.record")
    ap.add_argument("score")
    ap.add_argument("mix")
    ap.add_argument("first", type=float)
    ap.add_argument("bars", type=float)
    ap.add_argument("songs")
    ap.add_argument("name")
    a = ap.parse_args(argv)
    score = json.loads(Path(a.score).read_text(encoding="utf-8"))
    sys.stdout.write(f"recorded: {record(score, a.mix, a.first, a.bars, a.songs, a.name)}\n")


if __name__ == "__main__":
    main()
