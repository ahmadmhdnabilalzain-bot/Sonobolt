"""``GET /health``: liveness (the process answers) and readiness (it can take an order). The public answer is ok or
not ok; the checks, the queue depth and the rest are for the admin (``GET /api/admin/health``). Booleans and counts."""
from __future__ import annotations

import os
import shutil
import tempfile
import threading
import time

from . import mail

CACHE_S = 5.0          # the write probe and the ffmpeg lookup run at most this often, whoever asks


def data_dir_writable(data) -> bool:
    """A file of its own name per call: concurrent probes must not delete each other's."""
    try:
        fd, name = tempfile.mkstemp(prefix=".health-", dir=data)
    except OSError:
        return False
    try:
        os.write(fd, b"1")
        return True
    except OSError:
        return False
    finally:
        os.close(fd)
        try:
            os.unlink(name)
        except OSError:
            pass


def queue_wedged(manager, settings) -> bool:
    """A job running with no sign of life for ``job_stall_s`` (the cleanup thread's stall guard then exits the
    process; until it does, say so). A full queue is busy, not wedged."""
    return bool(manager.current) and settings.job_stall_s > 0 and time.monotonic() - manager._beat > settings.job_stall_s


class Readiness:
    """The worker and the queue are read live (memory only); the disk write and the ffmpeg lookup are cached."""

    def __init__(self, manager, settings, cache_s: float = CACHE_S):
        self.manager, self.settings, self.cache_s = manager, settings, cache_s
        self._slow: tuple[float, bool, bool] | None = None
        self._lock = threading.Lock()

    def _slow_checks(self) -> tuple[bool, bool]:
        with self._lock:
            now = time.monotonic()
            if self._slow is None or now - self._slow[0] >= self.cache_s:
                self._slow = (now, data_dir_writable(self.manager.data), shutil.which("ffmpeg") is not None)
            return self._slow[1], self._slow[2]

    def check(self) -> dict:
        manager, settings = self.manager, self.settings
        writable, ffmpeg = self._slow_checks()
        checks = {"worker": manager.alive(), "data_dir_writable": writable, "ffmpeg": ffmpeg,
                  "queue": not queue_wedged(manager, settings)}
        return {"ok": all(checks.values()), "running": manager.current is not None, "queued": len(manager._pending),
                "disk_ok": manager.disk_ok(), "mail_ok": mail.configured(settings), "checks": checks}
