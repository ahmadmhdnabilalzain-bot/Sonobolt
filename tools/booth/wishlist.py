"""What the DJ still misses in the booth: he writes three full sets on made-up songs, and every "needs" line he gives is
collected (DJAI-573). One command, the model named by the caller, as for ``djai.lean dj``.

    PYTHONPATH=src python -m tools.booth.wishlist --out OUT --model FULL_MODEL_ID

The songs are synthetic (drums, bass, a sung tone, a chord; several tempos and keys), so his taste in songs means nothing
here and what he writes is not a mix; only what he asks of the booth is read. ``OUT/wishlist.txt`` lists each distinct wish
with the sets that asked for it. Each turn sends the whole knowledge pool: this is a paid run.
"""
from __future__ import annotations

import argparse
import logging
import os
from pathlib import Path

import numpy as np
import soundfile as sf

from djai.lean.booth import deck, dj

RATE = 44100
SETS = {      # name: (the task, the songs as (tempo, root in semitones above A))
    "house": ("A 4 minute house set for a club. Keep the floor moving.", ((120, 0), (122, 7), (124, 0), (123, 5))),
    "open format": ("A 4 minute open-format set with at least one tempo change and one surprise.",
                    ((100, 3), (128, 10), (100, 8), (95, 0))),
    "competition": ("A 4 minute championship routine: show scratching, sampling and three techniques.",
                    ((118, 2), (120, 9), (122, 2), (120, 4))),
}
log = logging.getLogger("wishlist")


def made_up_song(folder: Path, out: Path, no: str, bpm: float, root: int, bars: int = 24) -> None:
    """One synthetic recording with its stems, put on a deck as a real one is."""
    beat = 60.0 / bpm
    n = int(bars * 4 * beat * RATE)
    t = np.arange(n) / RATE
    rng = np.random.default_rng(int(no))
    hz = lambda semitones: 110.0 * 2 ** ((root + semitones) / 12)         # noqa: E731
    drums, hit = np.zeros(n), np.arange(int(0.2 * RATE)) / RATE
    for k in range(bars * 4):
        i = int(round(k * beat * RATE))
        piece = 0.6 * np.sin(2 * np.pi * 55 * hit) * np.exp(-hit / 0.05)
        if k % 4 in (1, 3):
            piece = piece + 0.2 * rng.standard_normal(len(hit)) * np.exp(-hit / 0.04)
        drums[i:i + len(hit)] += piece[: max(n - i, 0)]
    section = (t // (8 * 4 * beat)).astype(int)                          # eight bars each: quiet, sung, full
    sung = (section % 3 == 1) & ((t / beat) % 8 < 5)
    stems = {"drums": drums, "bass": 0.15 * np.sin(2 * np.pi * hz(-12) * t) * (section > 0),
             "vocals": 0.15 * np.sin(2 * np.pi * hz(12) * t) * sung,
             "other": 0.05 * sum(np.sin(2 * np.pi * hz(s) * t) for s in (12, 15, 19))}
    folder.mkdir(parents=True, exist_ok=True)
    low = stems["drums"] + stems["bass"]
    played = {"instrumental": low + stems["other"], "beat_bass": low}         # what the booth plays (DJAI-626)
    for name, x in {**stems, **played, "song": sum(stems.values())}.items():
        sf.write(folder / f"{name}.wav", np.stack((x, x), 1).astype(np.float32), RATE, subtype="FLOAT")
    beats = np.arange(0, n / RATE - 0.05, beat)
    deck.make(folder / "song.wav", folder, out, no, beats=(beats, beats[::4]), sections=False)


def wishes(turns: list[dict]) -> list[str]:
    return [str(w).strip() for turn in turns for w in turn.get("needs") or [] if str(w).strip()]


def run(out: str | Path, ask, sets: dict = SETS, *, rounds: int = 3, bars: int = 24) -> dict[str, list[str]]:
    """``{wish: [the sets that asked]}``, also written to ``out/wishlist.txt``."""
    out = Path(out)
    found: dict[str, list[str]] = {}
    for name, (task, songs) in sets.items():
        root = out / name.replace(" ", "_")
        for k, (bpm, key) in enumerate(songs, 1):
            if not (root / "songs" / f"{k:02d}" / "song.json").is_file():
                made_up_song(root / "rec" / f"{k:02d}", root / "songs", f"{k:02d}", bpm, key, bars)
        made = dj.make(task, root / "songs", root / "out", ask, competition=name == "competition", rounds=rounds)
        for wish in wishes(made["turns"]):
            found.setdefault(wish, [])
            if name not in found[wish]:
                found[wish].append(name)
        lines = [f"- {wish}  [{', '.join(by)}]" for wish, by in sorted(found.items(), key=lambda x: -len(x[1]))]
        (out / "wishlist.txt").write_text("\n".join(lines or ["(no wish)"]) + "\n", encoding="utf-8")
        log.info("set %s: %d turns, %d wishes so far", name, len(made["turns"]), len(found))
    return found


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="tools.booth.wishlist")
    ap.add_argument("--out", required=True)
    ap.add_argument("--model", default=os.environ.get("DJAI_DJ_MODEL"), help="the one model that may answer (or DJAI_DJ_MODEL)")
    a = ap.parse_args(argv)
    if not a.model:
        ap.error("name the DJ's model: --model or DJAI_DJ_MODEL")
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    run(a.out, dj.closed_book(a.model))


if __name__ == "__main__":
    main()
