"""The Latin set judged where the owner hears it: in a full mixed beat, under the chorus melody of store song 66.

    python -m djai.lean.producer.latin_judge [--out DIR]

Eight bars of reggaeton at 96 BPM through the studio's renderer: kick, dembow snare stack, hats, the Latin figures of
``latin_patterns`` with two timbale fills, sub bass, montuno on piano, and the melody (read from
``docs/research/producer/first-remix-66.json``, our own transcription) on nylon guitar, brass from bar 5. The beat is
measured the way ``remix-parts.json`` measured the drum part and the whole mix of the drop of a human remix of this song,
with and without the Latin percussion. Limits: the reference is a house remix at 128 BPM split from a finished record, so
its shape is a yardstick for how full and how wide, not for the rhythm; **numbers are not listening**.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

from . import drum_judge, latin_patterns
from . import score as sc

SCORE_66 = drum_judge.REFERENCE.parent / "first-remix-66.json"
BPM, BARS = 96, 8
LATIN = ("tumbao", "martillo", "cascara", "mambo_bell", "campana", "guiro", "maracas", "clave", "timbal", "latin")


class Bare:
    """What the renderer asks of a song when a score takes nothing from one."""
    rate, bpm, bars, cents = 44100, float(BPM), 16, 0
    parts: list = []
    tunes: dict = {}
    folder = None

    def facts(self) -> dict:
        return {"bars": self.bars, "parts": [], "tunes": []}


def hook() -> list[list]:
    """The four bars of the drop's lead in the song's score."""
    score = json.loads(SCORE_66.read_text(encoding="utf-8"))
    return next(t for t in score["tracks"] if t["name"] == "drop lead")["play"][0]["notes"]


def score(latin: bool = True) -> dict:
    t = latin_patterns.tracks

    def track(name, sound, pattern, first=1, to=BARS + 1, **more):
        return {"name": name, "sound": sound, "play": [{"pattern": pattern, "from": first, "to": to}], **more}

    def notes(name, sound, rows, first, to, bars, **more):
        return {"name": name, "sound": sound, "play": [{"notes": rows, "bars": bars, "from": first, "to": to}], **more}

    drums = [track("kick", "kit.reggaeton_kick", "X...X...X...X..."),
             track("hat", "kit.reggaeton_hat", "x.o.x.o.x.o.x.o.", pan=0.1), *t("dembow_layers", 1, BARS + 1)]
    percussion = []
    if latin:
        percussion = [*t("tumbao", 1, BARS + 1), *t("guiro", 1, BARS + 1), *t("cascara", 1, 5), *t("martillo", 1, 5),
                      *t("mambo_bell", 5, BARS + 1), *t("maracas", 5, BARS + 1),
                      *latin_patterns.fill("timbal_roll", 4), *latin_patterns.fill("timbal_break", BARS)]
    # sub on the root in the tresillo, the fifth leading back
    sub = [[1, 1, 3, "G1", 0.95], [1, 4, 3, "G1", 0.8], [1, 7, 4, "G1", 0.85], [1, 11, 2, "D2", 0.75], [1, 13, 4, "G1", 0.85]]
    tune = hook()
    music = [notes("bass", "bass.sub", sub, 1, BARS + 1, 1),
             notes("montuno", "latin.tres", latin_patterns.montuno(["Gm", "Gm"], low=55, velocity=0.65), 1, BARS + 1, 2,
                   level=-4, pan=-0.25),
             notes("swell", "latin.brass_swell", [[1, 9, 8, 62, 0.8]], 4, 5, 1, level=-6),
             notes("fall", "latin.brass_fall", [[1, 13, 3, 67, 0.95]], BARS, BARS + 1, 1, level=-4),
             notes("hook", "guitar.nylon", tune, 1, BARS + 1, 4),
             notes("hook brass", "brass.stabs", [[b, s, ln, sc.midi(p) - 12, v] for b, s, ln, p, v in tune], 5, BARS + 1, 4, level=-3)]
    for d in percussion:
        d["name"] = f"latin {d['name']}"
    glue = {"tracks": [d["name"] for d in drums + percussion],
            "strip": [{"kind": "clip", "drive_db": 3, "ceiling_db": -6, "relative": True}]}
    return {"style": "reggaeton", "bpm": BPM, "bars": 16, "key": "G minor",
            "sections": [{"name": "drop", "kind": "drop", "from": 1, "to": 17, "energy": 1}],
            "tracks": drums + percussion + music, "buses": {"drums": glue}, "master": {"lufs": -8.5}}


def render(latin: bool = True):
    from . import credits
    from . import render as desk      # deferred: slow

    # credits.py does not yet know the kit.* and latin.* sounds and refuses the score. All are CC0 or made here and owe
    # nothing; only for this test render are they answered so, until credits.py learns them.
    real = credits.sources
    credits.sources = lambda name: [] if name.startswith(("latin.", "kit.")) else real(name)
    try:
        return desk.render(score(latin), Bare(), bars=(1, BARS + 1))
    finally:
        credits.sources = real


def parts(got, written: dict) -> dict:
    """The drum tracks, the Latin ones alone, and the mix."""
    names = {tr["name"]: tr["sound"] for tr in written["tracks"]}
    is_drum = lambda s: s.split(".")[0] in ("kit", "hit", "latin")
    add = lambda keep: sum((got.tracks[n] for n in names if keep(n)), np.zeros_like(got.mix))
    return {"drums": add(lambda n: is_drum(names[n])), "latin": add(lambda n: n.startswith("latin ")), "mix": got.mix}


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, help="write the beats as wav here (outside the repository)")
    args = ap.parse_args(argv)
    ref = drum_judge.reference()
    for latin in (True, False):
        got = render(latin)
        p = parts(got, score(latin))
        tracks_sum = sum(got.tracks.values())
        sys.stdout.write(f"\n=== {'with' if latin else 'without'} the Latin percussion; warnings: {got.report['warnings']}\n")
        sys.stdout.write(drum_judge.report(drum_judge.measure(p["drums"], tracks_sum, got.rate), ref) + "\n")
        mix = drum_judge.measure(p["mix"], p["mix"], got.rate)
        sys.stdout.write(f"master: peak over average {mix['peak_over_rms_db']} dB, side against middle "
                         + ", ".join(f"{k} {v:g}" for k, v in mix["side_db"].items()) + "\n")
        if latin:
            alone = drum_judge.measure(p["latin"], tracks_sum, got.rate)
            sys.stdout.write(f"the Latin tracks: {alone['level_db']} dB of the whole, side {alone['side_db']}\n")
        if args.out:
            import soundfile as sf

            args.out.mkdir(parents=True, exist_ok=True)
            sf.write(args.out / f"latin_66_{'with' if latin else 'without'}.wav", got.mix, got.rate, subtype="PCM_24")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
