"""The customer's receipt and expiry reminder, and the count of downloads (owner's workflow, 9 Nov 2026).

* ``receipt`` (+ ``receipt_copy`` for the owner): when ``payments`` confirms the card hold, the customer is sent what
  was ordered (order, estimated length, the most that is held, "you pay only the exact length delivered", the 24 hour
  and only-copy reminder, the invoice link) in English and Arabic. The copy goes to ``Settings.alert_email``, else the
  operator address; it is the same text with the job and account ids added. It holds the customer's first name (the
  greeting) and nothing else about them: no email address, no audio, no download link (none exists yet).
* ``reminder``: once, when a delivered mix has not been downloaded and its link closes within ``REMINDER_WINDOW_S``
  (4 h). It points to the earlier email (only a hash of the link is stored) and is never sent after the expiry.
* ``record_download``: ``job["downloads"]`` = count, first and last time, and a ``mix_downloaded`` event; no address
  and no link in either.

Nothing is sent on a request. ``queue`` only marks a notice pending in the job record (``job["notices"][kind]``: pending,
sent, skipped or gave_up, so a restart never repeats one); ``tick`` (its own ``background.Ticker`` thread) sends what
is pending, retried like the alerts: one failed attempt per tick, ``background.MAX_TRIES`` tries in all."""
from __future__ import annotations

import logging
import os

from . import background, invoices, mail, retention
from .util import event

log = logging.getLogger(__name__)

REMINDER_WINDOW_S = 4 * 3600


def enabled(manager) -> bool:
    settings = manager.settings
    return bool(settings.mail_dryrun or mail.configured(settings))


# ---------------------------------------------------------------- recording

def queue(manager, job: dict, *kinds: str) -> None:
    """Mark notices as owed, once each. Safe under the manager lock; never raises."""
    try:
        if not enabled(manager):
            return
        with manager._lock:
            owed = job.setdefault("notices", {})
            new = [kind for kind in kinds if kind not in owed]
            for kind in new:
                owed[kind] = background.new_entry()
            if new:
                manager._save(job)
    except Exception as exc:          # noqa: BLE001 - the caller is a payment webhook; the type only
        log.warning("notices: could not queue %s (%s)", "/".join(kinds), type(exc).__name__)


def queue_receipt(manager, job: dict) -> None:
    queue(manager, job, "receipt", "receipt_copy")


def record_download(manager, job_id: str) -> None:
    """Count one download of the mix (``routes.mixes.download``). Never raises."""
    try:
        with manager._lock:
            job = manager._jobs[job_id]
            downloads = job.setdefault("downloads", {"count": 0, "first_at": None, "last_at": None})
            now = manager.clock()
            downloads["count"] += 1
            downloads["first_at"] = downloads["first_at"] or now
            downloads["last_at"] = now
            manager._save(job)
        event("mix_downloaded", job=job_id, count=downloads["count"])
    except Exception as exc:          # noqa: BLE001 - a download must never fail on its own record
        log.warning("notices: could not record a download (%s)", type(exc).__name__)


def _downloaded(job: dict) -> bool:
    return bool((job.get("downloads") or {}).get("count"))


def _scan_reminders(manager, now: float) -> None:
    """Queue the reminder for every delivered, untouched mix whose link closes within the window."""
    with manager._lock:
        for job in list(manager._jobs.values()):
            delivery = job.get("delivery") or {}
            if (job.get("status") != "done" or delivery.get("state") != "sent" or job.get("audio_deleted_at")
                    or job.get("takedown") or delivery.get("token_cancelled_at") or _downloaded(job)):
                continue
            expires = retention.expires_at(job, manager.settings.retention_hours)
            if expires is not None and now < expires <= now + REMINDER_WINDOW_S:
                queue(manager, job, "reminder")


# ---------------------------------------------------------------- composing

def _reminder_message(manager, job: dict, common: dict, now: float):
    expires = retention.expires_at(job, manager.settings.retention_hours)
    if expires is None or now >= expires or _downloaded(job) or job.get("status") != "done" or job.get("audio_deleted_at"):
        return None          # taken, or gone, or closed: a reminder would be wrong
    return mail.compose_reminder(job["order"]["customer"]["email"], expires_at=expires, **common)


def _receipt_message(manager, job: dict, common: dict, *, copy: bool):
    if job.get("status") in ("failed", "review") or job.get("withdrawn_at"):
        return None          # the order did not go on: "we have your order" would not be true
    settings, order = manager.settings, job["order"]
    quote, invoice = order.get("quote") or {}, job.get("invoice") or {}
    number = invoice.get("number") or job["id"][:8]
    return mail.compose_receipt(
        (settings.alert_email or invoices.operator(settings)["email"]) if copy else order["customer"]["email"],
        reference=f"{number} (job {job['id']}, account {order.get('account_id')})" if copy else number,
        length=quote.get("length") or "", minutes=int(quote.get("minutes") or 0), hold=quote.get("total") or "",
        hours=settings.retention_hours, copy=copy, **common,
        invoice_url=f"{common['base']}{invoice['html_url']}" if invoice.get("html_url") else "")


def _message(manager, job: dict, kind: str, now: float):
    """The email for one notice, or None when it no longer applies (or has nobody to go to)."""
    customer = (job.get("order") or {}).get("customer") or {}
    if not customer.get("email"):
        return None
    settings = manager.settings
    common = dict(first_name=(customer.get("name") or "").split(" ")[0],
                  base=(settings.public_url or "http://localhost").rstrip("/"),
                  sender=os.environ.get("DJAI_MAIL_FROM", ""), op=invoices.operator(settings))
    if kind == "reminder":
        return _reminder_message(manager, job, common, now)
    return _receipt_message(manager, job, common, copy=kind == "receipt_copy")


# ---------------------------------------------------------------- sending

def _attempt(manager, job: dict, kind: str, entry: dict, now: float) -> str:
    """Send one notice. Returns its new state: sent, skipped (no longer applies), pending (retry) or gave_up."""
    message = _message(manager, job, kind, now)
    if message is None:
        return "skipped"
    try:
        mail.transport(manager.settings, message)
    except Exception as exc:          # noqa: BLE001 - the type only: SMTP errors can quote the address
        event("mail_failed", job=job["id"], what=kind, error=type(exc).__name__)
        return background.record_failure(entry, now)
    event("mail_sent", job=job["id"], what=kind)
    return "sent"


def _due(manager, now: float) -> list[tuple[dict, str, dict]]:
    with manager._lock:
        return [(job, kind, entry) for job in manager._jobs.values() for kind, entry in (job.get("notices") or {}).items()
                if entry["state"] == "pending" and entry["next_at"] <= now]


def tick(manager) -> int:
    """Queue the reminders now due and send what is pending. Never raises; returns the emails sent."""
    try:
        if not enabled(manager):
            return 0
        now, sent = manager.clock(), 0
        _scan_reminders(manager, now)
        for job, kind, entry in _due(manager, now):
            state = _attempt(manager, job, kind, entry, now)
            entry.update(state=state, at=now)
            with manager._lock:
                manager._save(job)
            sent += state == "sent"
            if state == "pending":
                break          # the mail server is down: one attempt per tick is enough
        return sent
    except Exception as exc:          # noqa: BLE001 - never kill the loop; the type only
        log.warning("notices: the tick failed (%s)", type(exc).__name__)
        return 0
