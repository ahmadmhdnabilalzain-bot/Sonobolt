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
* ``GET  /api/jobs/{id}``         the customer's view (``views.public_job``): state (uploading, composing, ready,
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
* ``GET  /health`` (also ``/api/health``)   ``{"ok"}`` only; 503 when the worker is not running, the data dir is not
                                  writable, ffmpeg is missing or a running job has gone silent

Status ``review``: the engine's ears rejected the mix (or could not check it), so it
is held for an internal review instead of delivered (``jobs.Settings.hold_rejected``).
``job["quality"]`` is the client-facing quality summary. Internal (only when
``DJAI_ADMIN_TOKEN`` is set; header ``X-Admin-Token``):

* ``GET  /api/admin/jobs/{id}``           the whole job: status, stages, log, critic summary, delivery
* ``POST /api/admin/jobs/{id}/resend``    a new download link by email and a fresh period
* ``GET  /api/admin/health``             the checks, the queue depth, disk and mail
* ``GET  /api/admin/reviews``            held mixes with the critic's score/verdict/findings
* ``POST /api/admin/jobs/{id}/review``   ``{"approve": true|false, "note": ""}``
* ``GET  /api/admin/jobs/{id}/invoice.html``   the invoice with the name and email
* ``POST /api/admin/jobs/{id}/hold``     ``{"hold": true|false, "note": ""}``: legal hold (Terms 9.7)
* ``GET  /api/admin/notices``            takedown notices
* ``GET  /api/admin/strikes``            strikes in force
* ``POST /api/admin/jobs/{id}/strike``   ``{"notice": "", "note": ""}``: an upheld notice against the job's email
* ``POST /api/admin/strikes/{id}/remove`` ``{"note": ""}``: counter-notice stands, or notice withdrawn or wrong
* ``POST /api/admin/jobs/{id}/takedown`` ``{"notice": "", "note": "", "files": []}``: B8, stop the job, delete
  its audio and mix, end its link, block its files' SHA-256 (``DATA_DIR/blocklist.jsonl``, refused at upload)
"""
from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import compliance, mail
from .context import AppContext
from .guards import install_upload_gate, redact_access_log
from .jobs import JobManager, Settings
from .routes import admin, mixes, orders, public


ADMIN_TOKEN_MIN = 32


def refuse_unready_production(settings: Settings) -> None:
    """B10: a production start (``DJAI_PRODUCTION=1``) needs the owner's facts and working email (without it every
    job fails at ``mail_hold_hours``). Nothing is filled in for him. It also needs a strong admin token, the proxy
    header trusted and an https public URL."""
    if not settings.production:
        return
    missing = settings.owner_values_missing()
    if not settings.behind_cloudflare and not (settings.geoip_db and Path(settings.geoip_db).is_file()):
        missing.append("DJAI_BEHIND_CLOUDFLARE=1 or DJAI_GEOIP_DB (an existing file), for the country check (B5)")
    if settings.mail_dryrun or not mail.configured(settings):
        missing.append("DJAI_SMTP_HOST, DJAI_MAIL_FROM, DJAI_MAIL_REPLY_TO and DJAI_PUBLIC_URL (no DJAI_MAIL_DRYRUN)")
    if len(settings.admin_token) < ADMIN_TOKEN_MIN:          # unset fails too: production needs the admin routes
        missing.append(f"DJAI_ADMIN_TOKEN of at least {ADMIN_TOKEN_MIN} characters (it guards names, emails and takedowns)")
    if not settings.trust_proxy:
        missing.append("DJAI_TRUST_PROXY=1 (behind Caddy every visitor is the proxy's address: one rate-limit bucket, "
                       "every country check fails)")
    if not settings.public_url.startswith("https://"):
        missing.append("DJAI_PUBLIC_URL starting with https:// (emailed links and downloads)")
    if missing:
        raise RuntimeError("DJAI_PRODUCTION=1, but these are not set: " + ", ".join(missing))


def create_app(settings: Settings | None = None, engine=None, clock=None) -> FastAPI:
    settings = settings or Settings()
    refuse_unready_production(settings)
    manager = JobManager(settings, engine, clock=clock)
    redact_access_log()

    @asynccontextmanager
    async def lifespan(_app):
        manager.start()
        try:
            yield
        finally:
            manager.stop()

    app = FastAPI(title="Sonobolt", lifespan=lifespan, docs_url=None, redoc_url=None)
    app.state.manager = manager
    app.state.settings = settings
    strikes = compliance.Strikes(manager.data)
    ctx = AppContext(settings, manager, notices=compliance.JsonLog(manager.data / "notices.jsonl"), strikes=strikes,
                     notice_limit=compliance.RateLimit(), job_limit=compliance.RateLimit(per_client=settings.jobs_per_hour),
                     blocklist=compliance.JsonLog(manager.data / "blocklist.jsonl"))
    manager.record_logs = [ctx.notices, strikes.log, ctx.blocklist]          # Privacy 4: 6 years from the notice

    install_upload_gate(app, ctx)
    if settings.allowed_origins:          # the website is on another host and uploads straight here (DJAI-098)
        app.add_middleware(CORSMiddleware, allow_origins=settings.allowed_origins, allow_methods=["GET", "POST"],
                           allow_headers=["Content-Type", "Range"], expose_headers=["Content-Range", "Accept-Ranges"])
    for group in (public, orders, mixes, admin):
        app.include_router(group.router(ctx))
    return app


app = create_app()
