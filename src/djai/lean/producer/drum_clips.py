"""The clips a listener judges the kits by (DJAI-683).

    python -m djai.lean.producer.drum_clips SONG_FOLDER --out DIR --reference DRUMS.wav [--styles club,house]

For each style an 8-bar beat of its kit with an off-beat sub bass on the song's key (the kick as ``kick_choice`` sets it),
the same loudness as the reference, and ``clips.json``: every beat against the reference in both orders, with what to ask.
``DRUMS.wav``: the drums of a released passage, best the one ``docs/research/producer/remix-parts.json`` was measured on
(set 1, the drop, bars 53 to 60, 128 BPM). This only makes the clips: **it hears nothing and calls nothing**. Keep DIR
outside the repository.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

from ..loudness import _lufs
from . import drum_judge, kick_choice

LUFS = -14.0
BARS = 8
STYLES = ("club", "house", "afro_house", "amapiano", "reggaeton")
ASK = ("Two drum and bass passages, one after the other. In your own words: what do the drums of the first and of the second "
       "sound like, what is better in each, and what in either sounds cheap, thin, harsh or out of place? No marks or scores.")


def _score(style: str, key: str, chords) -> dict:
    kit = kick_choice.KIT[style]
    score = drum_judge.beat(kit, bars=BARS)
    score["style"] = style
    got = kick_choice.choose(key, chords, drum_judge.BPM, style, "bass.sub")
    kick = next(t for t in score["tracks"] if t["name"] == "kick")
    kick.update(values=got["values"], level=got["level"])
    root = kick_choice.NAMES[kick_choice._chord(kick_choice.home(chords) or key)[0]]
    low = f"{root}1" if kick_choice.pitch_class(root) >= 4 else f"{root}2"        # E1 to D#2: the bass's own octave
    score["tracks"].append({"name": "bass", "sound": "bass.sub", "duck": {"by": "kick", "depth_db": 9, "beats": 0.5},
                            "play": [{"notes": [[1, s, 2, low, 0.9] for s in (3, 7, 11, 15)], "bars": 1, "from": 1, "to": BARS + 1}]})
    score["buses"]["drums"]["tracks"] = [t for t in score["buses"]["drums"]["tracks"] if t != "bass"]
    return score


def _at_loudness(x: np.ndarray, rate: int) -> np.ndarray:
    x = np.asarray(x, np.float32)
    now = _lufs(x, rate)
    if now is None:
        raise ValueError("a clip is silent or too short to be measured")
    y = x * 10 ** ((LUFS - now) / 20)
    return y / max(1.0, float(np.abs(y).max()) / 0.98)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("song", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--reference", type=Path)
    ap.add_argument("--styles", default=",".join(STYLES))
    args = ap.parse_args(argv)
    import soundfile as sf

    from . import material, render      # deferred: slow

    song = material.load(args.song)
    args.out.mkdir(parents=True, exist_ok=True)
    pairs, names = [], [s.strip() for s in args.styles.split(",") if s.strip()]
    for style in names:
        got = render.render(_score(style, song.key or "A minor", getattr(song, "chords", []) or []), song, bars=(1, BARS + 1))
        sf.write(args.out / f"{style}.wav", _at_loudness(got.mix, got.rate), got.rate)
    listed = {"ask": ASK, "loudness_lufs": LUFS, "bars": BARS, "bpm": drum_judge.BPM, "beats": [f"{s}.wav" for s in names], "pairs": pairs}
    if args.reference:
        audio, rate = sf.read(args.reference, dtype="float32", always_2d=True)
        sf.write(args.out / "reference.wav", _at_loudness(audio[: int(round(BARS * 240 / drum_judge.BPM * rate))], rate), rate)
        for style in names:
            pairs += [{"first": f"{style}.wav", "second": "reference.wav"}, {"first": "reference.wav", "second": f"{style}.wav"}]
    else:
        listed["missing"] = "no reference drums: run again with --reference and the released passage's drums"
    (args.out / "clips.json").write_text(json.dumps(listed, indent=1), encoding="utf-8")
    sys.stdout.write(f"{len(names)} beats, {len(pairs)} pairs in {args.out}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
