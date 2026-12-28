"""A folder of new songs in, song folders out, and a report of what is not ready.

    python -m djai.lean.booth.intake INBOX SONGS [--no-words]      # INBOX/NAME/ holds one recording and a stems/ folder
    python -m djai.lean.booth.intake --ready SONGS

The parts have to be separated already. A recording that is in the collection (the same file bytes) is not made twice.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from . import deck, duplicates, notes, shelf

AUDIO = (".mp3", ".wav", ".flac", ".m4a", ".ogg")
SOURCE = "source.json"


def _sha(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        while block := f.read(1 << 20):
            digest.update(block)
    return digest.hexdigest()


def have(songs_dir: str | Path) -> dict[str, str]:
    """Recording's hash -> the song folder made from it."""
    out = {}
    for path in Path(songs_dir).glob(f"*/{SOURCE}"):
        try:
            out[json.loads(path.read_text(encoding="utf-8"))["sha256"]] = path.parent.name
        except (OSError, ValueError, KeyError):
            continue
    return out


def intake(inbox: str | Path, songs_dir: str | Path, *, sections: bool = True, make=None) -> list[str]:
    """One line a folder of ``inbox``. One that fails is said and does not stop the others."""
    make, songs_dir, said = make or deck.make, Path(songs_dir), []
    songs_dir.mkdir(parents=True, exist_ok=True)
    for folder in sorted(p for p in Path(inbox).iterdir() if p.is_dir()):
        recordings = [p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in AUDIO]
        if len(recordings) != 1 or not (folder / "stems").is_dir():
            said.append(f"{folder.name}: needs one recording and a stems folder")
            continue
        digest = _sha(recordings[0])
        if same := have(songs_dir).get(digest):
            said.append(f"{folder.name}: duplicate of song {same}, not made again")
            continue
        if (songs_dir / folder.name / "song.json").is_file():
            said.append(f"{folder.name}: there is a song {folder.name} already, from another recording")
            continue
        try:
            made = make(recordings[0], folder / "stems", songs_dir, folder.name, sections=sections)
            (Path(made) / SOURCE).write_text(json.dumps({"sha256": digest}), encoding="utf-8")
            said.append(f"{folder.name}: made")
            for a, b, score in duplicates.pairs(songs_dir, only=folder.name):
                other = b if a == folder.name else a
                said.append(f"{folder.name}: the same recording as song {other} ({score:g}), though not the same file")
        except Exception as exc:  # noqa: BLE001 - whatever one song does wrong, the others are still wanted
            said.append(f"{folder.name}: FAILED {type(exc).__name__}: {exc}")
    return said


def readiness(songs_dir: str | Path) -> list[str]:
    """What is still missing, one line a song; a song with nothing missing says ``ready``."""
    broken = shelf.broken(songs_dir)
    out = [f"{no}: BROKEN, {why}" for no, why in broken.items()]
    for path in sorted(Path(songs_dir).glob("*/song.json")):
        folder = path.parent
        if folder.name in broken or (folder / "made.json").is_file():
            continue
        record = json.loads(path.read_text(encoding="utf-8"))
        try:
            noted = notes.read(folder)
            steps = json.loads((folder / "sheet.json").read_text(encoding="utf-8")).get("steps") or {}
        except (OSError, ValueError):
            noted, steps = {}, {}
        lacking = [f"the {part} part is silent" for part, v in steps.items() if part in ("drums", "bass") and not any(v)]
        lacking += ["no song sheet"] if not steps else []
        lacking += ["no title or artist"] if not (noted.get("title") and noted.get("artist")) else []
        lacking += ["no sections"] if not (record.get("sections") or (folder / "structure.json").is_file()) else []
        lacking += ["no words"] if not (folder / "words.json").is_file() else []
        lacking += ["weak grid"] if record.get("confidence") == "low" else []
        out.append(f"{folder.name}: {', '.join(lacking) or 'ready'}")
    return out


def main(argv=None) -> None:
    import argparse
    import sys

    ap = argparse.ArgumentParser(prog="djai.lean.booth.intake")
    ap.add_argument("folders", nargs="+", metavar="FOLDER")
    ap.add_argument("--ready", action="store_true")
    ap.add_argument("--no-words", action="store_true")
    a = ap.parse_args(argv)
    if len(a.folders) != (1 if a.ready else 2):
        ap.error("INBOX SONGS, or --ready SONGS")
    said = readiness(a.folders[0]) if a.ready else intake(*a.folders, sections=not a.no_words)
    sys.stdout.write("\n".join(said) + "\n")


if __name__ == "__main__":
    main()
