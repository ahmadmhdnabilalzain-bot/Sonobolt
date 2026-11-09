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
sent, skipped or gave_up, so a restart never repeats one); ``tick`` (the alert loop, ``alerts.Ticker``) sends what is
pending, retried like the alerts: ``MAX_TRIES`` tries with growing waits, one failed attempt per tick."""
from __future__ import annotations

import logging
import os

from . import invoices, mail, retention
from .alerts import MAX_TRIES, RETRY_S
from .util import event

log = logging.getLogger(__name__)

REMINDER_WINDOW_S = 4 * 3600


def enabled(manager) -> bool:
    s = manager.settings
    return bool(s.mail_dryrun or mail.configured(s))


def queue(manager, job: dict, *kinds: str) -> None:
    """Mark notices as owed, once each. Safe under the manager lock; never raises."""
    try:
        if not enabled(manager):
            return
        with manager._lock:
            book = job.setdefault("notices", {})
            new = [k for k in kinds if k not in book]
            for k in new:
                book[k] = {"state": "pending", "tries": 0, "next_at": 0}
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
            d = job.setdefault("downloads", {"count": 0, "first_at": None, "last_at": None})
            now = manager.clock()
            d["count"] += 1
            d["first_at"] = d["first_at"] or now
            d["last_at"] = now
            manager._save(job)
        event("mix_downloaded", job=job_id, count=d["count"])
    except Exception as exc:          # noqa: BLE001 - a download must never fail on its own record
        log.warning("notices: could not record a download (%s)", type(exc).__name__)


def _downloaded(job: dict) -> bool:
    return bool((job.get("downloads") or {}).get("count"))


def _scan_reminders(manager, now: float) -> None:
    hours = manager.settings.retention_hours
    with manager._lock:
        for job in list(manager._jobs.values()):
            d = job.get("delivery") or {}
            if (job.get("status") != "done" or d.get("state") != "sent" or job.get("audio_deleted_at")
                    or job.get("takedown") or d.get("token_cancelled_at") or _downloaded(job)):
                continue
            exp = retention.expires_at(job, hours)
            if exp is not None and now < exp <= now + REMINDER_WINDOW_S:
                queue(manager, job, "reminder")


def _message(manager, job: dict, kind: str, now: float):
    """The email for one notice, or None when it no longer applies."""
    s = manager.settings
    order = job.get("order") or {}
    customer = order.get("customer") or {}
    base = (s.public_url or "http://localhost").rstrip("/")
    common = dict(first_name=(customer.get("name") or "").split(" ")[0], base=base,
                  sender=os.environ.get("DJAI_MAIL_FROM", ""), op=invoices.operator(s))
    if kind == "reminder":
        exp = retention.expires_at(job, s.retention_hours)
        if exp is None or now >= exp or _downloaded(job) or job.get("status") != "done" or job.get("audio_deleted_at"):
            return None
        return mail.compose_reminder(customer["email"], expires_at=exp, **common)
    if job.get("status") in ("failed", "review") or job.get("withdrawn_at"):
        return None          # the order did not go on: "we have your order" would not be true
    quote, inv = order.get("quote") or {}, job.get("invoice") or {}
    number = inv.get("number") or job["id"][:8]
    copy = kind == "receipt_copy"
    return mail.compose_receipt(
        (s.alert_email or invoices.operator(s)["email"]) if copy else customer["email"],
        reference=f"{number} (job {job['id']}, account {order.get('account_id')})" if copy else number,
        length=quote.get("length") or "", minutes=int(quote.get("minutes") or 0), hold=quote.get("total") or "",
        hours=s.retention_hours, invoice_url=f"{base}{inv['html_url']}" if inv.get("html_url") else "", copy=copy,
        **common)


def tick(manager) -> int:
    """Queue the reminders now due and send what is pending. Never raises; returns the emails sent."""
    try:
        if not enabled(manager):
            return 0
        now = manager.clock()
        _scan_reminders(manager, now)
        with manager._lock:
            due = [(job, kind, e) for job in manager._jobs.values() for kind, e in (job.get("notices") or {}).items()
                   if e.get("state") == "pending" and e.get("next_at", 0) <= now]
        sent = 0
        for job, kind, e in due:
            customer = (job.get("order") or {}).get("customer") or {}
            msg = _message(manager, job, kind, now) if customer.get("email") else None
            if msg is None:
                state = "skipped"
            else:
                try:
                    mail.transport(manager.settings, msg)
                    state, sent = "sent", sent + 1
                except Exception as exc:          # noqa: BLE001 - the type only: SMTP errors can quote the address
                    e["tries"] = e.get("tries", 0) + 1
                    e["next_at"] = now + RETRY_S[min(e["tries"], len(RETRY_S)) - 1]
                    state = "gave_up" if e["tries"] >= MAX_TRIES else "pending"
                    event("mail_failed", job=job["id"], what=kind, error=type(exc).__name__)
            e["state"], e["at"] = state, now
            with manager._lock:
                manager._save(job)
            if state == "sent":
                event("mail_sent", job=job["id"], what=kind)
            elif state == "pending":
                break          # the mail server is down: one attempt per tick is enough
        return sent
    except Exception as exc:          # noqa: BLE001 - never kill the loop; the type only
        log.warning("notices: the tick failed (%s)", type(exc).__name__)
        return 0
