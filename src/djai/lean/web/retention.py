"""Audio retention (ledger DJAI-157, owner 5 Nov 2026): a customer's songs and stems go as soon as
the mix is ready; the finished mix stays for its link. Two deletions, each by allowlist, so a file
nobody thought of goes too.

``delete_songs``, once job.json says the job is settled and no audio will be read from its working
files again (``status`` delivering, done, review or failed; a job that may still resume is ``running``):
everything goes except the records below, ``error.txt`` until the expiry, and ``out/mix.mp3``:

* delivering, then done: the mix waits for its link. ``_run`` has verified it; ``status`` turns "done" (what a
  customer sees as ready, and when the email is owed) only when the songs are gone, in the same step. A job whose
  deletion fails stays "delivering", reads as still composing, and sends nothing until a retry succeeds; after
  ``ALERT_AFTER_FAILURES`` failures an ERROR is logged once, and after ``max_job_age_hours`` the job fails (invoice void).
* review (held by the critic): the mix waits for the reviewer, who needs only the mix and
  ``job["review"]``, since approving or declining renders nothing. Declined, or no decision within
  ``retention_hours`` of the hold: deleted with the job's failure. No clock runs longer than that.
* failed, however it failed (declined, undelivered, withdrawn, too old, second kill): the mix goes
  too, at once. No automatic retry follows a failure. The retries that exist come before it: a step
  runs twice within its call, and a killed job resumes while still ``running`` (once, at the next
  start, ``MAX_ATTEMPTS``), and neither has lost a file.

A kill mid-deletion or a file that cannot be deleted leaves the job unmarked: it is logged, and the
next start and every cleanup run (``cleanup_interval_s``, 10 minutes) try again.

``purge_job_audio``, ``Settings.retention_hours`` (24 h) from the successful send of the email
(``mail.py``; until then the mix is held, for at most ``Settings.mail_hold_hours``), or from the
failure: everything in the job's folder goes except (for the periods below):

* ``job.json`` (order, rights acceptance, tracklist), without the engine log and the
  songs' SHA-256;
* ``attestation.json`` (ledger DJAI-106): the uploader's rights and age confirmations and
  a SHA-256 fingerprint of each uploaded file, kept on purpose as the evidence the legal
  documents rely on. No audio, no lyrics; the fingerprints in ``job.json`` still go;
* ``out/set_plan.json`` and ``out/mix_report.json``.

Outside the job's folder its audio is only in what a killed step leaves in the temp folder, the
critic's decoded mix (``ears_*``) and MVSEP's upload copy (``mvsep_*``, MVSEP is off by default):
``_sweep_strays`` deletes both. The invoice (``DATA_DIR/invoices/``) stays.
A job still queued or running after ``max_job_age_hours`` fails.

Privacy 4: job records go 6 years after the job, invoices 7 years after their year, takedown
and strike records 6 years after the case's last event. ``job["legal_hold"]`` (Terms 9.7) stops
both deletions and the job's timers until an admin lifts it. ``DJAI_KEEP_INTERMEDIATE=1``, for
debugging only, leaves ``out/`` to the expiry; the songs and stems go all the same.

Also here: the salted IP hash stored with the rights acceptance.
"""
from __future__ import annotations

import gc
import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import shutil
import tempfile
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

from . import mail
from .util import event

log = logging.getLogger(__name__)

FINISHED = ("done", "failed")
SETTLED = (*FINISHED, "review", "delivering")          # no audio will be read from the job's working files again
ALERT_AFTER_FAILURES = 5          # failed deletions of one job before the operator is alerted (an ERROR log, once)
DELIVERY_FILE = "mix.mp3"
ATTESTATION_FILE = "attestation.json"          # DJAI-106: outlives the audio, see write_attestation
KEPT_IN_JOB = ("job.json", ATTESTATION_FILE, "out")
KEPT_IN_OUT = ("set_plan.json", "mix_report.json")
YEAR_S = 365.25 * 86400
RECORD_YEARS = 6          # job folder with attestation.json; takedown and strike records
INVOICE_YEARS = 7         # after the end of the invoice's year
ERROR_KIND = re.compile(r"[^(:“\"]{0,80}")          # an error's words up to any detail, quote or colon
TOO_OLD = "This mix waited too long and could not be made. Nothing is owed for it. Please press Create mix again."


def expires_at(job: dict, retention_hours: float) -> float | None:
    if job.get("status") not in FINISHED:
        return None
    if job.get("expires_at") is not None:
        return float(job["expires_at"])
    if (job.get("delivery") or {}).get("state") == "pending":          # the clock starts when the email goes
        return None
    base = job.get("finished_at") or job.get("updated_at") or job.get("created_at")
    return float(base) + retention_hours * 3600 if base else None


def is_expired(job: dict, now: float, retention_hours: float) -> bool:
    if job.get("audio_deleted_at"):
        return True
    exp = expires_at(job, retention_hours)
    return exp is not None and now >= exp


def _remove(p: Path) -> None:
    """Raises when it cannot delete: a job is never marked deleted while audio remains. One locked file
    in a folder does not save the rest of the folder."""
    if p.is_dir() and not p.is_symlink():
        shutil.rmtree(p, ignore_errors=True)
        if p.exists():
            shutil.rmtree(p)          # again, for the real error
    else:
        p.unlink(missing_ok=True)


def _delete_except(*rules: tuple[Path, tuple]) -> list[OSError]:
    """Everything in each folder but the names kept, trying every path. Returns what went wrong."""
    gc.collect()                      # Windows cannot delete a file that a dropped memory map still holds
    errors = []
    for folder, kept in rules:
        for p in folder.glob("*"):
            if p.name not in kept:
                try:
                    _remove(p)
                except OSError as exc:
                    errors.append(exc)
    return errors


def delete_songs(manager, job: dict) -> bool:
    """DJAI-157, see the module doc. Safe to call at any time and to repeat; never raises for a file, as it
    runs in the worker's ``finally``. Logs the error's type only: an OSError's text names the customer's file."""
    with manager._lock:
        if job.get("status") == "delivering" and (job.get("songs_deleted_at") or job.get("legal_hold")):
            manager._publish(job)          # songs gone already (held for review, or a kill); or a hold keeps them
            return False
        if (job.get("status") not in SETTLED or job.get("songs_deleted_at") or job.get("audio_deleted_at")
                or job.get("legal_hold")):
            return False
        jd = manager.job_dir(job["id"])
        kept_out = KEPT_IN_OUT if job["status"] == "failed" else (*KEPT_IN_OUT, DELIVERY_FILE)
        rules = [(jd, (*KEPT_IN_JOB, "error.txt"))]
        if not manager.settings.keep_intermediate:
            rules.append((jd / "out", kept_out))
        try:
            manager._save(job)        # on disk first: a restart must never resume into deleted files
            errors = _delete_except(*rules)
            if not errors:
                job["songs_deleted_at"] = manager.clock()
                manager._log(job, "songs, stems and working files deleted")
                event("songs_deleted", job=job["id"], status=job["status"])
                if job["status"] == "delivering":          # a kill before this is finished by the guard above
                    manager._publish(job)          # Terms 9.1: the mix is ready only now, the songs gone
                return True
        except OSError as exc:
            errors = [exc]
        event("delete_failed", job=job["id"], what="songs", paths=len(errors), error=type(errors[0]).__name__)
        job["delete_failures"] = n = int(job.get("delete_failures") or 0) + 1
        if n == ALERT_AFTER_FAILURES:          # once per job: the operator must look at the disk
            log.error("ALERT: the songs of job %s could not be deleted %d times (%s); it stays unfinished and its "
                      "customer is not notified until they go. Check the disk and permissions of its folder.",
                      job["id"], n, type(errors[0]).__name__)
        return False


def purge_job_audio(manager, job: dict, now: float) -> None:
    """Delete one job's audio, the mix included (caller holds ``manager._lock``)."""
    jd = manager.job_dir(job["id"])
    errors = _delete_except((jd, KEPT_IN_JOB), (jd / "out", KEPT_IN_OUT))
    if errors:
        raise errors[0]
    for s in job.get("songs") or []:
        s.pop("sha256", None)
        if s.get("error"):               # C5: the kind of error, not its text ("analysis failed (KeyError)")
            s["error"] = ERROR_KIND.match(str(s["error"])).group(0).strip() or "error"
    if job.get("error"):
        job["error"] = job.get("error_type") or "failed"
    job["log"] = []              # engine output has no place in a record kept for years
    job["audio_deleted_at"] = now


def _sweep_strays(manager) -> None:
    """What no job record covers: an upload whose request died before ``submit``, the
    shared ``cache/`` of earlier versions, the decoded mix of a killed critic, the upload
    copy of a killed MVSEP step. Their timestamps are real, so this compares with the real clock."""
    limit = time.time() - manager.settings.retention_hours * 3600
    strays = [d for d in manager.jobs_dir.glob("*") if d.name not in manager._jobs]
    temp = Path(tempfile.gettempdir())
    strays += [manager.data / "cache", *temp.glob("ears_*"), *temp.glob("mvsep_*")]
    for p in strays:
        try:
            if p.exists() and p.stat().st_mtime < limit:
                _remove(p)
        except OSError as exc:
            log.warning("cleanup: could not delete %s (%s); will retry", p.name, type(exc).__name__)


def purge_old_records(manager, now: float) -> None:
    """The timers of Privacy 4 (caller holds ``manager._lock``)."""
    limit = now - RECORD_YEARS * YEAR_S
    for job in list(manager._jobs.values()):
        if float(job.get("created_at") or now) < limit and job.get("status") in FINISHED and not job.get("legal_hold"):
            shutil.rmtree(manager.job_dir(job["id"]))
            del manager._jobs[job["id"]]
    for p in manager.invoices.root.glob("*.json"):
        if p.stem not in manager._jobs and (m := re.match(r"DJAI-(\d{4})-", json.loads(p.read_text()).get("number", ""))):
            year_end = datetime(int(m.group(1)) + 1, 1, 1, tzinfo=timezone.utc).timestamp()
            if now >= year_end + INVOICE_YEARS * YEAR_S:
                p.unlink()
    for log in manager.record_logs:
        log.drop_cases_before(limit)


def cleanup_expired(manager, now: float | None = None) -> list[str]:
    """Finish any ``delete_songs`` still owed, and delete the audio of every finished job past its expiry.
    Returns job ids purged. A job whose files could not all be deleted stays unmarked, so the next run retries."""
    now = manager.clock() if now is None else now
    hours = manager.settings.retention_hours
    purged = []
    with manager._lock:
        for job in list(manager._jobs.values()):
            if job.get("status") == "delivering":
                delete_songs(manager, job)          # not ready until this works; then its email is owed
    mail.process_queue(manager, now)          # first, and outside the lock: SMTP can take a while
    with manager._lock:
        for job in list(manager._jobs.values()):
            if job.get("audio_deleted_at") or job.get("legal_hold"):
                continue
            try:
                if job.get("status") in ("queued", "running", "delivering") and \
                        now >= float(job.get("created_at") or now) + manager.settings.max_job_age_hours * 3600:
                    manager.stop_job(job, TOO_OLD, "the mix could not be made")
                if job.get("status") == "review" and now >= job.get("review_requested_at", 0) + hours * 3600:
                    manager.resolve_review(job["id"], approve=False, note="no decision within the retention period")
                    job["expires_at"] = now
                delete_songs(manager, job)
                if job.get("status") not in FINISHED or not is_expired(job, now, hours):
                    continue
                purge_job_audio(manager, job, now)
            except OSError as exc:
                event("delete_failed", job=job["id"], what="audio", error=type(exc).__name__)
                continue
            job["log"].append(f"audio deleted after {hours:g} h retention")
            manager._save(job)
            purged.append(job["id"])
        _sweep_strays(manager)
        try:
            purge_old_records(manager, now)
        except OSError as exc:
            log.warning("cleanup: old records not fully deleted (%s); will retry", type(exc).__name__)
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
                self.manager.check_stall()
                cleanup_expired(self.manager)
            except Exception as exc:          # never kill the thread; report and retry
                log.warning("cleanup failed: %s", type(exc).__name__)          # its text can name a song's file
            if self._stop.wait(self.interval_s):
                return

    def stop(self, timeout: float = 5.0) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout)


# ---------------------------------------------------------------- rights acceptance

def write_attestation(job_dir: Path, record: dict) -> None:
    """The job's evidence record (DJAI-106). Mode "x": a second write raises, never overwrites."""
    with open(Path(job_dir) / ATTESTATION_FILE, "x", encoding="utf-8") as f:
        json.dump(record, f, indent=1, ensure_ascii=False)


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
