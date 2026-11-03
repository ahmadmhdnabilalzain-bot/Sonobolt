"""Audio retention (ledger DJAI-064): the mix download is valid for
``Settings.retention_hours`` (48 h) after the job finishes; then a cleanup task
deletes the audio permanently:

* the job's ``uploads/`` (client originals), ``songs/`` and ``work/`` links,
  and every audio/array file in ``out/`` (``mix.mp3``, ``mix.wav``, decks, ...);
* the shared analysis cache ``cache/<sha256>/`` of each of the job's songs (canonical
  copy of the upload + stems) unless another job whose audio is still kept uses it.

Kept: ``job.json`` (order, rights acceptance, tracklist), ``set_plan.json``,
``mix_report.json`` and the invoice (``DATA_DIR/invoices/``).

Failed jobs follow the same clock (their uploads are deleted 48 h after the failure).

Also here: the salted IP hash stored with the rights acceptance.
"""
from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import shutil
import threading
from pathlib import Path

AUDIO_SUFFIXES = (".mp3", ".wav", ".m4a", ".flac", ".npy", ".npz", ".ogg", ".aac")
FINISHED = ("done", "failed")


def expires_at(job: dict, retention_hours: float) -> float | None:
    if job.get("status") not in FINISHED:
        return None
    if job.get("expires_at") is not None:
        return float(job["expires_at"])
    base = job.get("finished_at") or job.get("updated_at") or job.get("created_at")
    return float(base) + retention_hours * 3600 if base else None


def is_expired(job: dict, now: float, retention_hours: float) -> bool:
    if job.get("audio_deleted_at"):
        return True
    exp = expires_at(job, retention_hours)
    return exp is not None and now >= exp


def _keeps_audio(job: dict) -> bool:
    return not job.get("audio_deleted_at")


def purge_job_audio(manager, job: dict, now: float) -> dict:
    """Delete one job's audio (caller holds ``manager._lock``). Returns what was removed."""
    jd = manager.job_dir(job["id"])
    removed = {"dirs": [], "files": 0, "cache": []}
    for sub in ("uploads", "songs", "work"):
        p = jd / sub
        if p.is_symlink() or p.is_file():
            p.unlink()
            removed["dirs"].append(sub)
        elif p.is_dir():
            shutil.rmtree(p, ignore_errors=True)
            removed["dirs"].append(sub)
    out = jd / "out"
    if out.is_dir():
        shutil.rmtree(out / "decks", ignore_errors=True)
        for f in out.rglob("*"):
            if f.is_file() and f.suffix.lower() in AUDIO_SUFFIXES:
                f.unlink(missing_ok=True)
                removed["files"] += 1
    # shared cache: only when no other job that still keeps audio refers to the recording
    mine = {s.get("sha256") for s in job.get("songs") or [] if s.get("sha256")}
    others = set()
    for other in manager._jobs.values():
        if other["id"] != job["id"] and _keeps_audio(other):
            others.update(s.get("sha256") for s in other.get("songs") or [])
    for sha in sorted(mine - others):
        if not (isinstance(sha, str) and len(sha) == 64 and all(c in "0123456789abcdef" for c in sha)):
            continue
        c = manager.cache_dir / sha
        if c.exists():
            shutil.rmtree(c, ignore_errors=True)
            removed["cache"].append(sha)
    job["audio_deleted_at"] = now
    return removed


def cleanup_expired(manager, now: float | None = None) -> list[str]:
    """Delete the audio of every finished job past its expiry. Returns job ids purged."""
    now = manager.clock() if now is None else now
    hours = manager.settings.retention_hours
    purged = []
    with manager._lock:
        for job in list(manager._jobs.values()):
            if job.get("audio_deleted_at") or job.get("status") not in FINISHED:
                continue
            if not is_expired(job, now, hours):
                continue
            removed = purge_job_audio(manager, job, now)
            job.setdefault("log", []).append(
                f"audio deleted after {hours:g} h retention ({len(removed['dirs'])} folder(s), "
                f"{removed['files']} output file(s), {len(removed['cache'])} cached recording(s))")
            manager._save(job)
            purged.append(job["id"])
    return purged


class CleanupThread:
    """Runs ``cleanup_expired`` at start and then every ``interval_s`` seconds."""

    def __init__(self, manager, interval_s: float):
        self.manager = manager
        self.interval_s = max(1.0, float(interval_s))
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self._thread = threading.Thread(target=self._loop, name="djai-cleanup", daemon=True)
        self._thread.start()

    def _loop(self) -> None:
        while True:
            try:
                cleanup_expired(self.manager)
            except Exception as exc:          # never kill the thread; report and retry
                print(f"cleanup failed: {type(exc).__name__}: {exc}", flush=True)
            if self._stop.wait(self.interval_s):
                return

    def stop(self, timeout: float = 5.0) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout)


# ---------------------------------------------------------------- rights acceptance

def _salt(data_dir: Path) -> bytes:
    env = os.environ.get("DJAI_IP_SALT")
    if env:
        return env.encode()
    p = Path(data_dir) / "ip_salt.key"
    if not p.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
        try:
            fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            pass
        else:
            with os.fdopen(fd, "w") as f:
                f.write(secrets.token_hex(32))
    return p.read_text().strip().encode()


def ip_hash(ip: str, data_dir: Path) -> str:
    """HMAC-SHA256 of the client IP with a per-installation secret (a plain hash of an
    IPv4 address can be reversed by trying all 2^32 addresses)."""
    return hmac.new(_salt(data_dir), (ip or "unknown").encode(), hashlib.sha256).hexdigest()
