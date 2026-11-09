"""Proof that nothing is kept by accident (docs/legal/DELETION-PROOF.md 2.2, 2.3 and 3; CODE-CHANGES D4-D7, D10).

* ``run_daily``: once a day the cleanup thread scans the data volume for audio that should not exist, deletes it
  through the logged path (reason ``stray_24h``), raises an ERROR, re-reads the whole deletion log to check its
  chain, writes ``audits/YYYY-MM-DD.json`` and an ``audit`` line in the log, and emails the latest log line number
  and hash to the owner (the anchor). The email is the part of the proof that a rewritten log cannot match.
* ``runtime_problems``: at start, what the code can check about where audio may land: temp files, core dumps, swap.

Audio is found by extension and by content signature (ID3, fLaC, RIFF/WAVE, OggS, ftyp, MPEG frame sync), so a
renamed file is found too. Arrays of samples (``.npy``, ``.npz``) count as audio. Nothing here records a file
name: findings carry the path class, the job id and the size.
"""
from __future__ import annotations

import html
import json
import logging
import os
import tempfile
import time
from email.message import EmailMessage
from pathlib import Path

from . import deletion_log, mail, retention
from .util import atomic_write_json, event

log = logging.getLogger(__name__)

AUDIO_EXT = {".mp3", ".wav", ".flac", ".m4a", ".mp4", ".aac", ".ogg", ".oga", ".opus", ".wma", ".aif", ".aiff",
             ".aifc", ".caf", ".webm", ".mka", ".npy", ".npz"}
SKIP_DIRS = ("numba-cache", "audits")          # nothing of a customer's lives there
GRACE_S = 600          # a file this new may belong to a request still writing it
OWNER_EMAIL = "management@quotesdone.com"
TMP_VARS = ("TMPDIR", "TEMP", "TMP")


def looks_like_audio(path: Path) -> bool:
    if path.suffix.lower() in AUDIO_EXT:
        return True
    try:
        with open(path, "rb") as f:
            h = f.read(12)
    except OSError:
        return False
    return (h[:3] == b"ID3" or h[:4] in (b"fLaC", b"OggS") or (h[:4] in (b"RIFF", b"RF64") and h[8:12] == b"WAVE")
            or h[4:8] == b"ftyp" or (len(h) > 1 and h[0] == 0xFF and (h[1] & 0xE0) == 0xE0))


def _allowed(job: dict, rel: tuple[str, ...], now: float, hours: float) -> bool:
    """May this audio file of a known job exist now? Mirrors the promises: nothing but the mix once the songs are
    gone, nothing at all once the mix has expired or the job has failed. A legal hold explains anything."""
    if job.get("legal_hold"):
        return True
    if job.get("status") in ("awaiting_payment", "queued", "running", "delivering"):
        return True
    return job.get("status") in ("done", "review") and not retention.is_expired(job, now, hours) \
        and rel == ("out", retention.DELIVERY_FILE)


def scan(manager, now: float) -> tuple[list[dict], dict]:
    """Audio files that should not exist (caller holds the manager lock), and the counts of what was looked at."""
    hours = manager.settings.retention_hours
    wall = time.time()          # file times are real
    data = manager.data
    jobs_dir = manager.jobs_dir
    counts = {"files_scanned": 0, "audio_files": 0, "held_by_legal_hold": 0}
    found: list[dict] = []
    temp = Path(tempfile.gettempdir())
    roots = [data]
    if not temp.resolve().is_relative_to(data.resolve()):          # development: only our own prefixes in the system temp
        roots += [p for pat in ("ears_*", "mvsep_*") for p in temp.glob(pat)]
    for root in roots:
        for d, dirs, names in os.walk(root, followlinks=False):
            dirs[:] = [x for x in dirs if not (Path(d) == data and x in SKIP_DIRS)]
            for n in names:
                p = Path(d) / n
                counts["files_scanned"] += 1
                if p.is_symlink() or not looks_like_audio(p):
                    continue
                counts["audio_files"] += 1
                try:
                    st = p.stat()
                except OSError:
                    continue
                job_id, rel, base = None, (), None
                try:
                    parts = p.relative_to(jobs_dir).parts
                    job_id, rel, base = parts[0], parts[1:], jobs_dir / parts[0]
                except ValueError:
                    pass
                job = manager._jobs.get(job_id) if job_id else None
                if job is not None:
                    if _allowed(job, rel, now, hours):
                        counts["held_by_legal_hold"] += bool(job.get("legal_hold"))
                        continue
                    why = "job_past_deletion"
                elif job_id:          # a folder no job record covers: grace of the retention period, as _sweep_strays
                    if st.st_mtime > wall - hours * 3600:
                        continue
                    why = "no_live_job"
                else:
                    if st.st_mtime > wall - GRACE_S or (manager.current and p.is_relative_to(temp)):
                        continue          # too new, or a running job's own temp file
                    why = "outside_jobs"
                found.append({"path": p, "job": job_id if job_id and retention.JOB_ID.fullmatch(job_id) else None,
                              "base": base, "why": why, "bytes": st.st_size})
    return found, counts


def run(manager, now: float | None = None) -> dict:
    """One audit, now (D10). Deletes what it finds. Returns the record that goes to ``audits/<day>.json``."""
    now = manager.clock() if now is None else now
    day = deletion_log.iso(now)[:10]
    with manager._lock:
        found, counts = scan(manager, now)
        findings = []
        for f in found:
            deleted = False
            try:
                retention._delete_logged(manager, f["path"], reason="stray_24h", job_id=f["job"], base=f["base"],
                                         kind=None if f["base"] else "temp")
                deleted = True
            except OSError as exc:
                event("delete_failed", job=f["job"], what="stray", error=type(exc).__name__)
            findings.append({"kind": deletion_log.path_class(f["path"].relative_to(f["base"]).parts) if f["base"]
                             else "temp", "job": f["job"], "why": f["why"], "bytes": f["bytes"], "deleted": deleted})
    anchors = deletion_log.stored_anchors(manager.data)          # every one already emailed: the file must still match
    chain = deletion_log.verify(manager.deletions.path, anchors)
    manager.deletions.event("audit", None, audio_files=counts["audio_files"], found=len(findings),
                            deleted=sum(f["deleted"] for f in findings), chain_ok=chain["ok"])
    seq, tail = manager.deletions.tail()
    record = {"date": day, "at": deletion_log.iso(now), **counts, "findings": findings, "chain": chain,
              "log_tail": {"seq": seq, "sha256": tail}, "anchor_emailed": False}
    event("self_audit", found=len(findings), deleted=sum(f["deleted"] for f in findings), chain_ok=chain["ok"],
          audio_files=counts["audio_files"])
    if findings:
        log.error("ALERT: the self-audit found %d audio file(s) that should have been deleted (%s) and deleted %d. "
                  "Something kept audio past its time; find out what.", len(findings),
                  ", ".join(sorted({f["why"] for f in findings})), sum(f["deleted"] for f in findings))
    if not chain["ok"]:
        log.error("ALERT: the deletion log's hash chain or an emailed anchor does not check (%s). The log may have "
                  "been edited.", chain["error"])
    return record


def _send(manager, subject: str, lines: list[str]) -> bool:
    """One plain email to the owner. Never raises: the type of a failure is logged."""
    settings = manager.settings
    if not (mail.configured(settings) or settings.mail_dryrun):
        return False
    msg = EmailMessage()
    msg["Subject"], msg["To"] = subject, os.environ.get("DJAI_AUDIT_EMAIL", OWNER_EMAIL)
    msg["From"] = os.environ.get("DJAI_MAIL_FROM") or "Sonobolt <no-reply@example.invalid>"
    msg["Reply-To"] = mail.reply_to() or "support@sonobolt.com"
    msg.set_content("\n".join(lines))
    msg.add_alternative("<pre>" + html.escape("\n".join(lines)) + "</pre>", subtype="html")
    try:
        mail.transport(settings, msg)
    except Exception as exc:          # noqa: BLE001 - the type only: SMTP errors can quote an address
        event("mail_failed", what="audit", error=type(exc).__name__)
        return False
    return True


def send_anchor(manager, record: dict) -> bool:
    """D4: the latest log line number and hash, by email. The receiving server's timestamp is outside our control."""
    t = record["log_tail"]
    return _send(manager, f"Sonobolt deletion log anchor {record['date']} seq {t['seq']}", [
        f"Date (UTC): {record['date']}", f"Latest line: {t['seq']}", f"SHA-256 of that line: {t['sha256']}",
        f"Chain check: {'ok' if record['chain']['ok'] else 'BROKEN: ' + str(record['chain']['error'])}",
        f"Audio files found that should not exist: {len(record['findings'])}",
        "Keep this email for 6 years (docs/legal/DELETION-PROOF.md 2.2)."])


def run_daily(manager) -> dict | None:
    """Run by the cleanup thread on every tick; acts once per UTC day (and retries a failed anchor email). Never
    raises."""
    try:
        now = manager.clock()
        path = manager.data / "audits" / f"{deletion_log.iso(now)[:10]}.json"
        if path.exists():
            record = json.loads(path.read_text(encoding="utf-8"))
            if record.get("anchor_emailed"):
                return None
            fresh = False
        else:
            record, fresh = run(manager, now), True
        record["anchor_emailed"] = send_anchor(manager, record)
        path.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_json(path, record)
        if fresh and (record["findings"] or not record["chain"]["ok"]):
            _send(manager, "Sonobolt self-audit: ACTION NEEDED", [
                f"Date (UTC): {record['date']}", f"Audio files found past their time: {len(record['findings'])}",
                f"Deleted: {sum(f['deleted'] for f in record['findings'])}",
                f"Chain check: {'ok' if record['chain']['ok'] else 'BROKEN: ' + str(record['chain']['error'])}",
                "Details: audits/" + path.name + " on the data volume."])
        return record
    except Exception as exc:          # noqa: BLE001 - never kill the cleanup thread; the type only
        log.error("ALERT: the daily self-audit failed (%s)", type(exc).__name__)
        return None


# ---------------------------------------------------------------- start-up checks (D6, D7)

def runtime_problems(data: Path, tmpdir: str | None = None) -> tuple[list[str], list[str]]:
    """What the code can check about where audio may land: ``(blocking, warnings)``. Core dumps are switched off
    here (``RLIMIT_CORE`` 0) and read back. ``tmpdir`` is the ``TMPDIR`` the operator left in the environment (read
    before the app sets its own): set outside ``data``, it is a deployment that sends temp files off the volume the
    backups leave out. Swap and backups cannot be seen from inside a container, so swap is a warning and backups are
    in deploy/README.md. Production refuses to start on a blocking problem; development logs both."""
    blocking, warnings = [], []
    try:
        import resource          # deferred: POSIX only; the module does not exist on Windows
    except ImportError:
        warnings.append("core dumps cannot be checked on this operating system (the production container is Linux)")
    else:
        try:
            resource.setrlimit(resource.RLIMIT_CORE, (0, resource.getrlimit(resource.RLIMIT_CORE)[1]))
        except (ValueError, OSError):
            pass
        if resource.getrlimit(resource.RLIMIT_CORE)[0] != 0:
            blocking.append("core dumps are on and could not be switched off (RLIMIT_CORE): a crash would write "
                            "audio from memory to disk; run the container with --ulimit core=0")
    if tmpdir and not Path(tmpdir).resolve().is_relative_to(Path(data).resolve()):
        blocking.append("TMPDIR is set outside DJAI_DATA, so temporary files would escape the deletion sweep and the "
                        "backup exclusion; set TMPDIR to a folder inside DJAI_DATA (or leave it unset)")
    try:
        swaps = Path("/proc/swaps").read_text().splitlines()[1:]
    except OSError:
        swaps = []
    if swaps and os.environ.get("DJAI_SWAP_ENCRYPTED") != "1":
        warnings.append("swap is on: memory holding audio can reach the disk. Turn swap off, or encrypt it and set "
                        "DJAI_SWAP_ENCRYPTED=1 (Terms 9.4, deploy/README.md)")
    return blocking, warnings
