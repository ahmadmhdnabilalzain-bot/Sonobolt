"""Runs the free measures of ``BOOTH-CHECKS.md`` on real booth mixes: development fixes the thresholds, held out is measured.

``python -m tools.dj_ear.booth_checks --songs DIR --out DIR`` (``DIR`` of songs: ``booth.deck`` folders 01..13). Writes
``report.json`` with counts; audio stays in ``--out``, outside the repository.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

from djai.lean.booth import engine, score as booth_score, song as deck_song

from . import booth_measures as measures, booth_mix, kinds

DEVELOPMENT, HELD_OUT = range(1, 7), range(7, 14)
TONE_DB = 1.0               # as in the listening set's measure
FAULTS = ("clean", "muddy", "harsh", "robot", "scramble")


def ring(numbers: range) -> list[tuple[str, str]]:
    names = [f"{n:02d}" for n in numbers]
    return list(zip(names, names[1:] + names[:1]))


def faulted(mix: np.ndarray, frames: list[int], folder: Path) -> dict[str, np.ndarray]:
    """The mix clean and with each fault in all of it. Clean and robot both go through the same split and sum."""
    voice, rest = kinds.separate(mix)
    scrambled = mix.copy()
    for a, b in zip(frames[:-1], frames[1:]):
        scrambled = kinds.scramble(scrambled, a, b - a)
    out = {"clean": mix, "resummed": voice + rest, "robot": kinds.robot(voice) + rest, "scramble": scrambled}
    out.update({name: kinds.boost(mix, band) for name, band in kinds.BANDS.items()})
    for name, audio in out.items():
        sf.write(folder / f"{name}.wav", audio, booth_mix.RATE, subtype="FLOAT")
    return out


def one(a, b, key: int, folder: Path, cache: Path) -> dict:
    """Every block's and bar's measured values for one mix, clean and faulty."""
    folder.mkdir(parents=True, exist_ok=True)
    songs = {a.no: a, b.no: b}
    score = booth_mix.score_of(a, b, key)
    refused, _ = booth_score.check(score, songs, booth_mix.RATE)
    if refused:
        raise ValueError("; ".join(refused))
    rendered = engine.render(score, songs, cache=cache)
    tempo = booth_score.tempo_map(score, booth_mix.RATE)
    frames = [booth_score.frame(tempo, bar) for bar in range(1, booth_mix.BARS + 2)]
    mix = np.zeros((frames[-1], 2))
    mix[:min(len(rendered.audio), frames[-1])] = rendered.audio[:frames[-1]]
    files = faulted(mix, frames, folder)
    heard_voice = {name: kinds.separate(files[name])[0] for name in ("resummed", "robot")}

    parts = {part: [booth_mix.reference_bar(score, songs, frames, bar, part) for bar in range(1, booth_mix.BARS + 1)]
             for part in ("mix", "vocals")}
    total = {part: np.concatenate([sum(plays) for plays in bars]) for part, bars in parts.items()}
    loud = measures.loudest(total["vocals"])

    blocks, bars = [], []
    for k in range(booth_mix.BARS // booth_mix.BLOCK):
        first = k * booth_mix.BLOCK
        span = slice(frames[first], frames[first + booth_mix.BLOCK])
        row = {"moved": any(booth_mix.tone_moved(score, first + i + 1) for i in range(booth_mix.BLOCK))}
        for name, band in kinds.BANDS.items():
            pieces = [y for bar in parts["mix"][first:first + booth_mix.BLOCK] for y in bar]
            power = [(10 ** (kinds.band_db(y, band) / 10) * np.mean(y ** 2), np.mean(y ** 2), len(y)) for y in pieces]
            share = sum(p * n for p, _, n in power) / sum(t * n for _, t, n in power)
            for fault in ("clean", name):
                row[f"{name}_{fault}_db"] = kinds.band_db(files[fault][span], band) - float(10 * np.log10(share))
        frames_sung = measures.voiced_frames(total["vocals"][span], total["mix"][span], loud)
        for fault, name in (("clean", "resummed"), ("robot", "robot")):
            row[f"voice_{fault}"] = measures.voice_match(heard_voice[name][span], total["vocals"][span], frames_sung)
        blocks.append(row)
    for i in range(booth_mix.BARS):
        span = slice(frames[i], frames[i + 1])
        written = measures.beats_of(total["mix"][span])
        row = {"shows": measures.order_shows(written)}
        for fault in ("clean", "scramble"):
            row[fault] = measures.beat_margin(measures.likeness(measures.beats_of(files[fault][span]), written))
        bars.append(row)
    return {"blocks": blocks, "bars": bars}


def count(flags: list[bool]) -> str:
    return f"{sum(flags)}/{len(flags)}"


def report(mixes: list[dict], voice_at: float, order_at: float) -> dict:
    blocks = [b for m in mixes for b in m["blocks"]]
    plain = [b for b in blocks if not b["moved"]]
    out = {"blocks": len(blocks), "blocks_with_tone_moves": len(blocks) - len(plain)}
    for name in kinds.BANDS:
        for rule, group in (("rule_a_all", blocks), ("rule_b_unmoved", plain)):
            out[f"{name}_{rule}"] = {
                "found": count([b[f"{name}_{name}_db"] > TONE_DB for b in group]),
                "clean_flagged": count([b[f"{name}_clean_db"] > TONE_DB for b in group])}
        out[f"{name}_clean_flagged_on_moved"] = count([b[f"{name}_clean_db"] > TONE_DB for b in blocks if b["moved"]])
    sung = [b for b in blocks if b["voice_clean"] is not None]
    out["own_voice"] = {"judged": f"{len(sung)}/{len(blocks)}",
                        "found": count([b["voice_robot"] < voice_at for b in sung]),
                        "clean_flagged": count([b["voice_clean"] < voice_at for b in sung])}
    bars = [b for m in mixes for b in m["bars"]]
    shown = [b for b in bars if b["shows"]]
    out["beat_order"] = {"judged": f"{len(shown)}/{len(bars)}",
                         "found": count([b["scramble"] > order_at for b in shown]),
                         "clean_flagged": count([b["clean"] > order_at for b in shown])}
    return out


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--songs", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    mixes = {}
    for group, numbers in (("development", DEVELOPMENT), ("held_out", HELD_OUT)):
        mixes[group] = []
        for k, (first, second) in enumerate(ring(numbers)):
            done = a.out / f"{group}-{k + 1}.json"                     # a stopped run goes on from here
            if not done.is_file():
                songs = [deck_song.load(a.songs / no) for no in (first, second)]
                row = one(*songs, 1 if k % 2 == 0 else -1, a.out / f"{group}-{k + 1}", a.out / "cache")
                done.write_text(json.dumps(row, default=float), encoding="utf-8")
            mixes[group].append(json.loads(done.read_text(encoding="utf-8")))
            print(f"{group} mix {k + 1}", file=sys.stderr, flush=True)
    dev = mixes["development"]
    voiced = [b for m in dev for b in m["blocks"] if b["voice_clean"] is not None]
    voice_at = measures.threshold([b["voice_robot"] for b in voiced], [b["voice_clean"] for b in voiced])
    order_at = measures.threshold([b["clean"] for m in dev for b in m["bars"]],
                                  [b["scramble"] for m in dev for b in m["bars"]])
    result = {"thresholds": {"voice": round(voice_at, 3), "beat_order": round(order_at, 3), "tone_db": TONE_DB},
              **{group: report(rows, voice_at, order_at) for group, rows in mixes.items()}}
    (a.out / "report.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
