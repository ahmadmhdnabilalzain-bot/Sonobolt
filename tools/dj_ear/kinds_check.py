"""Do our free checks see the listener-only faults? Measured, not read from code.

    PYTHONPATH=<src with djai.lean.booth>:. python -m tools.dj_ear.kinds_check --set DIR --songs DIR_OF_MP3 --out R.json

The booth check gets each file as a one-deck mix with its bar lines, a join where there is one and htdemucs channels; a
fault counts as found when a check fails on the faulty file and not on its unfaulted twin. Also measured: each tone band
against (a) the same stretch of the song alone and (b) the whole song.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf

from djai.lean.booth import check

from . import kinds
from .kinds import RATE

SAME_STRETCH_DB = 1.0        # fixed before looking: a band this far over the song's own stretch is a fault


def channels(path: Path) -> dict[str, np.ndarray]:
    with tempfile.TemporaryDirectory() as folder:
        subprocess.run([sys.executable, "-m", "demucs", "-n", "htdemucs", "--float32", "-o", folder, str(path)],
                       check=True, capture_output=True)
        base = Path(folder) / "htdemucs" / path.stem
        return {f"1.{n}": sf.read(base / f"{n}.wav", dtype="float32")[0] for n in ("vocals", "bass", "drums", "other")}


def fails(path: Path, row: dict) -> list[str]:
    x = sf.read(path, dtype="float32")[0]
    bar = row["bar_frames"]
    bars = [i * bar for i in range(kinds.BARS + 1) if i * bar <= len(x)]
    plan = {"bars": bars, "bpm": [round(240 * RATE / bar)] * (len(bars) - 1),
            "decks": [{"song": "a", "from_bar": 1, "to_bar": len(bars), "channel": 1}], "joins": []}
    if row["kind"] == "scrambled_join":
        plan["joins"] = [{"from_bar": kinds.BARS // 2 + 1, "to_bar": kinds.BARS // 2 + 1}]
    parts = {k: v[:len(x)] for k, v in channels(path).items()}
    return sorted(c.name for c in check.check_mix(x, RATE, plan, parts) if c.judged and not c.passed)


def main() -> None:
    parser = argparse.ArgumentParser(prog="dj_ear.kinds_check")
    for name in ("set", "songs", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    rows = json.loads((args.set / "truth.json").read_text())
    paths = sorted(args.songs.glob("*.mp3"))
    songs: dict[int, np.ndarray] = {}
    out = []
    for row in rows:
        name = f"{row['name']}.wav"
        got = {"name": row["name"], "kind": row["kind"], "faulty": row["faulty"], "fails": fails(args.set / name, row)}
        if row["faulty"]:
            got["twin_fails"] = fails(args.set / "twins" / name, row)
        if row["kind"] in kinds.BANDS:
            n = row["song"]
            if n not in songs:
                raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(paths[n]), "-f", "f32le", "-ac", "2", "-ar",
                                      str(RATE), "-"], check=True, capture_output=True).stdout
                songs[n] = np.frombuffer(raw, np.float32).reshape(-1, 2).astype(np.float64)
            x = sf.read(args.set / name)[0]
            band = kinds.BANDS[row["kind"]]
            own = songs[n][row["start"]:row["start"] + len(x)]
            got["over_stretch_db"] = round(kinds.band_db(x, band) - kinds.band_db(own, band), 2)
            got["over_song_db"] = round(kinds.band_db(x, band) - kinds.band_db(songs[n], band), 2)
        out.append(got)
        args.out.write_text(json.dumps(out))
        print(len(out), flush=True)
    print(json.dumps(report(out), indent=1))


def report(out: list[dict]) -> dict:
    result = {}
    for kind in kinds.KINDS:
        bad = [r for r in out if r["kind"] == kind and r["faulty"]]
        good = [r for r in out if r["kind"] == kind and not r["faulty"]]
        new = [set(r["fails"]) - set(r["twin_fails"]) for r in bad]
        row = {"found": sum(map(bool, new)), "faulty": len(bad), "by": sorted(set().union(*new)) if new else [],
               "clean_flagged": sum(bool(r["fails"]) for r in good), "clean": len(good),
               "clean_flagged_by": sorted({n for r in good for n in r["fails"]})}
        if kind in kinds.BANDS:
            row["same_stretch"] = {"found": sum(r["over_stretch_db"] > SAME_STRETCH_DB for r in bad),
                                   "false": sum(r["over_stretch_db"] > SAME_STRETCH_DB for r in good)}
            # the whole-song line is chosen on these files, so it flatters itself
            best = max((sum(r["over_song_db"] > t for r in bad) + sum(r["over_song_db"] <= t for r in good), t)
                       for t in np.arange(-6, 8, 0.25))
            row["whole_song_best"] = {"right": int(best[0]), "of": len(bad) + len(good), "line_db": float(best[1])}
        result[kind] = row
    return result


if __name__ == "__main__":
    main()
