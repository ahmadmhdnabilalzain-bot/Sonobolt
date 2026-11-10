"""Audio retention (ledger DJAI-157, owner 5 Nov 2026): a customer's songs and stems go as soon as
the mix is ready; the finished mix stays for its link. Two deletions, each by allowlist, so a file
nobody thought of goes too.

``delete_songs``, once job.json says the job is settled and no audio will be read from its working
files again (``status`` delivering, done, review or failed; a job that may still resume is ``running``):
everything goes except the records below, ``error.txt`` until the expiry, and ``out/mix.mp3``:

* delivering, then done: the mix waits for its link. ``_run`` has verified it; ``status`` turns "done" (what a
  customer sees as ready, and when the email is owed) only when the songs are gone, in the same step. A job whose
  deletion fails stays "delivering", reads as still composing, and sends nothing until a retry succeeds; after
  ``ALERT_AFTER_FAILURES`` failures an ERROR is logged once (and the operator emailed, ``alerts.py``), and after
  ``max_job_age_hours`` (24 h) the job fails (invoice void).
* review (held by the critic): the mix waits for the reviewer, who needs only the mix and
  ``job["review"]``, since approving or declining renders nothing. Declined, or no decision within
  ``retention_hours`` of the hold, or ``max_job_age_hours`` (24 h) after the order, whichever comes first: deleted
  with the job's failure, the invoice void and the card hold released. No clock runs longer than that.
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
A job still queued or running after ``max_job_age_hours`` (24 h, the owner's rule) fails: ``stop_job`` voids the
invoice, releases the card hold (``payments.release``) and deletes the songs with their deletion-log lines.

Privacy 4: job records go 6 years after the job, invoices 7 years after their year, takedown
and strike records 6 years after the case's last event. ``job["legal_hold"]`` (Terms 9.7) stops
both deletions and the job's timers until an admin lifts it. ``DJAI_KEEP_INTERMEDIATE=1``, for
debugging only, leaves ``out/`` to the expiry; the songs and stems go all the same.

Deletion proof (``deletion_log.py``, ``self_audit.py``, docs/legal/DELETION-PROOF.md): every deletion above, the
record purges and the stray sweep write one line per file to ``DATA_DIR/deletions.jsonl`` (hash and size taken before,
line written after, only for files really gone). Deleting a mix, or a failed job's files, or a takedown, also cancels
the emailed link's token. A deletion is never held up by the log: a file that cannot be hashed is deleted unhashed, and
a log that cannot be written is an ERROR.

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
import tempfile
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

from . import alerts, deletion_log, mail
from .util import event

log = logging.getLogger(__name__)

FINISHED = ("done", "failed")
SETTLED = (*FINISHED, "review", "delivering")          # no audio will be read from the job's working files again
ALERT_AFTER_FAILURES = 5          # failed deletions of one job before the operator is alerted (an ERROR log, once)
DELIVERY_FILE = "mix.mp3"
ATTESTATION_FILE = "attestation.json"          # DJAI-106: outlives the audio, see write_attestation
KEPT_IN_JOB = ("job.json", ATTESTATION_FILE, "out")
KEPT_IN_OUT = ("set_plan.json", "mix_report.json")
JOB_ID = re.compile(r"[0-9a-f]{32}")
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


def review_deadline(job: dict, settings) -> float:
    """When a held mix is declined for want of a decision: ``retention_hours`` after the hold, and never later than the
    job age limit counted from the order (the owner: a mix and its songs live 48 hours at most)."""
    return min(job.get("review_requested_at", 0) + settings.retention_hours * 3600,
               float(job.get("created_at") or 0) + settings.max_job_age_hours * 3600)


def is_expired(job: dict, now: float, retention_hours: float) -> bool:
    if job.get("audio_deleted_at"):
        return True
    exp = expires_at(job, retention_hours)
    return exp is not None and now >= exp


_remove = deletion_log.remove          # the name tests replace to make a deletion fail


def _delete_logged(manager, p: Path, *, reason: str, job_id: str | None, base: Path | None = None,
                   kind: str | None = None, op: str = "deleted") -> None:
    """``_remove`` ``p`` and write one deletion-log line for each file really gone (D1, D2); see
    ``deletion_log.log_deletion``. Under the manager lock this stats and deletes: uploads and the mix were hashed
    before the lock was taken (``prehash``), and stems and working files are not hashed at all."""
    deletion_log.log_deletion(p, reason, job=job_id, kind=kind, base=base, op=op, log=manager.deletions,
                              remove=_remove)


def log_deletion(manager, path: Path, reason: str, *, job_id: str | None = None, kind: str | None = None,
                 base: Path | None = None) -> None:
    """For code outside this module that deletes audio or anything derived from it (an order refused or blocked, the
    accounts code): delete ``path`` and log it; ``base`` is the job's folder, for the path class. Raises what the
    deletion raises."""
    _delete_logged(manager, Path(path), reason=reason, job_id=job_id, kind=kind, base=base)


def prehash(manager, job: dict) -> None:
    """Hash the job's uploads, songs and mix now, off every lock, so that the deletion that follows (under the
    manager lock, which status polls, downloads and submits also need) only finds the hashes by size and mtime. Never
    raises: a hash missed here is taken then."""
    try:
        jd = manager.job_dir(job["id"])
        if jd.is_dir():
            deletion_log.inventory(jd, jd, None, manager.deletions.hashes)
    except Exception as exc:          # noqa: BLE001 - the type only
        log.warning("could not hash the files of job %s ahead of their deletion (%s)", job.get("id"), type(exc).__name__)


def _delete_except(manager, jd: Path, job_id: str, reason: str, *rules: tuple[Path, tuple]) -> list[OSError]:
    """Everything in each folder but the names kept, trying every path. Returns what went wrong."""
    gc.collect()                      # Windows cannot delete a file that a dropped memory map still holds
    errors = []
    for folder, kept in rules:
        for p in folder.glob("*"):
            if p.name not in kept:
                try:
                    _delete_logged(manager, p, reason=reason, job_id=job_id, base=jd)
                except OSError as exc:
                    errors.append(exc)
    return errors


def deletion_reason(job: dict, default: str) -> str:
    """Why a job's files go, for the deletion log: a takedown or a withdrawal, a legal hold that ended after they
    were due, a failure, or the normal ``default``."""
    if job.get("takedown"):
        return "takedown"
    if job.get("withdrawn_at"):
        return "withdrawn"
    if job.get("account_deleted_at"):
        return "account_deleted"
    if job.get("hold_lifted_overdue"):
        return "legal_hold_lifted"
    return "job_failed" if job.get("status") == "failed" else default


def cancelled_marker(token_hash: str) -> str:
    """What stays of a cancelled link: a hash of its hash, which opens nothing. It lets the link answer "expired"
    (``JobManager.job_for_token``) instead of "no such link"."""
    return hashlib.sha256(b"cancelled:" + token_hash.encode()).hexdigest()


def cancel_token(manager, job: dict, now: float, reason: str) -> None:
    """D3: end the emailed link. The stored token hash is removed, ``token_cancelled_at`` says when, and the log says
    it. Except after a takedown (the link then answers as if it never existed, as before), a marker that opens
    nothing lets it answer "expired". Caller holds the lock and saves the job."""
    d = job.get("delivery")
    if d and (known := d.pop("token_sha256", None)):
        d["token_cancelled_at"] = now
        if reason != "takedown":
            d["token_cancelled_marker"] = cancelled_marker(known)
        manager.deletions.event("token_cancelled", job["id"], reason=reason)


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
            errors = _delete_except(manager, jd, job["id"], deletion_reason(job, "render_ready"), *rules)
            if not errors:
                if job["status"] == "failed":          # no mix, so no link to it either
                    cancel_token(manager, job, manager.clock(), deletion_reason(job, "job_failed"))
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
            alerts.job_alert(manager, job, "delete_failed", f"songs not deleted (job {job['id'][:4]}…)", [
                f"The songs of job {job['id']} could not be deleted {n} times ({type(errors[0]).__name__}).",
                "The job stays unfinished and its customer is not notified until they go.",
                "Check the disk and the permissions of its folder."])
        return False


def purge_job_audio(manager, job: dict, now: float) -> None:
    """Delete one job's audio, the mix included (caller holds ``manager._lock``)."""
    jd = manager.job_dir(job["id"])
    reason = deletion_reason(job, "link_expired")
    errors = _delete_except(manager, jd, job["id"], reason, (jd, KEPT_IN_JOB), (jd / "out", KEPT_IN_OUT))
    if errors:
        raise errors[0]
    cancel_token(manager, job, now, reason)          # the mix is gone, and so is the link
    for s in job.get("songs") or []:
        s.pop("sha256", None)
        if s.get("error"):               # C5: the kind of error, not its text ("analysis failed (KeyError)")
            s["error"] = ERROR_KIND.match(str(s["error"])).group(0).strip() or "error"
    if job.get("error"):
        job["error"] = job.get("error_type") or "failed"
    job["log"] = []              # engine output has no place in a record kept for years
    (job.get("result") or {}).pop("mix_shape", None)          # the picture of the mix goes with the mix
    job["audio_deleted_at"] = now


def _sweep_strays(manager) -> None:
    """What no job record covers: an upload whose request died before ``submit``, the
    shared ``cache/`` of earlier versions, the decoded mix of a killed critic, the upload
    copy of a killed MVSEP step. Their timestamps are real, so this compares with the real clock."""
    limit = time.time() - manager.settings.retention_hours * 3600
    strays = [(d, d.name, d) for d in manager.jobs_dir.glob("*") if d.name not in manager._jobs]
    temp = Path(tempfile.gettempdir())
    strays += [(p, None, None) for p in (manager.data / "cache", *temp.glob("ears_*"), *temp.glob("mvsep_*"))]
    for p, job_id, base in strays:
        try:
            if p.exists() and p.stat().st_mtime < limit:
                _delete_logged(manager, p, reason="stray_24h", base=base,
                               job_id=job_id if job_id and JOB_ID.fullmatch(job_id) else None,
                               kind=None if base else "temp")
        except OSError as exc:
            log.warning("cleanup: could not delete %s (%s); will retry", p.name, type(exc).__name__)


def purge_old_records(manager, now: float) -> None:
    """The timers of Privacy 4 (caller holds ``manager._lock``)."""
    limit = now - RECORD_YEARS * YEAR_S
    for job in list(manager._jobs.values()):
        if float(job.get("created_at") or now) < limit and job.get("status") in FINISHED and not job.get("legal_hold"):
            _delete_logged(manager, manager.job_dir(job["id"]), reason="record_expired", job_id=job["id"],
                           base=manager.job_dir(job["id"]), kind="record", op="record_purged")
            del manager._jobs[job["id"]]
    for p in manager.invoices.root.glob("*.json"):
        if p.stem not in manager._jobs and (m := re.match(r"DJAI-(\d{4})-", json.loads(p.read_text()).get("number", ""))):
            year_end = datetime(int(m.group(1)) + 1, 1, 1, tzinfo=timezone.utc).timestamp()
            if now >= year_end + INVOICE_YEARS * YEAR_S:
                _delete_logged(manager, p, reason="record_expired", job_id=p.stem, kind="invoice", op="record_purged")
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
        due = [j for j in manager._jobs.values() if j.get("status") in FINISHED and not j.get("audio_deleted_at")
               and not j.get("legal_hold") and is_expired(j, now, hours)]
    for job in due:
        prehash(manager, job)          # outside the lock: a mix is up to ~0.5 GB
    with manager._lock:
        for job in list(manager._jobs.values()):
            if job.get("audio_deleted_at") or job.get("legal_hold"):
                continue
            try:
                if job.get("status") in ("queued", "running", "delivering") and \
                        now >= float(job.get("created_at") or now) + manager.settings.max_job_age_hours * 3600:
                    manager.stop_job(job, TOO_OLD, "the mix could not be made")
                if job.get("status") == "review" and now >= review_deadline(job, manager.settings):
                    manager.resolve_review(job["id"], approve=False, note="no decision in time")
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
                self.manager.cleanup_expired()          # the audio, and with Stripe on the payments' reconciliation
                from . import self_audit          # deferred: it imports this module
                self_audit.run_daily(self.manager)          # D10, D4: once a day, never raises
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
