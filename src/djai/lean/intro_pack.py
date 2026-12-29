"""The owner's zip: the finished intros the DJ approved, and only those.

    python -m djai.lean.cli intros pack BUILDS --approvals DIR --names LIST --out FILE.zip [--originals DIR] [--need 99] [--same 130=110]

BUILDS: the build folders (every ``*_qa.json`` or ``NN-qa.json`` in them, with its MP3 beside it). DIR: the DJ's records,
JSON files (``song_check``'s ``NN_checked.json``) whose ``verdict`` holds ``decision``, ``counts``, ``mp3_sha256`` and
``beat_one``: a song goes in only when a record says "approved", counted, for exactly the bytes of its MP3, and none says
otherwise about them. A record of a file the owner approved by ear says ``by`` "owner". The records hold titles: they are read, never packed. LIST: the originals' names, as
``intro-inputs.json`` (``files``: ``order``, ``filename``, ``sha256``) or one name a line. Two names of one file (the same
``sha256``) both go in, under each name; so do two the list holds as different files of one recording, when ``--same`` names
them: song 130 then takes the finished file of 110. ORIGINALS: the original files, to compare title and artist with; without it the
tags the build copied from them (in its report) are compared.

Every file is checked again before it goes in: it decodes to the end, beat 1 is at its start (``file_check``; where that
cannot be judged, the song goes in only when the record says beat one is "settled" by the evidence of the whole song, as a
rightly empty 1 is), its BPM tag is the grid's tempo, title and artist are the original's, and no name is used twice. A file's name in the zip is the
original's (``.mp3``).

The names are private: only song numbers and counts are printed, never a name or a path.

Limits: nothing here listens. The approval is the DJ's, the checks are measurements. An MP3 changed after its approval is
held back, whatever changed.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import tempfile
import unicodedata
import zipfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from .filehash import sha256_file

APPROVED, SETTLED, OWNER = "approved", "settled", "owner"          # what the owner approved by ear starts where he heard it start
OTHERS = ("usable", "open points", "own opening", "no usable sound", "rejected", "undecided")     # said of a file, not "yes"


@dataclass(frozen=True)
class Entry:
    number: int                  # its place in the list: all that is ever printed of it
    name: str                    # the original's file name: private
    source: str | None = None    # sha256 of the original, when the list states it


@dataclass(frozen=True)
class Build:
    mp3: Path
    report: dict


@dataclass(frozen=True)
class Result:
    packed: list[int]
    held: list[tuple[int, str]]     # (number, why)
    missing: list[int]              # in the list, no finished file
    total: int
    written: bool


def _same(name: str) -> str:
    """A name as it is compared: one Unicode form, no case (the owner's disk may not tell two apart)."""
    return unicodedata.normalize("NFC", name).casefold()


def packed_name(original: str) -> str:
    return f"{PurePosixPath(original).stem}.mp3"


def read_names(path: Path) -> list[Entry]:
    text = path.read_text(encoding="utf-8-sig")
    try:
        data = json.loads(text)
    except ValueError:
        return [Entry(i, line.strip()) for i, line in enumerate((x for x in text.splitlines() if x.strip()), 1)]
    items = data["files"] if isinstance(data, dict) else data
    return [Entry(int(x.get("order", i)), str(x["filename"]), x.get("sha256")) for i, x in enumerate(items, 1)]


def read_builds(root: Path) -> list[Build]:
    """Every report with its file; a report without one is left out (its song then counts as missing)."""
    found = []
    for report in sorted(root.rglob("*qa.json")):
        try:
            rep = json.loads(report.read_text(encoding="utf-8"))
            out = rep.get("output") or {}
            names = [out.get("name"), Path(out.get("path") or "").name,
                     report.name.replace("-qa.json", "-intro.mp3") if report.name.endswith("-qa.json") else None]
            mp3 = next((report.parent / n for n in names if n and (report.parent / n).is_file()), None)
            if mp3 and isinstance(rep.get("song"), str):
                found.append(Build(mp3, rep))
        except (OSError, ValueError, AttributeError, TypeError):
            continue
    return found


def read_records(root: Path) -> dict[str, list[tuple[str, bool, bool]]]:
    """``{sha256 of an MP3: [(decision, counts, beat one settled), ...]}`` of every record that names its file."""
    out: dict[str, list[tuple[str, bool, bool]]] = {}
    for path in sorted(root.rglob("*.json")):
        try:
            said = json.loads(path.read_text(encoding="utf-8"))["verdict"]
            if said["mp3_sha256"]:
                out.setdefault(str(said["mp3_sha256"]).lower(), []).append(
                    (str(said["decision"]), said.get("counts") is True, said.get("beat_one") == SETTLED or said.get("by") == OWNER))
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return out


def approval(digest: str, records: dict[str, list[tuple[str, bool, bool]]]) -> str | None:
    """None when the file is approved; else why it is not."""
    said = records.get(digest, [])
    if not said:
        return "no record of this exact file"
    if other := sorted({d for d, _, _ in said if d != APPROVED}):
        return f"a record says {' and '.join(other) if set(other) <= set(OTHERS) else 'something else'}"
    if not all(counts for _, counts, _ in said):
        return "approved, but the approval does not count"
    return None


# ------------------------------------------------------------------ the checks of one file
def decodes(mp3: Path) -> bool:
    """To its end, without one complaint."""
    run = subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-i", str(mp3.absolute()), "-map", "0:a", "-f", "null", "-"],
                         capture_output=True, check=False)
    return run.returncode == 0 and not run.stderr.strip()


def starts_on_one(mp3: Path, bpm: float, settled: bool = False) -> str | None:
    """``settled``: the record says the evidence of the whole song puts the 1 there: that stands where this one reading
    of the start cannot tell, never where it finds the start wrong."""
    from . import audio_io, file_check      # deferred: numpy and scipy, only needed when a file is judged

    found = file_check.check_start(audio_io.load(mp3, file_check.ASR).mean(axis=1), bpm)
    if not found.judged:
        return None if settled else "beat 1 at the start could not be judged"
    return None if found.passed else "beat 1 is not at the start"


def tags_of(mp3: Path) -> dict:
    """``title``, ``artist`` and ``bpm`` as the file carries them."""
    from .groove_export import read_tags

    run = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format_tags", "-of", "json", str(mp3.absolute())],
                         capture_output=True, check=True)
    raw = {k.lower(): str(v).strip() for k, v in json.loads(run.stdout).get("format", {}).get("tags", {}).items()}
    found = read_tags(mp3)
    return {"title": found.get("title"), "artist": found.get("artist"), "bpm": raw.get("tbpm") or raw.get("bpm")}


def check_file(build: Build, original: dict | None, settled: bool = False) -> str | None:
    """None when the file may go in; else why not. ``original``: title and artist of the original, None to take them from
    the build's report."""
    if not decodes(build.mp3):
        return "does not decode to the end"
    bpm = build.report.get("bpm")
    if not isinstance(bpm, (int, float)) or not 30 <= bpm <= 300:
        return "the report gives no grid tempo"
    tags = tags_of(build.mp3)
    try:
        if abs(float(tags["bpm"]) - bpm) > 0.005:
            return "the BPM tag is not the grid's tempo"
    except (TypeError, ValueError):
        return "no BPM tag"
    kept = original if original is not None else (build.report.get("output") or {}).get("tags")
    if kept is None:
        return "nothing to compare title and artist with"
    for key in ("title", "artist"):
        if (kept.get(key) or None) != (tags[key] or None):
            return f"the {key} tag is not the original's"
    return starts_on_one(build.mp3, float(bpm), settled)


# ------------------------------------------------------------------ choosing and packing
def choose(entries: list[Entry], builds: list[Build], records: dict, check: Callable[[Entry, Build, bool], str | None],
           digest: Callable[[Path], str] = sha256_file, same: dict[int, int] | None = None) -> tuple[list[tuple[Entry, Build]], list[tuple[int, str]], list[int]]:
    """``(what goes in, held back with why, missing)``. Pure but for ``check`` and ``digest``. ``same``: a number -> the number whose finished file is also its own."""
    names = {e.number: e.name for e in entries}
    if unknown := sorted({n for pair in (same or {}).items() for n in pair} - names.keys()):
        raise ValueError(f"not in the list: {unknown}")
    by_name: dict[str, list[Build]] = {}
    for b in builds:
        by_name.setdefault(_same(PurePosixPath(b.report["song"]).name), []).append(b)
    by_source: dict[str, list[Build]] = {}
    for e in entries:
        if e.source:
            by_source.setdefault(e.source, []).extend(by_name.get(_same(e.name), []))
    taken: set[str] = set()
    packed, held, missing = [], [], []
    for e in entries:
        candidates = by_name.get(_same(e.name)) or by_source.get(e.source or "", []) or by_name.get(_same(names.get((same or {}).get(e.number), "")), [])
        if not candidates:
            missing.append(e.number)
            continue
        hashed = {digest(b.mp3): b for b in candidates}
        fine = {h: b for h, b in hashed.items() if approval(h, records) is None}
        if not fine:
            held.append((e.number, approval(next(iter(hashed)), records) if len(hashed) == 1
                         else f"none of its {len(hashed)} files is approved"))
            continue
        if len(fine) > 1:
            held.append((e.number, f"{len(fine)} different files are approved"))
            continue
        ((approved, build),) = fine.items()
        name = _same(packed_name(e.name))
        if name in taken:
            held.append((e.number, "its file name is already used"))
            continue
        if why := check(e, build, all(settled for _, _, settled in records[approved])):
            held.append((e.number, why))
            continue
        taken.add(name)
        packed.append((e, build))
    return packed, held, missing


def _write_zip(out: Path, packed: list[tuple[Entry, Build]]) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    handle, part = tempfile.mkstemp(dir=out.parent, suffix=".part")
    os.close(handle)
    try:
        with zipfile.ZipFile(part, "w", zipfile.ZIP_STORED) as z:           # MP3 does not get smaller
            for entry, build in packed:
                z.write(build.mp3, packed_name(entry.name))
        os.replace(part, out)
    finally:
        Path(part).unlink(missing_ok=True)


def pack(builds: Path, approvals: Path, names: Path, out: Path, originals: Path | None = None, need: int = 0,
         same: dict[int, int] | None = None) -> Result:
    """With fewer than ``need`` songs no zip is written (and an older ``out`` is left as it was)."""
    from .groove_export import read_tags

    entries = read_names(names)

    def check(entry: Entry, build: Build, settled: bool) -> str | None:
        try:
            original = None
            if originals is not None:
                source = originals / entry.name
                if not source.is_file():
                    return "the original is not in the originals folder"
                original = read_tags(source)
            return check_file(build, original, settled)
        except Exception as exc:  # noqa: BLE001 -- the type only: a message may hold a name
            return f"the check failed ({type(exc).__name__})"

    packed, held, missing = choose(entries, read_builds(builds), read_records(approvals), check, same=same)
    written = bool(packed) and len(packed) >= need
    if written:
        _write_zip(out, packed)
    return Result([e.number for e, _ in packed], held, missing, len(entries), written)


def report(result: Result, need: int = 0) -> str:
    lines = [f"listed {result.total}: in {len(result.packed)}, held back {len(result.held)}, missing {len(result.missing)}"]
    lines += [f"held back {n}: {why}" for n, why in result.held]
    if result.missing:
        lines.append("missing (no finished file): " + ", ".join(map(str, result.missing)))
    if need and len(result.packed) < need:
        lines.append(f"NOT COMPLETE: {len(result.packed)} of the {need} needed. No zip written.")
    elif not result.written:
        lines.append("nothing to pack. No zip written.")
    else:
        lines.append(f"zip written with {len(result.packed)} songs" + (f" (needed {need})" if need else ""))
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="djai.lean intros pack")
    ap.add_argument("builds", type=Path)
    ap.add_argument("--approvals", type=Path, required=True)
    ap.add_argument("--names", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--originals", type=Path)
    ap.add_argument("--need", type=int, default=0)
    ap.add_argument("--same", action="append", default=[], metavar="NUMBER=OTHER", help="NUMBER is the same recording as OTHER: it gets OTHER's finished file, under its own name")
    a = ap.parse_args(argv)
    try:
        same = {int(x): int(y) for x, _, y in (pair.partition("=") for pair in a.same)}
    except ValueError:
        ap.error("--same is NUMBER=OTHER")
    for what, path in (("builds", a.builds), ("approvals", a.approvals), ("originals", a.originals)):
        if path is not None and not path.is_dir():
            ap.error(f"{what} is not a folder")
    try:
        result = pack(a.builds, a.approvals, a.names, a.out, a.originals, a.need, same)
    except (OSError, ValueError, KeyError, TypeError) as exc:       # the type only: a message may hold a name
        ap.error(f"the list could not be read or the zip not written ({type(exc).__name__})")
    print(report(result, a.need))
    return 0 if result.written else 1
