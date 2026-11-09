#!/usr/bin/env python3
"""Put a records backup back (stdlib only, runs on the host).

    ... | age -d -i key.txt | restore.py DATA_DIR [--force]

The archive is checked member by member before anything is written: only regular files that pass backup.is_record,
nothing that looks like audio, no path outside DATA_DIR. One bad member refuses the whole archive. DATA_DIR must be
new or empty unless --force. No folder or file on the way down may be a symbolic link (a planted link would send a
write outside DATA_DIR), and each file is written to a temporary name in its own folder and renamed into place, which
replaces a link rather than following it. Afterwards: chown -R 1000:1000 DATA_DIR (the image's user).
"""
from __future__ import annotations

import os
import secrets
import sys
import tarfile
from pathlib import Path, PurePosixPath

from backup import MAX_JSONL, check_record, is_record

MAX_MEMBERS = 1_000_000          # invoices, jobs and log files over the years; a crafted archive cannot exceed this
MAX_TOTAL = 1024 * 1024 * 1024          # all members together: they are held in memory until every one has passed


def read_archive(src) -> list[tuple[str, bytes]]:
    records, total = [], 0
    with tarfile.open(fileobj=src, mode="r|gz") as tar:
        for m in tar:
            total += m.size
            if (not m.isreg() or not is_record(m.name) or m.size > MAX_JSONL or len(records) >= MAX_MEMBERS
                    or total > MAX_TOTAL):
                raise SystemExit(f"restore refused: unexpected or oversized archive member {m.name!r}; nothing was written")
            blob = tar.extractfile(m).read()
            try:
                check_record(m.name, blob)
            except SystemExit as exc:
                raise SystemExit(f"restore {exc}") from None
            records.append((m.name, blob))
    return records


def _checked_parent(target: Path, rel: str, create: bool) -> Path:
    """The folder for ``rel`` under ``target``, every component checked to be a real folder, never a link."""
    cur = target
    for part in PurePosixPath(rel).parts[:-1]:
        cur = cur / part
        if cur.is_symlink():
            raise SystemExit(f"restore refused: {cur} is a symbolic link; nothing was written")
        if create:
            cur.mkdir(exist_ok=True)
            if cur.is_symlink():          # swapped between the check and the mkdir
                raise SystemExit(f"restore refused: {cur} is a symbolic link; nothing was written")
        if cur.exists() and not cur.is_dir():
            raise SystemExit(f"restore refused: {cur} is not a folder; nothing was written")
    if not cur.resolve().is_relative_to(target):
        raise SystemExit(f"restore refused: {rel!r} leaves {target}; nothing was written")
    return cur


def restore(src, target: Path, force: bool = False) -> int:
    records = read_archive(src)
    if target.is_symlink():
        raise SystemExit(f"restore refused: {target} is a symbolic link; nothing was written")
    if target.exists() and not target.is_dir():
        raise SystemExit(f"restore refused: {target} is not a folder; nothing was written")
    if not force and target.is_dir() and any(target.iterdir()):
        raise SystemExit(f"restore refused: {target} is not empty (use --force); nothing was written")
    target.mkdir(parents=True, exist_ok=True)
    target = target.resolve()
    for rel, _ in records:          # every path checked before the first byte is written
        dest = _checked_parent(target, rel, create=False).joinpath(PurePosixPath(rel).name)
        if dest.is_symlink():
            raise SystemExit(f"restore refused: {rel} is a symbolic link; nothing was written")
        if dest.is_dir():
            raise SystemExit(f"restore refused: {rel} exists as a folder; nothing was written")
    for rel, blob in records:
        folder = _checked_parent(target, rel, create=True)
        dest = folder / PurePosixPath(rel).name
        tmp = folder / f".restore-{secrets.token_hex(8)}"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0), 0o600)
        with os.fdopen(fd, "wb") as f:
            f.write(blob)
        os.replace(tmp, dest)          # replaces a link at dest, never writes through it
    return len(records)


def main(argv: list[str]) -> int:
    args = [a for a in argv[1:] if a != "--force"]
    if len(args) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    n = restore(sys.stdin.buffer, Path(args[0]), "--force" in argv)
    print(f"restored {n} record files into {args[0]}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
