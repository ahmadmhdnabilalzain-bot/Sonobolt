"""Customer web app for the lean DJ-mix engine.

Run: ``uvicorn djai.lean.web.app:app --host 0.0.0.0 --port 8000``

Endpoints
* ``GET  /``                      the single-page UI (static/index.html)
* ``GET  /api/config``            upload limits, allowed extensions
* ``POST /api/parse``             preview what a request text means ({text, titles})
* ``POST /api/jobs/{id}/withdraw`` stop the order until delivery; the invoice goes void (Terms 10.10)
* ``POST /api/quote``             mix-length estimate + price from the songs' lengths ({song_seconds});
                                  the answer is {estimate, quote} (docs/LENGTH-ESTIMATE.md, "API");
* ``POST /api/jobs``              multipart ``files`` (repeat; audio files or zips, see zipsafe.py),
                                  ``version`` (clean|explicit, required), ``rights``, ``age``, ``terms``, ``request``, optional ``quote_total`` (the maximum
                                  price the customer was shown; a different one -> 409) -> job id; the server reads the
                                  songs' lengths itself, estimates the mix, holds exactly that price (``quote``);
                                  400 without all ticks, one evidence record per job (DJAI-106);
                                  403 for a repeat infringer's email (COPYRIGHT.md 8). Header ``Idempotency-Key``
                                  (16-128 chars, optional): a retry with the same key returns the first order.
                                  With Stripe keys set (payments.py) the job waits as ``awaiting_payment`` and the
                                  answer carries ``checkout_url``; nothing is processed before the hold is confirmed
* ``POST /api/jobs/{id}/pay``     the checkout URL of an unpaid order (its account only)
* ``POST /api/stripe/webhook``    Stripe's signed events (signature, event-id dedupe, payments.py)
* ``GET  /api/jobs/{id}``         the customer's view (``views.public_job``): state (uploading, composing, ready,
                                  held, failed), percent, tracks (title, bpm, camelot, key, energy), plain notes,
                                  expiry, invoice. Nothing about how the mix is made; never the name or email
* ``GET  /api/me/mixes``          the signed-in customer's jobs, same view; 401 when not signed in (accounts.py)
* ``/account``, ``/account/delete``, ``/api/auth/*``, ``/api/account/*``   sign-up, sign-in by an emailed code,
                                  re-acceptance and deletion (routes/auth.py, accounts.py). ``POST /api/jobs``
                                  needs a signed-in account; every signed-in POST needs the CSRF token (security.py)
* ``GET  /download/{token}``      the emailed link (Range, attachment); expires with the mix (mail.py)
* ``GET  /api/jobs/{id}/mix.mp3`` the finished mix (supports Range); 410 after the retention period
* ``GET  /api/jobs/{id}/invoice`` invoice JSON; ``/invoice.html`` printable page (kept after expiry), both
                                  without name and email. Issued with the quote; finalized for the
                                  delivered length (DJAI-067)
* ``GET  /terms`` ``/privacy`` ``/copyright``   the documents in ``docs/legal`` (``DJAI_LEGAL_DIR``)
* ``POST /copyright``             a takedown notice, recorded in ``DATA_DIR/notices.jsonl``
* ``GET  /health`` (also ``/api/health``)   ``{"ok"}`` only; 503 when the worker is not running, the data dir is not
                                  writable, ffmpeg is missing or a running job has gone silent

With ``DJAI_ALLOWED_COUNTRIES`` set, every route above but the Stripe webhook and the health checks answers 403 to a
visitor from anywhere else (``country_gate.py``).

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

import os
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from . import alerts, avscan, background, compliance, country_gate, mail, notices, payments, security
from .accounts import Accounts, review_problems
from .context import AppContext
from .guards import install_upload_gate, redact_access_log
from .jobs import JobManager, Settings
from .no_store import NoStore
from .routes import admin, auth, mixes, orders, public
from .routes import payments as payment_routes
from .settings import MAX_JOB_AGE_LIMIT_H, MAX_LIFE_H, MAX_RETENTION_H

# Orders a day from everyone together. Fairness is per account and per address (routes/orders.py, guards.py); this
# is only a safety net against a flood, and reaching it logs an ALERT for the operator (compliance.RateLimit).
ORDERS_SAFETY_NET = 2000
# Quote and parse answers are cheap but unauthenticated, and the page asks for them as it goes (every song change, every
# Confirm step): a generous limit per address. No overall limit (as accounts.opens_per_ip): a shared counter would let
# a few clients lock everyone out.
READS_PER_HOUR = 600


ADMIN_TOKEN_MIN = 32
# DJAI-272: a malformed request is told only that; FastAPI's default 422 lists field names, the validator's own error
# types and a link to its documentation, which describe the API to whoever probes it.
INVALID_REQUEST = "That request could not be read. Please reload the page and try again."


def openapi_url(settings: Settings) -> str | None:
    """DJAI-272: no published description of the API. ``/openapi.json`` would list every route and schema; it is
    served only when a developer asks for it (``DJAI_OPENAPI=1``) and never in production."""
    return "/openapi.json" if settings.openapi and not settings.production else None


def refuse_unready_production(settings: Settings) -> None:
    """B10: a production start (``DJAI_PRODUCTION=1``) needs the owner's facts and working email (without it every
    job fails at ``mail_hold_hours``). Nothing is filled in for him. It also needs a strong admin token, the proxy
    header trusted, an https public URL and the clamd that scans every upload for malware (``avscan.py``). The job age
    limit may not exceed 24 hours, the limit plus the mail hold 48, the retention 24, and the operator alert address
    (``DJAI_ALERT_EMAIL``, ``alerts.py``) may not be empty. A fixed App Review code (``DJAI_REVIEW_CODE``) needs a
    closing date at most 30 days ahead (``accounts.review_problems``)."""
    if not settings.production:
        return
    if os.environ.get("DJAI_DEV_AUTH") == "1":          # no development sign-in may ever reach production
        raise RuntimeError("DJAI_PRODUCTION=1 with DJAI_DEV_AUTH=1: remove DJAI_DEV_AUTH. Only an account signed in "
                           "with an emailed code may order.")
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
    if settings.max_job_age_hours > MAX_JOB_AGE_LIMIT_H:          # the owner's rule: no order takes longer than 24 hours
        missing.append(f"DJAI_MAX_JOB_AGE_HOURS of at most {MAX_JOB_AGE_LIMIT_H} (is {settings.max_job_age_hours:g}): "
                       "an order not finished in 24 hours fails")
    if settings.max_job_age_hours + settings.mail_hold_hours > MAX_LIFE_H:          # a mix lives 48 h at most from the order
        missing.append(f"DJAI_MAX_JOB_AGE_HOURS ({settings.max_job_age_hours:g}) + DJAI_MAIL_HOLD_HOURS "
                       f"({settings.mail_hold_hours:g}) of at most {MAX_LIFE_H} (a mix and its songs live 48 hours at most)")
    if settings.retention_hours > MAX_RETENTION_H:
        missing.append(f"DJAI_RETENTION_HOURS of at most {MAX_RETENTION_H} (is {settings.retention_hours:g}): the download "
                       "link, and a mix held for review, last 24 hours at most")
    if "@" not in settings.alert_email:          # unset means the owner's inbox; only an explicit empty value gets here
        missing.append("DJAI_ALERT_EMAIL (the address that is told when a job fails, is late or a payment cannot be taken)")
    missing += payments.key_problems(settings) + payments.hold_window_problems(settings)          # no test key; a hold must outlast its job
    missing += avscan.config_problems()          # every upload is scanned for malware by clamd, or none is accepted
    missing += review_problems(time.time())          # a fixed sign-in code only inside a dated review window
    if missing:
        raise RuntimeError("DJAI_PRODUCTION=1, but these are not set: " + ", ".join(missing))


def create_app(settings: Settings | None = None, engine=None, clock=None, gateway=None) -> FastAPI:
    """``gateway``: the Stripe client (tests pass a fake); by default built from ``DJAI_STRIPE_SECRET_KEY``."""
    settings = settings or Settings()
    refuse_unready_production(settings)
    avscan.scanner()          # development without DJAI_CLAMD: logs once that nothing is scanned
    if problems := payments.key_problems(settings):          # a key without its webhook secret (or the reverse) is never run
        raise RuntimeError("Stripe is half set up: " + ", ".join(problems))
    manager = JobManager(settings, engine, clock=clock)
    alerts.of(manager)          # the deletion log's ALERT conditions are emailed from here on
    tickers = [background.Ticker("alerts", settings.alert_interval_s, lambda: alerts.tick(manager)),
               background.Ticker("notices", settings.alert_interval_s, lambda: notices.tick(manager))]          # apart: a slow receipt never delays an alert
    if settings.stripe_secret_key:
        manager.payments = payments.Payments(settings, manager, gateway or payments.StripeGateway(settings.stripe_secret_key))
    redact_access_log()

    @asynccontextmanager
    async def lifespan(_app):
        manager.start()
        accounts.start()
        for ticker in tickers:
            ticker.start()
        try:
            yield
        finally:
            for ticker in tickers:
                ticker.stop()
            accounts.stop()
            manager.stop()

    app = FastAPI(title="Sonobolt", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=openapi_url(settings))

    @app.exception_handler(RequestValidationError)
    async def invalid_request(_request: Request, _exc: RequestValidationError):
        return JSONResponse({"detail": INVALID_REQUEST}, status_code=422)

    app.state.manager = manager
    app.state.settings = settings
    accounts = Accounts(manager.data, settings, manager.clock, lambda doc, lang: public.served_doc(settings, doc, lang))
    app.state.accounts = accounts
    strikes = compliance.Strikes(manager.data)
    ctx = AppContext(settings, manager, notices=compliance.JsonLog(manager.data / "notices.jsonl"), strikes=strikes,
                     notice_limit=compliance.RateLimit(), job_limit=compliance.RateLimit(per_client=settings.jobs_per_hour,
                                                                    overall=ORDERS_SAFETY_NET),
                     read_limit=compliance.RateLimit(per_client=READS_PER_HOUR, overall=10 ** 9),
                     blocklist=compliance.JsonLog(manager.data / "blocklist.jsonl"), accounts=accounts)
    manager.record_logs = [ctx.notices, strikes.log, ctx.blocklist]          # Privacy 4: 6 years from the notice

    install_upload_gate(app, ctx)
    if settings.allowed_origins:          # the website is on another host and uploads straight here (DJAI-098)
        app.add_middleware(CORSMiddleware, allow_origins=settings.allowed_origins, allow_methods=["GET", "POST"],
                           allow_headers=["Content-Type", "Range", "Idempotency-Key"], expose_headers=["Content-Range", "Accept-Ranges"])
    for group in (public, auth, orders, payment_routes, mixes, admin):
        app.include_router(group.router(ctx))
    security.install(app, settings)          # CSRF before any body is read
    country_gate.install(app, settings)          # DJAI-473: added after it, so it answers first
    app.add_middleware(NoStore)          # D8, outermost: covers the 403/413/500 the security layer and upload gate build too
    return app


app = create_app()
