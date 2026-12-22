"""Who may open the app at all (DJAI-473): one middleware in front of every page, API route, upload, download and file.

``DJAI_ALLOWED_COUNTRIES`` (two-letter codes, comma-separated; ``AE`` is the UAE) switches it on; empty is off. The
country comes from ``geo.origin``, the same source as the order's country check, so there is one lookup and one rule
about what is believed. An unknown country is refused. Each refusal is one ``country_blocked`` log line with its reason
(never the path, which can be a download link, nor the address).

Only ``EXEMPT_PATHS`` stay open: calls made by other machines, not by visitors.
"""
from __future__ import annotations

import base64
import logging
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse

from . import geo
from .guards import client_ip
from .security import BASE_HEADERS
from .settings import Settings
from .util import event

# The payment provider's signed webhook and the health checks. Exact paths: nothing under or beside them is open.
EXEMPT_PATHS = frozenset({"/api/stripe/webhook", "/health", "/api/health"})
BLOCKED_DETAIL = "Available in the UAE only. متاح في دولة الإمارات العربية المتحدة فقط."
BLOCKED_PAGE = Path(__file__).with_name("static") / "blocked.html"
FONT = Path(__file__).with_name("static") / "site" / "assets" / "fonts" / "host-grotesk.woff2"
# The page carries its own font and style and asks the server for nothing else (every other file is refused too).
BLOCKED_HEADERS = {**BASE_HEADERS, "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
                   "Cache-Control": "private, no-store",
                   "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; font-src data:; "
                                              "img-src data:; frame-ancestors 'none'; base-uri 'none'; "
                                              "form-action 'none'"}

log = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def blocked_html() -> str:
    """The blocked page with the site's font inside it."""
    font = base64.b64encode(FONT.read_bytes()).decode("ascii")
    return BLOCKED_PAGE.read_text(encoding="utf-8").replace("{{FONT}}", font)


def refusal(request: Request, settings: Settings) -> str | None:
    """Why this request's country is refused, or None when it is allowed."""
    peer = client_ip(request, settings.trust_proxy)          # geo.origin needs the connecting address itself
    cf_country = request.headers.get("cf-ipcountry")
    reason = "unknown_country"
    for allowed in settings.allowed_countries:
        try:
            country, _source = geo.origin(peer, cf_country, settings, allowed)
        except (OSError, ValueError):          # the country table is missing or unreadable
            return "lookup_failed"
        if country == allowed:
            return None
        if country is not None:
            reason = "other_country"
    return reason


def blocked_response(path: str):
    if path == "/api" or path.startswith("/api/"):
        return JSONResponse({"detail": BLOCKED_DETAIL}, status_code=403, headers=BLOCKED_HEADERS)
    return HTMLResponse(blocked_html(), status_code=403, headers=BLOCKED_HEADERS)


def install(app: FastAPI, settings: Settings) -> None:
    """Call after ``security.install``: the last added runs first, so a refusal reads no body and sets no cookie."""
    if not settings.allowed_countries:
        if settings.production:
            log.warning("DJAI_ALLOWED_COUNTRIES is not set: the app is open to visitors from every country.")
        return
    blocked_html()          # a missing page or font stops the start, not the first refused visitor
    if settings.geoip_db:          # read the table now rather than inside the first request
        for allowed in settings.allowed_countries:
            try:
                geo.in_country("0.0.0.0", settings.geoip_db, allowed)
            except (OSError, ValueError) as exc:
                log.error("The country table cannot be read (%s): visitors it would decide are refused.",
                          type(exc).__name__)

    @app.middleware("http")
    async def country_gate(request: Request, call_next):
        path = request.scope["path"]          # the path the router matches
        if path not in EXEMPT_PATHS and (reason := refusal(request, settings)):
            event("country_blocked", reason=reason, method=request.method)
            return blocked_response(path)
        return await call_next(request)
