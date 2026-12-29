"""``POST /api/jobs``: check an order, store its songs, record the customer's confirmations, queue the job.

Each step is its own function, in the order the request meets them: ``_check_order`` (everything that can
be refused before a byte is stored), ``_store_uploads`` (files and zips), then ``_submit``.

A1: only a signed-in account orders (``guards`` refuses before the body is read, ``_check_account`` again here),
and the name and email on the order are the account's, its email confirmed by a code: links and mail go only
there. The length of the mix is not asked: it is estimated from the songs and priced on arrival (``_price_order``).
A9: an account that has not accepted the current Terms version is sent to accept it first. Each order's
raw IP and approximate location go to the account's order record (``Accounts.record_order``, A3).
"""
from __future__ import annotations

import hashlib
import os
import re
import shutil
import threading
import zipfile
import zlib
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from pathlib import Path

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse

from .. import avscan, geo, pricing, retention, services, zipsafe
from ..accounts import jobs_of
from ..compliance import blocked_hashes
from ..context import AppContext, quote_for
from ..guards import client_ip, real_client_ip
from ..invoices import iso
from ...decode_check import DecodeFault
from ..pipeline import backlog_audio_seconds, stems_overrun_hours
from ..util import ALLOWED_EXTENSIONS, event, sanitize_filename, sniff_audio
from ..views import public_job
from .. import statements
from ..statements import TERMS_VERSION

CHUNK = 1 << 20
TRUE = ("1", "true", "on", "yes")
PROBE_THREADS = 8
DISK_FULL = "The server is short of disk space. Please try again later."
# English, then Arabic. The first: these songs alone are more than this server can separate in the job age limit.
TOO_SLOW = ("This server could not make a mix from these songs within {limit:g} hours (their separation alone would "
            "take about {need:.0f}). Nothing was charged. Please send fewer or shorter songs.\n"
            # "This server cannot make a mix from these songs within N hours (separating them alone would take about
            # M hours). Nothing was charged. Please send fewer or shorter songs."
            "لا يستطيع هذا الخادم إنجاز مكس من هذه الأغاني خلال {limit:g} ساعة (فصلها وحده يستغرق نحو {need:.0f} ساعة). "
            "لم يُخصم أي مبلغ. يُرجى إرسال عدد أقل من الأغاني أو أغانٍ أقصر.")
# The second: with the songs already waiting, this order would not be done in time.
BUSY = ("We are busy right now, so this order would not be finished in time. Nothing was charged. Please try again "
        "later.\n"
        # "We are busy at the moment, so this order would not be completed in time. No amount was charged. Please
        # try again later."
        "نحن مشغولون حالياً، ولذلك لن يكتمل هذا الطلب في الوقت المناسب. لم يُخصم أي مبلغ. يُرجى المحاولة لاحقاً.")
BUSY_RETRY_AFTER_S = "3600"
SERVICE_COUNTRY = "AE"          # Terms 4.5
ACCOUNT_ACTIVE_JOBS = 2         # mixes one account may have queued or in the making
ACCOUNT_DAILY_ORDERS = 10       # orders one account may place in 24 hours
IDEMPOTENCY_KEY = re.compile(r"[A-Za-z0-9._:\-]{16,128}")          # a client-made order key, for example a UUID
CHECKOUT_FAILED = ("We could not start the payment, so nothing was charged and no order was placed. "
                   "Please try again in a moment.")
SCAN_REFUSED = ("One of your files was refused by our safety check, so the order was not placed. "
                "Nothing was kept.")
_inflight: set[str] = set()          # order keys whose first request is still being received
_inflight_lock = threading.Lock()


@dataclass
class CheckedOrder:
    """What an order asks for once every field has been validated. ``quote`` is the longest mix this order could
    be (a placeholder until the songs are read); ``_price_order`` replaces it with the real quote."""
    quote: dict
    text: str
    preset: str          # the one service (``pricing.SERVICE``): what invoices and the attestation record
    version: str          # "clean" or "explicit", chosen by the customer (no default); stored and passed to the engine
    customer: dict
    location: dict          # B5: country, its source, the service area
    account: dict           # A1: who ordered


def _unique_name(name: str, used: set[str]) -> str:
    stem, ext = os.path.splitext(name)
    out, k = f"{stem}{ext.lower()}", 2
    while out.lower() in used:
        out, k = f"{stem} ({k}){ext.lower()}", k + 1
    used.add(out.lower())
    return out


def _is_zip(f: UploadFile) -> bool:
    return os.path.splitext(f.filename or "")[1].lower() == ".zip"


def _scan(ctx: AppContext, path: Path) -> None:
    """The malware scan of one stored file (``avscan``); raises ``avscan.ScanRefused``. Blocks: run off the event loop."""
    avscan.scan(path, ctx.settings.production)


def _probe_members(ctx: AppContext, out: list[dict], up: Path) -> None:
    """Each extracted song, checked in this order: its first bytes, ClamAV, then ffprobe's reading of the whole
    container. The scan comes before any decoder reads a byte."""
    def unreadable(name: str) -> HTTPException:
        return HTTPException(415, f"“{sanitize_filename(name)}” in that zip is not an audio file we can read.")

    def probe(m: dict) -> str | None:
        try:
            if ctx.manager.engine.probe(up / m["stored"]) > 0:
                return None
        except Exception:          # noqa: BLE001 - whatever the reason, this is not usable audio
            pass
        return m["filename"]

    for m in out:
        if not sniff_audio(m["head"], Path(m["stored"]).suffix.lower()):
            raise unreadable(m["filename"])
    with ThreadPoolExecutor(PROBE_THREADS) as pool:
        try:
            list(pool.map(lambda m: _scan(ctx, up / m["stored"]), out))
        except BaseException:
            pool.shutdown(wait=True, cancel_futures=True)          # the first refusal ends it: no scanning of the rest
            raise
        bad = next((b for b in pool.map(probe, out) if b), None)
    if bad:
        raise unreadable(bad)


def _expand_zip(ctx: AppContext, f: UploadFile, up: Path, used: set[str], budget: int) -> list[dict]:
    """Every song in an uploaded zip, written under ``up`` and checked by content. Runs off the event loop."""
    settings = ctx.settings
    try:
        zipsafe.check_directory(f.file)
        with zipfile.ZipFile(f.file) as archive:
            infos = zipsafe.audio_members(archive, ALLOWED_EXTENSIONS, settings.max_file_bytes, budget)
            if not ctx.manager.disk_ok(sum(i.file_size for i in infos)):
                raise HTTPException(507, DISK_FULL)
            out = []
            for info in infos:
                name = _unique_name(sanitize_filename(zipsafe.member_name(info)), used)
                dest = up / name
                if dest.resolve().parent != up.resolve():          # defence in depth
                    raise zipsafe.ZipRejected("That zip contains an unsafe path, so it was not opened.")
                m = zipsafe.extract_member(archive, info, dest, budget)
                budget -= m["bytes"]
                out.append({**m, "stored": name})
    except zipsafe.ZipRejected as exc:
        raise HTTPException(exc.status, str(exc)) from None
    except (*zipsafe.ZIP_ERRORS, zlib.error):
        raise HTTPException(400, "That zip could not be read. Please create it again.") from None
    _probe_members(ctx, out, up)
    for m in out:
        m.pop("head")
    return out


def _check_files(ctx: AppContext, files: list[UploadFile]) -> None:
    settings = ctx.settings
    if not files:
        raise HTTPException(400, "Add at least two songs (mp3, wav, m4a or flac), or a zip of them.")
    if len(files) < settings.min_files and not any(_is_zip(f) for f in files):
        raise HTTPException(400, f"Add at least {settings.min_files} songs; a mix blends songs together.")
    if len(files) > settings.max_files:
        raise HTTPException(400, f"Too many files (max {settings.max_files}).")


def _check_quote(ctx: AppContext, request) -> tuple[dict, str, str]:
    """Request text: (placeholder quote, text, service). The length of the mix is not
    asked: it is estimated from the songs once they are stored and read (``_price_order``)."""
    settings = ctx.settings
    text = (request or "").strip()
    if len(text) > 1000:
        raise HTTPException(400, "Request text is too long (max 1000 characters).")
    preset = pricing.SERVICE["id"]          # there is one mix: no style or mode is asked (owner, 3 Dec 2026)
    try:
        q = pricing.quote(settings.max_minutes / 60.0, min_minutes=settings.min_minutes,
                          max_minutes=settings.max_minutes)
    except pricing.PricingError as exc:
        raise HTTPException(400, str(exc)) from None
    return q, text, preset


def _check_version(version) -> str:
    """The customer's one choice: a clean or an explicit version. Nothing is assumed when it is missing."""
    v = (version or "").strip().lower()
    if v not in pricing.VERSIONS:
        raise HTTPException(400, "Choose a clean or an explicit version of your mix.")
    return v


def _check_confirmations(rights, age, terms, residence, shown_sha256, retention_hours: float, area: str,
                         preset: str) -> None:
    if (rights or "").strip().lower() not in TRUE:
        raise HTTPException(400, "Please confirm that you own these songs or are licensed to use them.")
    if (age or "").strip().lower() not in TRUE:
        raise HTTPException(400, "Please confirm that you are 18 or older, or the age of majority "
                                 "where you live if that is higher.")
    if (terms or "").strip().lower() not in TRUE:
        raise HTTPException(400, "Please accept the Terms of Service.")
    if (residence or "").strip().lower() not in TRUE:
        raise HTTPException(400, "Please confirm where you live, that you are in the United Arab Emirates now, "
                                 "and that you are not named on a sanctions list.")
    if (shown_sha256 or "").strip() != statements.sha256(statements.shown(retention_hours, area, preset)):
        raise HTTPException(409, "The wording of the confirmations has changed. Please reload the page and "
                                 "tick them again.")


def _check_country(ctx: AppContext, http: Request) -> dict:
    """Terms 4.5: the order's country from a source the client cannot type (``geo.origin``), at country level
    for either service area, as an address cannot tell the emirates apart. Refused outside the UAE, and in
    production when the country cannot be determined. The tick stays the main rule: residents abroad and
    travellers break an address check. Returns what the order records."""
    settings = ctx.settings
    country, source = geo.origin(client_ip(http, settings.trust_proxy), http.headers.get("cf-ipcountry"),
                                 settings, SERVICE_COUNTRY)
    if country is None and settings.production:
        raise HTTPException(403, "We could not confirm that your connection comes from the United Arab Emirates. "
                                 "If you live in the UAE and are there now, turn off any VPN and try again.")
    if country is not None and country != SERVICE_COUNTRY:
        raise HTTPException(403, "We offer this service only to people in the United Arab Emirates, and your "
                                 "connection does not come from there. If you live in the UAE and are there "
                                 "now, turn off any VPN and try again.")
    return {"ip_country": country, "source": source, "residence_confirmed": True,
            "service_area": settings.service_area}


def _check_account(ctx: AppContext, http: Request, preset: str) -> dict:
    account = ctx.accounts.account_for(http)
    if account is None:
        raise HTTPException(401, "Please sign in to order. Your account page is at /account.")
    if account.get("terms_version") != TERMS_VERSION or preset not in services.accepted(account["terms_version"]):
        raise HTTPException(428, "Our Terms of Service have changed. Please open and accept the new version on "
                                 "your account page (/account) before you order.")
    # fairness: one account cannot fill the shared queue (max_queue) or the day
    now, mine = ctx.manager.clock(), jobs_of(ctx.manager, account)
    if sum(1 for j in mine if j["status"] in ("awaiting_payment", "queued", "running", "delivering")) >= ACCOUNT_ACTIVE_JOBS:
        raise HTTPException(429, f"You already have {ACCOUNT_ACTIVE_JOBS} mixes being made. Please wait for one "
                                 "to finish before you order another.")
    if sum(1 for j in mine if float(j.get("created_at") or 0) > now - 86400) >= ACCOUNT_DAILY_ORDERS:
        raise HTTPException(429, f"You can place up to {ACCOUNT_DAILY_ORDERS} orders a day. Please try again "
                                 "tomorrow.")
    return account


def _check_customer(ctx: AppContext, account: dict) -> dict:
    """The invoice's name and email: the account's, never typed with the order."""
    cust_name, cust_email = account["name"], account["email"]
    if ctx.strikes.refused(cust_email):
        raise HTTPException(403, "We cannot accept orders from this email address under the repeat-infringer "
                                 "rules in section 8 of our Copyright Policy (/copyright). To challenge "
                                 "this decision, write to the address shown there.")
    return {"name": cust_name, "email": cust_email}


def _check_order(ctx: AppContext, http: Request, files: list[UploadFile], form: dict) -> CheckedOrder:
    """Everything that can be refused before a byte is stored, in the order a customer meets it."""
    _check_files(ctx, files)
    q, text, preset = _check_quote(ctx, form["request"])
    account = _check_account(ctx, http, preset)
    _check_confirmations(form["rights"], form["age"], form["terms"], form["residence"], form["statements_sha256"],
                         ctx.settings.retention_hours, ctx.settings.service_area, preset)
    version = _check_version(form["version"])
    location = _check_country(ctx, http)
    customer = _check_customer(ctx, account)
    for f in files:
        ext = os.path.splitext(f.filename or "")[1].lower()
        if ext not in ALLOWED_EXTENSIONS and ext != ".zip":
            raise HTTPException(415, f"“{sanitize_filename(f.filename)}” is not an allowed type "
                                     f"({', '.join(ALLOWED_EXTENSIONS)} or .zip).")
    if ctx.manager.queue_full():
        raise HTTPException(503, "The mixer is busy with other mixes. Please try again later.")
    return CheckedOrder(q, text, preset, version, customer, location, account)


async def _save_upload(ctx: AppContext, f: UploadFile, up: Path, used: set[str], total: int) -> dict:
    """One song, streamed to disk under its size limits and checked by its first bytes."""
    settings = ctx.settings
    name = _unique_name(sanitize_filename(f.filename), used)
    ext = os.path.splitext(name)[1]
    dest = up / name
    if dest.resolve().parent != up.resolve():          # defence in depth
        raise HTTPException(400, "Invalid file name.")
    h, size, head = hashlib.sha256(), 0, b""
    with open(dest, "wb") as out:
        while chunk := await f.read(CHUNK):
            if len(head) < 64:
                head += chunk[:64 - len(head)]
            size += len(chunk)
            total += len(chunk)
            if size > settings.max_file_bytes:
                raise HTTPException(413, f"“{name}” is larger than {settings.max_file_mb:g} MB.")
            if total > settings.max_total_bytes:
                raise HTTPException(413, f"Upload too large (max {settings.max_total_mb:g} MB in total).")
            h.update(chunk)
            out.write(chunk)
    if size == 0:
        raise HTTPException(400, f"“{name}” is empty.")
    if not sniff_audio(head, ext):
        raise HTTPException(415, f"“{name}” does not look like a {ext[1:]} audio file.")
    await run_in_threadpool(_scan, ctx, dest)          # before any decoder reads it (the probe runs in the job)
    return {"filename": f.filename, "stored": name, "sha256": h.hexdigest(), "bytes": size}


async def _store_uploads(ctx: AppContext, files: list[UploadFile], up: Path) -> list[dict]:
    settings = ctx.settings
    stored, total, used = [], 0, set()
    for f in files:
        if _is_zip(f):
            members = await run_in_threadpool(_expand_zip, ctx, f, up, used, settings.max_total_bytes - total)
            stored += members
            total += sum(m["bytes"] for m in members)
            continue
        record = await _save_upload(ctx, f, up, used, total)
        total += record["bytes"]
        stored.append(record)
    if len(stored) > settings.max_files:
        raise HTTPException(400, f"Too many files (max {settings.max_files}).")
    if not ctx.manager.disk_ok(songs=len(stored)):
        event("upload_refused", reason="disk", songs=len(stored))
        raise HTTPException(507, DISK_FULL)
    return stored


def _scan_refusal(exc: avscan.ScanRefused) -> HTTPException:
    """The answer to an order whose files the scan flagged (422) or could not check (503). The operator's event holds
    the kind and, for malware, ClamAV's signature name: never a file name or any audio."""
    event("upload_refused", reason="malware" if isinstance(exc, avscan.Infected) else "scan_failed",
          **({"signature": exc.signature} if isinstance(exc, avscan.Infected) else {"error": str(exc)}))
    return HTTPException(422 if isinstance(exc, avscan.Infected) else 503, SCAN_REFUSED)


def _discard_order(ctx: AppContext, jd: Path, job_id: str, reason: str) -> None:
    """The uploads of an order that was refused or never finished go through the deletion log (path class and
    hash only, no names). A deletion that fails is retried by the stray sweep and the self-audit; it never raises."""
    try:
        retention.log_deletion(ctx.manager, jd, reason, job_id=job_id, base=jd)
    except OSError:
        shutil.rmtree(jd, ignore_errors=True)


def _body(ctx: AppContext, job: dict) -> dict:
    """The answer to an order, built from the stored job so that a replay (same order key) gets the same one."""
    order = job.get("order") or {}
    url = ctx.manager.payments.checkout_url(job["id"]) if ctx.manager.payments is not None else None
    return {"id": job["id"], "status_url": f"/api/jobs/{job['id']}", "job": public_job(job),
            "quote": order.get("quote"), "estimate": order.get("estimate"), "invoice": job.get("invoice"),
            **({"checkout_url": url} if url else {})}


def _order_key(ctx: AppContext, http: Request) -> str | None:
    """The order's idempotency fingerprint: the account and its ``Idempotency-Key`` header, hashed. A malformed key is
    refused, and with payment on a missing one too (a retried upload must never mean a second charge). Without payment
    (development) it stays optional. Keys are per account, so nobody can replay or block another's."""
    raw = http.headers.get("idempotency-key")
    if raw is None:
        if ctx.manager.payments is not None:
            raise HTTPException(400, "Idempotency-Key is required: send one new UUID per order, and the same one "
                                     "when you retry it.")
        return None
    if not IDEMPOTENCY_KEY.fullmatch(raw):
        raise HTTPException(400, "Idempotency-Key must be 16 to 128 letters, digits or . _ : - (a UUID is fine).")
    account = ctx.accounts.account_for(http)
    return hashlib.sha256(f"{account['id']}:{raw}".encode()).hexdigest() if account else None


def _start_checkout(ctx: AppContext, http: Request, job_id: str, email: str) -> str:
    """Create the Stripe Checkout Session for the stored order. If Stripe cannot be reached the order is cancelled
    (void invoice, uploads deleted) and the customer told to try again: nothing is half placed."""
    settings, manager = ctx.settings, ctx.manager
    base = (settings.public_url or str(http.base_url)).rstrip("/")
    try:
        return manager.payments.start_checkout(job_id, email, base)
    except Exception as exc:          # noqa: BLE001 - Stripe down, a refused key, a malformed answer: all the same to the customer
        event("checkout_failed", job=job_id, error=type(exc).__name__)
        manager.stop_job(manager._jobs[job_id], CHECKOUT_FAILED, "payment could not be started")
        raise HTTPException(503, CHECKOUT_FAILED) from None


class PriceChanged(HTTPException):
    """The price the customer was shown is not the one the server's own reading of the songs gives: 409, and the body
    carries the new ``estimate`` and ``quote`` so the page can show them and ask again."""

    def __init__(self, priced: dict):
        q, e = priced["quote"], priced["estimate"]
        super().__init__(409, f"The price has changed: these songs make a mix of about {e['length']} and the most you "
                              f"can pay is {q['total']}. Please check the quote and confirm again.")
        self.priced = priced


def _check_capacity(ctx: AppContext, audio_s: float, songs: int) -> None:
    """Refuse, before anything is held, an order the job would fail after payment because the stems cannot be made
    within the job age limit: on their own (``TOO_SLOW``), or behind the songs already waiting (``BUSY``). A GPU server
    has no estimate (``stems_seconds`` is None), so nothing is refused there."""
    engine, limit_h = ctx.manager.engine, ctx.settings.max_job_age_hours
    alone = stems_overrun_hours(engine, audio_s, limit_h * 3600)
    if alone is not None:
        event("upload_refused", reason="too_slow", songs=songs, need_hours=round(alone, 1))
        raise HTTPException(400, TOO_SLOW.format(limit=limit_h, need=alone))
    if stems_overrun_hours(engine, audio_s + backlog_audio_seconds(ctx.manager), limit_h * 3600) is not None:
        event("upload_refused", reason="busy", songs=songs)
        raise HTTPException(503, BUSY, headers={"Retry-After": BUSY_RETRY_AFTER_S})


def _price_order(ctx: AppContext, jd: Path, job_id: str, stored: list[dict], order: CheckedOrder,
                 quote_total: str | None) -> tuple[CheckedOrder, dict]:
    """Estimate the mix from the songs as the server's own ffprobe reads them (never the client's numbers) and
    price it: (the order with its real quote, the estimate). The quote is the most the customer can pay (the top of
    the estimate's band, at most the longest mix). Refused, and the uploads deleted, when the songs make a mix over
    the longest we make, when too few are usable songs, when this server could not separate them within the job age
    limit, when the disk cannot hold it, or when the price is not the one the customer was shown (``quote_total``)."""
    settings, up = ctx.settings, jd / "uploads"

    def seconds(m: dict) -> float:
        try:
            return float(ctx.manager.engine.probe(up / m["stored"]))
        except DecodeFault:          # ours: the song is not dropped from the price for it
            event("upload_refused", reason="busy", songs=len(stored))
            raise HTTPException(503, BUSY, headers={"Retry-After": BUSY_RETRY_AFTER_S}) from None
        except Exception:          # noqa: BLE001 - unreadable audio: the pipeline refuses it too, so it is not priced
            return 0.0

    try:
        with ThreadPoolExecutor(PROBE_THREADS) as pool:
            secs = [s for s in pool.map(seconds, list({m["sha256"]: m for m in stored}.values()))
                    if 0 < s <= settings.max_song_minutes * 60]                          # what the pipeline will use
        if len(secs) < settings.min_files:
            raise HTTPException(400, f"Fewer than {settings.min_files} of these files are songs we can use (readable, "
                                     f"at most {settings.max_song_minutes:g} minutes long). "
                                     "Please check them and add more.")
        _check_capacity(ctx, sum(secs), len(stored))
        priced = quote_for(ctx, secs)
        q = priced["quote"]
        if not ctx.manager.disk_ok(songs=len(stored), minutes=float(q["minutes"])):
            event("upload_refused", reason="disk", songs=len(stored), minutes=q["minutes"])
            raise HTTPException(507, DISK_FULL)
        if quote_total not in (None, "") and str(quote_total).strip() != q["total_amount"]:
            raise PriceChanged(priced)
    except HTTPException:
        _discard_order(ctx, jd, job_id, "order_refused")
        raise
    return replace(order, quote=q), {**priced["estimate"], "audio_seconds": round(sum(secs))}


def _submit(ctx: AppContext, http: Request, job_id: str, jd: Path, stored: list[dict], order: CheckedOrder,
            quote_total: str | None, order_key: str | None = None) -> dict | JSONResponse:
    """Price the order, record the customer's confirmations, then store the job: queued at once without payment keys
    (development), else waiting for the card payment (``payments.py``) and queued by its confirmation."""
    settings, manager = ctx.settings, ctx.manager
    try:
        order, estimate = _price_order(ctx, jd, job_id, stored, order, quote_total)
    except PriceChanged as exc:          # the uploads are already discarded; the answer carries the new quote
        return JSONResponse({"detail": exc.detail, **exc.priced}, status_code=409)
    now = manager.clock()
    client_hash = retention.ip_hash(real_client_ip(http, settings), manager.data)
    shown = statements.shown(settings.retention_hours, settings.service_area, order.preset)
    location = order.location
    # DJAI-106: evidence that this uploader confirmed their rights. Written before the
    # job starts, so no job runs without it; a failed write leaves only a stray upload.
    retention.write_attestation(jd, {
        "job_id": job_id, "time_utc": iso(now), "customer": order.customer, "account_id": order.account["id"],
        "ip_hash": client_hash, "service": order.preset,
        "terms_version": TERMS_VERSION, "statements": shown, "statements_sha256": statements.sha256(shown),
        "location": location, "files_sha256": [s["sha256"] for s in stored]})
    q = order.quote
    ctx.accounts.record_order(order.account, job_id, http, location)          # A3: raw IP, kept 2 years
    placed = {"customer": order.customer, "account_id": order.account["id"],
              "rights": {"accepted": True, "accepted_at": now, "accepted_at_iso": iso(now),
                         "ip_hash": client_hash,
                         "statement": shown["rights"]["en"], "statement_version": TERMS_VERSION,
                         "statements_sha256": statements.sha256(shown)},
              "location": location,
              "quote": q,
              "estimate": estimate,
              "payment": ({"status": "awaiting", "provider": "stripe", "amount": q["total_amount"],
                           "currency": q["currency"]} if manager.payments is not None
                          else {"status": "unpaid", "note": "payment integration pending"}),
              **({"idempotency": order_key} if order_key else {})}
    job = manager.submit(job_id, stored, minutes=float(q["minutes"]), request_text=order.text,
                         preset=order.preset, version=order.version, order=placed,
                         awaiting_payment=manager.payments is not None)
    if manager.payments is not None:
        url = _start_checkout(ctx, http, job_id, order.customer["email"])
        return {**_body(ctx, manager.get(job_id)), "checkout_url": url}
    return _body(ctx, job)


def router(ctx: AppContext) -> APIRouter:
    r = APIRouter()

    @r.post("/api/jobs", status_code=201)
    async def create_job(http: Request, files: list[UploadFile] | None = File(None),
                         request: str | None = Form(None), version: str | None = Form(None),
                         rights: str | None = Form(None),
                         age: str | None = Form(None), terms: str | None = Form(None),
                         residence: str | None = Form(None), quote_total: str | None = Form(None),
                         statements_sha256: str | None = Form(None)):
        """An order key (``Idempotency-Key``) makes a retry safe: the same key from the same account returns the
        order the first request made (with its checkout link) and never a second order or charge. A retry that
        arrives while the first is still being received is refused with 409."""
        key = _order_key(ctx, http)
        if key:
            with _inflight_lock:
                known = ctx.manager.job_for_key(key)
                if known is None and key in _inflight:
                    raise HTTPException(409, "This order is still being received. Please wait a moment.")
                if known is None:
                    _inflight.add(key)
            if known is not None:
                return JSONResponse(_body(ctx, known), status_code=201, headers={"Idempotent-Replayed": "true"})
        try:
            return await _create_job(ctx, http, files, key, {
                "request": request, "version": version,
                "rights": rights, "age": age, "terms": terms, "residence": residence,
                "statements_sha256": statements_sha256}, quote_total)
        finally:
            if key:
                with _inflight_lock:
                    _inflight.discard(key)

    return r


async def _create_job(ctx: AppContext, http: Request, files: list[UploadFile] | None, key: str | None, form: dict,
                      quote_total: str | None) -> dict:
    files = [f for f in (files or []) if f is not None and (f.filename or "").strip()]
    order = _check_order(ctx, http, files, form)
    manager = ctx.manager
    job_id = manager.new_job_id()
    jd = manager.job_dir(job_id)
    up = jd / "uploads"
    up.mkdir(parents=True, exist_ok=True)
    try:
        stored = await _store_uploads(ctx, files, up)
        blocked = blocked_hashes(ctx.blocklist)
        if any(s["sha256"] in blocked for s in stored):          # B8, Terms 6.4
            event("upload_refused", reason="blocklist")
            raise HTTPException(451, "One of these files is the subject of a copyright notice, so we cannot "
                                     "accept it. Write to support@sonobolt.com if you think this is wrong.")
    except BaseException as exc:
        blocked_order = isinstance(exc, HTTPException) and exc.status_code == 451
        _discard_order(ctx, jd, job_id, exc.reason if isinstance(exc, avscan.ScanRefused)
                       else "blocked" if blocked_order else "order_refused")
        if isinstance(exc, avscan.ScanRefused):
            raise _scan_refusal(exc) from None
        raise
    finally:
        for f in files:
            await f.close()
    if len({s["sha256"] for s in stored}) < ctx.settings.min_files:
        _discard_order(ctx, jd, job_id, "order_refused")
        raise HTTPException(400, "These files are the same song; add at least two different songs.")
    if ctx.accounts.get(order.account["id"]) is None:          # deleted while the upload arrived
        _discard_order(ctx, jd, job_id, "account_deleted")
        raise HTTPException(401, "Please sign in to order. Your account page is at /account.")
    return await run_in_threadpool(_submit, ctx, http, job_id, jd, stored, order, quote_total, key)          # Stripe is called in here
