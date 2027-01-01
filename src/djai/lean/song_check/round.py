"""The DJ's whole round on one song: build, sheet, his order, build again, sheet, until he approves it or nothing helps.

    DJAI_DJ_MODEL=<his model> python -m djai.lean.song_check.round SONG --stems STEMS_FOLDER --out OUT --number 97

``STEMS_FOLDER`` holds drums, bass, vocals and other, and the played files instrumental and beat_bass; without these two a build stops (``--four-parts``). Everything is written to ``OUT/<number>/``: one folder a build (kept: started again, a finished build is read, not made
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

import numpy as np

from .. import bar_mend, grid, groove_deck, lay_bars, written
from . import dj, engine, hearing, looks, loop, sheet


SAME_DB = -40.0                     # a bar that differs by less than this under its own level is the same bar


def run(song: Path, stems: Path, out: Path, number: str, ask: dj.Ask | None, spent=lambda: 0.0, *, rounds: int = loop.ROUNDS, cap_usd: float = loop.CAP_USD,
        sections: bool = True, structure: Path | None = None, tracker: bool = True, four_parts: bool = False, intro_only: bool = False,
        ears: hearing.Ears | None = None) -> dict:
    folder = Path(out) / number
    folder.mkdir(parents=True, exist_ok=True)
    read: dict[str, tuple] = {}
    seen: list[int] = []

    def track(path: str) -> tuple:
        if path not in read:
            read[path] = grid.estimate_beats(path)
        return read[path]

    def measure(report: dict) -> sheet.Sheet:
        found = sheet.of_build(report, song=number, track=track if tracker else None, intro_only=intro_only)
        seen.append(1)
        (folder / f"sheet-{len(seen)}.txt").write_text(sheet.as_text(found) + "\n", encoding="utf-8")
        return found

    builder = engine.Builder(song, stems, folder, sections=sections, structure=structure, four_parts=four_parts)
    record = loop.check_song(number, builder, ask, measure, rounds=rounds, cap_usd=cap_usd, spent=spent, hear=None if ears is None else ears.hear, eyes=looks.Eyes(builder.song, None if ears is None else ears.hear))
    loop.write(record, folder)
    builder.close()
    return record


def changed(before: groove_deck.Deck, after: groove_deck.Deck, named: list[tuple[int, int]]) -> str:
    """The bars of the two files outside the named ones that differ by more than ``SAME_DB`` under their own level, once the one volume change
    of the whole file is taken out (a file is levelled as a whole: louder bars laid softer turn all the others up)."""
    if list(before.bar_frames) != list(after.bar_frames):
        return f"the bar lines themselves are not the same: {len(before.bar_frames) - 1} bars at {before.bpm:g} BPM before, {len(after.bar_frames) - 1} at {after.bpm:g} after"
    pairs = {bar: tuple(np.asarray(d.mix[a:b], np.float64) for d in (before, after)) for bar, (a, b) in enumerate(zip(before.bar_frames, before.bar_frames[1:]), 1)
             if not any(p <= bar <= q for p, q in named)}
    gains = [float((x * y).sum() / (x ** 2).sum()) for x, y in pairs.values() if (x ** 2).mean() > 1e-8]
    gain = float(np.median(gains)) if gains else 1.0
    other = [bar for bar, (x, y) in pairs.items() if np.sqrt(((gain * x - y) ** 2).mean()) > 10 ** (SAME_DB / 20) * gain * np.sqrt((x ** 2).mean()) + 1e-6]
    return (f"{len(other)} of {len(pairs)} bars outside the named ones changed" + (f": {bar_mend.bar_names(other)}" if other else "")
            + f"; the whole file is {20 * np.log10(max(gain, 1e-6)):+.1f} dB against before")


def choices(report: dict) -> dict:
    """What the build chose by itself, each a place where two builds of one song can part: the tempo map, the entry, the passage, a made beat under bars of the song."""
    song, groove = report.get("one_tempo") or {}, report.get("groove") or {}
    return {"tempo map": (song.get("pulse") or {}).get("map"), "own tempo": song.get("native_bpm"), "bar_shifts": song.get("bar_shifts"), "entry bar": report.get("entry_bar"),
            "entry by": report.get("entry_source"), "version": report.get("chosen"), "intro source": report.get("source"), "passage": groove.get("segments"),
            "made beat": report.get("beat_added")}


def lay(song: Path, stems: Path, out: Path, number: str, bars: list[tuple[int, int]], *, sections: bool = True, four_parts: bool = False) -> str:
    """The song built, the named bars of the file laid again, and what the sheet says of its kicks before and after. Nobody is asked, nothing is paid."""
    builder = engine.Builder(song, stems, Path(out) / number, sections=sections, four_parts=four_parts)
    first = builder.build([])
    second = builder.build([builder.action({"repair": lay_bars.ORDER, "bars": bars}, first)])
    builder.close()
    names = ("kicks", "source_bars", "lines_on_beat", "laid_bars")
    decks = [groove_deck.load(report["deck"]) for report in (first, second) if report.get("deck")]
    outside = changed(*decks, bars) if len(decks) == 2 else "not compared: a deck is missing"
    was, now = choices(first), choices(second)
    parted = "; ".join(f"{k}: {was[k]} before, {now[k]} after" for k in was if was[k] != now[k]) or "none"
    return f"outside: {outside}\nchosen otherwise by the second build: {parted}\n" + "\n".join(f"{when} {line.name} [{line.state}] {line.says}" for when, report in (("before", first), ("after", second))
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
    ap.add_argument("--four-parts", action="store_true", help="the folder has no played files (instrumental, beat_bass): build all the same, the grid is then not final")
    ap.add_argument("--intro-only", action="store_true", help="the file is wanted as the same track with an intro: what matters to a mix alone is told and holds nothing back")
    ap.add_argument("--listen-usd", type=float, default=hearing.SONG_USD, help="most the listener may cost for this song (default %(default)s)")
    ap.add_argument("--most-listen-usd", type=float, default=hearing.RUN_USD, help="most he may cost for all songs of OUT together (default %(default)s)")
    ap.add_argument("--no-listen", action="store_true", help="nobody listens; the record then says that the file was not heard")
    ap.add_argument("--by-files", action="store_true", help="his answers come from files, nobody is called")
    ap.add_argument("--lay-bars", type=_runs, metavar="62-66,41", help="only lay these bars of the file again and print the kicks before and after; nobody is asked")
    args = ap.parse_args(argv)
    if not args.number.isalnum():
        ap.error("--number is a number or a short name of letters and digits")
    if not args.song.is_file() or not args.stems.is_dir():
        ap.error("the song or the folder of its parts is not there")
    if args.lay_bars:
        print(lay(args.song, args.stems, args.out, args.number, args.lay_bars, sections=not args.no_sections, four_parts=args.four_parts))
        return 0
    if args.by_files:
        ask, spent = dj.by_files(args.out / args.number / "questions"), lambda: 0.0
    else:
        ask, spent = dj.from_environment()
        if ask is None:
            ap.error(f"the DJ cannot be asked: set {dj.MODEL} (and DJAI_DJ_VIA=api with ANTHROPIC_API_KEY for the other door), or use --by-files")
    ears = None if args.no_listen else hearing.from_environment(args.out / "listening.json", args.number, args.listen_usd, args.most_listen_usd, kept=args.out / args.number / "heard")
    try:
        record = run(args.song, args.stems, args.out, args.number, ask, spent, rounds=args.rounds, cap_usd=args.cap_usd, sections=not args.no_sections,
                     structure=args.structure, tracker=not args.no_tracker, four_parts=args.four_parts, intro_only=args.intro_only, ears=ears)
    except written.Waiting as wait:
        print(f"song {args.number}: {wait}")
        return 2
    for k, entry in enumerate(record["rounds"], 1):
        said = entry["answer"] or {}
        print(f"  {k}: built with {', '.join(entry['actions']) or 'nothing ordered'}; faults: {', '.join(entry['sheet']['faults']) or 'none'}; "
              + (f"he says {'approved' if said.get('approved') else 'usable' if said.get('ready') else 'not usable'}, orders {said.get('repair') or 'nothing'}" if said
                 else entry.get("no_answer") or "not asked"))
    print(f"song {args.number}: {record['outcome']} by {record['by']}, ${record['usd']:.2f}, {'heard' if record['heard']['heard'] else 'NOT HEARD'} (${record['listen_usd']:.3f}), {len(record['rounds'])} round(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
