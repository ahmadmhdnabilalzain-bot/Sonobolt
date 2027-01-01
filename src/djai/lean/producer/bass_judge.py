"""A bass inside a full drop, beside the bass of a measured human remix (DJAI-683).

    python -m djai.lean.producer.bass_judge write [--out DIR]

The drop (bars 49 to 56) of the repository's first remix score of store song 66, its drums and its bass line only, plays
through the studio's renderer (usual chains and balance) with the bass sound swapped in, moved to the octave the remix's
bass sits in (G1), ducked 11 dB under the kick for 0.3 of a beat. Its part is measured as ``drum_judge`` measures parts
and set beside the bass of the drop in ``docs/research/producer/remix-parts.json``. No song audio is used.

Limits: the reference bass was split from a finished record (the splitter leaks, and misses what the kick covers); ours is
our own track. One song, one line. **Numbers are not listening.**
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

from .drum_judge import CENTRES, REFERENCE, measure

ROOT = Path(__file__).resolve().parents[4]
SCORE = ROOT / "docs/research/producer/first-remix-66.json"
PAGE = ROOT / "docs/research/producer/BASSGEN.md"
FROM, TO = 49, 57
# the drum machine's pieces stand as made drums here: made ones need no recordings, and the beat stays the same everywhere
MADE = {"kit.club_clap": "clap.tight", "kit.club_openhat": "hat.open", "kit.club_hat": "hat.closed", "kit.club_shaker": "shaker.soft"}


class NoSong:
    """A stand-in for the song: the score's drums and bass are all made sounds, so nothing of a recording is asked for."""
    rate, bars, cents, key, bpm = 44100, 200, 0, "G minor", 128.0
    parts: tuple = ()
    chords: list = []
    sections: list = []
    words: list = []
    tunes: dict = {}

    def facts(self):
        return {"bars": self.bars, "parts": [], "tunes": []}

    def take(self, *a, **k):
        raise ValueError("no recording here")


def score(sound: str, values: dict | None = None, octave: int = -1) -> dict:
    """The drop alone, from bar 1: the drums of the first remix and its bass line played by ``sound``."""
    whole = json.loads(SCORE.read_text(encoding="utf-8"))
    tracks = []
    for track in whole["tracks"]:
        plays = [p for p in track.get("play", []) if p.get("from") == FROM and "sound" in track and "tune" not in p and track["name"] != "wall"]
        if not plays:
            continue
        clip = [{**p, "from": 1, "to": TO - FROM + 1} for p in plays]
        kept = {k: v for k, v in track.items() if k not in ("play", "moves", "why")}
        if track["name"] == "bass":
            notes = [[b, s, long, pitch[:-1] + str(int(pitch[-1]) + octave), vel] for b, s, long, pitch, vel in clip[0]["notes"]]
            clip = [{**clip[0], "notes": notes}]
            kept = {"name": "bass", "sound": sound, "values": values or {}, "duck": {"by": "kick", "depth_db": 11, "beats": 0.3}}
        tracks.append({**kept, "sound": MADE.get(kept["sound"], kept["sound"]), "play": clip})
    names = [t["name"] for t in tracks]
    buses = {k: {**v, "tracks": [n for n in v["tracks"] if n in names]} for k, v in whole.get("buses", {}).items()}
    return {"style": whole["style"], "bpm": whole["bpm"], "bars": 16, "key": whole["key"], "buses": buses, "master": {"lufs": -8.5},
            "sections": [{"name": "drop", "kind": "drop", "from": 1, "to": 17, "energy": 1}], "tracks": tracks}


def rise_db(part: np.ndarray, rate: int) -> float:
    """How far the level climbs in the first 10 ms of a strike, middle of the strikes: the level in 5 ms blocks, and for each
    climb of more than 6 dB, the most it gains over 10 ms."""
    size = int(0.005 * rate)
    mono = part.mean(axis=1)
    level = 10 * np.log10(np.array([np.mean(mono[i:i + size] ** 2) for i in range(0, len(mono) - size, size)]) + 1e-9)
    climb = level[2:] - level[:-2]
    peaks = [c for i, c in enumerate(climb) if c > 6 and c == climb[max(i - 8, 0):i + 9].max()]
    return float(np.median(peaks)) if peaks else 0.0


def judge(sound: str, values: dict | None = None, octave: int = -1) -> tuple[dict, np.ndarray, int]:
    from . import render              # deferred: slow

    got = render.render(score(sound, values, octave), NoSong(), bars=(1, 9))
    bass = got.tracks["bass"]
    mix = sum(got.tracks.values())
    return {**measure(bass, mix, got.rate), "rise_db": round(rise_db(bass, got.rate), 1)}, got.mix, got.rate


def reference() -> dict:
    passages = next(iter(json.loads(REFERENCE.read_text(encoding="utf-8"))["remixes"].values()))
    return next(v["bass"] for k, v in passages.items() if k.startswith("drop"))


def gaps(ours: dict, ref: dict) -> list[tuple[int, float]]:
    """Third octaves from 50 Hz to 2 kHz, each part's against its own level: how far our shape lies from the remix's."""
    return [(c, (a - ours["level_db"]) - (b - ref["level_db"])) for c, a, b in zip(CENTRES, ours["thirds_db"], ref["thirds_db"]) if 50 <= c <= 2016]


def row(name: str, ours: dict, ref: dict) -> str:
    off = gaps(ours, ref)
    heavy = {c: ours["thirds_db"][CENTRES.index(c)] - ours["level_db"] for c in (50, 100, 200, 400)}
    return (f"| {name} | {ours['level_db']} | {ours['peak_over_rms_db']} | {ours['rise_db']} | {ours['side_db']['under_120']:g} | "
            + " | ".join(f"{v:+.0f}" for v in heavy.values())
            + f" | {np.mean([abs(g) for _, g in off]):.1f} | {sum(abs(g) > 5 for _, g in off)}/{len(off)} |")


def report(out: Path | None = None) -> str:
    from . import bass_gen

    ref = reference()
    lines = ["# The bass generator in a full drop, beside a human remix", "",
             "Written by `python -m djai.lean.producer.bass_judge write`. The method and its limits head `bass_judge.py`. **Nobody has heard any of it.**",
             "Level: the bass against the whole drop, dB. Peak: highest over average, dB. Rise: dB gained in 10 ms at a strike (our own way of reading",
             "it; the remix file's is not written down, so its figure is not compared). Side: under 120 Hz, side against middle. Then the third octaves",
             "at 50, 100, 200 and 400 Hz against the part's own level, the mean distance of the shape from the remix's (50 Hz to 2 kHz), and how many",
             "thirds are over 5 dB off.", "",
             "| bass | level | peak | rise | side<120 | 50 | 100 | 200 | 400 | mean gap | off |", "|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|"]
    own = {c: ref["thirds_db"][CENTRES.index(c)] - ref["level_db"] for c in (50, 100, 200, 400)}
    lines.append(f"| the human remix | {ref['level_db']} | {ref['peak_over_rms_db']} | ({ref.get('rise_10ms_db')}) | {ref['side_db']['under_120']:g} | "
                 + " | ".join(f"{v:+.0f}" for v in own.values()) + " | 0 | 0 |")
    names = ["bass.rolling"] + [f"bass.{f.name}" for f in bass_gen.FAMILIES]
    for name in names:
        ours, mix, rate = judge(name)
        lines.append(row(name + (" (ours before)" if name == "bass.rolling" else ""), ours, ref))
        if out:
            import soundfile as sf

            out.mkdir(parents=True, exist_ok=True)
            sf.write(out / f"drop_{name.replace('.', '_')}.wav", mix, rate)
    return "\n".join(lines) + "\n"


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("do", choices=("write",))
    ap.add_argument("--out", type=Path, help="also write each drop as a wav here (outside the repository)")
    args = ap.parse_args(argv)
    PAGE.write_text(report(args.out), encoding="utf-8")
    sys.stdout.write(PAGE.read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
