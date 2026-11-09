"""The site's own pages (site-v3, ``node build.mjs --app``) as the app serves them from ``static/site/``.

Every page is a finished file whose only script is inline, allowed by its hash. Two kinds of token are filled in when it is
served, never inside a script (that would change the hash): ``{{SITE_URL}}``, the marketing site (``DJAI_SITE_URL``, else the
production site), and the named values of one page (the expired link's hours and job, a document's title and text).
"""
from __future__ import annotations

import html
import os
import re
from pathlib import Path

from fastapi import HTTPException
from fastapi.responses import HTMLResponse

from .security import _sha256_source, page_csp

SITE = Path(__file__).resolve().parent / "static" / "site"
SITE_TOKEN = "{{SITE_URL}}"


def site_url() -> str:
    """The marketing site the pages link back to: ``DJAI_SITE_URL`` (an origin), else the production site."""
    url = os.environ.get("DJAI_SITE_URL", "").strip().rstrip("/")
    return url if re.fullmatch(r"https?://[A-Za-z0-9.\-]+(:\d+)?", url) else "https://sonobolt.com"


def fill(text: str, values: dict | None = None, raw: dict | None = None) -> str:
    """``{{NAME}}`` replaced by ``values`` (HTML-escaped) or ``raw`` (already HTML); the marketing address always."""
    text = text.replace(SITE_TOKEN, site_url())
    for key, value in (values or {}).items():
        text = text.replace("{{%s}}" % key, html.escape(str(value)))
    for key, value in (raw or {}).items():
        text = text.replace("{{%s}}" % key, value)
    return text


def read(name: str) -> str:
    file = SITE / name / "index.html"
    if not file.is_file():
        raise HTTPException(404, "Not found.")
    return file.read_text(encoding="utf-8")


def csp(page: str) -> str:
    """The policy for a page held as text: its own inline scripts by hash, nothing else runs (as ``security.page_csp``)."""
    hashes = " ".join(_sha256_source(s) for s in re.findall(r"<script>(.*?)</script>", page, flags=re.S)) or "'none'"
    return (f"default-src 'self'; script-src {hashes}; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
            "media-src 'self' blob:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; "
            "form-action 'self'; object-src 'none'")


def site_page(file: Path, status: int = 200, **values) -> HTMLResponse:
    """A built page with its tokens filled in (``values`` are escaped), as a response with its own CSP."""
    if not file.is_file():
        raise HTTPException(404, "Not found.")
    return HTMLResponse(fill(file.read_text(encoding="utf-8"), values), status_code=status,
                        headers={"Cache-Control": "no-store", "Content-Security-Policy": page_csp(file)})
