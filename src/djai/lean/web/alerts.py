"""Operator alerts by email (owner's rule, 9 Nov 2026: a mix is made in about its own length, an order not finished in
24 hours is a platform failure, and he is told on the spot when something major goes wrong).

One short plain-text email to ``Settings.alert_email`` (``DJAI_ALERT_EMAIL``, default the owner's business inbox that
the daily deletion-log anchor already goes to; empty turns alerts off, production requires it) when:

* ``failed``: a job failed, for any reason but the customer's own choice (a withdrawal, an abandoned checkout);
* ``late``: a job is past its target time, 1.5 times the mix length it was ordered for (the order's quote; 1 h without);
* ``age20``: a job reaches 20 hours, 4 before ``max_job_age_hours`` (24) fails it;
* ``delete_failed``: a job's songs could not be deleted ``retention.ALERT_AFTER_FAILURES`` times;
* ``capture_failed``: the payment of a delivered mix could not be captured (``payments.Payments.settle``);
* the ALERT conditions of the deletion log (``deletion_log.DeletionLog._alert``).

The body holds a job id and an account id, a reason class and times: no customer name or email address, no file name
or title, no audio, no engine message (which can quote lyrics).

Nothing here blocks a job or a request. Conditions are only RECORDED where they arise (cheap, no network); the
``Ticker`` thread finds the time-based ones (failed, late, age20) and sends everything pending, off every lock.

* Once per job and kind: the state is in the job record (``job["alerts"][kind]``: pending, sent, summarized or
  gave_up), so a restart never resends. Conditions without a job (the deletion log's) are kept per key in
  ``DATA_DIR/alerts.json``, with the rate-limit book.
* At most ``PER_HOUR`` (20) alert emails in any hour; what is over the limit is held, and one summary email (job ids and
  kinds) goes out instead, at most once an hour, after which those alerts count as told.
* A send that fails is retried ``MAX_TRIES`` times with growing waits, then logged as given up. The cost is one
  wasted attempt per tick while the mail server is down.

ponytail: one recipient, one process. Add paging (SMS, a webhook) here if email proves too slow for the owner.
"""
from __future__ import annotations

import html
import json
import logging
import os
import re
import threading
from email.message import EmailMessage
from typing import Callable, NamedTuple

from . import mail
from .settings import MAX_JOB_AGE_LIMIT_H
from .util import atomic_write_json

log = logging.getLogger(__name__)

STATE_FILE = "alerts.json"
SUBJECT_PREFIX = "Sonobolt alert: "
PER_HOUR = 20
MAX_TRIES = 5
RETRY_S = (60, 300, 900, 3600)
SUMMARY_MAX_LINES = 40
LATE_FACTOR = 1.5          # target time = the ordered mix length times this (the owner: 1 h of mix in about 1 h)
DEFAULT_MIX_MINUTES = 60          # an order without a quote
WARN_HOURS = 20.0          # of the 24 allowed
RECENT_FAILURE_H = 48          # a failure older than this was not new when the loop found it (a first start after an upgrade)
KEEP_TOLD_DAYS = 30          # how long a sent alert without a job stays in the book
ACTIVE_STATUSES = ("queued", "running", "delivering")
CUSTOMER_CHOICE = ("payment was not completed", "withdrawn by the customer")          # no fault of the platform
REASON = re.compile(r"[^(:“\"]{0,80}")          # a reason's words up to any detail, quote or colon


def new_entry(**fields) -> dict:
    """A message owed: pending, never tried, due at once. The shape ``notices.py`` shares."""
    return {"state": "pending", "tries": 0, "next_at": 0, **fields}


def record_failure(entry: dict, now: float) -> str:
    """Note a failed send: wait longer before the next try, or give up. Returns the entry's new state."""
    entry["tries"] += 1
    entry["next_at"] = now + RETRY_S[min(entry["tries"], len(RETRY_S)) - 1]
    return "gave_up" if entry["tries"] >= MAX_TRIES else "pending"


def target_hours(job: dict) -> float:
    """The time a job should take at most before the operator hears of it: ``LATE_FACTOR`` times the mix length of
    its order (the quote), else of the request, else one hour."""
    quote = (job.get("order") or {}).get("quote") or {}
    minutes = quote.get("minutes") or job.get("minutes_requested") or DEFAULT_MIX_MINUTES
    return LATE_FACTOR * float(minutes) / 60


def warn_hours(limit_h: float) -> float:
    """The age at which a job is warned about: 20 of the 24 hours (in proportion for a shorter limit)."""
    return WARN_HOURS if limit_h >= MAX_JOB_AGE_LIMIT_H else limit_h * WARN_HOURS / MAX_JOB_AGE_LIMIT_H


def _hours(seconds: float) -> str:
    return f"{seconds / 3600:.1f} h"


def _title(what: str, job: dict) -> str:
    return f"{what} (job {job['id'][:4]}…)"


class Pending(NamedTuple):
    """One alert waiting to go: its book entry and the job record that holds it (None: the global book)."""
    key: str
    entry: dict
    job: dict | None


class Alerter:
    def __init__(self, manager):
        self.manager = manager
        self._lock = threading.Lock()          # the global book; never held across a send
        self.path = manager.data / STATE_FILE
        self.book = {"global": {}, "sent": [], "summary_at": 0.0}
        try:
            if self.path.exists():
                self.book.update(json.loads(self.path.read_text(encoding="utf-8")))
        except Exception as exc:          # noqa: BLE001 - a damaged book must not stop the alerts; the type only
            log.warning("alerts: could not read %s (%s)", STATE_FILE, type(exc).__name__)

    def enabled(self) -> bool:
        settings = self.manager.settings
        return bool(settings.alert_email) and bool(settings.mail_dryrun or mail.configured(settings))

    # ------------------------------------------------------------ recording (cheap, no network)
    def job_alert(self, job: dict, kind: str, subject: str, lines: list[str]) -> None:
        """Record one alert for ``job``, once per kind. Safe under the manager lock; never raises."""
        try:
            if not self.enabled():
                return
            with self.manager._lock:
                alerts = job.setdefault("alerts", {})
                if kind not in alerts:
                    alerts[kind] = new_entry(at=self.manager.clock(), subject=SUBJECT_PREFIX + subject,
                                             body="\n".join(lines))
                    self._save_job(job)
        except Exception as exc:          # noqa: BLE001 - an alert must never break the caller; the type only
            log.warning("alerts: could not record %s (%s)", kind, type(exc).__name__)

    def global_alert(self, key: str, subject: str, lines: list[str]) -> None:
        """An alert with no job record of its own, once per ``key``."""
        try:
            if not self.enabled():
                return
            with self._lock:
                if key not in self.book["global"]:
                    self.book["global"][key] = new_entry(at=self.manager.clock(), subject=SUBJECT_PREFIX + subject,
                                                         body="\n".join(lines))
                    self._write_book()
        except Exception as exc:          # noqa: BLE001
            log.warning("alerts: could not record %s (%s)", key.split(":")[0], type(exc).__name__)

    def _save_job(self, job: dict) -> None:
        try:
            self.manager._save(job)
        except Exception as exc:          # noqa: BLE001 - a full disk is one of the things we report
            log.warning("alerts: could not save job %s (%s)", job.get("id"), type(exc).__name__)

    def _write_book(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_json(self.path, self.book)

    # ------------------------------------------------------------ finding the time-based conditions
    def scan(self, now: float) -> None:
        """Record what the clock and the job states say. Cheap: it saves a job only when it records something."""
        with self.manager._lock:
            for job in list(self.manager._jobs.values()):
                if job.get("status") == "failed":
                    self._scan_failed(job, now)
                elif job.get("status") in ACTIVE_STATUSES:
                    self._scan_active(job, now)

    def _scan_failed(self, job: dict, now: float) -> None:
        finished = float(job.get("finished_at") or job.get("updated_at") or now)
        if (job.get("withdrawn_at") or job.get("error_type") in CUSTOMER_CHOICE
                or now - finished > RECENT_FAILURE_H * 3600):
            return
        reason = REASON.match(str(job.get("error_type") or "failed")).group(0).strip() or "failed"
        elapsed = finished - float(job.get("created_at") or finished)
        self.job_alert(job, "failed", _title("job failed", job),
                       self._job_lines(job, now, "A job failed.") + [f"Reason: {reason}",
                                                                      f"Elapsed when it failed: {_hours(elapsed)}"])

    def _scan_active(self, job: dict, now: float) -> None:
        age = now - float(job.get("created_at") or now)
        limit_h = self.manager.settings.max_job_age_hours
        warn = warn_hours(limit_h)
        if age > 3600 * target_hours(job):
            self.job_alert(job, "late", _title("job past its target time", job),
                           self._job_lines(job, now, "A job is past its target time.")
                           + [f"Target: {target_hours(job):.1f} h ({LATE_FACTOR:g} times the mix length)"])
        if age >= 3600 * warn:
            self.job_alert(job, "age20", _title(f"job at {warn:g} h", job),
                           self._job_lines(job, now, f"A job reached {warn:g} h; at {limit_h:g} h it fails and "
                                                     "the customer owes nothing."))

    def _job_lines(self, job: dict, now: float, head: str) -> list[str]:
        """What every job alert says about the job: ids, state, age, ordered length, and where to look."""
        order = job.get("order") or {}
        age = now - float(job.get("created_at") or now)
        url = self.manager.settings.public_url.rstrip("/")
        return [head, f"Job: {job['id']}", f"Account: {order.get('account_id') or 'none'}",
                f"Status: {job.get('status')}, stage: {job.get('stage')}",
                f"Age: {_hours(age)} (the limit is {self.manager.settings.max_job_age_hours:g} h)",
                f"Mix ordered: {(order.get('quote') or {}).get('length') or 'unknown length'}",
                *([f"Admin: {url}/api/admin/jobs/{job['id']}"] if url else [])]

    # ------------------------------------------------------------ sending
    def flush(self, now: float) -> int:
        """Send what is pending within the hourly limit, then a summary of what was held back. Never raises;
        returns the emails sent."""
        room, sent, held = self._room(now), 0, []
        for item in self._pending_items():
            if item.entry["next_at"] > now:
                continue
            if room <= 0:
                held.append(item)
            elif self._deliver(item, now):
                room, sent = room - 1, sent + 1
            else:
                break          # the mail server is down: one attempt per tick is enough
        if held and now - self.book["summary_at"] >= 3600:
            sent += self._summarize(held, now)
        return sent

    def _room(self, now: float) -> int:
        """How many alert emails may still go in this hour."""
        with self._lock:
            self.book["sent"] = [t for t in self.book["sent"] if now - t < 3600]
            return PER_HOUR - len(self.book["sent"])

    def _pending_items(self) -> list[Pending]:
        with self.manager._lock:
            items = [Pending(kind, entry, job) for job in self.manager._jobs.values()
                     for kind, entry in (job.get("alerts") or {}).items() if entry["state"] == "pending"]
        with self._lock:
            items += [Pending(key, entry, None) for key, entry in self.book["global"].items()
                      if entry["state"] == "pending"]
        return items

    def _deliver(self, item: Pending, now: float) -> bool:
        """Send one alert; on a failure schedule its retry, or give up on it."""
        if self._send(item.entry["subject"], item.entry["body"]):
            self._mark(item, "sent", now)
            self._count_sent(now)
            return True
        state = record_failure(item.entry, now)
        if state == "gave_up":
            log.error("alerts: giving up on the alert %s after %d tries", item.key.split(":")[0], item.entry["tries"])
        self._mark(item, state, now)
        return False

    def _send(self, subject: str, body: str) -> bool:
        settings = self.manager.settings
        msg = EmailMessage()
        msg["Subject"], msg["To"] = subject, settings.alert_email
        msg["From"] = os.environ.get("DJAI_MAIL_FROM") or "Sonobolt <no-reply@example.invalid>"
        msg.set_content(body)
        msg.add_alternative("<pre>" + html.escape(body) + "</pre>", subtype="html")
        try:
            mail.transport(settings, msg)
        except Exception as exc:          # noqa: BLE001 - the type only: SMTP errors can quote an address
            log.warning("alerts: the alert email could not be sent (%s)", type(exc).__name__)
            return False
        return True

    def _mark(self, item: Pending, state: str, now: float) -> None:
        """Set an alert's state, dropping its text once it is no longer owed, and store it where it lives."""
        item.entry.update(state=state, at=now)
        if state != "pending":
            item.entry.pop("subject", None)
            item.entry.pop("body", None)
        if item.job is None:
            with self._lock:
                self._write_book()
        else:
            with self.manager._lock:
                self._save_job(item.job)

    def _count_sent(self, now: float) -> None:
        with self._lock:
            self.book["sent"].append(now)
            self._write_book()

    def _summarize(self, held: list[Pending], now: float) -> int:
        """One email naming the alerts the hourly limit held back; they count as told. Returns emails sent."""
        shown = held[:SUMMARY_MAX_LINES]
        lines = [f"{len(held)} more alerts were held back: {PER_HOUR} alert emails went out in the last hour.", "",
                 *(f"- {item.key.split(':')[0]}: {item.job['id'] if item.job else item.key}" for item in shown)]
        if len(held) > len(shown):
            lines.append(f"... and {len(held) - len(shown)} more")
        if not self._send(f"{SUBJECT_PREFIX}{len(held)} more alerts held back", "\n".join(lines)):
            return 0
        for item in held:
            self._mark(item, "summarized", now)
        with self._lock:
            self.book["summary_at"] = now
            self.book["sent"].append(now)
            self.book["global"] = {key: entry for key, entry in self.book["global"].items()
                                   if entry["state"] == "pending" or now - entry["at"] < KEEP_TOLD_DAYS * 86400}
            self._write_book()
        return 1


# ---------------------------------------------------------------- module interface

_make = threading.Lock()


def of(manager) -> Alerter:
    """The manager's alerter, made on first use; it also takes over the deletion log's ALERT conditions."""
    with _make:
        alerter = getattr(manager, "_alerter", None)
        if alerter is None:
            alerter = manager._alerter = Alerter(manager)
            deletions = manager.deletions
            deletions.on_alert = alerter.global_alert
            for alert in deletions.early_alerts:
                alerter.global_alert(*alert)
            deletions.early_alerts.clear()
        return alerter


def job_alert(manager, job: dict, kind: str, subject: str, lines: list[str]) -> None:
    """Record an alert about ``job`` (see ``Alerter.job_alert``) for the code that raises one."""
    of(manager).job_alert(job, kind, subject, lines)


def tick(manager) -> int:
    """Find what is due and send what is pending. Never raises; returns the emails sent."""
    try:
        alerter = of(manager)
        if not alerter.enabled():
            return 0
        now = manager.clock()
        alerter.scan(now)
        return alerter.flush(now)
    except Exception as exc:          # noqa: BLE001 - never kill the loop; the type only
        log.warning("alerts: the tick failed (%s)", type(exc).__name__)
        return 0


class Ticker:
    """Runs the given ticks (``alerts.tick``, ``notices.tick``) at start and then every ``interval_s`` seconds. An
    interval of 0 runs nothing: tests call the ticks themselves."""

    def __init__(self, interval_s: float, *ticks: Callable[[], object]):
        self.interval_s = float(interval_s)
        self.ticks = ticks
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self.interval_s > 0:
            self._thread = threading.Thread(target=self._loop, name="djai-alerts", daemon=True)
            self._thread.start()

    def _loop(self) -> None:
        while True:
            for tick_once in self.ticks:
                tick_once()
            if self._stop.wait(self.interval_s):
                return

    def stop(self, timeout: float = 5.0) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout)
