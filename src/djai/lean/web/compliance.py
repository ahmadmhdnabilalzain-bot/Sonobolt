"""What the legal documents promise the web app does: legal pages, takedown notices, strikes.

* ``render_markdown`` / ``legal_page``: ``docs/legal/*.md`` as pages, no dependency. Everything
  is escaped before the few supported marks are applied. A draft banner stays until no bracketed
  placeholder is left in the document.
* ``parse_notice``: the required fields of COPYRIGHT.md section 3 (copyright) or 4 (EU and other
  illegal content). Stored as JSON and only ever served as JSON to the admin; no page echoes them.
* ``Strikes``: COPYRIGHT.md section 8, three upheld notices within 12 months and the email is
  refused for good. A strike is held against a keyed hash of the account's email (refused at sign-up,
  sign-in and order) and of its phone (A7: section 8.4, one person behind several accounts). Phones are
  not verified, so a phone match only flags a new sign-up for a person to review.
"""
from __future__ import annotations

import html
import json
import logging
import os
import re
import secrets
import threading
import unicodedata
from collections import defaultdict, deque
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs

from . import retention

log = logging.getLogger(__name__)

EMAIL_RE = re.compile(r"^[^@\s<>\"',;()\[\]\\]{1,64}@[^@\s<>\"',;()\[\]\\]{1,190}\.[A-Za-z]{2,24}$")          # no list separators
PLACEHOLDER_RE = re.compile(r"\[[A-Z][A-Z ]+\]")
LEGAL_DOCS = {"terms": ("TERMS.md", "Terms of Service"), "privacy": ("PRIVACY.md", "Privacy Policy"),
              "copyright": ("COPYRIGHT.md", "Copyright Policy")}
# no script at all on these pages, and they post only to themselves
PAGE_HEADERS = {"Cache-Control": "no-cache", "X-Content-Type-Options": "nosniff",
                "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; "
                                           "base-uri 'none'; frame-ancestors 'none'"}
DRAFT_BANNER = ('<p class="draft" role="status"><b>Draft.</b> This document is not final: '
                "the items in square brackets are still to be filled in.</p>")
FOOTER = ('<footer><a href="/">Order page</a> · <a href="/terms">Terms</a> · <a href="/privacy">Privacy</a> · '
          '<a href="/copyright">Copyright</a></footer>')
PAGE = """<!DOCTYPE html><html {lang}><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>{title}</title>
<style>body{{font:15px/1.6 system-ui,sans-serif;max-width:760px;margin:0 auto;padding:24px 18px;color:#111;background:#fff}}
table{{border-collapse:collapse;width:100%}}th,td{{border:1px solid #ccc;padding:6px 8px;text-align:left;vertical-align:top}}
blockquote{{margin:12px 0;padding-left:14px;border-left:3px solid #ccc}}footer{{margin-top:32px;color:#555}}
.draft{{padding:10px 14px;background:#fff3cd;border:1px solid #b45309}}label{{display:block;margin:12px 0 4px}}
input[type=text],input[type=email],input[type=tel],textarea{{width:100%;box-sizing:border-box;padding:8px;font:inherit}}
.tick{{display:flex;gap:8px;align-items:flex-start}}</style></head><body>{banner}{body}{footer}</body></html>"""


def page(title: str, body: str, *, draft: bool = False, lang: str = "en") -> str:
    return PAGE.format(title=html.escape(title), body=body, banner=DRAFT_BANNER if draft else "", footer=FOOTER,
                       lang='lang="ar" dir="rtl"' if lang == "ar" else 'lang="en"')


def clean_text(value: str | None, limit: int) -> str:
    value = unicodedata.normalize("NFKC", value or "")
    value = "".join(c for c in value if unicodedata.category(c)[0] != "C")
    return re.sub(r"\s+", " ", value).strip()[:limit]


# ---------------------------------------------------------------- legal pages

def _inline(text: str) -> str:
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", html.escape(text, quote=False))


def render_markdown(text: str) -> str:
    """The subset the legal documents use: headings, lists, quotes, tables, bold, paragraphs."""
    out, block = [], None

    def switch(tag):
        nonlocal block
        if tag != block:
            out.extend(([f"</{block}>"] if block else []) + ([f"<{tag}>"] if tag else []))
            block = tag

    for line in re.sub(r"<!--.*?-->", "", text, flags=re.S).splitlines():
        line = line.strip()
        if m := re.fullmatch(r"(#{1,4}) (.*)", line):
            switch(None)
            out.append(f"<h{len(m[1])}>{_inline(m[2])}</h{len(m[1])}>")
        elif line.startswith("- "):
            switch("ul")
            out.append(f"<li>{_inline(line[2:])}</li>")
        elif line.startswith("> "):
            switch("blockquote")
            out.append(f"{_inline(line[2:])}<br>")
        elif line.startswith("|"):
            if re.fullmatch(r"[|\-: ]+", line):
                continue
            cell = "th" if block != "table" else "td"
            switch("table")
            out.append("<tr>" + "".join(f"<{cell}>{_inline(c.strip())}</{cell}>"
                                        for c in line.strip("|").split("|")) + "</tr>")
        else:
            switch(None)
            if line:
                out.append(f"<p>{_inline(line)}</p>")
    switch(None)
    return "\n".join(out)


def legal_page(legal_dir: Path, doc: str, extra: str = "", *, fill: dict | None = None,
               lang: str = "en") -> tuple[str, int]:
    """(html, status). A missing document is 404 with the banner, never a blank or a guess. ``lang="ar"`` serves
    ``<NAME>.ar.md`` when it exists (B1), else the English. ``fill`` puts the owner's values (B10) into their
    bracketed placeholders; the draft banner stays while any placeholder is left."""
    name, title = LEGAL_DOCS[doc]
    path = Path(legal_dir) / name
    arabic = Path(legal_dir) / name.replace(".md", ".ar.md")
    if lang == "ar" and arabic.is_file():
        path = arabic
    else:
        lang = "en"
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return page(title, f"<h1>{title}</h1><p>This document has not been published yet.</p>{extra}", draft=True), 404
    for placeholder, value in (fill or {}).items():
        if value:
            text = text.replace(placeholder, value)
    return page(title, render_markdown(text) + extra, draft=bool(PLACEHOLDER_RE.search(text)), lang=lang), 200


# ---------------------------------------------------------------- append-only records

def blocked_hashes(blocklist: "JsonLog") -> set[str]:
    """B8: the SHA-256 on the block list, less any block lifted (a record ``{"removes": id}``, as for strikes)."""
    records = blocklist.read()
    gone = {r["removes"] for r in records if "removes" in r}
    return {r["sha256"] for r in records if r.get("sha256") and r.get("id") not in gone}


class JsonLog:
    """One JSON object per line, appended and flushed before the caller reports success."""

    def __init__(self, path: Path):
        self.path = Path(path)
        self._lock = threading.Lock()

    def append(self, record: dict) -> None:
        line = json.dumps(record, ensure_ascii=False) + "\n"
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.path, "a", encoding="utf-8") as f:
                f.write(line)
                f.flush()
                os.fsync(f.fileno())

    def drop_cases_before(self, limit: float) -> None:
        """Privacy 4: drop a case's records once its last event is older than ``limit``.
        A case is an ``id`` and the records that name it in ``removes``."""
        def when(r: dict) -> float:          # a record without a readable time is kept
            try:
                return float(r["time"]) if "time" in r else datetime.strptime(
                    r["time_utc"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp()
            except (KeyError, TypeError, ValueError):
                return float("inf")

        records = self.read()
        last: dict = {}
        for r in records:
            case = r.get("removes") or r.get("id")
            last[case] = max(last.get(case, 0.0), when(r))
        keep = [r for r in records if last[r.get("removes") or r.get("id")] >= limit]
        if len(keep) < len(records):
            with self._lock:
                tmp = self.path.with_suffix(".tmp")
                tmp.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in keep), encoding="utf-8")
                os.replace(tmp, self.path)

    def read(self) -> list[dict]:
        with self._lock:
            try:
                lines = self.path.read_text(encoding="utf-8").splitlines()
            except FileNotFoundError:
                return []
        out = []
        for line in lines:
            try:
                out.append(json.loads(line))
            except ValueError:          # a crash mid-write: keep the rest usable, and say so
                log.warning("%s: unreadable line skipped", self.path.name)
        return out


# ---------------------------------------------------------------- takedown notices

NOTICE_MAX_BYTES = 64 * 1024
LONG = 5000
NOTICE_KINDS = {
    "copyright": {
        "fields": {"signature": 200, "work": LONG, "material": LONG, "name": 200, "address": 500, "phone": 40,
                   "email": 254},
        "statements": {
            "good_faith": "I believe in good faith that the use described here is not authorised by the owner "
                          "of the right, its agent or the law.",
            "accurate": "The information in this notice is accurate and, under penalty of perjury, I am "
                        "authorised to act for the owner of the right."}},
    "other": {
        "fields": {"work": LONG, "material": LONG, "name": 200, "email": 254},
        "statements": {
            "good_faith": "I believe in good faith that the information and allegations in this notice are "
                          "accurate and complete."}},
}


def parse_notice(body: bytes, time_utc: str) -> dict:
    """The record for an urlencoded form body. ValueError (fixed wording, no input in it) if invalid."""
    form = parse_qs(body.decode("ascii", "replace"), keep_blank_values=True, max_num_fields=30,
                    encoding="utf-8", errors="replace")
    get = lambda k: form.get(k, [""])[-1]          # noqa: E731
    kind = NOTICE_KINDS.get(get("kind"))
    if kind is None:
        raise ValueError("Choose the kind of notice.")
    fields = {}
    for key, limit in kind["fields"].items():
        if len(get(key)) > limit:          # never cut a legal notice short without saying so
            raise ValueError(f"The {key} field is too long (max {limit} characters).")
        fields[key] = clean_text(get(key), limit)
        if not fields[key]:
            raise ValueError(f"Please complete the {key} field; a notice needs every field.")
    if not EMAIL_RE.fullmatch(fields["email"]):
        raise ValueError("Please enter a valid email address.")
    for key in kind["statements"]:
        if get(key) != "1":
            raise ValueError("Please tick each statement; a notice needs them.")
    return {"id": "N-" + secrets.token_hex(8), "time_utc": time_utc, "kind": get("kind"), "fields": fields,
            "statements": list(kind["statements"].values())}


def _notice_form(kind: str, labels: dict) -> str:
    spec = NOTICE_KINDS[kind]
    parts = [f'<form method="post" action="/copyright"><input type="hidden" name="kind" value="{kind}">']
    for key, limit in spec["fields"].items():
        attrs = f'id="{kind}-{key}" name="{key}" maxlength="{limit}" required'
        parts.append(f'<label for="{kind}-{key}">{labels[key]}</label>')
        if limit == LONG:
            parts.append(f'<textarea {attrs} rows="4"></textarea>')
        else:
            kinds = {"email": "email", "phone": "tel"}
            parts.append(f'<input type="{kinds.get(key, "text")}" {attrs}>')
    for key, statement in spec["statements"].items():
        parts.append(f'<label class="tick"><input type="checkbox" name="{key}" value="1" required>'
                     f"<span>{html.escape(statement)}</span></label>")
    parts.append("<p><button>Send notice</button></p></form>")
    return "".join(parts)


NOTICE_FORMS = (
    "<h2>Send a copyright notice</h2>"
    + _notice_form("copyright", {
        "signature": "Your signature (type your full name), or that of the person authorised to act for the owner",
        "work": "The work you say is infringed (a representative list if there are several)",
        "material": "The material you say is infringing, and how we can find it: the order number or download "
                    "link if you have it, otherwise the title, the artist, the date and how you came to know of it",
        "name": "Your name", "address": "Your address", "phone": "Your telephone number", "email": "Your email"})
    + "<h2>Report other illegal content, or report from the EU</h2>"
    + _notice_form("other", {
        "work": "Why you consider the content illegal",
        "material": "Its exact location, such as the link or order number, or as much detail as you have",
        "name": "Your name", "email": "Your email"}))


class RateLimit:
    """Per client and overall, counting every attempt.
    ponytail: in memory, so a restart forgets; one process serves the app (deploy/Dockerfile)."""

    def __init__(self, per_client: int = 10, overall: int = 200, window_s: float = 3600.0, overall_s: float = 86400.0):
        self.per_client, self.overall, self.window_s, self.overall_s = per_client, overall, window_s, overall_s
        self._hits: dict[str, deque] = defaultdict(deque)
        self._all: deque = deque()
        self._lock = threading.Lock()
        self._alerted = False
        self._next_sweep = 0.0

    def allow(self, client: str, now: float) -> bool:
        with self._lock:
            # this client's own record on every call, idle clients at most once a minute: a call costs the same
            # however many other clients there are, and the record stays bounded
            sweep = now >= self._next_sweep
            if sweep:
                self._next_sweep = now + 60.0
            for key in list(self._hits) if sweep else [client] if client in self._hits else []:
                q = self._hits[key]
                while q and q[0] <= now - self.window_s:
                    q.popleft()
                if not q:
                    del self._hits[key]
            while self._all and self._all[0] <= now - self.overall_s:
                self._all.popleft()
            if len(self._all) >= self.overall:          # the safety net: an operator must look
                if not self._alerted:
                    log.error("ALERT: the overall limit of %d per %.0f s was reached; requests are refused until it "
                              "clears. Check for abuse.", self.overall, self.overall_s)
                    self._alerted = True
                return False
            self._alerted = False
            if len(self._hits.get(client, ())) >= self.per_client:
                return False
            self._hits[client].append(now)
            self._all.append(now)
            return True


# ---------------------------------------------------------------- repeat infringers

STRIKE_LIMIT = 3                      # COPYRIGHT.md 8.2
STRIKE_WINDOW_S = 366 * 86400.0       # "within any 12 months"


def email_hash(email: str, data_dir: Path) -> str:
    """Keyed, so the log holds no email. ponytail: a new address gets past it; accounts narrow that."""
    norm = re.sub(r"\+[^@]*@", "@", (email or "").strip().casefold())
    return retention.ip_hash("email:" + norm, data_dir)


def phone_hash(phone: str, data_dir: Path) -> str:
    """Keyed like ``email_hash``; ``phone`` is E.164 (accounts.e164)."""
    return retention.ip_hash("phone:" + phone, data_dir)


class Strikes:
    """Append-only (a claim in view must not lose its history): removal is a later record."""

    def __init__(self, data_dir: Path):
        self.data = Path(data_dir)
        self.log = JsonLog(self.data / "strikes.jsonl")

    def add(self, email: str, now: float, *, job_id: str, notice: str = "", note: str = "", phone: str = "") -> dict:
        record = {"id": "S-" + secrets.token_hex(8), "time": now,
                  "time_utc": datetime.fromtimestamp(now, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                  "email_hash": email_hash(email, self.data), "job_id": job_id, "notice": notice, "note": note}
        if phone:          # A7: the account's phone, so section 8.4 can see one person behind several accounts
            record["phone_hash"] = phone_hash(phone, self.data)
        self.log.append(record)
        return record

    def remove(self, strike_id: str, now: float, note: str = "") -> bool:
        """COPYRIGHT.md 8.3: a counter-notice stands, or the notice is withdrawn or shown to be wrong."""
        if strike_id not in {s["id"] for s in self.active()}:
            return False
        self.log.append({"removes": strike_id, "time": now, "note": note})
        return True

    def active(self) -> list[dict]:
        records = self.log.read()
        gone = {r["removes"] for r in records if "removes" in r}
        return [r for r in records if "id" in r and r["id"] not in gone]

    def phone_matches(self, phone: str) -> bool:
        """A7: a strike in force against this phone number. Phones are not verified: a signal for a person to
        review (section 8.4), never a refusal by itself."""
        key = phone_hash(phone, self.data) if phone else None
        return bool(key) and any(s.get("phone_hash") == key for s in self.active())

    def refused(self, email: str) -> bool:
        """Three within ANY 12 months, not the last 12: termination does not wear off with time."""
        key = email_hash(email, self.data)
        times = sorted(s["time"] for s in self.active() if s["email_hash"] == key)
        return any(later - first <= STRIKE_WINDOW_S
                   for first, later in zip(times, times[STRIKE_LIMIT - 1:]))
