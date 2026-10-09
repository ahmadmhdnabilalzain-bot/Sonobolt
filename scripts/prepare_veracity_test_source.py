"""Place pinned MIT architecture source at the unchanged parity test's path.

Stdlib only. This copies source and its notice, never model weights. Existing
identical files are accepted; different files and links are refused.
"""
from pathlib import Path
import hashlib
import json
import os
import stat

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "third_party/veracity-svd"
TARGET = ROOT / "models/veracity-svd-audit"
FILES = (
    ("model.py", "svd/core/model.py", 9823,
     "ad2710170f5c30e2916ac75297ea2f0de73f3b05fb076bfec6bda36437e09d1c"),
    ("LICENSE", "LICENSE", 1094,
     "f3bfdb7f13a860dadd274e58c048c49531393f050c515a3c8228c3ee4cfd2f56"),
)


def regular_bytes(path, size, digest):
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode) or path.is_symlink():
        raise ValueError(f"Expected regular source file: {path}")
    with path.open("rb") as stream:
        data = stream.read(size + 1)
    after = path.lstat()
    keys = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")
    if any(getattr(before, k) != getattr(after, k) for k in keys):
        raise ValueError(f"Source changed during read: {path}")
    if len(data) != size or hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"Pinned source mismatch: {path}")
    return data


def directories(path, *, create):
    current = ROOT
    for part in path.relative_to(ROOT).parts:
        current = current / part
        if create:
            try:
                current.mkdir()
            except FileExistsError:
                pass
        item = current.lstat()
        if not stat.S_ISDIR(item.st_mode) or current.is_symlink() or current.resolve() != current:
            raise ValueError(f"Expected physical directory: {current}")


def main():
    directories(SOURCE, create=False)
    buffers = [(name, destination, size, digest, regular_bytes(SOURCE / name, size, digest))
               for name, destination, size, digest in FILES]
    result = []
    for name, destination, size, digest, data in buffers:
        target = TARGET / destination
        directories(target.parent, create=True)
        try:
            with target.open("xb") as output:
                output.write(data)
                output.flush()
                os.fsync(output.fileno())
        except FileExistsError:
            pass
        if regular_bytes(target, size, digest) != data:
            raise ValueError(f"Written source mismatch: {target}")
        result.append({"path": target.relative_to(ROOT).as_posix(), "bytes": size, "sha256": digest})
    for name, _, size, digest, data in buffers:
        if regular_bytes(SOURCE / name, size, digest) != data:
            raise ValueError("Fixture changed during preparation")
    print(json.dumps({"status": "source_fixture_prepared", "files": result, "weights_copied": False}))


if __name__ == "__main__":
    main()
