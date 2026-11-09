"""One small JSON state file shared by every process that serves the app (OPS-PER-USE part F).

``StateFile`` is only the file: an exclusive lock across threads and processes (the deletion log's lock file, so
``flock`` on Linux and ``msvcrt`` on Windows), a read that tells missing from corrupt, and an atomic replace
(temp file + ``os.replace``, ``util.atomic_write_json``). What the file means, and what expires, is the caller's.

Use it as ``with state.locked(): data = state.read(); ...; state.write(data)``. Read and write both happen inside the
lock, so two processes never lose each other's update.
"""
from __future__ import annotations

import contextlib
import json
import threading
from pathlib import Path

from .deletion_log import _file_lock
from .util import atomic_write_json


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

    def write(self, data: dict) -> None:
        try:
            atomic_write_json(self.path, data)
        except BaseException:
            # the temp file ``atomic_write_json`` names after the thread; it holds pending sign-ups, so it does not stay
            self.path.with_name(f"{self.path.name}.{threading.get_ident()}.tmp").unlink(missing_ok=True)
            raise
