"""Checks made before a request is read: the client's address, the access-log redaction, the upload gate."""
from __future__ import annotations

import logging
import re

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from .context import AppContext
from .util import event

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


def install_upload_gate(app: FastAPI, ctx: AppContext) -> None:
    """Refuse an oversized, unsized or unaffordable order before its body is read."""
    settings, manager = ctx.settings, ctx.manager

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
            if not ctx.job_limit.allow(client_ip(request, settings.trust_proxy), manager.clock()):
                return JSONResponse({"detail": "Too many orders from this address. Please try again later."},
                                    status_code=429)
        return await call_next(request)
