"""Sheets of songs that are already built: ``python -m djai.lean.song_check FOLDER ... --out SHEETS``.

``FOLDER``: where a build wrote ``<song>_qa.json``, its MP3 and ``<song>_work``; every song in it is read. One ``song-NN.txt`` a song, a number and no title, no
words of the song, no audio; ``numbers.json`` beside the folders, not among the sheets, says which file each number is and stays on the machine. Builds nothing, asks nobody.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .. import grid
from . import engine, sheet

SUFFIX = "_qa.json"


def reports(folders: list[Path]) -> list[Path]:
    return sorted(p for folder in folders for p in folder.rglob(f"*{SUFFIX}"))


def read(path: Path, number: str, *, source: Path | None = None, stems: Path | None = None, structure: Path | None = None, tracker: bool = True, intro_only: bool = False) -> sheet.Sheet:
    stem = path.name[:-len(SUFFIX)]
    report = json.loads(path.read_text(encoding="utf-8"))
    told = (report.get("output") or {}).get("path")
    if told and not Path(told).is_file() and (here := path.parent / Path(told).name).is_file():      # the folder was moved
        report["output"]["path"] = str(here)
    if report.get("deck") and not Path(report["deck"]).is_dir():
        report["deck"] = str(path.parent / f"{stem}_deck") if (path.parent / f"{stem}_deck").is_dir() else None
    report = engine.with_origin(report, path.parent / f"{stem}_work", source, stems, structure=structure)
    return sheet.of_build(report, song=number, track=grid.estimate_beats if tracker else None, intro_only=intro_only)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m djai.lean.song_check", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folders", nargs="+", type=Path, help="build folders")
    ap.add_argument("--out", type=Path, required=True, help="folder for the sheets")
    ap.add_argument("--source", type=Path, help="the untouched song, when a single song is read and its build no longer says where it is")
    ap.add_argument("--stems", type=Path, help="with --source: the folder of its separated parts")
    ap.add_argument("--structure", type=Path, help="when a single song is read: its folder with structure.json and vocals.npy, for its sung lines (no word is written)")
    ap.add_argument("--no-tracker", action="store_true", help="leave the beat tracker out (faster, one witness fewer for every bar)")
    ap.add_argument("--intro-only", action="store_true", help="the file is wanted as the same track with an intro: what matters to a mix alone is told as a note")
    args = ap.parse_args(argv)
    found = reports(args.folders)
    if not found:
        ap.error(f"no *{SUFFIX} under the given folders")
    if (args.source or args.structure) and len(found) != 1:
        ap.error(f"--source and --structure go with one song, {len(found)} were found")
    args.out.mkdir(parents=True, exist_ok=True)
    failed, names = 0, {}
    for k, path in enumerate(found, 1):
        number = f"{k:02d}"
        names[number] = str(path)
        try:
            text = sheet.as_text(read(path, number, source=args.source, stems=args.stems, structure=args.structure, tracker=not args.no_tracker, intro_only=args.intro_only))
        except Exception as exc:  # noqa: BLE001 - one bad song does not stop the others, and it is said
            failed += 1
            text = f"SONG {number}: no sheet, {type(exc).__name__}"            # the message may hold a file name
        (args.out / f"song-{number}.txt").write_text(text + "\n", encoding="utf-8")
        print(text.splitlines()[0])
    (args.out.parent / f"{args.out.name}-numbers.json").write_text(json.dumps(names, indent=1, ensure_ascii=False), encoding="utf-8")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
