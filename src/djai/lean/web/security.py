"""Browser-facing protections, now that a session cookie exists (accounts.py): CSRF, security headers, safe
redirects.

* CSRF: a double-submit token. ``__Host-sb_csrf`` is a random host-only cookie the page can read (not
  HttpOnly); every protected POST must echo it in the ``X-CSRF-Token`` header, compared in constant time.
  Protected: every ``/api/auth/`` and ``/api/account/`` POST (sign-in CSRF too), and every other ``/api/``
  POST that carries the session cookie, since only that one has ambient authority. A request with no session
  cookie acts on nothing of anyone's account.
  Admin routes use their own header token, never a cookie. An ``Origin`` (or, without it, ``Referer``) from
  another site is refused as well; a client that sends neither still needs the token.
* Headers on every response: ``nosniff``, ``Referrer-Policy``, ``Permissions-Policy`` (nothing asked: Privacy 11,
  CODE-CHANGES M9), clickjacking off (``frame-ancestors 'none'`` and ``X-Frame-Options``), HSTS over HTTPS, and a
  Content-Security-Policy unless the route set its own. The two pages with script allow only their own inline
  script by its SHA-256 (``page_csp``); nothing else runs script.
* ``safe_next``: where the page goes after sign-in, from a fixed list of local paths only.
"""
from __future__ import annotations

import base64
import logging
import hashlib
import hmac
import re
import secrets
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlparse

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

CSRF_COOKIE = "__Host-sb_csrf"
CSRF_HEADER = "x-csrf-token"
SESSION_COOKIE = "__Host-sb_session"          # host-only, Secure, Path=/: a sibling host cannot set it
ALWAYS_PROTECTED = ("/api/auth/", "/api/account/")
MAX_FORM_BYTES = 16 * 1024          # account requests carry a few short fields; no unsized body is read
NEXT_PATHS = ("/", "/account", "/account/delete")
PRINT_HANDLER = "window.print()"          # the invoice's print button (invoices.render_html)
BASE_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "X-Frame-Options": "DENY",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=(), usb=()",
}


def _sha256_source(text: str) -> str:
    return "'sha256-" + base64.b64encode(hashlib.sha256(text.encode("utf-8")).digest()).decode() + "'"


# Pages without script of their own: the invoice's one print handler is allowed by its hash, nothing else.
DEFAULT_CSP = ("default-src 'none'; style-src 'unsafe-inline'; font-src 'self'; img-src 'self' data:; "
               f"script-src 'unsafe-hashes' {_sha256_source(PRINT_HANDLER)}; "
               "frame-ancestors 'none'; base-uri 'none'; form-action 'self'")


@lru_cache(maxsize=8)
def _page_csp(path: str, mtime: float) -> str:
    scripts = re.findall(r"<script>(.*?)</script>", Path(path).read_text(encoding="utf-8"), flags=re.S)
    hashes = " ".join(_sha256_source(s) for s in scripts) or "'none'"
    return (f"default-src 'self'; script-src {hashes}; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
            "media-src 'self' blob:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; "
            "form-action 'self'; object-src 'none'")


def page_csp(path: Path) -> str:
    """The policy for a static page: its own inline scripts, by hash (an edit to the page changes the hash)."""
    return _page_csp(str(path), path.stat().st_mtime)


def safe_next(raw: str | None) -> str:
    """An allowlisted local path, else "/": never another host, scheme or ``//`` path."""
    return raw if raw in NEXT_PATHS else "/"


def new_csrf_token() -> str:
    return secrets.token_urlsafe(32)


def set_csrf_cookie(response, token: str) -> None:
    response.set_cookie(CSRF_COOKIE, token, max_age=30 * 86400, path="/", secure=True, httponly=False,
                        samesite="lax")


def _trusted_origins(request: Request, settings) -> set[str]:
    host = request.headers.get("host", "")
    out = ({f"https://{host}"} | (set() if settings.production else {f"http://{host}"})) if host else set()
    if settings.public_url:
        u = urlparse(settings.public_url)
        out.add(f"{u.scheme}://{u.netloc}")
    return out | set(settings.allowed_origins)


def foreign_origin(request: Request, settings) -> bool:
    """True when the browser says the request comes from another site."""
    origin = request.headers.get("origin")
    if origin is None and (ref := request.headers.get("referer")):
        u = urlparse(ref)
        origin = f"{u.scheme}://{u.netloc}"
    return origin is not None and origin not in _trusted_origins(request, settings)


def needs_csrf(request: Request) -> bool:
    path = request.url.path
    if request.method != "POST" or not path.startswith("/api/") or path.startswith("/api/admin/"):
        return False
    return path.startswith(ALWAYS_PROTECTED) or SESSION_COOKIE in request.cookies


def csrf_ok(request: Request) -> bool:
    cookie, header = request.cookies.get(CSRF_COOKIE, ""), request.headers.get(CSRF_HEADER, "")
    return bool(cookie) and hmac.compare_digest(cookie.encode(), header.encode())


def install(app: FastAPI, settings) -> None:
    """Registered last, so it runs first: a refused request reads no body."""

    @app.middleware("http")
    async def protect(request: Request, call_next):
        length = request.headers.get("content-length", "")
        if needs_csrf(request) and (foreign_origin(request, settings) or not csrf_ok(request)):
            response = JSONResponse({"detail": "This request could not be verified. Please reload the page and "
                                               "try again."}, status_code=403)
        elif request.method == "POST" and request.url.path.startswith(ALWAYS_PROTECTED) and not (
                length.isdigit() and int(length) <= MAX_FORM_BYTES):          # a sign-in form is small
            response = JSONResponse({"detail": "Request too large."}, status_code=413)
        else:
            try:
                response = await call_next(request)
            except Exception as exc:          # noqa: BLE001 - logged by type; the body names nothing
                logging.getLogger(__name__).error("unhandled %s on %s", type(exc).__name__, request.url.path)
                response = JSONResponse({"detail": "Something went wrong on our side. Please try again."},
                                        status_code=500)
        for k, v in BASE_HEADERS.items():
            response.headers.setdefault(k, v)
        response.headers.setdefault("Content-Security-Policy", DEFAULT_CSP)
        proto = request.headers.get("x-forwarded-proto", "") if settings.trust_proxy else ""
        if request.url.scheme == "https" or proto == "https":
            response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        if CSRF_COOKIE not in request.cookies and request.method == "GET":
            set_csrf_cookie(response, new_csrf_token())          # any page view gives the page its token
        return response
