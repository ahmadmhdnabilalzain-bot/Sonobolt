"""``GET /health``: liveness (the process answers) and readiness (it can take an order). Booleans and counts only."""
from __future__ import annotations

import os
import shutil
import time
from pathlib import Path

from . import mail


def data_dir_writable(data: Path) -> bool:
    probe = Path(data) / f".health-{os.getpid()}"
    try:
        probe.write_bytes(b"1")
        probe.unlink()
        return True
    except OSError:
        return False


def queue_wedged(manager, settings) -> bool:
    """A job running with no sign of life for ``job_stall_s`` (the cleanup thread's stall guard then exits the
    process; until it does, say so). A full queue is busy, not wedged."""
    return bool(manager.current) and settings.job_stall_s > 0 and time.monotonic() - manager._beat > settings.job_stall_s


def readiness(manager, settings) -> dict:
    checks = {"worker": manager.alive(), "data_dir_writable": data_dir_writable(manager.data),
              "ffmpeg": shutil.which("ffmpeg") is not None, "queue": not queue_wedged(manager, settings)}
    return {"ok": all(checks.values()), "running": manager.current is not None, "queued": len(manager._pending),
            "disk_ok": manager.disk_ok(), "mail_ok": mail.configured(settings), "checks": checks}
