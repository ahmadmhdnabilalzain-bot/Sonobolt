"""Judge a build where it will stand: swapped into a whole remix of a song, with the bars before it and the drop after it, and
measured half bar by half bar the way the released remixes were (DJAI-683).

    python -m djai.lean.producer.buildups_judge SONG_FOLDER OUT_FOLDER [--kinds toms,loop] [--style club|auto] [--bars 8]

The remix is ``render_demo.score_for`` (a plain hand-written one for any song); its first build is replaced. One wav a kind
(8 bars before, the build, 8 after) and ``figures.json`` (with what the checks' ``builds`` line says) go to OUT_FOLDER; keep it
outside the checkout.
The sung line is the first of the voice loops tool's where that is here, else the first sung phrase of about two bars.

**Figures only.** An AI listener was tried on these builds (1 January 2027) and is not a judge: its answers followed the
order of the clips. Do not spend on it again. What decides is the released ranges, then the owner's ear.

Limits: tone centre is a power-weighted spectral centroid; the released figures are one person's readings of a few remixes.
A figure inside its range does not make a build good.
"""
from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfilt

from . import brief, buildups

AROUND = 8                       # bars of the remix heard before the build and after it
RANGES = {                       # what released builds did, with a little room
    "bass under the drop's at the build's end, dB": ("bass_under_drop_db", None, 5, 40),       # standards: bass_out
    "500 Hz to 2 kHz rise, dB": ("mid_rise_db", None, 2, 6), "tone centre at the start, Hz": ("centroid_hz", 0, 150, 450),
    "level swing before the hole, dB": ("level_span_db", None, 0, 3),       # no bound on the tone at the end: 6 of 18 drops rise
    "hole against the bar before, dB": ("hole_db", None, -8, -4), "drop against the build, dB": ("drop_jump_db", None, 3, 17),      # standards: drop_over_build
}
_GONE = ("riser", "snare_roll", "silence", "downlifter")


def into(score: dict, built: dict) -> dict:
    """The score with ``built`` standing where it says: what played in those bars is cut away, takes that reach into them and
    the old risers and silences too. The score given is not changed."""
    out = copy.deepcopy(score)
    a, b = built["from"], built["to"]
    tracks = []
    for track in out["tracks"]:
        plays = []
        for play in track["play"]:
            if "take" in play:
                long = (play["take"][1] - play["take"][0]) * play.get("stretch", 1)
                if play["at"] + long <= a + 1e-6 or play["at"] >= b - 1e-6:
                    plays.append(play)
                continue
            plays += [{**play, "from": x, "to": y} for x, y in ((play["from"], min(play["to"], a)), (max(play["from"], b), play["to"]))
                      if y - x > 1e-6]
        if plays:
            tracks.append({**track, "play": plays})
    names = {t["name"] for t in tracks} | {t["name"] for t in built["tracks"]}
    for track in tracks:
        if track.get("duck") and track["duck"]["by"] not in names:
            del track["duck"]
    out["tracks"] = tracks + copy.deepcopy(built["tracks"])
    for bus in (out.get("buses") or {}).values():
        bus["tracks"] = [n for n in bus["tracks"] if n in names]
    old = [f for f in out.get("fx") or [] if not (f["kind"] in _GONE and a <= f.get("from", f.get("at")) < b)]
    out["fx"] = old + copy.deepcopy(built["fx"])
    if built["chops"]:
        out["chops"] = {**(out.get("chops") or {}), **built["chops"]}
    return out


def figures(mix: np.ndarray, rate: int, bpm: float, bars: int, hole: float, after: int = 4) -> dict:
    """``mix`` begins on the build's first bar: ``bars`` of build, the last ``hole`` of them the hole, then ``after`` of drop."""
    mono = mix.mean(axis=1)
    half = 120 / bpm * rate
    low = sosfilt(butter(4, 120, "lowpass", fs=rate, output="sos"), mono)
    mid = sosfilt(butter(4, [500, 2000], "bandpass", fs=rate, output="sos"), mono)
    rows = []
    for k in range(2 * (bars + after)):
        a, b = int(k * half), int((k + 1) * half)
        x = mono[a:b]
        power = np.abs(np.fft.rfft(x * np.hanning(len(x)))) ** 2
        energy = float(np.mean(x ** 2)) + 1e-12
        rows.append((10 * np.log10(energy), 10 * np.log10((float(np.mean(low[a:b] ** 2)) + 1e-12) / energy),
                     10 * np.log10((float(np.mean(mid[a:b] ** 2)) + 1e-12) / energy),
                     float((power * np.fft.rfftfreq(len(x), 1 / rate)).sum() / (power.sum() + 1e-12))))
    rows = np.array(rows)
    end = int(round(2 * (bars - hole)))
    body, gap, drop = rows[:end], rows[end:2 * bars], rows[2 * bars:]
    one = lambda v: round(float(v), 1)
    return {"lows_db": [one(body[:2, 1].mean()), one(body[-2:, 1].mean())], "mid_rise_db": one(body[-2:, 2].mean() - body[:2, 2].mean()),
            "centroid_hz": [int(body[:2, 3].mean()), int(body[-2:, 3].mean())],
            "lows_drop_db": one(drop[:, 1].mean()), "level_span_db": one(body[:, 0].max() - body[:, 0].min()),
            "bass_under_drop_db": one((drop[:, 0] + drop[:, 1]).mean() - (body[-2:, 0] + body[-2:, 1]).mean()),
            "hole_db": one(gap[:, 0].mean() - body[-2:, 0].mean()),
            "drop_jump_db": one(drop[:, 0].mean() - body[:, 0].mean())}


def outside(found: dict, kind: str = "", ingredients: list | tuple = ()) -> list[str]:
    """The figures that leave the released range, in words. A quiet build has no range here: it follows another example. Where
    the bass stays (a shape released remixes have too), the low end is not asked to leave."""
    if kind in buildups.QUIET:
        return []
    out = []
    for what, (key, at, low, high) in RANGES.items():
        if key == "bass_under_drop_db" and "lows_stays" in ingredients:
            continue
        value = found[key] if at is None else found[key][at]
        if not low <= value <= high:
            out.append(f"{what}: {value:g} (range {low:g} to {high:g})")
    return out


def _sung_line(material) -> list[float] | None:
    if loops := brief.optional("voice_loops"):
        if found := loops.ranked(material.song, material, n=1):
            return [found[0].get("start", found[0]["from"]), found[0]["to"]]
    return next(([a, b] for a, b in material.phrases if 1.5 <= b - a <= 4 and a >= 2), None)


def chosen_style(material, asked: str) -> str:
    """``asked``, or for "auto" the style the chooser puts first for this song."""
    if asked != "auto":
        return asked
    from . import styles

    return styles.fits(material)[0][0]


def main(argv: list[str] | None = None) -> int:
    ask = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ask.add_argument("song")
    ask.add_argument("out", type=Path)
    ask.add_argument("--kinds", default=",".join(buildups.KINDS))
    ask.add_argument("--style", default="club")
    ask.add_argument("--bars", type=int, default=8, choices=buildups.LENGTHS)
    got = ask.parse_args(argv)
    import soundfile as sf

    from . import checks, material as reader, render, render_demo      # deferred: slow

    material = reader.load(got.song)
    got.style = chosen_style(material, got.style)
    print("style", got.style, flush=True)
    score = render_demo.score_for(material, got.style)
    first = next(s for s in score["sections"] if s["kind"] == "build")
    drop, line = first["to"], _sung_line(material)
    a = drop - got.bars                                        # the build ends where the remix's drop begins
    tune = next((t for t in ("hook", "riff") if t in material.tunes), None)
    got.out.mkdir(parents=True, exist_ok=True)
    rows = {}
    for kind in got.kinds.split(","):
        have = {"tune": tune, "voice": line, "chords": material.chords}
        if kind in buildups.NEEDS and not have[buildups.NEEDS[kind]]:
            rows[kind] = {"left out": f"the song gives no {buildups.NEEDS[kind]}"}
            continue
        bar = int(line[0]) if line else None
        built = buildups.build(kind, a, got.bars, got.style, score["key"], voice_line=line, tune=tune,
                               chords=buildups.chords_under(material.chords, bar, a, got.bars) if bar else None,
                               music_bar=bar if "music" in material.parts else None)
        whole = {**into(score, built), "master": {"lufs": -14}}
        done = render.render(whole, material, bars=(a - AROUND, drop + AROUND))
        found = figures(done.mix[done.at(a):], done.rate, whole["bpm"], got.bars, 0.5 if got.bars == 4 else 1)
        only = [x if x["kind"] != "build" or x["from"] == a else {**x, "kind": "break"} for x in whole["sections"]]
        said = checks.check(done, {**whole, "sections": only}, material, only=("builds",))[0]     # the remix's other build is not ours
        rows[kind] = {**found, "outside": outside(found, kind, built["ingredients"]), "ingredients": built["ingredients"],
                      "check builds": f"{said.state}: {said.text}"}
        sf.write(got.out / f"{kind}.wav", done.mix, done.rate, subtype="PCM_24")
        print(kind, json.dumps(rows[kind]), flush=True)
    (got.out / "figures.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
