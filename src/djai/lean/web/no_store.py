"""D8: nothing under a job link, an account or an emailed download link is ever kept by a cache.

The job id and the emailed token are bearer links, and CDNs cache ``.mp3`` by extension, so one ASGI middleware sets
``Cache-Control: private, no-store, no-transform`` and ``CDN-Cache-Control: no-store`` (the header Cloudflare and other
CDNs read first) on every response under ``/api/jobs``, ``/api/me`` and ``/download``: files, JSON, the 201 of an
order, 404 and 410 pages, and ranges. No route sets these itself, so a new route there cannot forget them.
"""
from __future__ import annotations

PREFIXES = ("/api/jobs", "/api/me", "/download")
HEADERS = ((b"cache-control", b"private, no-store, no-transform"), (b"cdn-cache-control", b"no-store"))


class NoStore:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        path = scope.get("path", "")
        if scope["type"] != "http" or not any(path == p or path.startswith(p + "/") for p in PREFIXES):
            return await self.app(scope, receive, send)

        async def send_with_headers(message):
            if message["type"] == "http.response.start":
                own = {name for name, _ in HEADERS}
                message = {**message, "headers": [(k, v) for k, v in message.get("headers", [])
                                                  if k.lower() not in own] + list(HEADERS)}
            await send(message)

        return await self.app(scope, receive, send_with_headers)
