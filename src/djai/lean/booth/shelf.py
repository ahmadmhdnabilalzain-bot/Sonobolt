"""The collection round the song folders: which folders are broken, crates, what was played, search, and the track list
of a mix.

    python -m djai.lean.booth.shelf SONGS find --text nile --bpm 90-100 --camelot 8A --genre pop --min-rating 4 --crate set1
    python -m djai.lean.booth.shelf SONGS crate set1 add 03 07      # or: remove 07
    python -m djai.lean.booth.shelf SONGS broken
    python -m djai.lean.booth.shelf SONGS tracklist SCORE --format txt|csv|m3u8|cue

``crates.json`` and ``history.json`` lie beside the song folders. A crate is a named list of song numbers.
"""
from __future__ import annotations

import csv
import io
import json
from datetime import date
from pathlib import Path

from ..setplan import camelot_distance
from . import score as booth_score

PARTS = ("mix", "drums", "bass", "vocals", "other")
CRATES, HISTORY = "crates.json", "history.json"
RATE = 44100


def _json(path: Path, empty):
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else empty


def broken(songs_dir: str | Path) -> dict[str, str]:
    """Folder -> what is wrong with it, for every folder that looks like a song and cannot be played."""
    out = {}
    for folder in sorted(p for p in Path(songs_dir).iterdir() if p.is_dir()):
        missing = [f"{n}.npy" for n in PARTS if not (folder / f"{n}.npy").is_file()]
        if not (folder / "song.json").is_file():
            if len(missing) < len(PARTS):
                out[folder.name] = "no song.json"
            continue
        try:
            record = json.loads((folder / "song.json").read_text(encoding="utf-8"))
            lacking = [k for k in ("no", "bpm", "beat0", "bars") if k not in record]
        except (OSError, ValueError):
            out[folder.name] = "song.json cannot be read"
            continue
        if missing:
            out[folder.name] = "missing " + ", ".join(missing)
        elif lacking:
            out[folder.name] = "song.json has no " + ", ".join(lacking)
        elif any((folder / f"{n}.npy").stat().st_size < 128 for n in PARTS):
            out[folder.name] = "an audio file is empty"
    return out


def crates(songs_dir: str | Path) -> dict[str, list[str]]:
    return _json(Path(songs_dir) / CRATES, {})


def crate(songs_dir: str | Path, name: str, add: tuple = (), remove: tuple = ()) -> list[str]:
    """Change one crate; a crate left empty is gone. Only songs that have a folder can be added."""
    unknown = [no for no in add if not (Path(songs_dir) / no / "song.json").is_file()]
    if unknown:
        raise ValueError(f"no song folder: {', '.join(unknown)}")
    every = crates(songs_dir)
    kept = [no for no in dict.fromkeys([*every.get(name, []), *add]) if no not in remove]
    every[name] = kept
    if not kept:
        del every[name]
    (Path(songs_dir) / CRATES).write_text(json.dumps(every, ensure_ascii=False), encoding="utf-8")
    return kept


def note_played(songs_dir: str | Path, score: dict, mix: str | Path, on: str | None = None) -> None:
    """Remember the songs of a rendered mix. The same output folder again replaces its entry: it is the same mix."""
    path = Path(songs_dir) / HISTORY
    songs = sorted({p["song"] for p in score.get("plays", []) if isinstance(p.get("song"), str)})
    kept = [e for e in _json(path, []) if e["mix"] != str(mix)]
    path.write_text(json.dumps([*kept, {"mix": str(mix), "on": on or date.today().isoformat(), "songs": songs}]), encoding="utf-8")


def played(songs_dir: str | Path) -> dict[str, dict]:
    """Song -> ``{"mixes": how many it was in, "last": date}``."""
    out: dict[str, dict] = {}
    for entry in _json(Path(songs_dir) / HISTORY, []):
        for no in entry["songs"]:
            seen = out.setdefault(no, {"mixes": 0, "last": entry["on"]})
            seen["mixes"] += 1
            seen["last"] = max(seen["last"], entry["on"])
    return out


def find(listed: list[dict], *, text: str | None = None, bpm: tuple[float, float] | None = None, camelot: str | None = None,
         genre: str | None = None, min_rating: int | None = None, among: list[str] | None = None, sort: str = "no") -> list[dict]:
    """The rows of ``library.rows`` that pass every filter given. ``text`` looks in number, title, artist, album, genre,
    labels, comment, saved names and lyric lines; ``camelot`` takes keys that go with it (one step at most)."""
    def words(r: dict) -> str:
        lines = [x["text"] for s in r.get("sections") or [] for x in s.get("lines") or []]
        named = [m["name"] for kind in ("cues", "loops") for m in (r.get("notes") or {}).get(kind, [])]
        notes = r.get("notes") or {}
        return " ".join(map(str, [r["no"], r.get("title") or "", *(notes.get(k, "") for k in ("artist", "album", "genre", "comment")),
                                  *notes.get("labels", []), *named, *lines])).casefold()

    out = [r for r in listed
           if (text is None or text.casefold() in words(r))
           and (bpm is None or bpm[0] <= r["bpm"] <= bpm[1])
           and (camelot is None or (r.get("camelot") and camelot_distance(camelot, r["camelot"]) <= 1))
           and (genre is None or genre.casefold() in str((r.get("notes") or {}).get("genre", "")).casefold())
           and (min_rating is None or (r.get("notes") or {}).get("rating", 0) >= min_rating)
           and (among is None or r["no"] in among)]
    keys = {"no": lambda r: r["no"], "bpm": lambda r: r["bpm"], "key": lambda r: r.get("camelot") or "~",
            "title": lambda r: (r.get("title") or "~").casefold(), "rating": lambda r: -(r.get("notes") or {}).get("rating", 0),
            "energy": lambda r: (r.get("notes") or {}).get("energy", 99)}
    return sorted(out, key=keys[sort])


def tracklist(score: dict, listed: list[dict], form: str = "txt") -> str:
    """The songs of a score in the order they come in, each once a time it comes back after another, with the time."""
    tempo = booth_score.tempo_map(score, RATE)
    rows = {r["no"]: r for r in listed}
    tracks = []
    for play in sorted(score.get("plays", []), key=lambda p: p["at"]):
        if tracks and tracks[-1][1] == play["song"]:
            continue
        row = rows.get(play["song"]) or {}
        tracks.append((booth_score.frame(tempo, play["at"]) / RATE, play["song"], row.get("title") or f"song {play['song']}",
                       (row.get("notes") or {}).get("artist", "")))
    if form == "cue":
        out = ['TITLE "mix"', 'FILE "mix.wav" WAVE']
        for k, (at, _, title, artist) in enumerate(tracks, 1):
            n = int(at * 75)
            out += [f"  TRACK {k:02d} AUDIO", f'    TITLE "{title.replace(chr(34), chr(39))}"']
            out += [f'    PERFORMER "{artist.replace(chr(34), chr(39))}"'] if artist else []
            out += [f"    INDEX 01 {n // 4500:02d}:{n // 75 % 60:02d}:{n % 75:02d}"]
        return "\n".join(out) + "\n"
    clock = [f"{int(at // 60)}:{int(at % 60):02d}" for at, *_ in tracks]
    if form == "csv":
        sheet = io.StringIO()
        writer = csv.writer(sheet, lineterminator="\n")
        writer.writerow(["time", "number", "title", "artist"])
        writer.writerows([c, no, title, artist] for c, (_, no, title, artist) in zip(clock, tracks))
        return sheet.getvalue()
    if form == "m3u8":
        return "#EXTM3U\n" + "".join(f"#EXTINF:{round(rows.get(no, {}).get('seconds', -1))},{artist + ' - ' if artist else ''}{title}\n"
                                     f"{no}/mix.npy\n" for _, no, title, artist in tracks)
    if form != "txt":
        raise ValueError("format is txt, csv, m3u8 or cue")
    return "".join(f"{c}  {artist + ' - ' if artist else ''}{title}\n" for c, (_, _, title, artist) in zip(clock, tracks))


def main(argv=None) -> None:
    import argparse
    import sys

    from . import library

    ap = argparse.ArgumentParser(prog="djai.lean.booth.shelf")
    ap.add_argument("songs")
    sub = ap.add_subparsers(dest="do", required=True)
    f = sub.add_parser("find")
    for name in ("--text", "--bpm", "--camelot", "--genre", "--crate"):
        f.add_argument(name)
    f.add_argument("--min-rating", type=int)
    f.add_argument("--sort", default="no", choices=("no", "bpm", "key", "title", "rating", "energy"))
    c = sub.add_parser("crate")
    c.add_argument("name")
    c.add_argument("change", choices=("add", "remove", "show"))
    c.add_argument("numbers", nargs="*")
    sub.add_parser("broken")
    t = sub.add_parser("tracklist")
    t.add_argument("score")
    t.add_argument("--format", default="txt", choices=("txt", "csv", "m3u8", "cue"))
    a = ap.parse_args(argv)
    if a.do == "find":
        among = None if a.crate is None else crates(a.songs).get(a.crate, [])
        bpm = None if a.bpm is None else tuple(float(x) for x in a.bpm.split("-"))
        found = find(library.rows(a.songs), text=a.text, bpm=bpm, camelot=a.camelot, genre=a.genre,
                     min_rating=a.min_rating, among=among, sort=a.sort)
        said = library.text(found) if found else "no song passes"
    elif a.do == "crate":
        kept = crates(a.songs).get(a.name, []) if a.change == "show" else \
            crate(a.songs, a.name, **{a.change: tuple(a.numbers)})
        said = f"{a.name}: {', '.join(kept) or 'empty'}"
    elif a.do == "broken":
        said = "\n".join(f"{k}: {v}" for k, v in broken(a.songs).items()) or "no broken folder"
    else:
        score = json.loads(Path(a.score).read_text(encoding="utf-8"))
        said = tracklist(score, library.rows(a.songs), a.format).rstrip("\n")
    sys.stdout.write(said + "\n")


if __name__ == "__main__":
    main()
