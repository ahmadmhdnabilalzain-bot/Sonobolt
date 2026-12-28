"""The DJ's whole round on one song: build, sheet, his order, build again, sheet, until he approves it or nothing helps.

    DJAI_DJ_MODEL=<his model> python -m djai.lean.song_check.round SONG --stems STEMS_FOLDER --out OUT --number 97

``STEMS_FOLDER`` holds drums, bass, vocals and other. Everything is written to ``OUT/<number>/``: one folder a build (kept: started again, a finished build is read, not made
again), ``sheet-1.txt`` ... (what he read each time, no title and no word), and ``<number>_checked.json`` (every round's order and answer, and ``verdict`` with the file's sha256).
The last line printed is the outcome. ``--by-files``: he is not called; his question lies in ``OUT/<number>/questions`` and the command goes on when the answer is there.

What leaves the machine: his question, in numbers and fixed words, by the door of ``structure.dj_doors``; and, unless ``--no-sections`` or ``DJAI_LYRICS_REF=0``, title, artist and
length of the song to the lyrics index. Never audio: no listener is asked. What costs money: his answers alone, stopped at ``--cap-usd`` before the next question (one answer can
pass it).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .. import grid, lay_bars, written
from . import dj, engine, loop, sheet


def run(song: Path, stems: Path, out: Path, number: str, ask: dj.Ask | None, spent=lambda: 0.0, *, rounds: int = loop.ROUNDS, cap_usd: float = loop.CAP_USD,
        sections: bool = True, structure: Path | None = None, tracker: bool = True) -> dict:
    folder = Path(out) / number
    folder.mkdir(parents=True, exist_ok=True)
    read: dict[str, tuple] = {}
    seen: list[int] = []

    def track(path: str) -> tuple:
        if path not in read:
            read[path] = grid.estimate_beats(path)
        return read[path]

    def measure(report: dict) -> sheet.Sheet:
        found = sheet.of_build(report, song=number, track=track if tracker else None)
        seen.append(1)
        (folder / f"sheet-{len(seen)}.txt").write_text(sheet.as_text(found) + "\n", encoding="utf-8")
        return found

    builder = engine.Builder(song, stems, folder, sections=sections, structure=structure)
    record = loop.check_song(number, builder, ask, measure, rounds=rounds, cap_usd=cap_usd, spent=spent)
    loop.write(record, folder)
    builder.close()
    return record


def lay(song: Path, stems: Path, out: Path, number: str, bars: list[tuple[int, int]], *, sections: bool = True) -> str:
    """The song built, the named bars of the file laid again, and what the sheet says of its kicks before and after. Nobody is asked, nothing is paid."""
    builder = engine.Builder(song, stems, Path(out) / number, sections=sections)
    first = builder.build([])
    second = builder.build([builder.action({"repair": lay_bars.ORDER, "bars": bars}, first)])
    builder.close()
    names = ("kicks", "source_bars", "lines_on_beat", "laid_bars")
    return "\n".join(f"{when} {line.name} [{line.state}] {line.says}" for when, report in (("before", first), ("after", second))
                     for line in sheet.of_build(report, song=number).lines if line.name in names)


def _runs(told: str) -> list[tuple[int, int]]:
    return [(int(a), int(b or a)) for a, _, b in (part.strip().partition("-") for part in told.split(","))]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m djai.lean.song_check.round", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("song", type=Path)
    ap.add_argument("--stems", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--number", required=True, help="what the song is called everywhere: a number, never its title")
    ap.add_argument("--structure", type=Path, help="its folder with structure.json and vocals.npy, when there is one")
    ap.add_argument("--rounds", type=int, default=loop.ROUNDS, help="questions at most (default %(default)s)")
    ap.add_argument("--cap-usd", type=float, default=loop.CAP_USD, help="no further question once his answers cost this (default %(default)s)")
    ap.add_argument("--no-sections", action="store_true", help="no section map: no words are read and no lyrics looked up")
    ap.add_argument("--no-tracker", action="store_true")
    ap.add_argument("--by-files", action="store_true", help="his answers come from files, nobody is called")
    ap.add_argument("--lay-bars", type=_runs, metavar="62-66,41", help="only lay these bars of the file again and print the kicks before and after; nobody is asked")
    args = ap.parse_args(argv)
    if not args.number.isalnum():
        ap.error("--number is a number or a short name of letters and digits")
    if not args.song.is_file() or not args.stems.is_dir():
        ap.error("the song or the folder of its parts is not there")
    if args.lay_bars:
        print(lay(args.song, args.stems, args.out, args.number, args.lay_bars, sections=not args.no_sections))
        return 0
    if args.by_files:
        ask, spent = dj.by_files(args.out / args.number / "questions"), lambda: 0.0
    else:
        ask, spent = dj.from_environment()
        if ask is None:
            ap.error(f"the DJ cannot be asked: set {dj.MODEL} (and DJAI_DJ_VIA=api with ANTHROPIC_API_KEY for the other door), or use --by-files")
    try:
        record = run(args.song, args.stems, args.out, args.number, ask, spent, rounds=args.rounds, cap_usd=args.cap_usd, sections=not args.no_sections,
                     structure=args.structure, tracker=not args.no_tracker)
    except written.Waiting as wait:
        print(f"song {args.number}: {wait}")
        return 2
    for k, entry in enumerate(record["rounds"], 1):
        said = entry["answer"] or {}
        print(f"  {k}: built with {', '.join(entry['actions']) or 'nothing ordered'}; faults: {', '.join(entry['sheet']['faults']) or 'none'}; "
              + (f"he says {'approved' if said.get('approved') else 'usable' if said.get('ready') else 'not usable'}, orders {said.get('repair') or 'nothing'}" if said
                 else entry.get("no_answer") or "not asked"))
    print(f"song {args.number}: {record['outcome']} by {record['by']}, ${record['usd']:.2f}, {len(record['rounds'])} round(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
