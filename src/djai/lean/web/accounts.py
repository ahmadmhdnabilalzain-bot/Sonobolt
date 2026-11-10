"""Accounts: sign-up, sign-in by an emailed one-time code, sessions, re-acceptance and deletion (CODE-CHANGES A1
to A9; Terms 4.1, 5, 19.2; Privacy 2, 4, 5, 9, 11). No passwords: the emailed code is the sign-in (ledger DJAI-203).

Stored under ``DATA_DIR/accounts/``:

* ``accounts.json``: each account (id, name, mobile number in E.164, email, the Terms and Privacy versions it
  accepted) and the sessions, by the SHA-256 of their cookie token, never the token. An account's details go when
  it is deleted (Privacy 4 allows 30 days; this is at once).
* ``signups.jsonl``, append-only: the sign-up record of Terms 5.3 (A2), each re-acceptance (A9, Terms 19.2), and a
  ``closed`` line when the account goes. Only what Privacy 2 lists for the sign-up record: no phone number.
* ``orders.jsonl``, append-only: the raw IP and approximate location of each order, by job (A3, Privacy 2).
* ``signin_state.json`` (+ ``signin_state.lock``): the short-lived sign-in state, below. Version 1, one JSON object:
  ``{"v": 1, "codes": {"email|purpose|SHA-256 of the binding": {purpose, hash, expires, tries, payload}},
  "opened": {SHA-256 of the cookie: {"_at", "terms": {...}, "privacy": {...}}}, "wrong_per_email" | "wrong_known" |
  "inbox_hour" | "inbox_day": {key: [times]}}``.

Retention (Privacy 4), run by ``sweep`` on its own thread here: a raw IP older than 2 years is replaced by its
keyed hash (``retention.ip_hash``), the location stays; sign-up records go 6 years after the account is closed,
order lines 6 years after the order.

The phone number is not verified: nothing sends it a code, so a match is a signal for a person (A7), never proof.
The date of birth is checked for 18 or over before anything is kept, and then lives only in the sign-up record;
a date under 18 is refused and kept nowhere (Terms 4.1, Privacy 9).

One-time codes: 6 digits from ``secrets``; only an HMAC of the code (keyed like the IP hash) is held, for 10
minutes and 5 tries, and deleted when used. Each code is tied to the browser that asked for it (``sb_pending``, an
HttpOnly cookie; a deletion code to the signed-in account), and so is a pending sign-up: no other browser can
replace, burn or verify it, and the sign-up record is the one the verifying browser made. Sends are limited per
address, per email from that address and per inbox (5 an hour, 20 a day); wrong codes are capped at 20 an
hour per email from all strangers together, while a browser that signed in before keeps its own allowance. Sign-up and
sign-in answer the same whether or not the email has an account (an existing one is sent a sign-in code), so the
answers name no account.

Sign-in state is a small file, ``accounts/signin_state.json`` (``statefile.py``, OPS-PER-USE part F), not memory, so
a web app that scales to zero and wakes loses nothing: the codes (their HMAC only, never the code) with the pending
sign-ups bound to them, the documents opened before the tick, and the guess and inbox counters. Every operation
locks the file (an OS file lock across the threads and processes of one replica), reads it, drops what has expired,
does its work and replaces the file atomically (mode 0600); a guess is reserved before the code is compared and the
reservation is on disk when the lock is released. A file that cannot be trusted (corrupt or an unknown version) is
moved aside as ``signin_state.json.corrupt-<time>`` (removed after 24 hours) and holds no code: every verification
fails and no guess is let through, and this process's own guess counters are kept. If the file cannot be read or
written, or a new sign-up or sign-in code would pass its cap (``MAX_CODES`` codes, ``MAX_STATE_BYTES``), the request
is refused with 503; the account-deletion code is never refused for that, and opening a document never is (the oldest
of ``MAX_OPENED`` openings is dropped instead). Nothing is
kept that was not kept in memory before, and nothing for longer: a code and a pending sign-up for 10 minutes, an
opened document for an hour, the counters for their hour or day.

The lock is ``flock`` (``msvcrt`` on Windows). It is reliable within one replica; across containers on the Azure
Files share it is the unproven item of OPS-PER-USE "Locks on the share", and this module does not rely on it: the
plan runs one web replica.

Expired entries would otherwise stay in the file until the next request, and the app may sleep for days. So
``purge_expired(data_dir)`` opens the file under the lock and drops everything expired, the temp files a crash left
and quarantined files past 24 hours; it writes nothing when nothing changed. It runs at ``Accounts.start()`` and every
10 minutes in the accounts thread while the app is awake, and the cron tick job (part C, ``djai.lean.web.tick``)
calls it every 10 minutes without waking the web app::

    from djai.lean.web.accounts import purge_expired
    purge_expired(data_dir)          # DATA_DIR; the clock is time.time
"""
from __future__ import annotations

import contextlib
import hashlib
import hmac
import json
import logging
import math
import os
import re
import secrets
import threading
import time
from collections import deque
from datetime import date, datetime, timedelta, timezone
from ipaddress import ip_address, ip_network
from pathlib import Path

from fastapi import HTTPException, Request

from . import geo, retention, services, statements
from .compliance import EMAIL_RE, JsonLog, RateLimit, clean_text
from .guards import client_ip, real_client_ip
from .security import SESSION_COOKIE
from .statefile import Corrupt, StateFile
from .statements import TERMS_VERSION
from .util import atomic_write_json, event

log = logging.getLogger(__name__)

CODE_TTL_S = 600
CODE_TRIES = 5                      # wrong tries per code, then it is dead
WRONG_PER_EMAIL_HOUR = 20           # wrong codes per email per hour from strangers: odds of a guess <= 20 / 10**6
WRONG_KNOWN_HOUR = 10               # and from the owner's own browsers, a separate bucket: <= 30 / 10**6 in all
INBOX_PER_HOUR, INBOX_PER_DAY = 5, 20          # codes mailed to one inbox
# The daily lock (owner's decision, 10 Nov 2026, docs/SECURITY-CWE-REVIEW.md D3): 10 wrong sign-in or sign-up codes for
# one email within 24 hours, from unknown browsers, lock that email for 24 hours for every unknown browser: no code is
# mailed to it and no code is accepted from them, the right one included. The answers stay the ones every email gets, so the lock tells nobody whether the
# email has an account. The account-deletion code (signed in, its own code) is neither counted nor locked.
# A known browser (one that signed in to the account with its current binding within ``KNOWN_BROWSER_S``) is exempt:
# it keeps only its own hourly cap, so the lock cannot be used to keep a customer out of their account.
LOCK_WRONG, LOCK_SPAN_S, LOCK_S = 10, 86400, 86400
KNOWN_BROWSER_S = 90 * 86400
LOCKED = "Too many wrong codes for this email address. For your safety, sign-in to it is paused for 24 hours."
SESSION_TTL_S = 30 * 86400          # absolute: sign in again after 30 days
SESSION_IDLE_S = 7 * 86400          # and after 7 days unused
SESSION_TOUCH_S = 600               # last use is written at most this often
OPENED_COOKIE = "sb_opened"
BIND_COOKIE = "__Host-sb_pending"          # ties a code, and a pending sign-up, to the browser that asked for it
OPENED_TTL_S = 3600                 # an opened document counts for the tick for an hour
RAW_IP_S = 2 * retention.YEAR_S
RECORD_S = retention.RECORD_YEARS * retention.YEAR_S
SWEEP_S = 6 * 3600
STATE_FILE = "signin_state.json"
STATE_VERSION = 1
# Caps on the state file. A pending sign-up code is about 2 KB (the acceptance record it carries), so 1,000 of them
# are 2 MB; the counters (one entry per email asked about, for up to a day) may use as much again. New codes get a
# 503 past either number, and the byte budget does not count the opened documents (they have their own cap).
MAX_CODES = 1000
ADDED_WINDOWS = ("wrong_day", "email_lock")          # counters added after version 1: a file without them is still sound
MAX_STATE_BYTES = 4 * 1024 * 1024
MAX_OPENED = 2000                   # about 600 bytes each; past it the oldest opening is dropped, never refused
PURGE_S = 600                       # the accounts thread, and the tick job, drop expired state this often
CORRUPT_KEEP_S = 86400              # a damaged state file is kept aside this long, then removed
MIN_AGE = 18
GST = timezone(timedelta(hours=4))
PHONE_RE = re.compile(r"\+[1-9]\d{7,14}")
PLATFORMS = ("web", "ios", "android")
DOCS = ("terms", "privacy")
WRONG_CODE = "That code is not right, or it has expired. Ask for a new code and try again."
SENT = "If this email address can be used, we have sent it a 6-digit code. It works for 10 minutes."
# Privacy 5, what stays after an account is deleted, and why (shown before and after the deletion)
KEPT = [
    {"what": "Sign-up record: name, email, date of birth, the Terms you accepted, time, IP address and approximate "
             "location",
     "why": "To show that you accepted our Terms, and to bring or defend legal claims; 6 years after the account "
            "closes. The IP address is replaced by a keyed hash after 2 years"},
    {"what": "Evidence record of each job: the statements you ticked and a SHA-256 fingerprint of each file, no audio",
     "why": "To answer copyright complaints and bring or defend legal claims; 6 years from the job"},
    {"what": "Order record of each job: name, email, IP address, song titles, tracklist, no audio",
     "why": "To answer questions and complaints, and bring or defend legal claims; 6 years from the job. The IP "
            "address is replaced by a keyed hash after 2 years"},
    {"what": "Invoices", "why": "UAE tax and accounting law; 7 years after the end of their year"},
    {"what": "Deletion log: hash, size and time of each deleted file, no audio and no file names",
     "why": "Proof that the audio was deleted; 6 years from the deletion"},
]


def iso(t: float) -> str:
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ---------------------------------------------------------------- the App Review sign-in (M7)
# ``DJAI_REVIEW_EMAIL`` + ``DJAI_REVIEW_CODE`` give one account a fixed 6-digit code that is never mailed, for a store
# reviewer. A fixed code is a standing password shared in the review notes, so production accepts it only inside a
# window the owner opens on purpose: ``DJAI_REVIEW_UNTIL`` (UTC, ISO 8601, e.g. 2026-11-24T00:00:00Z), at most
# ``REVIEW_MAX_DAYS`` ahead. A production start with the code and no valid window is refused (app.py); once the window
# has passed the code is ignored without a restart. Development keeps the old behaviour (no window needed).
REVIEW_MAX_DAYS = 30


def review_until() -> float | None:
    """``DJAI_REVIEW_UNTIL`` as a UTC timestamp, or None when it is empty or not a date-time."""
    raw = os.environ.get("DJAI_REVIEW_UNTIL", "").strip()
    try:
        until = datetime.fromisoformat(raw.replace("Z", "+00:00")) if raw else None
    except ValueError:
        return None
    if until is None:
        return None
    return (until if until.tzinfo else until.replace(tzinfo=timezone.utc)).timestamp()


def review_open(now: float) -> bool:
    """The review window is set, still open and no longer than ``REVIEW_MAX_DAYS`` from now."""
    until = review_until()
    return until is not None and now < until <= now + REVIEW_MAX_DAYS * 86400


def review_problems(now: float) -> list[str]:
    """For a production start: what is wrong with the review sign-in's settings (nothing when it is off). A window
    that has already closed is not a problem: the code is then simply ignored."""
    email, code = os.environ.get("DJAI_REVIEW_EMAIL", "").strip(), os.environ.get("DJAI_REVIEW_CODE", "").strip()
    if not email and not code:
        return []
    out = []
    if not (EMAIL_RE.fullmatch(email.casefold()) and re.fullmatch(r"\d{6}", code)):
        out.append("DJAI_REVIEW_EMAIL and a 6-digit DJAI_REVIEW_CODE together, or neither")
    until = review_until()
    if until is None:
        out.append("DJAI_REVIEW_UNTIL (UTC, ISO 8601) closing the App Review window, since DJAI_REVIEW_CODE is set")
    elif until > now + REVIEW_MAX_DAYS * 86400:
        out.append(f"DJAI_REVIEW_UNTIL at most {REVIEW_MAX_DAYS} days ahead (the fixed review code is a shared "
                   "password; unset it when the review ends)")
    return out


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------- what a sign-up form carries

def normal_email(raw: str | None) -> str:
    email = clean_text(raw, 254).casefold()
    if not EMAIL_RE.fullmatch(email):
        raise HTTPException(400, "Please enter a valid email address.")
    return email


def e164(raw: str | None) -> str:
    """A mobile number in E.164. A UAE number may be typed the local way (050 123 4567)."""
    p = re.sub(r"[\s\-().]", "", clean_text(raw, 40))
    if p.startswith("00"):
        p = "+" + p[2:]
    elif p.startswith("0"):
        p = "+971" + p[1:]
    if not PHONE_RE.fullmatch(p):
        raise HTTPException(400, "Please enter your mobile number with its country code, for example "
                                 "+971 50 123 4567.")
    return p


def age_on(born: date, today: date) -> int:
    return today.year - born.year - ((today.month, today.day) < (born.month, born.day))


def check_dob(raw: str | None, now: float) -> str:
    """Terms 4.1: 18 or over on today's date in the UAE, or refused before the date is kept anywhere."""
    try:
        born = date.fromisoformat((raw or "").strip())
    except ValueError:
        raise HTTPException(400, "Please enter your date of birth.") from None
    today = datetime.fromtimestamp(now, GST).date()
    if born.year < 1900 or born > today:
        raise HTTPException(400, "Please check your date of birth.")
    if age_on(born, today) < MIN_AGE:
        raise HTTPException(403, "Sonobolt is only for people aged 18 or over, so we cannot create an account "
                                 "for you. We have not kept the date you entered.")
    return born.isoformat()


def approx_location(http: Request, settings) -> dict:
    """A3: from the network only, never the device. The country as ``geo.origin`` believes it; Cloudflare's
    visitor-location headers for region and city only when the country came from Cloudflare itself."""
    country, source = geo.origin(client_ip(http, settings.trust_proxy), http.headers.get("cf-ipcountry"),
                                 settings, "AE")
    out = {"country": country, "source": source}
    if source == "cloudflare":
        for key, header in (("region", "cf-region"), ("city", "cf-ipcity")):
            if value := clean_text(http.headers.get(header), 80):
                out[key] = value
    return out


def signup_statement() -> dict:
    """The acceptance tick: the same words as the order page's Terms tick (statements.py, one source, B6)."""
    return {"terms": {"en": statements.TERMS_STATEMENT, "ar": statements.TERMS_STATEMENT_AR}}


def jobs_of(manager, account: dict) -> list[dict]:
    """The account's own jobs, by its id: another account with the same email (after a deletion) sees none."""
    return [j for j in manager.jobs_for(account["email"]) if (j.get("order") or {}).get("account_id") == account["id"]]


def _retain(log: JsonLog, change) -> None:
    """Retention only (Privacy 4), the one change an append-only record may get: ``change(records)`` returns the
    records to keep, or None for no change. Read, change and replace under the log's lock, so no line appended
    meanwhile is lost."""
    with log._lock:
        try:
            records = [json.loads(x) for x in log.path.read_text(encoding="utf-8").splitlines() if x.strip()]
        except FileNotFoundError:
            return
        kept = change(records)
        if kept is not None:
            tmp = log.path.with_suffix(".tmp")
            tmp.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in kept), encoding="utf-8")
            os.replace(tmp, log.path)


class Window:
    """Events per key within ``span_s``, each check-and-add atomic (``try_add``). A call trims only its own key;
    stale keys go in a sweep at most once a minute, so the cost of a call does not grow with other keys and the
    state never holds much more than one window's events."""
    SWEEP_S = 60.0

    def __init__(self, span_s: float):
        self.span_s = span_s
        self._events: dict[str, deque] = {}
        self._lock = threading.Lock()
        self._next_sweep = 0.0

    def _trim(self, key: str, now: float) -> int:          # caller holds the lock
        q = self._events.get(key)
        while q and q[0] <= now - self.span_s:
            q.popleft()
        if q is not None and not q:
            del self._events[key]
        return len(q) if q else 0

    def _sweep(self, now: float) -> None:          # caller holds the lock
        if now >= self._next_sweep:
            self._next_sweep = now + self.SWEEP_S
            for key in list(self._events):
                self._trim(key, now)

    def count(self, key: str, now: float) -> int:
        with self._lock:
            self._sweep(now)
            return self._trim(key, now)

    def try_add(self, key: str, now: float, limit: float = float("inf")) -> int:
        """Reserve one event if fewer than ``limit`` are in the window: the count after it, or 0 if refused."""
        with self._lock:
            self._sweep(now)
            if self._trim(key, now) >= limit:
                return 0
            q = self._events.setdefault(key, deque())
            q.append(now)
            return len(q)

    def give_back(self, key: str) -> None:
        """Undo one reservation (a success, or a later check that refused)."""
        with self._lock:
            q = self._events.get(key)
            if q:
                q.pop()
                if not q:
                    del self._events[key]

    # ---- the stored form, {key: [times]}
    def expire(self, now: float) -> None:
        with self._lock:
            for key in list(self._events):
                self._trim(key, now)

    def dump(self) -> dict[str, list[float]]:
        with self._lock:
            return {k: list(q) for k, q in self._events.items()}

    @staticmethod
    def parse(stored) -> dict[str, deque]:
        """The events of a stored form, or ValueError if it is not one (nothing is replaced until it is sound)."""
        if not isinstance(stored, dict):
            raise ValueError("window")
        out = {}
        for key, times in stored.items():
            if not isinstance(times, list) or not all(_is_time(t) for t in times):
                raise ValueError("window")
            if times:
                out[str(key)] = deque(sorted(times))
        return out

    def replace(self, events: dict[str, deque]) -> None:
        with self._lock:
            self._events = events


def _is_time(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def ip_key(ip: str) -> str:
    """The rate-limit key of an address: IPv6 by its /64, which one client holds whole."""
    try:
        addr = ip_address(ip)
    except ValueError:
        return ip
    return str(ip_network(f"{addr}/64", strict=False)) if addr.version == 6 else str(addr)


class Accounts:
    def __init__(self, data_dir: Path, settings, clock, served_doc):
        """``served_doc(doc, lang)``: the text of the document ``/terms`` or ``/privacy`` serves (not the page around it), for its hash."""
        self.data_dir = Path(data_dir)
        self.dir = self.data_dir / "accounts"
        self.settings, self.clock, self.served_doc = settings, clock, served_doc
        self.signups = JsonLog(self.dir / "signups.jsonl")
        self.orders = JsonLog(self.dir / "orders.jsonl")
        self._lock = threading.RLock()
        self.state = StateFile(self.dir / STATE_FILE)
        self._alert_at = 0.0
        # The working copy of the state file, valid inside ``_state()`` only: every operation loads it afresh.
        self._codes: dict[str, dict] = {}          # "email|purpose|SHA-256 of the browser binding" -> the code owed
        self._opened: dict[str, dict] = {}         # SHA-256 of the opened-documents cookie -> {doc: when, which}
        self.wrong_per_email, self.wrong_known = Window(3600), Window(3600)
        self.inbox_hour, self.inbox_day = Window(3600), Window(86400)
        self.wrong_day, self.email_lock = Window(LOCK_SPAN_S), Window(LOCK_S)          # the daily lock
        self._windows = {"wrong_per_email": self.wrong_per_email, "wrong_known": self.wrong_known,
                         "inbox_hour": self.inbox_hour, "inbox_day": self.inbox_day,
                         "wrong_day": self.wrong_day, "email_lock": self.email_lock}
        # no overall cap: one would let anyone stop every sign-in for a day
        self.sends_per_email = RateLimit(per_client=3, overall=10 ** 9, window_s=900)          # per email and address
        self.sends_per_ip = RateLimit(per_client=10, overall=10 ** 9)
        self.checks_per_ip = RateLimit(per_client=30, overall=10 ** 9, window_s=900)
        self.opens_per_ip = RateLimit(per_client=120, overall=10 ** 9)
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        try:
            self._db = json.loads((self.dir / "accounts.json").read_text(encoding="utf-8"))
        except FileNotFoundError:
            self._db = {"accounts": {}, "sessions": {}}

    # ------------------------------------------------------------ storage
    def _save(self) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        atomic_write_json(self.dir / "accounts.json", self._db)

    def by_email(self, email: str) -> dict | None:
        with self._lock:
            return next((dict(a) for a in self._db["accounts"].values() if a["email"] == email), None)

    def get(self, account_id: str) -> dict | None:
        with self._lock:
            a = self._db["accounts"].get(account_id)
            return dict(a) if a else None

    # ------------------------------------------------------------ the sign-in state file
    def _dump(self, *, opened: bool = True) -> dict:
        state = {"v": STATE_VERSION, "codes": self._codes, **{name: w.dump() for name, w in self._windows.items()}}
        return {**state, "opened": self._opened} if opened else state

    def _expire(self, now: float) -> None:
        """Expired codes (with the pending sign-up each carries), stale document openings and old counter events."""
        for k in [k for k, c in self._codes.items() if c["expires"] <= now]:
            del self._codes[k]
        for k in [k for k, v in self._opened.items() if v["_at"] <= now - OPENED_TTL_S]:
            del self._opened[k]
        for w in self._windows.values():
            w.expire(now)

    def _load(self, stored: dict | None) -> None:
        """Replace the working copy by the stored state. Anything not exactly the stored form raises ``Corrupt``
        before anything is replaced."""
        if stored is None:
            self._codes, self._opened = {}, {}
            for w in self._windows.values():
                w.replace({})
            return
        try:
            if stored.get("v") != STATE_VERSION:
                raise ValueError("version")
            codes, opened = stored["codes"], stored["opened"]
            if not isinstance(codes, dict) or not isinstance(opened, dict):
                raise ValueError("shape")
            for k, c in codes.items():
                if not (isinstance(c, dict) and isinstance(c.get("purpose"), str) and isinstance(c.get("hash"), str)
                        and _is_time(c.get("expires")) and type(c.get("tries")) is int
                        and (c.get("payload") is None or isinstance(c["payload"], dict))):
                    raise ValueError("code")
            for k, v in opened.items():
                if not (isinstance(v, dict) and _is_time(v.get("_at")) and all(
                        isinstance(v[d], dict) and _is_time(v[d].get("opened_at"))
                        and all(f in v[d] for f in ("opened_at_utc", "lang", "sha256", "version"))
                        for d in DOCS if d in v)):
                    raise ValueError("opened")
            windows = {name: Window.parse(stored[name] if name not in ADDED_WINDOWS else stored.get(name, {}))
                       for name in self._windows}
        except (KeyError, TypeError, ValueError, AttributeError) as exc:
            raise Corrupt(type(exc).__name__) from None
        self._codes, self._opened = codes, opened
        for name, w in self._windows.items():
            w.replace(windows[name])

    def _snapshot(self, *, opened: bool = True) -> str:
        return json.dumps(self._dump(opened=opened), sort_keys=True, default=str)

    def _read_state(self) -> bool:
        """Load the file into the working copy. True if it could not be trusted: it is moved aside, and no code or
        opening is held (this process's counters are kept, so the hour of guesses is not reset)."""
        try:
            self._load(self.state.read())
            return False
        except Corrupt as exc:
            log.error("ALERT: the sign-in state file cannot be trusted (%s); it is moved aside for 24 hours and "
                      "replaced by an empty one, pending codes are lost and no guess is let through.", exc)
            self._codes, self._opened = {}, {}
            self.state.quarantine(self.clock())
            return True

    @contextlib.contextmanager
    def _state(self):
        """Everything that touches a code, a pending sign-up, an opened document or a counter runs in here: the file
        is locked across threads and processes, read, purged of what has expired, handed to the body, purged
        again and replaced atomically if it changed, even when the body raises (a refused guess still counted).
        A file that cannot be trusted holds no code, so nothing verifies; this process's counters are kept. If the
        file cannot be read or written the request is refused, never let through.
        ponytail: the whole file is read and replaced per operation, which is fine under the caps (``MAX_CODES``,
        ``MAX_STATE_BYTES``); past them, move to SQLite."""
        try:
            with self._lock, self.state.locked():
                before = None if self._read_state() else self._snapshot()
                try:
                    yield
                finally:
                    self._expire(self.clock())
                    if self._snapshot() != before:
                        self.state.write(self._dump())
        except OSError:
            log.exception("The sign-in state file could not be read or written.")
            raise HTTPException(503, "Sign-in is busy. Please try again in a moment.") from None

    def _require_room(self) -> None:
        """Inside ``_state()``, before a code or a counter is added: refuse (503, and an ALERT once a minute) when the
        state holds ``MAX_CODES`` codes or is past ``MAX_STATE_BYTES`` (the opened documents not counted) even after
        what has expired is dropped, so a flood of requests cannot grow the file without end."""
        self._expire(self.clock())
        if len(self._codes) >= MAX_CODES or len(self._snapshot(opened=False)) > MAX_STATE_BYTES:
            now = time.monotonic()
            if now >= self._alert_at:
                self._alert_at = now + 60
                log.error("ALERT: the sign-in state is full (%d codes, limit %d codes / %d bytes); new codes are "
                          "refused until entries expire. Check for abuse.", len(self._codes), MAX_CODES,
                          MAX_STATE_BYTES)
            raise HTTPException(503, "Sign-in is busy. Please try again in a moment.")

    def purge_expired(self) -> None:
        """Drop everything expired from the file now, without a sign-in request: expired codes and the pending
        sign-ups they carry, old document openings and counter events, plus the temp files a crash left and damaged
        files kept aside for over 24 hours. Writes nothing if nothing changed."""
        with self._state():
            self.state.purge_files(self.clock(), CORRUPT_KEEP_S)

    # ------------------------------------------------------------ one-time codes
    def _code_hash(self, email: str, purpose: str, code: str) -> str:
        return retention.ip_hash(f"otp:{purpose}:{email}:{code}", self.data_dir)

    def _review_code(self, email: str) -> str | None:
        """M7: the App Review account receives no mail; its fixed code is in the review notes. Off unless both
        variables are set; a code of anything but 6 digits is ignored. In production the code also needs an open
        review window (``review_open``): outside it the fixed code signs nobody in, and the account gets an
        ordinary mailed code like anyone else."""
        review, code = os.environ.get("DJAI_REVIEW_EMAIL", "").strip().casefold(), os.environ.get(
            "DJAI_REVIEW_CODE", "").strip()
        if not (review and email == review and re.fullmatch(r"\d{6}", code)):
            return None
        if getattr(self.settings, "production", False) and not review_open(self.clock()):
            return None
        return code

    def known_browser(self, email: str, bound_to: str | None) -> bool:
        """A browser that signed in to this email's account with its current ``__Host-sb_pending`` cookie within the
        last ``KNOWN_BROWSER_S`` (90 days), as recorded on the server at that sign-in: HttpOnly, host-only and replaced
        at every sign-in and sign-out, so a planted or old value is never known. It has its own capped allowance of
        guesses while strangers exhaust theirs, and the daily lock does not apply to it. An entry from before the
        sign-in time was recorded (a bare hash) has no date, so it counts as unknown."""
        account = self.by_email(email)
        if not (account and bound_to):
            return False
        mine, now = sha(bound_to), self.clock()
        return any(isinstance(b, dict) and b.get("sha") == mine and now - float(b.get("at") or 0) <= KNOWN_BROWSER_S
                   for b in account.get("browsers", ()))

    def limit_sends(self, email: str, ip: str, *, new_code: bool = False) -> None:
        """Per address, per email from that address, and per inbox for everyone (5 an hour, 20 a day, counted for
        every request, mailed or not, so a 429 never says whether the email has an account). ``new_code``: a code
        for a stranger follows, so a full state refuses first (503) and no inbox slot is spent on it; the signed-in
        customer's deletion code is never refused for that reason."""
        now, key = self.clock(), ip_key(ip)
        refused = not self.sends_per_ip.allow(key, now) or not self.sends_per_email.allow(f"{email}|{key}", now)
        if not refused:          # reserve atomically: concurrent requests cannot both take the last slot
            cap_hour, cap_day = INBOX_PER_HOUR, INBOX_PER_DAY
            with self._state():
                if new_code:
                    self._require_room()
                if not self.inbox_hour.try_add(email, now, cap_hour):
                    refused = True
                elif not self.inbox_day.try_add(email, now, cap_day):
                    self.inbox_hour.give_back(email)
                    refused = True
        if refused:
            raise HTTPException(429, "Too many codes asked for. Please wait a few minutes and try again.")

    @staticmethod
    def binding(http: Request) -> tuple[str, bool]:
        """(the browser's pending-code cookie, whether it is new). Every code is tied to the browser that asked."""
        token = http.cookies.get(BIND_COOKIE)
        return (token, False) if token else (secrets.token_urlsafe(24), True)

    @staticmethod
    def new_binding() -> str:
        return secrets.token_urlsafe(24)

    def issue(self, email: str, purpose: str, bound_to: str, payload: dict | None = None) -> str | None:
        """A new code for this email, for this purpose, for this browser (``bound_to``: its cookie, or the account
        id for a deletion). Codes owed to other browsers stay valid: a request can replace only its own. Returns
        the code to send, or None for the review account, whose code is fixed and never mailed."""
        fixed = self._review_code(email)
        code = fixed or f"{secrets.randbelow(10 ** 6):06d}"
        now = self.clock()
        entry = {"purpose": purpose, "hash": self._code_hash(email, purpose, code), "expires": now + CODE_TTL_S,
                 "tries": 0, "payload": payload}
        with self._state():
            if purpose != "delete":
                self._require_room()
            self._codes[f"{email}|{purpose}|{sha(bound_to)}"] = entry
        return None if fixed else code

    def locked(self, email: str) -> bool:
        """The email is under the daily lock (``LOCK_WRONG`` wrong codes within 24 hours)."""
        with self._state():
            return bool(self.email_lock.count(email, self.clock()))

    def check_code(self, email: str, code: str | None, ip: str, purposes: tuple[str, ...],
                   bound_to: str | None, known: bool = False) -> tuple[str, dict]:
        """(purpose, payload) once a code this browser asked for matches; it is gone after that or after its 5th
        miss. Guessing: at most ``WRONG_PER_EMAIL_HOUR`` (20) wrong codes an hour per email from every address,
        browser and code together, and ``WRONG_KNOWN_HOUR`` (10) from the owner's own browsers (``known``: one
        that signed in before, or a signed-in deletion) in a separate bucket, so strangers cannot lock the owner
        out and the odds of guessing a 6-digit code stay under 30 in 1,000,000 an hour. The inbox cap (5 codes an
        hour, 5 tries each) bounds it again. An email without an account holds a decoy code (``start_signin``),
        so it counts and refuses exactly like one with an account. On top: the daily lock (``LOCK_WRONG`` wrong
        sign-in or sign-up codes for the email in 24 hours from unknown browsers lock it for 24 hours, 429 ``LOCKED``
        for every try from an unknown browser, whether or not the email has an account), which bounds a slow guesser
        to 10 tries a day. A known browser (``known_browser``) is neither counted nor locked."""
        now = self.clock()
        if not self.checks_per_ip.allow(ip_key(ip), now):
            raise HTTPException(429, "Too many tries. Please wait a few minutes and try again.")
        typed = re.sub(r"\s", "", code or "")[:12]
        lockable = "delete" not in purposes and not known          # a known browser keeps only its hourly cap
        with self._state():
            if lockable and self.email_lock.count(email, now):          # locked: not even the right code
                raise HTTPException(429, LOCKED)
            keys = [f"{email}|{p}|{sha(bound_to)}" for p in purposes] if bound_to else []
            owed = [(k, self._codes[k]) for k in keys if k in self._codes and self._codes[k]["expires"] > now]
            if not owed:          # no code owed to this browser: nothing to guess, so nothing counts
                raise HTTPException(400, WRONG_CODE)
            bucket, cap = (self.wrong_known, WRONG_KNOWN_HOUR) if known else (self.wrong_per_email,
                                                                              WRONG_PER_EMAIL_HOUR)
            # reserve the guess before comparing: concurrent guesses cannot pass the cap
            reserved = bucket.try_add(email, now, cap)
            if not reserved:
                raise HTTPException(429, "Too many tries. Please wait a few minutes and try again.")
            for k, c in owed:
                if hmac.compare_digest(c["hash"], self._code_hash(email, c["purpose"], typed)):
                    del self._codes[k]
                    bucket.give_back(email)          # a right code is not a wrong guess
                    return c["purpose"], c["payload"] or {}
            for k, c in owed:
                c["tries"] += 1
                if c["tries"] >= CODE_TRIES:
                    del self._codes[k]
            if lockable and self.wrong_day.try_add(email, now) >= LOCK_WRONG:
                self.email_lock.try_add(email, now)
                log.error("ALERT: %d wrong sign-in codes in 24 hours for one email (account %s); it is locked for 24 "
                          "hours.", LOCK_WRONG, (self.by_email(email) or {}).get("id"))
        if reserved == cap:          # once, as it trips: one reservation gets this number
            log.error("ALERT: %d wrong sign-in codes in an hour for one email (account %s); further guesses are "
                      "refused for an hour.", WRONG_PER_EMAIL_HOUR, (self.by_email(email) or {}).get("id"))
        raise HTTPException(400, WRONG_CODE)

    def remember_browser(self, account_id: str, old: str | None, new: str) -> None:
        """After a verified code: the browser's binding is replaced by ``new``, which alone is known (the last 5
        browsers kept). A value planted in or copied from the browser before is never known."""
        with self._lock:
            account = self._db["accounts"].get(account_id)
            if account is not None:
                seen = [b for b in account.get("browsers", []) if isinstance(b, dict) and b.get("sha") != sha(old or "")]
                account["browsers"] = (seen + [{"sha": sha(new), "at": self.clock()}])[-5:]
                self._save()

    def forget_browser(self, account_id: str | None, bound_to: str | None) -> None:
        """At sign-out: that browser is no longer known."""
        with self._lock:
            account = self._db["accounts"].get(account_id or "")
            if account is not None and bound_to:
                account["browsers"] = [b for b in account.get("browsers", [])
                                       if isinstance(b, dict) and b.get("sha") != sha(bound_to)]
                self._save()

    # ------------------------------------------------------------ documents opened before the tick (A2)
    def open_doc(self, http: Request, doc: str, lang: str) -> str:
        """Record that this browser opened ``doc`` and the hash of exactly what it was served. Returns the cookie
        value that ties the opening to the browser."""
        now = self.clock()
        if not self.opens_per_ip.allow(ip_key(real_client_ip(http, self.settings)), now):
            raise HTTPException(429, "Too many requests. Please try again later.")
        token = http.cookies.get(OPENED_COOKIE) or secrets.token_urlsafe(24)
        text = self.served_doc(doc, lang)
        version = re.search(r"\d{4}-\d{2}-\d{2}", text)
        with self._state():
            key = sha(token)
            if key not in self._opened and len(self._opened) >= MAX_OPENED:
                del self._opened[min(self._opened, key=lambda k: self._opened[k]["_at"])]
            seen = self._opened.setdefault(key, {"_at": now})
            seen["_at"] = now
            seen[doc] = {"opened_at": now, "opened_at_utc": iso(now), "lang": lang, "sha256": sha(text),
                         "version": version.group(0) if version else None}
        return token

    def opened(self, http: Request) -> dict:
        """{doc: what was opened} for this browser within the last hour; KeyError names a document not opened."""
        now = self.clock()
        with self._state():
            seen = self._opened.get(sha(http.cookies.get(OPENED_COOKIE, "")), {})
            docs = {d: dict(seen[d]) for d in DOCS if d in seen and seen[d]["opened_at"] > now - OPENED_TTL_S}
        if len(docs) < len(DOCS):
            raise HTTPException(400, "Please open the Terms of Service and the Privacy Policy before you accept "
                                     "them.")
        return docs

    def check_acceptance(self, http: Request, accept: bool, statement_sha256: str | None) -> tuple[dict, dict]:
        """(documents opened, statement ticked), or refused: no pre-ticked or unseen acceptance (A2)."""
        shown = signup_statement()
        if not accept:
            raise HTTPException(400, "Please tick the box to accept the Terms of Service.")
        if (statement_sha256 or "") != statements.sha256(shown):
            raise HTTPException(409, "The wording of the acceptance has changed. Please reload the page and tick "
                                     "it again.")
        return self.opened(http), shown

    def _acceptance(self, http: Request, docs: dict, shown: dict, now: float, platform: str,
                    app_version: str) -> dict:
        """The fields every acceptance record shares (Terms 5.3)."""
        return {"time": now, "time_utc": iso(now), "terms_version": TERMS_VERSION,
                "privacy_version": docs["privacy"]["version"], "documents": docs,
                "terms_opened_at": docs["terms"]["opened_at_utc"], "statement": shown,
                "statement_sha256": statements.sha256(shown), "accepted_at": now, "accepted_at_utc": iso(now),
                "ip": real_client_ip(http, self.settings), "location": approx_location(http, self.settings),
                "platform": platform if platform in PLATFORMS else "web", "app_version": clean_text(app_version, 40),
                "services": services.accepted(TERMS_VERSION)}

    # ------------------------------------------------------------ sign-up and sign-in
    def start_signup(self, http: Request, bound_to: str, *, name, phone, email, dob, accept, statement_sha256,
                     platform="web", app_version="") -> tuple[str, str | None]:
        """Validate, then owe a code to this browser: (email, code to send). The details and the acceptance wait
        with the code, bound to the browser that gave them, so only that browser can turn them into an account. An
        email that already has an account gets a sign-in code and nothing it typed is kept: the same answer."""
        now = self.clock()
        name = clean_text(name, 120)
        if not name:
            raise HTTPException(400, "Please enter your name.")
        phone, email = e164(phone), normal_email(email)
        born = check_dob(dob, now)
        docs, shown = self.check_acceptance(http, accept, statement_sha256)
        self.limit_sends(email, real_client_ip(http, self.settings), new_code=True)
        if self.locked(email) and not self.known_browser(email, bound_to):          # the same answer, nothing mailed or kept
            return email, None
        pending = {"name": name, "phone": phone, "email": email, "dob": born,          # built either way: same time
                   **self._acceptance(http, docs, shown, now, platform, app_version)}
        exists = self.by_email(email) is not None
        return email, self.issue(email, "signin" if exists else "signup", bound_to, None if exists else pending)

    def start_signin(self, http: Request, bound_to: str, email) -> tuple[str, str | None]:
        """(email, code to mail, or None). An email without an account gets a decoy code, stored and never mailed,
        so its requests, guesses, limits and timing match an email with one."""
        email = normal_email(email)
        self.limit_sends(email, real_client_ip(http, self.settings), new_code=True)
        if self.locked(email) and not self.known_browser(email, bound_to):          # the same answer, and nothing mailed
            return email, None
        exists = self.by_email(email) is not None
        code = self.issue(email, "signin", bound_to)
        return email, code if exists else None

    def finish(self, purpose: str, payload: dict, email: str, phone_flag: bool = False) -> dict:
        """The account a verified code signs into, created now for a sign-up (Terms 5.2: after the tick and the
        code). A sign-up for an email that gained an account meanwhile signs into that one."""
        with self._lock:
            existing = self.by_email(email)
            if existing or purpose != "signup":
                if not existing:
                    raise HTTPException(400, WRONG_CODE)
                return existing
            now = self.clock()
            account_id = "A-" + secrets.token_hex(8)
            record = {"kind": "signup", "account_id": account_id, **{k: v for k, v in payload.items() if k != "phone"},
                      "email_confirmed_at_utc": iso(now)}
            if phone_flag:
                record["review"] = "phone number matches a repeat-infringer strike (a signal, not proof: A7)"
            self.signups.append(record)          # first: no account without its record
            account = {"id": account_id, "name": payload["name"], "phone": payload["phone"], "email": email,
                       "phone_verified": False, "created_at": now, "terms_version": TERMS_VERSION,
                       "privacy_version": payload["privacy_version"], "terms_accepted_at": payload["accepted_at"]}
            self._db["accounts"][account_id] = account
            self._save()
        event("account_created", account=account_id, review=phone_flag)
        return dict(account)

    def reaccept(self, http: Request, account: dict, statement_sha256: str | None, platform="web",
                 app_version="") -> dict:
        """A9, Terms 19.2: a new Terms version, opened and ticked, recorded like the sign-up."""
        docs, shown = self.check_acceptance(http, True, statement_sha256)
        now = self.clock()
        record = {"kind": "reaccept", "account_id": account["id"], "name": account["name"],
                  "email": account["email"], **self._acceptance(http, docs, shown, now, platform, app_version)}
        with self._lock:
            self.signups.append(record)
            stored = self._db["accounts"][account["id"]]
            stored.update(terms_version=TERMS_VERSION, privacy_version=record["privacy_version"],
                          terms_accepted_at=now)
            self._save()
            return dict(stored)

    # ------------------------------------------------------------ sessions (A6)
    def open_session(self, account_id: str, previous: str | None = None) -> str:
        """A new token for a sign-in; the one the browser held before is ended (rotation)."""
        token, now = secrets.token_urlsafe(32), self.clock()
        with self._lock:
            sessions = self._db["sessions"]
            for k in [k for k, s in sessions.items() if not self._live(s, now)]:
                del sessions[k]
            if previous:
                sessions.pop(sha(previous), None)
            sessions[sha(token)] = {"account_id": account_id, "created": now, "last_used": now}
            self._save()
        return token

    @staticmethod
    def _live(s: dict, now: float) -> bool:
        return now < s["created"] + SESSION_TTL_S and now < s["last_used"] + SESSION_IDLE_S

    def account_for(self, http: Request) -> dict | None:
        """The signed-in account, or None (no cookie, unknown, expired, idle too long, or account deleted)."""
        token = http.cookies.get(SESSION_COOKIE)
        if not token:
            return None
        now = self.clock()
        with self._lock:
            s = self._db["sessions"].get(sha(token))
            if s is None or not self._live(s, now):
                return None
            account = self._db["accounts"].get(s["account_id"])
            if account and now - s["last_used"] >= SESSION_TOUCH_S:
                s["last_used"] = now
                self._save()
            return dict(account) if account else None

    def end_session(self, token: str | None, *, everywhere: bool = False) -> None:
        with self._lock:
            s = self._db["sessions"].pop(sha(token or ""), None)
            if s and everywhere:
                self._end_all(s["account_id"])
            self._save()

    def _end_all(self, account_id: str) -> None:
        sessions = self._db["sessions"]
        for k in [k for k, s in sessions.items() if s["account_id"] == account_id]:
            del sessions[k]

    # ------------------------------------------------------------ orders (A3)
    def record_order(self, account: dict, job_id: str, http: Request, location: dict) -> None:
        now = self.clock()
        self.orders.append({"kind": "order", "account_id": account["id"], "job_id": job_id, "time": now,
                            "time_utc": iso(now), "ip": real_client_ip(http, self.settings),
                            "location": {**location, **approx_location(http, self.settings)}})

    # ------------------------------------------------------------ deletion (A5, Terms 5.5, Privacy 5)
    @staticmethod
    def holdings(manager, account: dict) -> dict:
        """What deleting would stop: jobs not finished, and mixes still waiting to be downloaded."""
        jobs = jobs_of(manager, account)
        return {"unfinished": sum(1 for j in jobs if j["status"] in ("awaiting_payment", "queued", "running", "delivering", "review")),
                "waiting": sum(1 for j in jobs if j["status"] == "done" and not j.get("expired"))}

    def delete(self, manager, account: dict) -> dict:
        """Cancel unfinished jobs (withdrawn: invoice void, refund, audio deleted), delete every mix still held
        and cancel its link, end every session, delete the account's details, keep the records of ``KEPT``.
        Audio goes through the job manager's own deletion paths, never here; a mix under legal hold (Terms 9.7)
        stays until the hold is lifted, as for any job."""
        now = self.clock()
        for job in jobs_of(manager, account):
            status = job["status"]
            try:
                if status == "review":
                    manager.resolve_review(job["id"], approve=False, note="account deleted")
                elif status in ("awaiting_payment", "queued", "running", "delivering"):
                    manager.withdraw(job["id"])
            except (ValueError, KeyError):          # finished meanwhile: handled below
                pass
            with manager._lock:
                live = manager._jobs.get(job["id"])
                if live and live.get("status") == "done" and not live.get("audio_deleted_at"):
                    delivery = live.get("delivery") or {}
                    retention.cancel_token(manager, live, now, "account_deleted")          # the emailed link stops now
                    if delivery.get("state") == "pending":
                        delivery["state"] = "cancelled"
                    live["expires_at"] = min(float(live.get("expires_at") or now), now)
                    live["account_deleted_at"] = now
                    manager._save(live)
        manager.cleanup_expired(now)          # the expired mixes go by the usual purge
        with self._lock:
            with self._state():          # first: a failure here leaves the account as it was
                for k in [k for k in self._codes if k.startswith(account["email"] + "|")]:
                    del self._codes[k]
            self._end_all(account["id"])
            self._db["accounts"].pop(account["id"], None)
            self._save()
            self.signups.append({"kind": "closed", "account_id": account["id"], "time": now, "time_utc": iso(now),
                                 "reason": "deleted by the customer"})
        event("account_deleted", account=account["id"])
        return {"deleted": True, "kept": KEPT}

    # ------------------------------------------------------------ retention (Privacy 4)
    def sweep(self, now: float | None = None) -> None:
        now = self.clock() if now is None else now
        closed = {r["account_id"]: r["time"] for r in self.signups.read() if r.get("kind") == "closed"}
        rules = ((self.signups, lambda r: r.get("account_id") not in closed or now < closed[r["account_id"]] + RECORD_S),
                 (self.orders, lambda r: now < float(r.get("time", now)) + RECORD_S))
        for log, keep in rules:
            def change(records, keep=keep):
                out, changed = [], False
                for r in records:
                    if not keep(r):
                        changed = True
                        continue
                    if r.get("ip") is not None and now >= float(r.get("time", now)) + RAW_IP_S:
                        r = {**r, "ip_hash": retention.ip_hash(r["ip"], self.data_dir)}
                        del r["ip"]
                        changed = True
                    out.append(r)
                return out if changed else None
            _retain(log, change)

    def start(self) -> None:
        if self._review_code(os.environ.get("DJAI_REVIEW_EMAIL", "").strip().casefold()):
            # M7: a fixed code for the App Review account, usable on the live app (where reviewers sign in). Set it
            # only while a review is open, then unset it; it is announced at every start.
            until = review_until()
            event("review_account_enabled", production=bool(self.settings.production),
                  until=iso(until) if until is not None else None)
        try:          # a start after days asleep: pending sign-ups that expired meanwhile go before anything is served
            self.purge_expired()
        except Exception as exc:          # noqa: BLE001 - the first request will retry
            event("accounts_purge_failed", error=type(exc).__name__)
        if self.settings.cleanup_interval_s <= 0:
            return

        def loop():
            next_sweep = 0.0
            while True:
                try:
                    self.purge_expired()
                except Exception as exc:          # noqa: BLE001 - never kill the thread; retried next round
                    event("accounts_purge_failed", error=type(exc).__name__)
                if time.monotonic() >= next_sweep:
                    try:
                        self.sweep()
                    except Exception as exc:          # noqa: BLE001
                        event("accounts_sweep_failed", error=type(exc).__name__)
                    next_sweep = time.monotonic() + SWEEP_S
                if self._stop.wait(PURGE_S):
                    return
        self._thread = threading.Thread(target=loop, name="djai-accounts", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(5)


def purge_expired(data_dir: Path, clock=time.time) -> None:
    """For the cron tick job (part C), every ``PURGE_S``: ``Accounts.purge_expired`` on ``DATA_DIR`` without the web
    app (which may be asleep). It reads ``accounts.json`` and never writes it."""
    Accounts(data_dir, None, clock, None).purge_expired()
