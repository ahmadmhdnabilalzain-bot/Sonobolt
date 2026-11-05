"""Customer web app for the lean DJ-mix engine.

Run: ``uvicorn djai.lean.web.app:app --host 0.0.0.0 --port 8000``

Endpoints
* ``GET  /``                      the single-page UI (static/index.html)
* ``GET  /api/config``            upload limits, allowed extensions, clean_available
* ``POST /api/parse``             preview what a request text means ({text, titles})
* ``POST /api/jobs/{id}/withdraw`` stop the order until delivery; the invoice goes void (Terms 10.10)
* ``POST /api/quote``             price + song-count estimate ({preset, hours, clean, uploaded, song_minutes});
                                  clean=true -> 400 "coming soon" while pricing.CLEAN_AVAILABLE is False
* ``POST /api/jobs``              multipart ``files`` (repeat; audio files or zips, see zipsafe.py), ``preset``, ``hours`` (or ``minutes``),
                                  ``clean``, ``rights``, ``age``, ``terms``, ``name``, ``email``, ``request`` -> job id;
                                  400 without all ticks, one evidence record per job (DJAI-106);
                                  403 for a repeat infringer's email (COPYRIGHT.md 8)
* ``GET  /api/jobs/{id}``         the customer's view (``jobs.public_job``): state (uploading, composing, ready,
                                  held, failed), percent, tracks (title, bpm, camelot, key, energy), plain notes,
                                  expiry, invoice. Nothing about how the mix is made; never the name or email
* ``GET  /api/me/mixes``          the signed-in customer's jobs, same view; 401 until accounts exist (auth.py)
* ``GET  /download/{token}``      the emailed link (Range, attachment); expires with the mix (mail.py)
* ``GET  /api/jobs/{id}/mix.mp3`` the finished mix (supports Range); 410 after the retention period
* ``GET  /api/jobs/{id}/invoice`` invoice JSON; ``/invoice.html`` printable page (kept after expiry), both
                                  without name and email. Issued with the quote; finalized for the
                                  delivered length (DJAI-067)
* ``GET  /terms`` ``/privacy`` ``/copyright``   the documents in ``docs/legal`` (``DJAI_LEGAL_DIR``)
* ``POST /copyright``             a takedown notice, recorded in ``DATA_DIR/notices.jsonl``
* ``GET  /health`` (also ``/api/health``)   503 when the worker is not running

Status ``review``: the engine's ears rejected the mix (or could not check it), so it
is held for an internal review instead of delivered (``jobs.Settings.hold_rejected``).
``job["quality"]`` is the client-facing quality summary. Internal (only when
``DJAI_ADMIN_TOKEN`` is set; header ``X-Admin-Token``):

* ``GET  /api/admin/jobs/{id}``           the whole job: status, stages, log, critic summary, delivery
* ``POST /api/admin/jobs/{id}/resend``    a new download link by email and a fresh period
* ``GET  /api/admin/reviews``            held mixes with the critic's score/verdict/findings
* ``POST /api/admin/jobs/{id}/review``   ``{"approve": true|false, "note": ""}``
* ``GET  /api/admin/jobs/{id}/invoice.html``   the invoice with the name and email
* ``POST /api/admin/jobs/{id}/hold``     ``{"hold": true|false, "note": ""}``: legal hold (Terms 9.7)
* ``GET  /api/admin/notices``            takedown notices
* ``GET  /api/admin/strikes``            strikes in force
* ``POST /api/admin/jobs/{id}/strike``   ``{"notice": "", "note": ""}``: an upheld notice against the job's email
* ``POST /api/admin/strikes/{id}/remove`` ``{"note": ""}``: counter-notice stands, or notice withdrawn or wrong
"""
from __future__ import annotations

import hashlib
import hmac
import html
import io
import logging
import os
import re
import shutil
import zipfile
import zlib
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from pydantic import BaseModel

from . import auth, compliance, mail, pricing, retention, zipsafe
from .compliance import EMAIL_RE, clean_text as _clean_text
from .invoices import iso, render_html
from .jobs import ALLOWED_EXTENSIONS, LYRIC_SOURCES, JobManager, Settings, sanitize_filename, display_title, event, \
    public_job, sniff_audio
from .request_parse import parse_request

STATIC = Path(__file__).with_name("static")
CHUNK = 1 << 20
TERMS_VERSION = "2026-11-05"          # recorded with each job; change it when the wording below changes
RIGHTS_STATEMENT = ("For every file in this job, I own or hold licences for all rights needed for it to be "
                    "copied, separated, altered and combined on my instructions by this service, and for my "
                    "planned use of the mix, in both the recording and the composition. Buying or downloading "
                    "a song does not by itself give me these rights.")
AGE_STATEMENT = "I confirm that I am 18 or older, or the age of majority where I live if that is higher."
# Terms 1.2. Separate from the two ticks above, which Terms 6.1 requires to stay separate.
TERMS_STATEMENT = f"I accept the Terms of Service (version {TERMS_VERSION}) and have read the Privacy Policy."
TRUE = ("1", "true", "on", "yes")
IMAGE_KINDS = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp"}
MAX_IMAGE_BYTES = 20 * 2 ** 20
MAX_IMAGE_PIXELS = 50_000_000
PROBE_THREADS = 8
TOKEN_PATH = re.compile(r"/download/[^\s?]+")


class RedactDownloadTokens(logging.Filter):
    """The access log prints each request's path, and the path of an emailed link is its secret."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple):
            record.args = tuple(TOKEN_PATH.sub("/download/[redacted]", a) if isinstance(a, str) else a
                                for a in record.args)
        return True


def delivery_statement(hours: float) -> str:
    """Shown before the order, and recorded with it (Terms 9)."""
    return (f"Your mix comes as one private download link by email, open for {hours:g} hours. It is the only copy: we "
            "keep no backup, and a mix not downloaded in time cannot be restored, so another mix would be a new "
            "order. If the fault is ours, we send it again at no charge.")


def _unique_name(name: str, used: set[str]) -> str:
    stem, ext = os.path.splitext(name)
    out, k = f"{stem}{ext.lower()}", 2
    while out.lower() in used:
        out, k = f"{stem} ({k}){ext.lower()}", k + 1
    used.add(out.lower())
    return out


class ParseIn(BaseModel):
    text: str = ""
    titles: list[str] = []


class HoldIn(BaseModel):
    hold: bool
    note: str = ""


class ReviewIn(BaseModel):
    approve: bool
    note: str = ""


class StrikeIn(BaseModel):
    notice: str = ""
    note: str = ""


class QuoteIn(BaseModel):
    preset: str = "dj"
    hours: float | str = 1
    clean: bool = False
    uploaded: int = 0
    song_minutes: list[float] = []


def _client_ip(request: Request, trust_proxy: bool) -> str:
    if trust_proxy:
        fwd = request.headers.get("x-forwarded-for", "")
        parts = [p.strip() for p in fwd.split(",") if p.strip()]
        if parts:
            return parts[-1]          # the address our own proxy saw
    return request.client.host if request.client else "unknown"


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


GONE_HTML = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Mix no longer available</title>
<style>body{{font:15px/1.5 system-ui,sans-serif;background:#0b0d12;color:#e9ecf3;display:grid;place-items:center;
min-height:100vh;margin:0}}main{{max-width:520px;padding:24px}}a{{color:#22d3ee}}</style></head>
<body><main><h1>This mix is no longer available</h1><p>{msg}</p>
<p><a href="/api/jobs/{job_id}/invoice.html">View the invoice</a> · <a href="/">Make a new mix</a></p></main></body></html>"""


def create_app(settings: Settings | None = None, engine=None, clock=None) -> FastAPI:
    settings = settings or Settings()
    manager = JobManager(settings, engine, clock=clock)
    access_log = logging.getLogger("uvicorn.access")
    if not any(isinstance(f, RedactDownloadTokens) for f in access_log.filters):
        access_log.addFilter(RedactDownloadTokens())

    @asynccontextmanager
    async def lifespan(_app):
        manager.start()
        try:
            yield
        finally:
            manager.stop()

    app = FastAPI(title="DJAI mix", lifespan=lifespan, docs_url=None, redoc_url=None)
    app.state.manager = manager
    app.state.settings = settings
    notices = compliance.JsonLog(manager.data / "notices.jsonl")
    strikes = compliance.Strikes(manager.data)
    manager.record_logs = [notices, strikes.log]
    notice_limit = compliance.RateLimit()
    job_limit = compliance.RateLimit(per_client=settings.jobs_per_hour)

    def _page(content: str, status: int = 200) -> HTMLResponse:
        return HTMLResponse(content, status_code=status, headers=compliance.PAGE_HEADERS)

    @app.middleware("http")
    async def limit_body(request: Request, call_next):
        if request.method == "POST" and request.url.path == "/api/jobs":
            # all before the body is read: parsing it spools the whole upload to disk
            cl = request.headers.get("content-length", "")
            if not cl.isdigit():
                return JSONResponse({"detail": "Upload length required."}, status_code=411)
            if int(cl) > settings.max_total_bytes + 1024 * 1024:
                return JSONResponse({"detail": f"Upload too large (max {settings.max_total_mb:g} MB in total)."},
                                    status_code=413)
            if not manager.disk_ok(int(cl)):
                event("upload_refused", reason="disk", bytes=int(cl))
                return JSONResponse({"detail": "The server is short of disk space. Please try again later."},
                                    status_code=507)
            if not job_limit.allow(_client_ip(request, settings.trust_proxy), manager.clock()):
                return JSONResponse({"detail": "Too many orders from this address. Please try again later."},
                                    status_code=429)
        return await call_next(request)

    if settings.allowed_origins:          # the website is on another host and uploads straight here (DJAI-098)
        app.add_middleware(CORSMiddleware, allow_origins=settings.allowed_origins, allow_methods=["GET", "POST"],
                           allow_headers=["Content-Type", "Range"], expose_headers=["Content-Range", "Accept-Ranges"])

    @app.get("/", include_in_schema=False)
    def index():
        return FileResponse(STATIC / "index.html", media_type="text/html",
                            headers={"Cache-Control": "no-cache"})

    @app.get("/terms", include_in_schema=False)
    def terms_page():
        return _page(*compliance.legal_page(settings.legal_dir, "terms"))

    @app.get("/privacy", include_in_schema=False)
    def privacy_page():
        return _page(*compliance.legal_page(settings.legal_dir, "privacy"))

    @app.get("/copyright", include_in_schema=False)
    def copyright_page():
        return _page(compliance.legal_page(settings.legal_dir, "copyright", compliance.NOTICE_FORMS)[0])

    @app.post("/copyright", include_in_schema=False)
    async def copyright_notice(http: Request):
        def answer(heading: str, text: str, status: int) -> HTMLResponse:
            return _page(compliance.page(heading, f"<h1>{heading}</h1><p>{html.escape(text)}</p>"), status)

        if not notice_limit.allow(_client_ip(http, settings.trust_proxy), manager.clock()):
            return answer("Too many notices", "Please try again later, or write to the address on the "
                                              "Copyright Policy page.", 429)
        body = b""
        async for chunk in http.stream():          # read here: a chunked body has no length to check first
            body += chunk
            if len(body) > compliance.NOTICE_MAX_BYTES:
                return answer("Notice too long", "Please shorten it, or write to the address on the "
                                                 "Copyright Policy page.", 413)
        try:
            record = compliance.parse_notice(body, iso(manager.clock()))
        except ValueError as exc:
            return answer("Notice not sent", str(exc), 400)
        notices.append(record)
        return answer("Notice received", f"Your reference is {record['id']}. Keep it: this page is your "
                                         "receipt. A person will review your notice.", 201)

    @app.get("/health")
    @app.get("/api/health")
    def health():
        ok = manager.alive()
        return JSONResponse({"ok": ok, "running": manager.current is not None, "queued": len(manager._pending),
                             "disk_ok": manager.disk_ok(), "mail_ok": mail.configured(settings)},
                            status_code=200 if ok else 503)

    @app.get("/api/config")
    def config():
        return {"allowed_extensions": list(ALLOWED_EXTENSIONS), "zip_accepted": True, "max_file_mb": settings.max_file_mb,
                "max_total_mb": settings.max_total_mb, "max_files": settings.max_files,
                "min_files": settings.min_files, "min_minutes": settings.min_minutes,
                "max_minutes": settings.max_minutes, "max_song_minutes": settings.max_song_minutes,
                "presets": pricing.public_presets(),
                "clean_available": pricing.clean_available(),
                "pricing": {"currency": pricing.CURRENCY, "mix_per_hour": pricing.money(pricing.RATE_PER_HOUR),
                            **({"clean_per_hour": pricing.money(pricing.CLEAN_PER_HOUR)}
                               if pricing.clean_available() else {}),
                            "pro_rata": "per minute", "max_hours": settings.max_minutes / 60,
                            "billing": "delivered length (the quote for the requested length is the maximum)"},
                "song_estimate": {"dj_avg_minutes": pricing.DJ_AVG_SONG_MINUTES,
                                  "full_avg_minutes": pricing.FULL_AVG_SONG_MINUTES},
                "retention_hours": settings.retention_hours,
                "rights_statement": RIGHTS_STATEMENT, "age_statement": AGE_STATEMENT,
                "terms_statement": TERMS_STATEMENT, "delivery_statement": delivery_statement(settings.retention_hours),
                "payment": "unpaid (payment integration pending)"}

    def _quote(preset: str, hours, clean: bool) -> dict:
        try:
            return pricing.quote(preset, pricing.parse_hours(hours), clean,
                                 min_minutes=settings.min_minutes, max_minutes=settings.max_minutes)
        except pricing.PricingError as exc:
            raise HTTPException(400, str(exc)) from None

    @app.post("/api/quote")
    def quote(body: QuoteIn):
        q = _quote(body.preset, body.hours, body.clean)
        est = pricing.estimate_songs(body.preset, q["minutes"], max(0, int(body.uploaded)),
                                     [m for m in body.song_minutes[:500] if 0 < m < 60] or None)
        return {"quote": q, "estimate": est}

    @app.post("/api/parse")
    def parse(body: ParseIn):
        titles = {f"{i + 1:02d}": display_title(t) for i, t in enumerate(body.titles[:200])}
        return parse_request(body.text[:2000], titles)

    @app.post("/api/jobs", status_code=201)
    async def create_job(http: Request, files: list[UploadFile] | None = File(None),
                         minutes: str | None = Form(None), hours: str | None = Form(None),
                         request: str | None = Form(None), preset: str | None = Form("dj"),
                         clean: str | None = Form(None), rights: str | None = Form(None),
                         age: str | None = Form(None), terms: str | None = Form(None),
                         name: str | None = Form(None), email: str | None = Form(None),
                         song_minutes: str | None = Form(None), lyric_video: str | None = Form(None),
                         lyric_source: str | None = Form(None), lyric_image: UploadFile | None = File(None)):
        files = [f for f in (files or []) if f is not None and (f.filename or "").strip()]
        if not files:
            raise HTTPException(400, "Add at least two songs (mp3, wav, m4a or flac), or a zip of them.")
        if len(files) < settings.min_files and not any(_is_zip(f) for f in files):
            raise HTTPException(400, f"Add at least {settings.min_files} songs; a mix blends songs together.")
        if len(files) > settings.max_files:
            raise HTTPException(400, f"Too many files (max {settings.max_files}).")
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
            q = _quote(preset, hours, want_clean)
        else:
            if mins is None:
                mins = parse_request(text, {}).get("minutes")
            if not mins:
                raise HTTPException(400, "Choose how many hours of mix you want.")
            q = _quote(preset, mins / 60.0, want_clean)
        if (rights or "").strip().lower() not in TRUE:
            raise HTTPException(400, "Please confirm that you own these songs or are licensed to use them.")
        if (age or "").strip().lower() not in TRUE:
            raise HTTPException(400, "Please confirm that you are 18 or older, or the age of majority "
                                     "where you live if that is higher.")
        if (terms or "").strip().lower() not in TRUE:
            raise HTTPException(400, "Please accept the Terms of Service.")
        cust_name, cust_email = _clean_text(name, 120), _clean_text(email, 254)
        if not cust_name:
            raise HTTPException(400, "Please enter your name for the invoice.")
        if not EMAIL_RE.fullmatch(cust_email):
            raise HTTPException(400, "Please enter a valid email address for the invoice.")
        if strikes.refused(cust_email):
            raise HTTPException(403, "We cannot accept orders from this email address under the repeat-infringer "
                                     "rules in section 8 of our Copyright Policy (/copyright). To challenge "
                                     "this decision, write to the address shown there.")
        for f in files:
            ext = os.path.splitext(f.filename or "")[1].lower()
            if ext not in ALLOWED_EXTENSIONS and ext != ".zip":
                raise HTTPException(415, f"“{sanitize_filename(f.filename)}” is not an allowed type "
                                         f"({', '.join(ALLOWED_EXTENSIONS)} or .zip).")
        if manager.queue_full():
            raise HTTPException(503, "The mixer is busy with other mixes. Please try again later.")
        want_video = (lyric_video or "").strip().lower() in TRUE
        source_mode = (lyric_source or "reference").strip().lower()
        if want_video and source_mode not in LYRIC_SOURCES:
            raise HTTPException(400, "Lyric source must be reference or listen.")

        job_id = manager.new_job_id()
        jd = manager.job_dir(job_id)
        up = jd / "uploads"
        up.mkdir(parents=True, exist_ok=True)
        stored, total, used = [], 0, set()
        try:
            for f in files:
                if _is_zip(f):
                    members = await run_in_threadpool(_expand_zip, f, up, used, settings.max_total_bytes - total)
                    stored += members
                    total += sum(m["bytes"] for m in members)
                    continue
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
                stored.append({"filename": f.filename, "stored": name, "sha256": h.hexdigest(), "bytes": size})
            if len(stored) > settings.max_files:
                raise HTTPException(400, f"Too many files (max {settings.max_files}).")
            if not manager.disk_ok(songs=len(stored), minutes=float(q["minutes"])):
                event("upload_refused", reason="disk", songs=len(stored), minutes=q["minutes"])
                raise HTTPException(507, "The server is short of disk space. Please try again later.")
        except BaseException:
            shutil.rmtree(jd, ignore_errors=True)
            raise
        finally:
            for f in files:
                await f.close()
        if len({s["sha256"] for s in stored}) < settings.min_files:
            shutil.rmtree(jd, ignore_errors=True)
            raise HTTPException(400, "These files are the same song; add at least two different songs.")
        now = manager.clock()
        customer = {"name": cust_name, "email": cust_email}
        client_hash = retention.ip_hash(_client_ip(http, settings.trust_proxy), manager.data)
        # DJAI-106: evidence that this uploader confirmed their rights. Written before the
        # job starts, so no job runs without it; a failed write leaves only a stray upload.
        retention.write_attestation(jd, {
            "job_id": job_id, "time_utc": iso(now), "customer": customer, "ip_hash": client_hash,
            "terms_version": TERMS_VERSION, "statements": {"rights": RIGHTS_STATEMENT, "age": AGE_STATEMENT,
                                                       "terms": TERMS_STATEMENT,
                                                       "delivery": delivery_statement(settings.retention_hours)},
            "files_sha256": [s["sha256"] for s in stored]})
        order = {"customer": customer,
                 "rights": {"accepted": True, "accepted_at": now, "accepted_at_iso": iso(now),
                            "ip_hash": client_hash,
                            "statement": RIGHTS_STATEMENT, "statement_version": TERMS_VERSION},
                 "quote": q,
                 "estimate": pricing.estimate_songs(preset, q["minutes"], len({s["sha256"] for s in stored}),
                                                    _parse_song_minutes(song_minutes) or None),
                 "payment": {"status": "unpaid", "note": "payment integration pending"}}
        video = None
        if want_video:
            video = {"source": source_mode, "image": None}
            if lyric_image is not None and (lyric_image.filename or "").strip():
                try:
                    video["image"] = await run_in_threadpool(_store_image, lyric_image, jd)
                except HTTPException:
                    shutil.rmtree(jd, ignore_errors=True)
                    raise
        job = manager.submit(job_id, stored, minutes=float(q["minutes"]), request_text=text, preset=preset,
                             clean=want_clean, order=order, lyric_video=video)
        return {"id": job_id, "status_url": f"/api/jobs/{job_id}", "job": public_job(job),
                "quote": q, "estimate": order["estimate"], "invoice": job.get("invoice")}

    def _store_image(f: UploadFile, jd: Path) -> str:
        """The client's background picture, by content and size. It lives in the job's folder, so the songs' deletion
        takes it, and only its pixels reach the video."""
        from PIL import Image
        data = f.file.read(MAX_IMAGE_BYTES + 1)
        if len(data) > MAX_IMAGE_BYTES:
            raise HTTPException(413, f"The picture is larger than {MAX_IMAGE_BYTES // 2 ** 20} MB.")
        try:
            with Image.open(io.BytesIO(data)) as im:
                kind = im.format
                if kind not in IMAGE_KINDS or im.width * im.height > MAX_IMAGE_PIXELS:
                    raise ValueError
                im.verify()
        except Exception:                 # noqa: BLE001 - whatever Pillow makes of a bad file, the answer is the same
            raise HTTPException(415, "The picture must be a JPEG, PNG or WebP photo.") from None
        name = "lyric_image" + IMAGE_KINDS[kind]
        (jd / name).write_bytes(data)
        return name

    def _is_zip(f: UploadFile) -> bool:
        return os.path.splitext(f.filename or "")[1].lower() == ".zip"

    def _expand_zip(f: UploadFile, up: Path, used: set[str], budget: int) -> list[dict]:
        """Every song in an uploaded zip, written under ``up`` and checked by content. Runs off the event loop."""
        try:
            zipsafe.check_directory(f.file)
            with zipfile.ZipFile(f.file) as archive:
                infos = zipsafe.audio_members(archive, ALLOWED_EXTENSIONS, settings.max_file_bytes, budget)
                if not manager.disk_ok(sum(i.file_size for i in infos)):
                    raise HTTPException(507, "The server is short of disk space. Please try again later.")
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

        def check(m: dict) -> str | None:
            """Real probing: the first bytes, then ffprobe's reading of the whole container."""
            path = up / m["stored"]
            try:
                if sniff_audio(m["head"], path.suffix.lower()) and manager.engine.probe(path) > 0:
                    return None
            except Exception:          # noqa: BLE001 - whatever the reason, this is not usable audio
                pass
            return m["filename"]

        with ThreadPoolExecutor(PROBE_THREADS) as pool:
            bad = next((b for b in pool.map(check, out) if b), None)
        if bad:
            raise HTTPException(415, f"“{sanitize_filename(bad)}” in that zip is not an audio file we can read.")
        for m in out:
            m.pop("head")
        return out

    def _job_or_404(job_id: str) -> dict:
        try:
            manager.job_dir(job_id)
        except KeyError:
            raise HTTPException(404, "No such mix.") from None
        job = manager.get(job_id)
        if job is None:
            raise HTTPException(404, "No such mix.")
        return job

    @app.get("/api/jobs/{job_id}")
    def job_status(job_id: str):
        return public_job(_job_or_404(job_id))

    @app.get("/api/me/mixes")
    def my_mixes(http: Request):
        user = auth.current_user(http)
        if not user:
            raise HTTPException(401, "Please sign in.")
        return JSONResponse({"mixes": [public_job(j) for j in manager.jobs_for(user)]},
                            headers={"Cache-Control": "no-store"})

    @app.post("/api/jobs/{job_id}/withdraw")
    def job_withdraw(job_id: str):
        _job_or_404(job_id)
        try:
            return public_job(manager.withdraw(job_id))
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from None

    @app.get("/api/jobs/{job_id}/mix.mp3")
    def job_mix(job_id: str, request: Request, download: int = 0):
        job = _job_or_404(job_id)
        if job.get("expired"):
            return _gone(job, request)
        p = manager.mix_path(job_id)
        if p is None:
            raise HTTPException(409, "The mix is not ready yet.")
        return FileResponse(p, media_type="audio/mpeg", filename=f"djai-mix-{job_id[:8]}.mp3",
                            content_disposition_type="attachment" if download else "inline")

    @app.get("/api/jobs/{job_id}/lyric_video.mp4")
    def job_video(job_id: str, request: Request, download: int = 0):
        job = _job_or_404(job_id)
        if job.get("expired"):
            return _gone(job, request)
        p = manager.video_path(job_id)
        if p is None:
            raise HTTPException(409, "There is no lyric video for this mix yet.")
        return FileResponse(p, media_type="video/mp4", filename=f"lyric-video-{job_id[:8]}.mp4",
                            content_disposition_type="attachment" if download else "inline")

    def _gone(job: dict, request: Request):
        msg = (f"The {settings.retention_hours:g} hours have passed and the mix has been deleted. We keep no "
               "backup, so it cannot be restored. A new mix is a new order. Your invoice is kept.")
        if "text/html" in request.headers.get("accept", ""):
            return HTMLResponse(GONE_HTML.format(msg=msg, job_id=job["id"]), status_code=410)
        return JSONResponse({"detail": msg, "expired": True, "expires_at": job.get("expires_at")}, status_code=410)

    @app.get("/download/{token}/video", include_in_schema=False)
    def download_video(token: str, request: Request):
        job = manager.job_for_token(token)
        if job is None:
            raise HTTPException(404, "No video at this link. Check that the link is complete.")
        if job.get("expired"):
            return _gone(job, request)
        p = manager.video_path(job["id"])
        if p is None:
            raise HTTPException(404, "No video at this link. Check that the link is complete.")
        return FileResponse(p, media_type="video/mp4", filename=f"lyric-video-{job['id'][:8]}.mp4",
                            headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer",
                                     "X-Robots-Tag": "noindex"})

    @app.get("/download/{token}", include_in_schema=False)
    def download(token: str, request: Request):
        job = manager.job_for_token(token)
        if job is None:
            raise HTTPException(404, "No mix at this link. Check that the link is complete.")
        if job.get("expired"):
            return _gone(job, request)
        p = manager.mix_path(job["id"])
        if p is None:
            raise HTTPException(404, "No mix at this link. Check that the link is complete.")
        return FileResponse(p, media_type="audio/mpeg", filename=f"mix-{job['id'][:8]}.mp3",
                            headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer",
                                     "X-Robots-Tag": "noindex"})

    def _named_invoice(job_id: str) -> dict:
        _job_or_404(job_id)
        inv = manager.invoices.get(job_id)
        if inv is None:
            raise HTTPException(404, "No invoice for this mix.")
        return inv

    def _invoice_or_404(job_id: str) -> dict:
        """Anyone holding the job link gets this, with no time limit, so no name or email. A named
        copy comes from the admin route until accounts or email can deliver one to the customer."""
        return {k: v for k, v in _named_invoice(job_id).items() if k != "customer"}

    @app.get("/api/jobs/{job_id}/invoice")
    def job_invoice(job_id: str):
        return _invoice_or_404(job_id)

    @app.get("/api/jobs/{job_id}/invoice.html", include_in_schema=False)
    def job_invoice_html(job_id: str):
        return HTMLResponse(render_html(_invoice_or_404(job_id), settings.retention_hours),
                            headers={"Cache-Control": "no-cache"})

    def _admin(request: Request) -> None:
        token = settings.admin_token
        if not token:
            raise HTTPException(404, "Not found.")
        given = request.headers.get("x-admin-token", "")
        if not hmac.compare_digest(given.encode(), token.encode()):
            raise HTTPException(403, "Forbidden.")

    @app.get("/api/admin/jobs/{job_id}", include_in_schema=False)
    def admin_job(job_id: str, request: Request):
        _admin(request)
        return _job_or_404(job_id)

    @app.post("/api/admin/jobs/{job_id}/resend", include_in_schema=False)
    def admin_resend(job_id: str, request: Request):
        _admin(request)
        _job_or_404(job_id)
        try:
            return {"delivery": mail.resend(manager, job_id).get("delivery")}
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from None

    @app.get("/api/admin/reviews", include_in_schema=False)
    def admin_reviews(request: Request):
        _admin(request)
        return {"reviews": manager.reviews()}

    @app.get("/api/admin/jobs/{job_id}/invoice.html", include_in_schema=False)
    def admin_invoice_html(job_id: str, request: Request):
        _admin(request)
        return HTMLResponse(render_html(_named_invoice(job_id), settings.retention_hours),
                            headers={"Cache-Control": "no-store"})

    @app.post("/api/admin/jobs/{job_id}/hold", include_in_schema=False)
    def admin_hold(job_id: str, body: HoldIn, request: Request):
        _admin(request)
        _job_or_404(job_id)
        return {"legal_hold": manager.set_hold(job_id, body.hold, _clean_text(body.note, 500))}

    @app.get("/api/admin/notices", include_in_schema=False)
    def admin_notices(request: Request):
        _admin(request)
        return {"notices": notices.read()}

    @app.get("/api/admin/strikes", include_in_schema=False)
    def admin_strikes(request: Request):
        _admin(request)
        return {"strikes": strikes.active()}

    @app.post("/api/admin/jobs/{job_id}/strike", include_in_schema=False)
    def admin_strike(job_id: str, body: StrikeIn, request: Request):
        _admin(request)
        email = (_named_invoice(job_id).get("customer") or {}).get("email")
        if not email:
            raise HTTPException(409, "This job holds no email to record a strike against.")
        strike = strikes.add(email, manager.clock(), job_id=job_id, notice=_clean_text(body.notice, 40),
                             note=_clean_text(body.note, 500))
        return {"strike": strike, "refused": strikes.refused(email)}

    @app.post("/api/admin/strikes/{strike_id}/remove", include_in_schema=False)
    def admin_strike_remove(strike_id: str, body: StrikeIn, request: Request):
        _admin(request)
        if not strikes.remove(strike_id, manager.clock(), _clean_text(body.note, 500)):
            raise HTTPException(404, "No such strike.")
        return {"removed": strike_id}

    @app.post("/api/admin/jobs/{job_id}/review", include_in_schema=False)
    def admin_review(job_id: str, body: ReviewIn, request: Request):
        _admin(request)
        _job_or_404(job_id)
        try:
            return manager.resolve_review(job_id, approve=body.approve, note=_clean_text(body.note, 500))
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from None

    return app


app = create_app()
