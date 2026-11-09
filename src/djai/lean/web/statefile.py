"""One small JSON state file shared by the processes that serve the app (OPS-PER-USE part F).

``StateFile`` is only the file: an exclusive lock across threads and processes (the deletion log's lock file, so
``flock`` on Linux and ``msvcrt`` on Windows), a read that tells missing from corrupt, an atomic replace (temp file in
the same folder, mode 0600, then ``os.replace``), and the housekeeping of the files it can leave beside itself. What
the file means, and what expires, is the caller's.

Use it as ``with state.locked(): data = state.read(); ...; state.write(data)``. Read and write both happen inside the
lock, so two processes on one host or one replica never lose each other's update. The lock is an OS file lock: over
an SMB share between separate containers it is the unproven item of OPS-PER-USE "Locks on the share", and nothing
here claims more than one replica.
"""
from __future__ import annotations

import contextlib
import json
import os
import threading
import time
from pathlib import Path

from .deletion_log import _file_lock
from .util import json_safe


class Corrupt(Exception):
    """The file exists but is not what was written (unreadable, not JSON, not an object)."""


class StateFile:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.lock_path = self.path.with_suffix(".lock")
        self._threads = threading.RLock()          # cheaper than every thread waiting on the file lock

    @contextlib.contextmanager
    def locked(self):
        with self._threads, _file_lock(self.lock_path):
            yield

    def read(self) -> dict | None:
        """The stored object, or None when there is no file yet. ``Corrupt`` when it cannot be trusted."""
        try:
            raw = self.path.read_bytes()
        except FileNotFoundError:
            return None
        try:
            data = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError) as exc:
            raise Corrupt(type(exc).__name__) from None          # never carry the content into a log line
        if not isinstance(data, dict):
            raise Corrupt("not an object")
        return data

    def _tmp(self) -> Path:
        return self.path.with_name(f"{self.path.name}.{os.getpid()}.{threading.get_ident()}.tmp")

    def write(self, data: dict) -> None:
        """Temp file (created 0600: it holds pending sign-ups; a no-op mode on Windows) and ``os.replace``. The temp
        file does not stay if anything fails."""
        tmp = self._tmp()
        try:
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(json_safe(data), f, ensure_ascii=False, allow_nan=False)
            for attempt in range(40):
                try:
                    os.replace(tmp, self.path)
                    return
                except PermissionError:          # Windows: a scanner or indexer has the file open for a moment
                    if attempt == 39:
                        raise
                    time.sleep(0.05)
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise

    def quarantine(self, now: float) -> None:
        """Move a file that cannot be trusted aside as ``<name>.corrupt-<time>``, for ``purge_files`` to remove."""
        aside = self.path.with_name(f"{self.path.name}.corrupt-{int(now)}")
        os.replace(self.path, aside)
        os.chmod(aside, 0o600)          # whatever mode the damaged file had; it may hold pending sign-ups

    def purge_files(self, now: float, keep_s: float) -> None:
        """Under the lock: the temp files a crash mid-write left (no writer is live while the lock is held) and the
        quarantined files older than ``keep_s``. Both can hold pending sign-ups."""
        for p in self.path.parent.glob(f"{self.path.name}.*.tmp"):
            p.unlink(missing_ok=True)
        for p in self.path.parent.glob(f"{self.path.name}.corrupt-*"):
            try:
                if now - int(p.name.rsplit("-", 1)[1]) >= keep_s:
                    p.unlink(missing_ok=True)
            except ValueError:
                pass          # not one of ours
