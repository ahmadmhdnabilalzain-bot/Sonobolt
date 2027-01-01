"""The drums of a beat beside those of a measured human remix (DJAI-683).

    python -m djai.lean.producer.drum_judge SONG_FOLDER [--style club] [--out DIR]

An 8-bar beat of the style's kit plays through the studio's renderer (its usual chains and balance) under the song's own
melody, and the drum tracks are measured the way ``docs/research/producer/remix-parts.json`` measured the drum part of the
drop of a human remix: third octaves of the part against the whole passage's power, peak over average, and side against
middle. Limits: the reference drums were split from a finished record (the splitter leaks), ours are our own tracks; the
way its ``rise_10ms_db`` was taken is not written down, so it is not compared; **numbers are not listening**.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfilt

from .drum_kits import LEVELS

REFERENCE = Path(__file__).resolve().parents[4] / "docs/research/producer/remix-parts.json"
CENTRES = [40, 50, 63, 79, 100, 126, 159, 200, 252, 317, 400, 504, 635, 800, 1008, 1270, 1600, 2016, 2540, 3200, 4032, 5080,
           6400, 8063, 10160, 12800]
SIDES = {"under_120": (None, 120), "120_500": (120, 500), "500_2k": (500, 2000), "2k_8k": (2000, 8000), "over_8k": (8000, None)}
BPM = 128


def _db(x: float) -> float:
    return round(float(10 * np.log10(x + 1e-12)), 1)


def measure(part: np.ndarray, mix: np.ndarray, rate: int) -> dict:
    power = np.abs(np.fft.rfft(part, axis=0)) ** 2
    hz = np.fft.rfftfreq(len(part), 1 / rate)
    whole = float(np.sum(np.mean(np.square(mix), axis=1)))
    # one-sided spectrum back to a sum of squares: twice over n, and the mean of the two channels
    total = lambda low, high: float(2 * power[(hz >= low) & (hz < high)].sum() / len(part) / part.shape[1])
    thirds = [_db(total(c * 2 ** (-1 / 6), c * 2 ** (1 / 6)) / whole) for c in CENTRES]
    mid, side = part.mean(axis=1), (part[:, 0] - part[:, 1]) / 2
    sides = {}
    for name, (low, high) in SIDES.items():
        kind, f = ("bandpass", [low, high]) if low and high else ("highpass", low) if low else ("lowpass", high)
        sos = butter(4, f, kind, fs=rate, output="sos")
        sides[name] = _db(float(np.sum(sosfilt(sos, side) ** 2)) / float(np.sum(sosfilt(sos, mid) ** 2) + 1e-12))
    rms = float(np.sqrt(np.mean(np.square(part))))
    return {"level_db": _db(float(np.sum(np.mean(np.square(part), axis=1))) / whole), "thirds_db": thirds,
            "peak_over_rms_db": round(float(20 * np.log10(np.abs(part).max() / (rms + 1e-12))), 1), "side_db": sides}


def reference(passage: str = "drop") -> dict:
    """The measured drums of the first remix's passage that begins with ``passage``."""
    remixes = json.loads(REFERENCE.read_text(encoding="utf-8"))["remixes"]
    passages = next(iter(remixes.values()))
    return next(v["drums"] for k, v in passages.items() if k.startswith(passage))


def report(ours: dict, ref: dict) -> str:
    """Band by band, as a shape: each part's thirds against its own level, so a louder drum bus is not a brighter one."""
    gaps = [(a - ours["level_db"]) - (b - ref["level_db"]) for a, b in zip(ours["thirds_db"], ref["thirds_db"])]
    far = [(c, g) for c, g in zip(CENTRES, gaps) if abs(g) > 5 and c >= 50]
    out = ["Drums of our beat beside the remix's. Measured only: nobody has heard either side of this comparison.",
           f"level against the whole: {ours['level_db']} dB (remix {ref['level_db']})",
           f"peak over average: {ours['peak_over_rms_db']} dB (remix {ref['peak_over_rms_db']})",
           "side against middle, dB: " + ", ".join(f"{k} {ours['side_db'][k]:g} ({ref['side_db'][k]:g})" for k in SIDES),
           f"bands more than 5 dB off in shape (ours less theirs): {len(far)} of {len(CENTRES)}: "
           + (", ".join(f"{c} Hz {g:+.0f}" for c, g in far) or "none")]
    return "\n".join(out)


def beat(style: str, bars: int = 8, tune: str | None = None) -> dict:
    """The score of the test beat: kick on every beat, clap on two and four, closed hats with an open one off the beat, a
    shaker, and the song's tune above."""
    def track(name, piece, pattern, **more):
        return {"name": name, "sound": f"kit.{style}_{piece}", "level": LEVELS[piece],
                "play": [{"pattern": pattern, "from": 1, "to": bars + 1}], **more}

    tracks = [track("kick", "kick", "X...X...X...X..."), track("clap", "clap", "....X.......X..."),
              track("hat", "hat", "x.o.x.o.x.o.x.o.", pan=0.1), track("open", "openhat", "..x...x...x...x."),
              track("shaker", "shaker", "xgogxgogxgogxgog", pan=-0.2)]
    if tune:
        tracks.append({"name": "tune", "sound": "lead.pluck", "play": [{"tune": tune, "from": 1, "to": bars + 1}]})
    bus = {"tracks": [t["name"] for t in tracks if t["name"] != "tune"], "strip": [
        {"kind": "glue"}, {"kind": "saturation", "drive_db": 4, "mix": 0.6},
        {"kind": "clip", "relative": True, "ceiling_db": -3, "knee_db": 3}]}
    return {"bpm": BPM, "bars": max(bars, 16), "key": "A minor", "buses": {"drums": bus}, "master": {"lufs": -8.5},
            "sections": [{"name": "drop", "kind": "drop", "from": 1, "to": max(bars, 16) + 1, "energy": 1}], "tracks": tracks}


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("song", type=Path)
    ap.add_argument("--style", default="club")
    ap.add_argument("--out", type=Path, help="write the beat as a wav here (outside the repository)")
    args = ap.parse_args(argv)
    from . import material, render      # deferred: slow

    song = material.load(args.song)
    score = beat(args.style, tune=next(iter(song.tunes), None))
    got = render.render(score, song, bars=(1, 9))
    drums = sum(got.tracks[t["name"]] for t in score["tracks"] if t["name"] != "tune")
    mix = drums + (got.tracks["tune"] if "tune" in got.tracks else 0)
    # the remix's drums were split from a finished record: ours are measured through the bus and the master too
    alone = render.render({**score, "tracks": [t for t in score["tracks"] if t["name"] != "tune"]}, song, bars=(1, 9)).mix
    ours = {**measure(alone, alone, got.rate), "level_db": measure(drums, mix, got.rate)["level_db"]}
    ours["thirds_db"] = [round(x + ours["level_db"], 1) for x in ours["thirds_db"]]
    sys.stdout.write(f"{args.style} kit, {'under the tune' if 'tune' in got.tracks else 'no tune was read'}\n")
    sys.stdout.write(report(ours, reference()) + "\n")
    if args.out:
        import soundfile as sf

        args.out.mkdir(parents=True, exist_ok=True)
        sf.write(args.out / f"beat_{args.style}.wav", got.mix, got.rate)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
