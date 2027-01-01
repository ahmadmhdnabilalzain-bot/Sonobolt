"""Judge a build where it will stand: swapped into a whole remix of a song, with the bars before it and the drop after it, and
measured half bar by half bar the way the released remixes were (DJAI-683).

    python -m djai.lean.producer.buildups_judge SONG_FOLDER OUT_FOLDER [--reference RELEASED.wav ...] [--bad BAD.wav]
        [--kinds toms,loop] [--style club] [--bars 8]

The remix is ``render_demo.score_for`` (a plain hand-written one for any song); its first build is replaced. One wav a kind
(8 bars before, the build, 8 after), ``figures.json`` and, for a listener, ``clips.json``: every build against every
``--reference`` and every ``--bad``, and every ``--bad`` against every ``--reference``, each pair both ways round (a listener
leans to whichever comes second), all at one loudness, with what to ask. Cut a reference the same way (some bars before its build,
the build, some of its drop). **It hears nothing and calls nothing.** Keep OUT_FOLDER outside the checkout.
The sung line is the first of the voice loops tool's where that is here, else the first sung phrase of about two bars.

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

from ..loudness import _lufs
from . import brief, buildups

AROUND = 8                       # bars of the remix heard before the build and after it
LUFS = -14.0                     # every clip of the listening set
ASK = ("Two passages one after the other, each a build and the drop it leads into. For each: does the build pull you towards "
       "the drop, and does the drop land? Is anything thin or artificial, and at which second? Which of the two does it better? "
       "In your own words; no marks or scores.")
RANGES = {                       # what released builds did, with a little room
    "under 120 Hz at the start, dB": ("lows_db", 0, -18, -8), "under 120 Hz at the end, dB": ("lows_db", 1, -40, -24),
    "500 Hz to 2 kHz rise, dB": ("mid_rise_db", None, 2, 6), "tone centre at the start, Hz": ("centroid_hz", 0, 150, 450),
    "tone centre at the end, Hz": ("centroid_hz", 1, 1100, 2100), "level swing before the hole, dB": ("level_span_db", None, 0, 3),
    "hole against the bar before, dB": ("hole_db", None, -8, -4), "drop against the build, dB": ("drop_jump_db", None, 3, 7),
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
            "hole_db": one(gap[:, 0].mean() - body[-2:, 0].mean()),
            "drop_jump_db": one(drop[:, 0].mean() - body[:, 0].mean())}


def outside(found: dict, kind: str = "") -> list[str]:
    """The figures that leave the released range, in words. A quiet build has no range here: it follows another example."""
    if kind in buildups.QUIET:
        return []
    out = []
    for what, (key, at, low, high) in RANGES.items():
        value = found[key] if at is None else found[key][at]
        if not low <= value <= high:
            out.append(f"{what}: {value:g} (range {low:g} to {high:g})")
    return out


def _at_loudness(x: np.ndarray, rate: int) -> np.ndarray:
    now = _lufs(np.asarray(x, np.float32), rate)
    if now is None:
        raise ValueError("a clip is silent or too short to be measured")
    y = x * 10 ** ((LUFS - now) / 20)
    return (y / max(1.0, float(np.abs(y).max()) / 0.98)).astype(np.float32)


def listening_set(out: Path, names: list[str], references: list, bad: list | tuple = ()) -> dict:
    """Bring ``out``'s wavs, the released passages and the known bad ones to one loudness and write ``clips.json``. Asked each
    way round: every build against every released one and every bad one, and every bad one against every released one (a set
    whose listener likes the bad one is void). Each pair says what it is "against"."""
    import soundfile as sf

    def brought(path, name: str) -> str:
        audio, rate = sf.read(path, dtype="float32", always_2d=True)
        sf.write(out / name, _at_loudness(audio, rate), rate, subtype="PCM_24")
        return name

    files = [brought(out / f"{name}.wav", f"{name}.wav") for name in names]
    against = [brought(path, f"reference_{k}.wav") for k, path in enumerate(references, 1)]
    worse = [brought(path, f"bad_{k}.wav") for k, path in enumerate(bad, 1)]
    pairs = [{"first": x, "second": y, "against": role}
             for role, ones, others in (("released", files, against), ("bad", files, worse),
                                        ("bad_against_released", worse, against))
             for one in ones for other in others for x, y in ((one, other), (other, one))]
    listed = {"ask": ASK, "loudness_lufs": LUFS, "builds": files, "references": against, "bad": worse, "pairs": pairs}
    if not against:
        listed["missing"] = "no released build: run again with --reference and a passage with its build and drop"
    (out / "clips.json").write_text(json.dumps(listed, indent=1), encoding="utf-8")
    return listed


def _sung_line(material) -> list[float] | None:
    if loops := brief.optional("voice_loops"):
        if found := loops.ranked(material.song, material, n=1):
            return [found[0].get("start", found[0]["from"]), found[0]["to"]]
    return next(([a, b] for a, b in material.phrases if 1.5 <= b - a <= 4 and a >= 2), None)


def main(argv: list[str] | None = None) -> int:
    ask = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ask.add_argument("song")
    ask.add_argument("out", type=Path)
    ask.add_argument("--kinds", default=",".join(buildups.KINDS))
    ask.add_argument("--reference", type=Path, action="append", default=[])
    ask.add_argument("--bad", type=Path, action="append", default=[], help="a passage known to be bad, to test the listener")
    ask.add_argument("--style", default="club")
    ask.add_argument("--bars", type=int, default=8, choices=buildups.LENGTHS)
    got = ask.parse_args(argv)
    import soundfile as sf

    from . import material as reader, render, render_demo      # deferred: slow

    material = reader.load(got.song)
    score = render_demo.score_for(material, got.style)
    first = next(s for s in score["sections"] if s["kind"] == "build")
    drop, line = first["to"], _sung_line(material)
    a = drop - got.bars                                        # the build ends where the remix's drop begins
    tune = next((t for t in ("hook", "riff") if t in material.tunes), None)
    got.out.mkdir(parents=True, exist_ok=True)
    rows = {}
    for kind in got.kinds.split(","):
        if (buildups.NEEDS.get(kind) == "tune" and not tune) or (buildups.NEEDS.get(kind) == "voice" and not line):
            rows[kind] = {"left out": f"the song gives no {buildups.NEEDS[kind]}"}
            continue
        built = buildups.build(kind, a, got.bars, got.style, score["key"], voice_line=line, tune=tune,
                               music_bar=int(line[0]) if line and "music" in material.parts else None)
        whole = {**into(score, built), "master": {"lufs": -14}}
        done = render.render(whole, material, bars=(a - AROUND, drop + AROUND))
        found = figures(done.mix[done.at(a):], done.rate, whole["bpm"], got.bars, 0.5 if got.bars == 4 else 1)
        rows[kind] = {**found, "outside": outside(found, kind), "ingredients": built["ingredients"]}
        sf.write(got.out / f"{kind}.wav", done.mix, done.rate, subtype="PCM_24")
        print(kind, json.dumps(rows[kind]), flush=True)
    (got.out / "figures.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
    made = [kind for kind, row in rows.items() if "left out" not in row]
    print(len(listening_set(got.out, made, got.reference, got.bad)["pairs"]), "pairs to hear")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
