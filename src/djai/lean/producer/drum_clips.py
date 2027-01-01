"""The clips a listener judges the kits by (DJAI-683).

    python -m djai.lean.producer.drum_clips SONG_FOLDER --out DIR --reference DRUMS_AND_BASS.wav [--styles club,house]

For each style an 8-bar beat of its kit with an off-beat bass with harmonics on the song's key (the kick as ``kick_choice`` sets it),
the same loudness as the reference, and ``clips.json``: every beat against the reference in both orders, with what to ask.
``DRUMS_AND_BASS.wav``: the drums **and bass** of a released remix at 128 BPM (the whole part will do: the 8 bars without a
break are found in it; it must begin on a one). Our clips are the tracks as they come out, balanced and ducked, with no
bus, clipper or limiter: what is judged is the kit. This only makes the clips: **it hears nothing and calls nothing**. Keep DIR
outside the repository.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfiltfilt

from ..loudness import _lufs
from . import drum_judge, drum_kits, kick_choice

LUFS = -14.0
BARS = 8
STYLES = ("club", "house", "afro_house", "amapiano", "reggaeton")
ASK = ("Two drum and bass passages, one after the other. In your own words: what do the drums of the first and of the second "
       "sound like, what is better in each, and what in either sounds cheap, thin, harsh or out of place? No marks or scores.")


def bass_of(style: str) -> str:
    """A bass with harmonics: a pure sine leaves 125 to 315 Hz empty, and the released beats hold -15 to -11 dB at 315 to 630."""
    return "bass.reese"


def _score(style: str, key: str, chords) -> dict:
    before = style == "club_before"          # the club beat as it was until its tops were lifted, for comparing
    style = "club" if before else style
    kit = kick_choice.KIT[style]
    score = drum_judge.beat(kit, bars=BARS)
    score["style"] = style
    got = kick_choice.choose(key, chords, drum_judge.BPM, style, bass_of(style))
    kick = next(t for t in score["tracks"] if t["name"] == "kick")
    # the clips turn the kick, not the bass: the same balance between the two
    kick.update(values=got["values"], level=-got["bass_level"])
    root = kick_choice.NAMES[kick_choice._chord(kick_choice.home(chords) or key)[0]]
    low = f"{root}1" if kick_choice.pitch_class(root) >= 4 else f"{root}2"        # E1 to D#2: the bass's own octave
    score["tracks"].append({"name": "bass", "sound": bass_of(style), "duck": {"by": "kick", "depth_db": 9, "beats": 0.5},
                            "play": [{"notes": [[1, s, 2, low, 0.9] for s in (3, 7, 11, 15)], "bars": 1, "from": 1, "to": BARS + 1}]})
    if before:
        for t in score["tracks"]:
            if t["name"] in ("hat", "open", "shaker"):
                piece = {"open": "openhat"}.get(t["name"], t["name"])
                t.update(level=drum_kits.LEVELS[piece], values={**t.get("values", {}), "air": 0.0})
    score["buses"]["drums"]["tracks"] = [t for t in score["buses"]["drums"]["tracks"] if t != "bass"]
    return score


def _at_loudness(x: np.ndarray, rate: int) -> np.ndarray:
    x = np.asarray(x, np.float32)
    now = _lufs(x, rate)
    if now is None:
        raise ValueError("a clip is silent or too short to be measured")
    y = x * 10 ** ((LUFS - now) / 20)
    return y / max(1.0, float(np.abs(y).max()) / 0.98)


def played(style: str, song) -> tuple[np.ndarray, int]:
    """The beat with its bass as the tracks come out, balanced and ducked, with no bus, clipper or limiter on it."""
    from . import render      # deferred: slow

    score = _score(style, getattr(song, "key", None) or "A minor", getattr(song, "chords", []) or [])
    got = render.render(score, song, bars=(1, BARS + 1))
    return sum(got.tracks[t["name"]] for t in score["tracks"] if t["name"] in got.tracks), got.rate


def steady(x: np.ndarray, rate: int, bpm: float, bars: int) -> int:
    """The frame where ``bars`` bars without a break begin: of the bar starts, the one whose weakest beat (under 120 Hz)
    is strongest."""
    low = sosfiltfilt(butter(4, 120, "lowpass", fs=rate, output="sos"), np.asarray(x, np.float64).reshape(len(x), -1).mean(axis=1))
    beat = 60 / bpm * rate
    peaks = [float(np.abs(low[int(i * beat): int((i + 1) * beat)]).max()) for i in range(int(len(low) / beat + 1e-6))]
    starts = range(0, max(1, len(peaks) - bars * 4 + 1), 4)
    best = max(starts, key=lambda i: (round(min(peaks[i: i + bars * 4], default=0.0), 4), -i))
    return int(round(best * beat))


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("song", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--reference", type=Path)
    ap.add_argument("--styles", default=",".join(STYLES))
    args = ap.parse_args(argv)
    import soundfile as sf

    from . import material      # deferred: slow

    song = material.load(args.song)
    args.out.mkdir(parents=True, exist_ok=True)
    pairs, names = [], [s.strip() for s in args.styles.split(",") if s.strip()]
    for style in names:
        clip, rate = played(style, song)
        sf.write(args.out / f"{style}.wav", _at_loudness(clip, rate), rate)
        sys.stdout.write(f"{style}: {drum_judge.numbers(clip, rate, drum_judge.BPM)}\n")
    listed = {"ask": ASK, "loudness_lufs": LUFS, "bars": BARS, "bpm": drum_judge.BPM, "beats": [f"{s}.wav" for s in names], "pairs": pairs}
    if args.reference:
        audio, rate = sf.read(args.reference, dtype="float32", always_2d=True)
        start = steady(audio, rate, drum_judge.BPM, BARS)
        cut = audio[start: start + int(round(BARS * 240 / drum_judge.BPM * rate))]
        sf.write(args.out / "reference.wav", _at_loudness(cut, rate), rate)
        sys.stdout.write(f"reference from {start / rate:.1f} s: {drum_judge.numbers(cut, rate, drum_judge.BPM)}\n")
        for style in names:
            pairs += [{"first": f"{style}.wav", "second": "reference.wav"}, {"first": "reference.wav", "second": f"{style}.wav"}]
    else:
        listed["missing"] = "no reference drums: run again with --reference and the released passage's drums"
    (args.out / "clips.json").write_text(json.dumps(listed, indent=1), encoding="utf-8")
    sys.stdout.write(f"{len(names)} beats, {len(pairs)} pairs in {args.out}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
