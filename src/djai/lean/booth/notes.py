"""What is known and noted about one song, kept beside it in ``notes.json``: its tags, a rating, an energy mark, labels,
a comment, and saved cues and loops with names. The song's audio is never touched.

    python -m djai.lean.booth.notes SONG_FOLDER show
    python -m djai.lean.booth.notes SONG_FOLDER tags RECORDING          # title, artist, genre ... of the file
    python -m djai.lean.booth.notes SONG_FOLDER set rating=4 energy=7 labels=wedding,arabic comment="..."
    python -m djai.lean.booth.notes SONG_FOLDER cue 17 "drop" --comment "after the fill"
    python -m djai.lean.booth.notes SONG_FOLDER loop 33 4 "horns"
    python -m djai.lean.booth.notes SONG_FOLDER censor 12.5 1 "word"       # bar 12, third beat, one beat
    python -m djai.lean.booth.notes SONG_FOLDER forget "horns"

Bars are counted from 1, as in the song sheet. Tags read from a file do not replace what was set by hand.
"""
from __future__ import annotations

import json
from pathlib import Path

from .. import groove_export

NAME = "notes.json"
TEXT = ("title", "artist", "album", "genre", "year", "language", "comment")
MARKS = {"rating": (0, 5), "energy": (1, 10)}


def read(folder: str | Path) -> dict:
    """The notes, ``{}`` where none are kept. A file that cannot be read raises ``ValueError``: it is not written over."""
    path = Path(folder) / NAME
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} is not a set of notes")
    return data


def _write(folder: Path, data: dict) -> dict:
    (folder / NAME).write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    return data


def set_fields(folder: str | Path, **fields) -> dict:
    """Set tags and marks; an empty value takes one away."""
    data = read(folder)
    for key, value in fields.items():
        if key in MARKS and value not in ("", None):
            low, high = MARKS[key]
            value = int(value)
            if not low <= value <= high:
                raise ValueError(f"{key} is {low} to {high}")
        elif key == "labels":
            value = sorted({x.strip() for x in (value.split(",") if isinstance(value, str) else value or []) if x.strip()})
        elif key not in TEXT and key not in MARKS:
            raise ValueError(f"no field {key!r}: {', '.join((*TEXT, *MARKS, 'labels'))}")
        if value in ("", None, []):
            data.pop(key, None)
        else:
            data[key] = value
    return _write(Path(folder), data)


def tags_from(folder: str | Path, recording: str | Path) -> dict:
    """Take title, artist, album, genre and year from the recording's own tags, where the notes have none yet."""
    found, data = groove_export.read_tags(recording), read(folder)
    for key in TEXT:
        if key != "comment" and found.get(key) and not data.get(key):
            data[key] = found[key]
    return _write(Path(folder), data)


def _place(folder: str | Path, kind: str, mark: dict) -> dict:
    record = json.loads((Path(folder) / "song.json").read_text(encoding="utf-8"))
    if not (1 <= mark["bar"] and mark["bar"] + mark.get("bars", 0) <= record["bars"] + 1):
        raise ValueError(f"the song has bars 1 to {record['bars']}")
    if not mark["name"].strip():
        raise ValueError("a saved place needs a name")
    data = read(folder)
    data[kind] = sorted([m for m in data.get(kind, []) if m["name"] != mark["name"]] + [mark], key=lambda m: m["bar"])
    return _write(Path(folder), data)


def add_cue(folder: str | Path, bar: float, name: str, comment: str = "") -> dict:
    return _place(folder, "cues", {"bar": bar, "name": name, **({"comment": comment} if comment else {})})


def add_loop(folder: str | Path, bar: float, bars: float, name: str) -> dict:
    if bars <= 0:
        raise ValueError("a loop has a length")
    return _place(folder, "loops", {"bar": bar, "bars": bars, "name": name})


def add_censor(folder: str | Path, bar: float, beats: float, word: str) -> dict:
    """A place in the song to silence or play backwards, kept with the song. The DJ writes it into his score."""
    if beats <= 0:
        raise ValueError("a censored place has a length")
    return _place(folder, "censor", {"bar": bar, "beats": beats, "name": word})


def forget(folder: str | Path, name: str) -> dict:
    data = read(folder)
    for kind in ("cues", "loops", "censor"):
        if kind in data:
            data[kind] = [m for m in data[kind] if m["name"] != name]
    return _write(Path(folder), data)


def saved_text(data: dict) -> list[str]:
    """His own cues and loops, one line each."""
    return [f"cue bar {c['bar']:g} \"{c['name']}\"" + (f": {c['comment']}" if c.get("comment") else "") for c in data.get("cues", [])] + \
           [f"loop bar {m['bar']:g}, {m['bars']:g} bars \"{m['name']}\"" for m in data.get("loops", [])] + \
           [f"censor at bar {m['bar']:g}, {m['beats']:g} beats: \"{m['name']}\"" for m in data.get("censor", [])]


def main(argv=None) -> None:
    import argparse
    import sys

    ap = argparse.ArgumentParser(prog="djai.lean.booth.notes")
    ap.add_argument("folder")
    sub = ap.add_subparsers(dest="do", required=True)
    sub.add_parser("show")
    sub.add_parser("tags").add_argument("recording")
    sub.add_parser("set").add_argument("fields", nargs="+", metavar="key=value")
    cue = sub.add_parser("cue")
    cue.add_argument("bar", type=float)
    cue.add_argument("name")
    cue.add_argument("--comment", default="")
    loop = sub.add_parser("loop")
    loop.add_argument("bar", type=float)
    loop.add_argument("bars", type=float)
    loop.add_argument("name")
    censor = sub.add_parser("censor")
    censor.add_argument("bar", type=float)
    censor.add_argument("beats", type=float)
    censor.add_argument("word")
    sub.add_parser("forget").add_argument("name")
    a = ap.parse_args(argv)
    if a.do == "show":
        data = read(a.folder)
    elif a.do == "tags":
        data = tags_from(a.folder, a.recording)
    elif a.do == "set":
        data = set_fields(a.folder, **dict(f.partition("=")[::2] for f in a.fields))
    elif a.do == "cue":
        data = add_cue(a.folder, a.bar, a.name, a.comment)
    elif a.do == "loop":
        data = add_loop(a.folder, a.bar, a.bars, a.name)
    elif a.do == "censor":
        data = add_censor(a.folder, a.bar, a.beats, a.word)
    else:
        data = forget(a.folder, a.name)
    sys.stdout.write(json.dumps(data, ensure_ascii=False, indent=1) + "\n")


if __name__ == "__main__":
    main()
