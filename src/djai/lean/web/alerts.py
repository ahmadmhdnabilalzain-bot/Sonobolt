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

from . import mail
from .settings import MAX_JOB_AGE_LIMIT_H
from .util import atomic_write_json

log = logging.getLogger(__name__)

STATE_FILE = "alerts.json"
PER_HOUR = 20
MAX_TRIES = 5
RETRY_S = (60, 300, 900, 3600)
SUMMARY_MAX_LINES = 40
LATE_FACTOR = 1.5          # target time = the ordered mix length times this (the owner: 1 h of mix in about 1 h)
DEFAULT_MIX_MINUTES = 60          # an order without a quote
WARN_HOURS = 20.0          # of the 24 allowed
RECENT_FAILURE_H = 48          # a failure older than this was not new when the loop found it (a first start after an upgrade)
KEEP_GLOBAL_DAYS = 30
ACTIVE = ("queued", "running", "delivering")
CUSTOMER_CHOICE = ("payment was not completed", "withdrawn by the customer")          # no fault of the platform
REASON = re.compile(r"[^(:“\"]{0,80}")          # a reason's words up to any detail, quote or colon


def _hours(seconds: float) -> str:
    return f"{seconds / 3600:.1f} h"


def target_hours(job: dict) -> float:
    """The time a job should take at most before the operator hears of it: ``LATE_FACTOR`` times the mix length of
    its order (the quote), else of the request, else one hour."""
    quote = (job.get("order") or {}).get("quote") or {}
    minutes = quote.get("minutes") or job.get("minutes_requested") or DEFAULT_MIX_MINUTES
    return LATE_FACTOR * float(minutes) / 60


def warn_hours(limit_h: float) -> float:
    return WARN_HOURS if limit_h >= MAX_JOB_AGE_LIMIT_H else limit_h * WARN_HOURS / MAX_JOB_AGE_LIMIT_H


class Alerter:
    def __init__(self, manager):
        self.m = manager
        self._lock = threading.Lock()          # the state file; never held across a send
        self.path = manager.data / STATE_FILE
        self.state = {"global": {}, "sent": [], "summary_at": 0.0}
        try:
            if self.path.exists():
                self.state.update(json.loads(self.path.read_text(encoding="utf-8")))
        except Exception as exc:          # noqa: BLE001 - a damaged book must not stop the alerts; the type only
            log.warning("alerts: could not read %s (%s)", STATE_FILE, type(exc).__name__)

    # ------------------------------------------------------------ recording (cheap, no network)
    def enabled(self) -> bool:
        s = self.m.settings
        return bool(s.alert_email) and bool(s.mail_dryrun or mail.configured(s))

    def _pending(self, now: float, subject: str, lines: list[str]) -> dict:
        return {"state": "pending", "tries": 0, "next_at": 0, "at": now, "subject": subject, "body": "\n".join(lines)}

    def job_alert(self, job: dict, kind: str, subject: str, lines: list[str]) -> None:
        """Record one alert for ``job``, once per kind. Safe under the manager lock; never raises."""
        try:
            if not self.enabled():
                return
            with self.m._lock:
                book = job.setdefault("alerts", {})
                if kind in book:
                    return
                book[kind] = self._pending(self.m.clock(), subject, lines)
                self._save(job)
        except Exception as exc:          # noqa: BLE001 - an alert must never break the caller; the type only
            log.warning("alerts: could not record %s (%s)", kind, type(exc).__name__)

    def global_alert(self, key: str, subject: str, lines: list[str]) -> None:
        """An alert with no job record of its own, once per ``key``."""
        try:
            if not self.enabled():
                return
            with self._lock:
                if key in self.state["global"]:
                    return
                self.state["global"][key] = self._pending(self.m.clock(), subject, lines)
                self._write()
        except Exception as exc:          # noqa: BLE001
            log.warning("alerts: could not record %s (%s)", key.split(":")[0], type(exc).__name__)

    def _save(self, job: dict) -> None:
        try:
            self.m._save(job)
        except Exception as exc:          # noqa: BLE001 - a full disk is one of the things we report
            log.warning("alerts: could not save job %s (%s)", job.get("id"), type(exc).__name__)

    def _write(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_json(self.path, self.state)

    # ------------------------------------------------------------ finding the time-based conditions
    def _job_lines(self, job: dict, now: float, head: str) -> list[str]:
        order, age = job.get("order") or {}, now - float(job.get("created_at") or now)
        quote = order.get("quote") or {}
        url = self.m.settings.public_url.rstrip("/")
        return [head, f"Job: {job['id']}", f"Account: {order.get('account_id') or 'none'}",
                f"Status: {job.get('status')}, stage: {job.get('stage')}",
                f"Age: {_hours(age)} (the limit is {self.m.settings.max_job_age_hours:g} h)",
                f"Mix ordered: {quote.get('length') or 'unknown length'}",
                *([f"Admin: {url}/api/admin/jobs/{job['id']}"] if url else [])]

    def scan(self, now: float) -> None:
        """Record what the clock and the job states say. Cheap: it saves a job only when it records something."""
        limit_h = self.m.settings.max_job_age_hours
        warn = warn_hours(limit_h)
        with self.m._lock:
            for job in list(self.m._jobs.values()):
                short = job["id"][:4] + "…"
                created = float(job.get("created_at") or now)
                age = now - created
                status = job.get("status")
                if status == "failed":
                    done = float(job.get("finished_at") or job.get("updated_at") or now)
                    if (job.get("withdrawn_at") or job.get("error_type") in CUSTOMER_CHOICE
                            or now - done > RECENT_FAILURE_H * 3600):
                        continue
                    reason = REASON.match(str(job.get("error_type") or "failed")).group(0).strip() or "failed"
                    self.job_alert(job, "failed", f"Sonobolt alert: job failed (job {short})",
                                   self._job_lines(job, now, "A job failed.")
                                   + [f"Reason: {reason}", f"Elapsed when it failed: {_hours(done - created)}"])
                elif status in ACTIVE:
                    if age > 3600 * target_hours(job):
                        self.job_alert(job, "late", f"Sonobolt alert: job past its target time (job {short})",
                                       self._job_lines(job, now, "A job is past its target time.")
                                       + [f"Target: {target_hours(job):.1f} h ({LATE_FACTOR:g} times the mix length)"])
                    if age >= 3600 * warn:
                        self.job_alert(job, "age20", f"Sonobolt alert: job at {warn:g} h (job {short})",
                                       self._job_lines(job, now, f"A job reached {warn:g} h; at "
                                                       f"{limit_h:g} h it fails and the customer owes nothing."))

    # ------------------------------------------------------------ sending
    def _transport(self, subject: str, body: str) -> bool:
        s = self.m.settings
        msg = EmailMessage()
        msg["Subject"], msg["To"] = subject, s.alert_email
        msg["From"] = os.environ.get("DJAI_MAIL_FROM") or "Sonobolt <no-reply@example.invalid>"
        msg.set_content(body)
        msg.add_alternative("<pre>" + html.escape(body) + "</pre>", subtype="html")
        try:
            mail.transport(s, msg)
        except Exception as exc:          # noqa: BLE001 - the type only: SMTP errors can quote an address
            log.warning("alerts: the alert email could not be sent (%s)", type(exc).__name__)
            return False
        return True

    def _items(self) -> list[tuple]:
        """Every pending alert as (holder dict, key, entry), job ones first."""
        with self.m._lock:
            items = [(job.get("alerts"), kind, e, job) for job in self.m._jobs.values()
                     for kind, e in (job.get("alerts") or {}).items() if e.get("state") == "pending"]
        with self._lock:
            items += [(self.state["global"], key, e, None) for key, e in self.state["global"].items()
                      if e.get("state") == "pending"]
        return items

    def _mark(self, item: tuple, state: str, now: float) -> None:
        _, key, e, job = item
        e["state"] = state
        e["at"] = now
        if state != "pending":
            e.pop("subject", None)
            e.pop("body", None)
        if job is not None:
            with self.m._lock:
                self._save(job)
        else:
            with self._lock:
                self._write()

    def flush(self, now: float) -> int:
        """Send what is pending, within the hourly limit; returns the emails sent. Never raises."""
        sent = 0
        with self._lock:
            self.state["sent"] = [t for t in self.state["sent"] if now - t < 3600]
            room = PER_HOUR - len(self.state["sent"])
        held = []
        for item in self._items():
            e = item[2]
            if e.get("next_at", 0) > now:
                continue
            if room <= 0:
                held.append(item)
                continue
            if self._transport(e["subject"], e["body"]):
                self._mark(item, "sent", now)
                with self._lock:
                    self.state["sent"].append(now)
                    self._write()
                room -= 1
                sent += 1
                continue
            e["tries"] = e.get("tries", 0) + 1
            e["next_at"] = now + RETRY_S[min(e["tries"], len(RETRY_S)) - 1]
            if e["tries"] >= MAX_TRIES:
                log.error("alerts: giving up on the alert %s after %d tries; see the log", item[1], e["tries"])
                self._mark(item, "gave_up", now)
            else:
                self._mark(item, "pending", now)
            break          # the mail server is down: one attempt per tick is enough
        if held and now - self.state.get("summary_at", 0) >= 3600:
            sent += self._summarize(held, now)
        return sent

    def _summarize(self, held: list[tuple], now: float) -> int:
        lines = [f"{len(held)} more alerts were held back: {PER_HOUR} alert emails went out in the last hour.", ""]
        lines += [f"- {key.split(':')[0]}: {job['id'] if job else key}" for _, key, _, job in held[:SUMMARY_MAX_LINES]]
        if len(held) > SUMMARY_MAX_LINES:
            lines.append(f"... and {len(held) - SUMMARY_MAX_LINES} more")
        if not self._transport(f"Sonobolt alert: {len(held)} more alerts held back", "\n".join(lines)):
            return 0
        for item in held:
            self._mark(item, "summarized", now)
        with self._lock:
            self.state["summary_at"] = now
            self.state["sent"].append(now)
            self.state["global"] = {k: v for k, v in self.state["global"].items()
                                    if v.get("state") == "pending" or now - v.get("at", now) < KEEP_GLOBAL_DAYS * 86400}
            self._write()
        return 1


# ---------------------------------------------------------------- module interface

_make = threading.Lock()


def of(manager) -> Alerter:
    """The manager's alerter, made on first use; it also takes over the deletion log's ALERT conditions."""
    with _make:
        a = getattr(manager, "_alerter", None)
        if a is None:
            a = manager._alerter = Alerter(manager)
            manager.deletions.on_alert = lambda key, subject, lines: a.global_alert(key, f"Sonobolt alert: {subject}", lines)
            for alert in manager.deletions.early_alerts:
                manager.deletions.on_alert(*alert)
            manager.deletions.early_alerts.clear()
        return a


def job_alert(manager, job: dict, kind: str, subject: str, lines: list[str]) -> None:
    of(manager).job_alert(job, kind, f"Sonobolt alert: {subject}", lines)


def tick(manager) -> int:
    """Find what is due and send what is pending. Never raises; returns the emails sent."""
    try:
        a = of(manager)
        if not a.enabled():
            return 0
        now = manager.clock()
        a.scan(now)
        return a.flush(now)
    except Exception as exc:          # noqa: BLE001 - never kill the loop; the type only
        log.warning("alerts: the tick failed (%s)", type(exc).__name__)
        return 0


class Ticker:
    """Runs ``tick`` (and ``notices.tick``) at start and then every ``Settings.alert_interval_s`` seconds (0: not at all, tests call ``tick``)."""

    def __init__(self, manager):
        self.manager = manager
        self.interval_s = float(manager.settings.alert_interval_s)
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self.interval_s > 0:
            self._thread = threading.Thread(target=self._loop, name="djai-alerts", daemon=True)
            self._thread.start()

    def _loop(self) -> None:
        from . import notices          # deferred: it imports this module
        while True:
            tick(self.manager)
            notices.tick(self.manager)          # the receipt and the expiry reminder go out on the same beat
            if self._stop.wait(self.interval_s):
                return

    def stop(self, timeout: float = 5.0) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout)
