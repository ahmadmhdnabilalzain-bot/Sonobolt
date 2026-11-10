"""Pages and answers that need no job: the page itself, legal documents, takedown notices, health, config, quote."""
from __future__ import annotations

import html
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from pydantic import BaseModel, Field

from .. import compliance, health, invoices, pricing, statements
from ..accounts import ip_key
from ..context import AppContext, page, quote_for
from ..guards import real_client_ip
from ..sitepage import SITE, site_page
from ..invoices import iso
from ..util import ALLOWED_EXTENSIONS, display_title
from ..request_parse import parse_request
from ..statements import AGE_STATEMENT, TERMS_STATEMENT, delivery_statement

STATIC = Path(__file__).resolve().parent.parent / "static"
SITE_PAGES = ("create", "sign-in", "sign-up", "my-mixes", "account")          # the site's own pages (sitepage.py)
MEDIA = {".woff2": "font/woff2", ".svg": "image/svg+xml", ".png": "image/png", ".webmanifest": "application/manifest+json", ".js": "text/javascript"}          # .js: the world modules (assets/w/)


class ParseIn(BaseModel):
    # the route reads the first 2000 characters of text and 200 titles; these are the limits it refuses beyond
    # (``guards.JSON_BODY_MAX`` already caps the whole body)
    text: str = Field("", max_length=10_000)
    titles: list[Annotated[str, Field(max_length=512)]] = Field([], max_length=500)


class QuoteIn(BaseModel):
    """The songs the customer chose: each one's length in seconds, as the browser reads it (a preview only; an order
    is priced from the lengths the server reads itself)."""
    preset: str = "dj"
    clean: bool = False
    song_seconds: list[Annotated[float, Field(gt=0, lt=3600)]] = Field([], max_length=500)


def public_config(ctx: AppContext) -> dict:
    settings = ctx.settings
    shown = {p: statements.shown(settings.retention_hours, settings.service_area, p) for p in pricing.PRESETS}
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
                        "billing": "delivered length (the quote, the estimate plus 10%, is the maximum)"},
            "length_estimate": {"dj_seconds_per_song": pricing.DJ_SECONDS_PER_SONG,
                                "dj_fixed_seconds": pricing.DJ_FIXED_SECONDS, "full_band": pricing.FULL_BAND,
                                "hold_margin_percent": pricing.HOLD_MARGIN_PERCENT},
            "retention_hours": settings.retention_hours,
            "rights_statement": shown["dj"]["rights"]["en"], "age_statement": AGE_STATEMENT,
            "terms_statement": TERMS_STATEMENT, "delivery_statement": delivery_statement(settings.retention_hours),
            # B6: the page renders the ticks for the chosen Service from here and sends that hash back
            "statements": shown, "statements_sha256": {p: statements.sha256(s) for p, s in shown.items()},
            "payment": "unpaid (payment integration pending)",
            "operator": invoices.operator(settings),          # B3: the identity block in the page's footer
            "analytics": settings.analytics}


def legal_fill(settings) -> dict:
    """B10: the owner's values in the documents' placeholders (CHECKLIST.md section 1)."""
    return {"[HOSTING PROVIDER]": settings.hosting_provider, "[SERVER COUNTRY]": settings.server_country,
            "[EMAIL PROVIDER]": settings.email_provider, "[EMAIL PROVIDER COUNTRY]": settings.email_provider_country}


def served_doc(settings, doc: str, lang: str) -> str:
    """The text of the document ``/terms`` or ``/privacy`` serves in that language, as written (with the owner's values in),
    not the page around it: its hash goes in the sign-up record, and stays the same whatever the page looks like."""
    return compliance.legal_text(settings.legal_dir, doc, fill=legal_fill(settings), lang=lang)[0] or ""


def router(ctx: AppContext) -> APIRouter:
    settings, manager = ctx.settings, ctx.manager
    r = APIRouter()
    readiness = health.Readiness(manager, settings)

    @r.get("/", include_in_schema=False)
    def index():
        """The app host's front door is the Create page. A redirect keeps the URL's fragment, so Stripe's return to
        ``/#job=…`` lands on ``/create/#job=…``."""
        return RedirectResponse("/create/", status_code=307)

    @r.get("/account/delete", include_in_schema=False)          # the public deletion page that Google Play asks for
    def account_delete_page():
        return site_page(SITE / "account" / "index.html")

    for lang in ("", "ar/"):
        for name in SITE_PAGES:
            def serve(file=SITE / lang / name / "index.html"):
                return site_page(file)
            for url in (f"/{lang}{name}", f"/{lang}{name}/"):
                r.add_api_route(url, serve, methods=["GET"], include_in_schema=False)

    @r.get("/assets/{name:path}", include_in_schema=False)
    def site_asset(name: str):
        root = (SITE / "assets").resolve()
        file = (root / name).resolve()
        if not file.is_file() or not file.is_relative_to(root):
            raise HTTPException(404, "Not found.")
        return FileResponse(file, media_type=MEDIA.get(file.suffix), headers={"Cache-Control": "public, max-age=3600"})

    fill = legal_fill(settings)

    @r.get("/terms", include_in_schema=False)
    def terms_page(lang: str = "en"):
        return page(*compliance.legal_page(settings.legal_dir, "terms", fill=fill, lang=lang))

    @r.get("/privacy", include_in_schema=False)
    def privacy_page(lang: str = "en"):
        return page(*compliance.legal_page(settings.legal_dir, "privacy", fill=fill, lang=lang))

    @r.get("/copyright", include_in_schema=False)
    def copyright_page(lang: str = "en"):
        return page(compliance.legal_page(settings.legal_dir, "copyright", compliance.NOTICE_FORMS, fill=fill,
                                          lang=lang)[0])

    @r.post("/copyright", include_in_schema=False)
    async def copyright_notice(http: Request):
        def answer(heading: str, text: str, status: int) -> HTMLResponse:
            return page(compliance.page(heading, f"<h1>{heading}</h1><p>{html.escape(text)}</p>"), status)

        if not ctx.notice_limit.allow(real_client_ip(http, settings), manager.clock()):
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
        ctx.notices.append(record)
        return answer("Notice received", f"Your reference is {record['id']}. Keep it: this page is your "
                                         "receipt. A person will review your notice.", 201)

    @r.get("/health")
    @r.get("/api/health")
    def health_check():
        ok = readiness.check()["ok"]
        return JSONResponse({"ok": ok}, status_code=200 if ok else 503)

    @r.get("/api/config")
    def config():
        return public_config(ctx)

    def within_read_limit(http: Request) -> None:
        if not ctx.read_limit.allow(ip_key(real_client_ip(http, settings)), manager.clock()):
            raise HTTPException(429, "Too many requests. Please wait a moment and try again.")

    @r.post("/api/quote")
    def quote(body: QuoteIn, http: Request):
        within_read_limit(http)
        if len(body.song_seconds) < ctx.settings.min_files:
            raise HTTPException(400, f"Add at least {ctx.settings.min_files} songs; a mix blends songs together.")
        return quote_for(ctx, body.preset, body.song_seconds, body.clean)

    @r.post("/api/parse")
    def parse(body: ParseIn, http: Request):
        within_read_limit(http)
        titles = {f"{i + 1:02d}": display_title(t) for i, t in enumerate(body.titles[:200])}
        return parse_request(body.text[:2000], titles)

    return r
