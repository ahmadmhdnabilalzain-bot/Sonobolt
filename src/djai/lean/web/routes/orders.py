"""``POST /api/jobs``: check an order, store its songs, record the customer's confirmations, queue the job.

Each step is its own function, in the order the request meets them: ``_check_order`` (everything that can
be refused before a byte is stored), ``_store_uploads`` (files and zips), then ``_submit``.

A1: only a signed-in account orders (``guards`` refuses before the body is read, ``_check_account`` again here),
and the name and email on the order are the account's, its email confirmed by a code: links and mail go only
there. A9: an account that has not accepted the current Terms version is sent to accept it first. Each order's
raw IP and approximate location go to the account's order record (``Accounts.record_order``, A3).
"""
from __future__ import annotations

import hashlib
import os
import shutil
import zipfile
import zlib
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.concurrency import run_in_threadpool

from .. import geo, pricing, retention, services, zipsafe
from ..accounts import jobs_of
from ..compliance import blocked_hashes
from ..context import AppContext, quote_for
from ..guards import client_ip, real_client_ip
from ..invoices import iso
from ..util import ALLOWED_EXTENSIONS, event, sanitize_filename, sniff_audio
from ..views import public_job
from ..request_parse import parse_request
from .. import statements
from ..statements import TERMS_VERSION

CHUNK = 1 << 20
TRUE = ("1", "true", "on", "yes")
PROBE_THREADS = 8
DISK_FULL = "The server is short of disk space. Please try again later."
SERVICE_COUNTRY = "AE"          # Terms 4.5
ACCOUNT_ACTIVE_JOBS = 2         # mixes one account may have queued or in the making
ACCOUNT_DAILY_ORDERS = 10       # orders one account may place in 24 hours


@dataclass
class CheckedOrder:
    """What an order asks for once every field has been validated."""
    quote: dict
    text: str
    preset: str
    clean: bool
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


def _parse_song_minutes(raw: str | None) -> list[float]:
    out = []
    for p in (raw or "").split(",")[:500]:
        try:
            v = float(p)
        except ValueError:
            continue
        if 0 < v < 60:
            out.append(v)
    return out


def _is_zip(f: UploadFile) -> bool:
    return os.path.splitext(f.filename or "")[1].lower() == ".zip"


def _probe_members(ctx: AppContext, out: list[dict], up: Path) -> None:
    """Real probing of each extracted song: the first bytes, then ffprobe's reading of the whole container."""
    def check(m: dict) -> str | None:
        path = up / m["stored"]
        try:
            if sniff_audio(m["head"], path.suffix.lower()) and ctx.manager.engine.probe(path) > 0:
                return None
        except Exception:          # noqa: BLE001 - whatever the reason, this is not usable audio
            pass
        return m["filename"]

    with ThreadPoolExecutor(PROBE_THREADS) as pool:
        bad = next((b for b in pool.map(check, out) if b), None)
    if bad:
        raise HTTPException(415, f"“{sanitize_filename(bad)}” in that zip is not an audio file we can read.")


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


def _check_quote(ctx: AppContext, minutes, hours, request, preset, clean) -> tuple[dict, str, str, bool]:
    """Length, request text, preset and price: (quote, text, preset, clean)."""
    settings = ctx.settings
    mins = None
    if minutes not in (None, ""):
        try:
            mins = float(str(minutes).replace(",", "."))
        except ValueError:
            raise HTTPException(400, "Duration must be a number of minutes.") from None
        if not settings.min_minutes <= mins <= settings.max_minutes:
            raise HTTPException(400, f"Duration must be between {settings.min_minutes:g} and "
                                     f"{settings.max_minutes:g} minutes.")
    text = (request or "").strip()
    if len(text) > 1000:
        raise HTTPException(400, "Request text is too long (max 1000 characters).")
    preset = (preset or "dj").strip().lower()
    if preset not in pricing.PRESETS:
        raise HTTPException(400, "Choose a preset: DJ mix or Full songs.")
    want_clean = (clean or "").strip().lower() in TRUE
    if hours not in (None, ""):
        q = quote_for(ctx, preset, hours, want_clean)
    else:
        if mins is None:
            mins = parse_request(text, {}).get("minutes")
        if not mins:
            raise HTTPException(400, "Choose how many hours of mix you want.")
        q = quote_for(ctx, preset, mins / 60.0, want_clean)
    return q, text, preset, want_clean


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
    if sum(1 for j in mine if j["status"] in ("queued", "running", "delivering")) >= ACCOUNT_ACTIVE_JOBS:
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
    q, text, preset, want_clean = _check_quote(ctx, form["minutes"], form["hours"], form["request"],
                                               form["preset"], form["clean"])
    account = _check_account(ctx, http, preset)
    _check_confirmations(form["rights"], form["age"], form["terms"], form["residence"], form["statements_sha256"],
                         ctx.settings.retention_hours, ctx.settings.service_area, preset)
    location = _check_country(ctx, http)
    customer = _check_customer(ctx, account)
    for f in files:
        ext = os.path.splitext(f.filename or "")[1].lower()
        if ext not in ALLOWED_EXTENSIONS and ext != ".zip":
            raise HTTPException(415, f"“{sanitize_filename(f.filename)}” is not an allowed type "
                                     f"({', '.join(ALLOWED_EXTENSIONS)} or .zip).")
    if ctx.manager.queue_full():
        raise HTTPException(503, "The mixer is busy with other mixes. Please try again later.")
    return CheckedOrder(q, text, preset, want_clean, customer, location, account)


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
    return {"filename": f.filename, "stored": name, "sha256": h.hexdigest(), "bytes": size}


async def _store_uploads(ctx: AppContext, files: list[UploadFile], up: Path, quote: dict) -> list[dict]:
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
    if not ctx.manager.disk_ok(songs=len(stored), minutes=float(quote["minutes"])):
        event("upload_refused", reason="disk", songs=len(stored), minutes=quote["minutes"])
        raise HTTPException(507, DISK_FULL)
    return stored


def _discard_order(ctx: AppContext, jd: Path, job_id: str, reason: str) -> None:
    """The uploads of an order that was refused or never finished go through the deletion log (path class and
    hash only, no names). A deletion that fails is retried by the stray sweep and the self-audit; it never raises."""
    try:
        retention.log_deletion(ctx.manager, jd, reason, job_id=job_id, base=jd)
    except OSError:
        shutil.rmtree(jd, ignore_errors=True)


def _submit(ctx: AppContext, http: Request, job_id: str, jd: Path, stored: list[dict], order: CheckedOrder,
            song_minutes: str | None) -> dict:
    """Record the customer's confirmations, then queue the job."""
    settings, manager = ctx.settings, ctx.manager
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
              "estimate": pricing.estimate_songs(order.preset, q["minutes"], len({s["sha256"] for s in stored}),
                                                 _parse_song_minutes(song_minutes) or None),
              "payment": {"status": "unpaid", "note": "payment integration pending"}}
    job = manager.submit(job_id, stored, minutes=float(q["minutes"]), request_text=order.text,
                         preset=order.preset, clean=order.clean, order=placed)
    return {"id": job_id, "status_url": f"/api/jobs/{job_id}", "job": public_job(job),
            "quote": q, "estimate": placed["estimate"], "invoice": job.get("invoice")}


def router(ctx: AppContext) -> APIRouter:
    r = APIRouter()

    @r.post("/api/jobs", status_code=201)
    async def create_job(http: Request, files: list[UploadFile] | None = File(None),
                         minutes: str | None = Form(None), hours: str | None = Form(None),
                         request: str | None = Form(None), preset: str | None = Form("dj"),
                         clean: str | None = Form(None), rights: str | None = Form(None),
                         age: str | None = Form(None), terms: str | None = Form(None),
                         song_minutes: str | None = Form(None), residence: str | None = Form(None),
                         statements_sha256: str | None = Form(None)):
        files = [f for f in (files or []) if f is not None and (f.filename or "").strip()]
        order = _check_order(ctx, http, files, {
            "minutes": minutes, "hours": hours, "request": request, "preset": preset, "clean": clean,
            "rights": rights, "age": age, "terms": terms, "residence": residence,
            "statements_sha256": statements_sha256})
        manager = ctx.manager
        job_id = manager.new_job_id()
        jd = manager.job_dir(job_id)
        up = jd / "uploads"
        up.mkdir(parents=True, exist_ok=True)
        try:
            stored = await _store_uploads(ctx, files, up, order.quote)
            blocked = blocked_hashes(ctx.blocklist)
            if any(s["sha256"] in blocked for s in stored):          # B8, Terms 6.4
                event("upload_refused", reason="blocklist")
                raise HTTPException(451, "One of these files is the subject of a copyright notice, so we cannot "
                                         "accept it. Write to support@sonobolt.com if you think this is wrong.")
        except BaseException as exc:
            blocked_order = isinstance(exc, HTTPException) and exc.status_code == 451
            _discard_order(ctx, jd, job_id, "blocked" if blocked_order else "order_refused")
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
        return _submit(ctx, http, job_id, jd, stored, order, song_minutes)

    return r
