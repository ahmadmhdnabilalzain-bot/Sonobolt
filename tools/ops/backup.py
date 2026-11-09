#!/usr/bin/env python3
"""Records-only backup of the data folder (stdlib only, runs on the host).

    backup.py make DATA_DIR  > records.tar.gz        pipe it on: ... | age -r KEY | rclone rcat remote:name
    backup.py list           < records.tar.gz        names only

What goes in is an allow-list by name: invoices/, each job's job.json and attestation.json, accounts/accounts.json,
audits/*.json and the *.jsonl records (deletions, notices, strikes, blocklist, signups, orders). Anything else is left
out, and a file on the list that looks like audio (extension or content signature, the same signs as
src/djai/lean/web/self_audit.py) stops the run before a byte is written: Terms 9.4 promise no backup of any song,
stem or mix (docs/legal/DELETION-PROOF.md 2.3). restore.py applies the same rule to what it reads.
"""
from __future__ import annotations

import io
import json
import os
import stat
import sys
import tarfile
from pathlib import Path, PurePosixPath

AUDIO_EXT = {".mp3", ".wav", ".flac", ".m4a", ".mp4", ".aac", ".ogg", ".oga", ".opus", ".wma", ".aif", ".aiff",
             ".aifc", ".caf", ".webm", ".mka", ".npy", ".npz"}
SKIP_DIRS = {"uploads", "songs", "work", "out", "tmp", "cache", "models", "numba-cache"}          # where audio lives


def looks_like_audio(name: str, head: bytes) -> bool:
    """By extension, or by the first bytes: ID3, fLaC, OggS, RIFF/WAVE, ftyp, an MPEG frame sync."""
    h = head[:12]
    return (PurePosixPath(name).suffix.lower() in AUDIO_EXT or h[:3] == b"ID3" or h[:4] in (b"fLaC", b"OggS")
            or (h[:4] in (b"RIFF", b"RF64") and h[8:12] == b"WAVE") or h[4:8] == b"ftyp"
            or (len(h) > 1 and h[0] == 0xFF and (h[1] & 0xE0) == 0xE0))


def is_record(rel: str) -> bool:
    """May this path (relative, forward slashes) be in a backup? The one rule, used on both sides."""
    if any(c in rel for c in "\\:\0"):          # a separator on Windows, a drive letter, a NUL: never in a record name
        return False
    p = PurePosixPath(rel)
    parts = p.parts
    if p.is_absolute() or ".." in parts or not parts or any(x in SKIP_DIRS for x in parts[:-1]):
        return False
    if p.suffix == ".jsonl":
        return True
    if parts[0] == "invoices":
        return len(parts) >= 2 and p.suffix == ".json"
    if parts[0] == "jobs":
        return len(parts) == 3 and parts[2] in ("job.json", "attestation.json")
    if parts[0] == "audits":
        return len(parts) == 2 and p.suffix == ".json"
    return rel == "accounts/accounts.json"


MAX_JSON = 64 * 1024 * 1024          # one record file; real ones are kilobytes (accounts.json grows with accounts)
MAX_JSONL = 256 * 1024 * 1024


def check_record(rel: str, blob: bytes) -> None:
    """Refuse audio, anything over the size cap, and anything that is not the JSON it is named for. A renamed song or
    stem has no signature we know of, but it is never valid JSON, so it cannot pass as ``job.json``."""
    if looks_like_audio(rel, blob):
        raise SystemExit(f"refused: {rel!r} looks like audio; nothing was written")
    if len(blob) > (MAX_JSONL if rel.endswith(".jsonl") else MAX_JSON):
        raise SystemExit(f"refused: {rel!r} is {len(blob)} bytes, over the cap for a record; nothing was written")
    try:
        if rel.endswith(".jsonl"):          # lines end at "\n" only, as the app writes and reads them (a title may hold U+2028)
            for line in blob.split(b"\n"):
                if line.strip():
                    json.loads(line.decode("utf-8"))
        else:
            json.loads(blob.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise SystemExit(f"refused: {rel!r} is not valid JSON; nothing was written") from None


def read_regular(path: Path) -> bytes | None:
    """The bytes of a regular file, or None. Opened without following a link and checked on the open descriptor, so a
    file swapped for a link after we looked is not followed (O_NOFOLLOW; Windows has none, the earlier check stays)."""
    try:
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0))
    except OSError:          # a link (ELOOP), or gone
        return None
    with os.fdopen(fd, "rb") as f:
        return f.read() if stat.S_ISREG(os.fstat(f.fileno()).st_mode) else None


def collect(data: Path) -> list[tuple[str, bytes]]:
    """Every record under ``data``, read whole (they are small). Raises if one looks like audio."""
    out = []
    for dirpath, dirs, files in os.walk(data, followlinks=False):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for n in sorted(files):
            path = Path(dirpath) / n
            rel = path.relative_to(data).as_posix()
            if path.is_symlink() or not is_record(rel):
                continue
            blob = read_regular(path)
            if blob is None:
                continue
            if looks_like_audio(rel, blob):          # on the raw bytes: cutting a partial line must not hide it
                raise SystemExit(f"backup refused: {rel!r} looks like audio; nothing was written")
            if rel.endswith(".jsonl"):          # a line still being appended: keep whole lines only
                blob = blob[:blob.rfind(b"\n") + 1]
            try:
                check_record(rel, blob)
            except SystemExit as exc:
                raise SystemExit(f"backup {exc}") from None
            out.append((rel, blob))
    return out


def make(data: Path, sink) -> int:
    records = collect(data)          # all checks happen before the first byte goes out
    with tarfile.open(fileobj=sink, mode="w|gz") as tar:
        for rel, blob in records:
            info = tarfile.TarInfo(rel)
            info.size, info.mode = len(blob), 0o600
            tar.addfile(info, io.BytesIO(blob))
    return len(records)


def main(argv: list[str]) -> int:
    if len(argv) == 3 and argv[1] == "make":
        n = make(Path(argv[2]), sys.stdout.buffer)
        sys.stdout.buffer.flush()
        print(f"backup: {n} record files", file=sys.stderr)
        return 0
    if argv[1:] == ["list"]:
        with tarfile.open(fileobj=sys.stdin.buffer, mode="r|gz") as tar:
            for m in tar:
                print(m.name)
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
