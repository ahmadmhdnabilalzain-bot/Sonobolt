#!/usr/bin/env python3
"""Put a records backup back (stdlib only, runs on the host).

    ... | age -d -i key.txt | restore.py DATA_DIR [--force]

The archive is checked member by member before anything is written: only regular files that pass backup.is_record,
nothing that looks like audio, no path outside DATA_DIR. One bad member refuses the whole archive. An existing file
is never overwritten without --force. Afterwards: chown -R 1000:1000 DATA_DIR (the image's user).
"""
from __future__ import annotations

import io
import sys
import tarfile
from pathlib import Path

from backup import is_record, looks_like_audio

MAX_MEMBER = 512 * 1024 * 1024          # a record is kilobytes; this stops a crafted archive from filling the disk


def read_archive(src) -> list[tuple[str, bytes]]:
    records = []
    with tarfile.open(fileobj=src, mode="r|gz") as tar:
        for m in tar:
            if not m.isreg() or not is_record(m.name) or m.size > MAX_MEMBER:
                raise SystemExit(f"restore refused: unexpected archive member {m.name!r}; nothing was written")
            blob = tar.extractfile(m).read()
            if looks_like_audio(m.name, blob):
                raise SystemExit(f"restore refused: {m.name!r} looks like audio; nothing was written")
            records.append((m.name, blob))
    return records


def restore(src, target: Path, force: bool = False) -> int:
    records = read_archive(src)
    target = target.resolve()
    for rel, _ in records:
        if not force and (target / rel).exists():
            raise SystemExit(f"restore refused: {rel} already exists (use --force); nothing was written")
    for rel, blob in records:
        dest = target / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(blob)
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
