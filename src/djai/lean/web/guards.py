"""Checks made before a request is read: the client's address, the access-log redaction, the upload gate."""
from __future__ import annotations

import hashlib
import hmac
import logging
import re
import threading
from collections import defaultdict, deque
from ipaddress import ip_address

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from . import geo
from .context import AppContext
from .util import event

JSON_BODY_MAX = 64 * 1024          # every request except the upload: forms, JSON, notices are all far smaller
TOKEN_PATH = re.compile(r"/download/[^\s?]+")


class RedactDownloadTokens(logging.Filter):
    """The access log prints each request's path, and the path of an emailed link is its secret."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple):
            record.args = tuple(TOKEN_PATH.sub("/download/[redacted]", a) if isinstance(a, str) else a
                                for a in record.args)
        return True


def redact_access_log() -> None:
    access_log = logging.getLogger("uvicorn.access")
    if not any(isinstance(f, RedactDownloadTokens) for f in access_log.filters):
        access_log.addFilter(RedactDownloadTokens())


def client_ip(request: Request, trust_proxy: bool) -> str:
    if trust_proxy:
        fwd = request.headers.get("x-forwarded-for", "")
        parts = [p.strip() for p in fwd.split(",") if p.strip()]
        if parts:
            return parts[-1]          # the address our own proxy saw
    return request.client.host if request.client else "unknown"


def real_client_ip(request: Request, settings) -> str:
    """The visitor's own address, for the IP hash, rate limits and order records. Behind Cloudflare
    (``DJAI_BEHIND_CLOUDFLARE=1``) that is ``CF-Connecting-IP``, but only when the connecting address is one of
    Cloudflare's published ranges (``geo.cloudflare_networks``): from anywhere else the header is typed by the
    client and never believed. Not for ``geo.origin``, which needs the connecting address itself."""
    peer = client_ip(request, settings.trust_proxy)
    if settings.behind_cloudflare:
        try:
            if any(ip_address(peer) in n for n in geo.cloudflare_networks()):
                return str(ip_address(request.headers.get("cf-connecting-ip", "").strip()))
        except ValueError:          # the peer or the header is no address: the connecting one stays
            pass
    return peer


def tokens_equal(given: str, expected: str) -> bool:
    """Constant-time token compare. Both sides are hashed first, so the length of the secret does not leak either."""
    return hmac.compare_digest(hashlib.sha256(given.encode()).digest(), hashlib.sha256(expected.encode()).digest())


class FailureLockout:
    """``limit`` failures from one client within ``window_s`` lock that client out for ``lockout_s``; a success
    clears its count. ``locked`` answers with the seconds left. In memory, so a restart forgets (as ``RateLimit``).
    ponytail: one process serves the app; a second would need shared state."""

    def __init__(self, limit: int = 5, window_s: float = 900.0, lockout_s: float = 900.0):
        self.limit, self.window_s, self.lockout_s = limit, window_s, lockout_s
        self._fails: dict[str, deque] = defaultdict(deque)
        self._until: dict[str, float] = {}
        self._lock = threading.Lock()

    def locked(self, client: str, now: float) -> float:
        with self._lock:
            until = self._until.get(client, 0.0)
            if until <= now:
                self._until.pop(client, None)
                return 0.0
            return until - now

    def fail(self, client: str, now: float) -> bool:
        """Count one failure; True when this one locks the client."""
        with self._lock:
            for key in list(self._fails):          # idle clients go, so the table stays bounded
                q = self._fails[key]
                while q and q[0] <= now - self.window_s:
                    q.popleft()
                if not q:
                    del self._fails[key]
            for key in [k for k, u in self._until.items() if u <= now]:
                del self._until[key]
            q = self._fails[client]
            q.append(now)
            if len(q) < self.limit:
                return False
            del self._fails[client]
            self._until[client] = now + self.lockout_s
            return True

    def succeed(self, client: str) -> None:
        with self._lock:
            self._fails.pop(client, None)


def install_upload_gate(app: FastAPI, ctx: AppContext) -> None:
    """Refuse an oversized, unsized or unaffordable order before its body is read, and any other request body
    over ``JSON_BODY_MAX`` (the audit's 20 MB ``titles`` cost 14 s of CPU and 221 MB)."""
    settings, manager = ctx.settings, ctx.manager

    @app.middleware("http")
    async def limit_body(request: Request, call_next):
        upload = request.method == "POST" and request.url.path == "/api/jobs"
        if request.method not in ("GET", "HEAD", "OPTIONS"):
            if "transfer-encoding" in request.headers:
                # a chunked body has no length to check first, and with a Content-Length beside it (RFC 9112:
                # chunked wins) the length is a lie that let 170 KB past the check below
                return JSONResponse({"detail": "Request length required."}, status_code=411)
            cl = request.headers.get("content-length", "")
            if not upload and cl.isdigit() and int(cl) > JSON_BODY_MAX:
                return JSONResponse({"detail": "Request too large."}, status_code=413)
        if upload:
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
            if ctx.accounts is not None and ctx.accounts.account_for(request) is None:          # A1
                return JSONResponse({"detail": "Please sign in to order."}, status_code=401)
            if not ctx.job_limit.allow(real_client_ip(request, settings), manager.clock()):
                return JSONResponse({"detail": "Too many orders from this address. Please try again later."},
                                    status_code=429)
        return await call_next(request)
