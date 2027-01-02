"""A plain hand-written club remix of any song folder, to measure the renderer with and to hold against a human remix.

    python -m djai.lean.producer.render_demo SONG_FOLDER OUT_FOLDER [--bars A B]

The score is written here once, for every song: intro, sung verse, build, drop, sung break, build, long drop, outro. What
depends on the song is read from its folder when it runs (tempo, key, tuning, chords, where the voice sings), so that
nothing of any song is in this file. It is no producer: it picks the fullest sung stretches and follows the song's chords
under the voice. ``OUT_FOLDER`` gets ``mix.flac``, ``score.json`` and ``report.json``; keep it outside the checkout.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import resource
import time
from pathlib import Path

import soundfile as sf

from . import styles
from .material import load
from .render import render
from .render_parts import signature

# name, kind, remix bars, energy
FORM = (("intro", "intro", 16, 0.55), ("verse", "verse", 16, 0.4), ("build 1", "build", 8, 0.7), ("drop 1", "drop", 16, 0.95),
        ("break", "break", 16, 0.3), ("build 2", "build", 8, 0.75), ("drop 2", "drop", 24, 1.0), ("outro", "outro", 16, 0.5))
PITCH = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def chord(name: str) -> tuple[int, bool] | None:
    """(pitch class of the root, whether minor) of a chord's name."""
    m = re.match(r"^([A-G])([#b]?)(m(?!aj)|dim)?", name or "")
    return None if not m else ((PITCH[m[1]] + {"#": 1, "b": -1, "": 0}[m[2]]) % 12, bool(m[3]))


def progression(key: str) -> list[tuple[int, bool]]:
    """i VI III VII of a minor key, I V vi IV of a major one."""
    m = re.match(r"^\s*([A-G])([#b]?)\s*(.*)$", key or "")
    tonic = (PITCH[m[1]] + {"#": 1, "b": -1, "": 0}[m[2]]) % 12 if m else (signature(key) or 0)
    if m and m[3].lower().startswith("maj"):
        return [(tonic, False), ((tonic + 7) % 12, False), ((tonic + 9) % 12, True), ((tonic + 5) % 12, False)]
    return [(tonic, True), ((tonic + 8) % 12, False), ((tonic + 3) % 12, False), ((tonic + 10) % 12, False)]


def sung(phrases: list, a: float, b: float) -> float:
    return sum(max(0.0, min(float(y), b) - max(float(x), a)) for x, y in phrases) / (b - a)


def cuts(phrases: list, a: float, b: float) -> int:
    """How many of the two ends of [a, b) fall inside a sung phrase."""
    return sum(any(float(x) + 0.1 < at < float(y) - 0.1 for x, y in phrases) for at in (a, b))


def windows(material, bars: float) -> list[float]:
    """Song bars at which a stretch of ``bars`` may begin: those at least half as sung as the fullest come first, among
    them those that cut no phrase, then the most sung, then the earliest."""
    starts = [float(a) for a in range(1, max(int(material.bars + 2 - bars), 2))]
    full = {a: sung(material.phrases, a, a + bars) for a in starts}
    enough = 0.5 * max(full.values())
    return sorted(starts, key=lambda a: (full[a] < enough, cuts(material.phrases, a, a + bars), -round(full[a], 2), a))


def apart(found: list[float], bars: float, taken: list[float]) -> float:
    return next((a for a in found if all(abs(a - t) >= bars for t in taken)), found[0])


def score_for(material, style: str = "club") -> dict:
    plan = styles.style(style)
    stretch = min((0.5, 1.0, 2.0), key=lambda s: abs(math.log(plan.tempo.usual / (material.bpm * s))))
    bpm = float(round(min(max(material.bpm * stretch * 1.015, plan.tempo.low), plan.tempo.high)))
    at, sections = {}, []
    bar = 1
    for name, kind, long, energy in FORM:
        at[name] = (bar, bar + long)
        sections.append({"name": name, "kind": kind, "from": bar, "to": bar + long, "energy": energy})
        bar += long
    total = bar - 1

    # where the voice comes from, in song bars: remix bars / stretch
    most = windows(material, 16 / stretch)
    verse = min(most[:max(len(most) // 5, 1)], key=lambda a: (cuts(material.phrases, a, a + 16 / stretch), a))
    rest = apart(most, 16 / stretch, [verse])
    hook = apart(windows(material, 8 / stretch), 8 / stretch, [verse])
    takes = {"verse": verse, "break": rest, "drop 1": hook, "drop 2": hook}

    keyed = progression(material.key)
    under: list[tuple[int, bool]] = []                 # the chord of every remix bar
    for name, _, long, _ in FORM:
        for k in range(long):
            here = keyed[(k // 2) % 4]
            if name in ("verse", "break"):              # under the voice: the song's own chord at the bar being sung
                song_bar = takes[name] + k / stretch
                read = [chord(n) for where, n in material.chords if where <= song_bar + 1e-6]
                here = next((c for c in reversed(read) if c), here)
            under.append(here)

    def clip(sound_bars, rows_of):
        a, b = sound_bars
        rows = [[k + 1, *row] for k in range(b - a) for row in rows_of(under[a - 1 + k])]
        return {"notes": rows, "bars": b - a, "from": a, "to": b}

    def low(c, base):
        return base + (c[0] - base) % 12

    def triad(c, base):
        root = low(c, base)
        return [root, root + (3 if c[1] else 4), root + 7]

    def pattern(text, *names):
        return [{"pattern": text, "from": at[n][0], "to": at[n][1]} for n in names]

    beat = ("drop 1", "drop 2")
    tracks = [
        {"name": "kick", "sound": "kick.punch", "play": pattern("X...X...X...X...", "intro", *beat, "outro")},
        {"name": "clap", "sound": "clap.club", "sends": {"room": -16}, "play": pattern("....X.......X...", *beat, "outro")},
        {"name": "open hat", "sound": "hat.open", "choke": "hats", "play": pattern("..x...x...x...x.", "intro", *beat, "outro")},
        {"name": "closed hat", "sound": "hat.closed", "choke": "hats", "play": pattern("xg.gxg.gxg.gxg.g", "verse", *beat)},
        {"name": "roll", "sound": "snare.tight", "role": "snare",
         "play": [p for n in ("build 1", "build 2") for p in (
             {"pattern": "x...x...x...x...", "from": at[n][0], "to": at[n][0] + 4},
             {"pattern": "x.x.x.x.x.x.x.x.", "from": at[n][0] + 4, "to": at[n][0] + 6},
             {"pattern": "xxxxxxxxxxxxxxxx", "from": at[n][0] + 6, "to": at[n][1]})]},
        {"name": "bass", "sound": "bass.house", "duck": {"by": "kick", "depth_db": 10, "beats": 0.6},
         "play": [clip(at[n], lambda c: [[s, 2, low(c, 33), 0.9] for s in (3, 7, 11, 15)]) for n in beat]},
        {"name": "pad", "sound": "pad.warm", "sends": {"hall": -18}, "moves": {"lowpass": [[at["build 1"][0], 900], [at["drop 1"][0], 9000]]},
         "play": [clip(at[n], lambda c: [[1, 16, p, 0.6] for p in triad(c, 55)]) for n in ("verse", "build 1", "break", "build 2")]},
        {"name": "stabs", "sound": "chords.supersaw", "duck": {"by": "kick", "depth_db": 7, "beats": 0.6},
         "play": [clip(at[n], lambda c: [[s, 2, p, 0.8] for s in (1, 4, 7, 11, 15) for p in triad(c, 57)]) for n in beat]},
        {"name": "lead", "sound": "lead.supersaw", "sends": {"hall": -16, "echo": -20}, "duck": {"by": "kick", "depth_db": 3, "beats": 0.4},
         "play": [clip(at["drop 2"], lambda c: [[s, 2, triad(c, 69)[i], 0.9] for s, i in ((1, 0), (4, 2), (7, 1), (11, 2), (13, 0))])]},
        {"name": "voice", "part": "voice", "sends": {"hall": -20, "echo": -18},
         "play": [{"take": [takes[n], takes[n] + (at[n][1] - at[n][0] if n in ("verse", "break") else 8) / stretch], "at": at[n][0],
                   "stretch": stretch} for n in ("verse", "break", *beat)]
         + [{"take": [hook, hook + 8 / stretch], "at": at["drop 2"][0] + 16, "stretch": stretch}]},
    ]
    if "hook" in material.tunes:
        tracks[-2] = {**tracks[-2], "play": [{"tune": "hook", "octave": 1, "from": at["drop 2"][0], "to": at["drop 2"][1]}]}
    fx = []
    for build, drop in (("build 1", "drop 1"), ("build 2", "drop 2")):
        a, b = at[build]
        fx += [{"kind": "riser", "from": a, "to": b}, {"kind": "silence", "from": b - 0.25, "to": b, "but": ["voice"]},
               {"kind": "impact", "at": at[drop][0]}, {"kind": "crash", "at": at[drop][0]}]
    fx += [{"kind": "downlifter", "from": at["break"][0], "to": at["break"][0] + 2}]
    # the peaks come off each group before the master, or the loudness is out of the limiter's reach (store song 66)
    clip = [{"kind": "clip", "relative": True, "ceiling_db": -8, "knee_db": 4}]
    groups = {"drums": ["kick", "clap", "open hat", "closed hat", "roll"], "low": ["bass"], "music": ["pad", "stabs", "lead"],
              "singer": ["voice"]}
    buses = {name: {"tracks": members, "strip": clip} for name, members in groups.items()}
    return {"style": style, "bpm": bpm, "bars": total, "key": material.key, "cents": material.cents, "sections": sections,
            "tracks": tracks, "fx": fx, "buses": buses}


def main(argv: list[str] | None = None) -> int:
    ask = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ask.add_argument("song")
    ask.add_argument("out", type=Path)
    ask.add_argument("--bars", nargs=2, type=float)
    ask.add_argument("--style", default="club")
    got = ask.parse_args(argv)
    began = time.monotonic()
    material = load(got.song)
    read = time.monotonic() - began
    score = score_for(material, got.style)
    done = render(score, material, bars=tuple(got.bars) if got.bars else None)
    got.out.mkdir(parents=True, exist_ok=True)
    sf.write(got.out / "mix.flac", done.mix, done.rate, format="FLAC", subtype="PCM_24")
    (got.out / "score.json").write_text(json.dumps(score, indent=1), encoding="utf-8")
    (got.out / "report.json").write_text(json.dumps(done.report, indent=1), encoding="utf-8")
    most = max(resource.getrusage(who).ru_maxrss for who in (resource.RUSAGE_SELF, resource.RUSAGE_CHILDREN))
    print(f"song read {read:.0f} s, render {done.report['render_seconds']:.0f} s, {done.report['seconds']:.0f} s of audio, "
          f"{len(score['tracks'])} tracks, made {done.report['made']} kept {done.report['kept']}, largest process {most / 1e6:.2f} GB")
    print("master", done.report["master"])
    print(*done.report["warnings"], sep="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
