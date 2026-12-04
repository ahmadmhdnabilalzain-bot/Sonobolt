"""What a customer does with a job once it exists: watch it, withdraw it, download the mix, read the invoice."""
from __future__ import annotations

import re

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response

from .. import notices
from ..accounts import jobs_of
from ..context import AppContext, job_or_404
from ..invoices import render_html
from ..views import public_job
from ..sitepage import SITE, site_page

def _starts_a_play(range_header: str | None) -> bool:
    """True when this request is the start of a whole fetch, so it counts once (DJAI-334).

    Counted: no ``Range`` header, or the open-ended ``bytes=0-`` a media element sends first. Not counted: any
    bounded range (a ``bytes=0-1`` support probe, a ``bytes=0-99`` peek) and any later range (a seek, a resume).
    A probe or partial read is not a play, and neither is a malformed header."""
    if range_header is None:
        return True
    return re.fullmatch(r"\s*bytes\s*=\s*0\s*-\s*", range_header, re.IGNORECASE) is not None


def named_invoice(ctx: AppContext, job_id: str) -> dict:
    """The invoice with the customer's name and email; only the admin routes may show it."""
    job_or_404(ctx, job_id)
    inv = ctx.manager.invoices.get(job_id)
    if inv is None:
        raise HTTPException(404, "No invoice for this mix.")
    return inv


def _invoice_or_404(ctx: AppContext, job_id: str) -> dict:
    """Anyone holding the job link gets this, with no time limit, so no name or email. A named
    copy comes from the admin route until accounts or email can deliver one to the customer."""
    inv = {k: v for k, v in named_invoice(ctx, job_id).items() if k != "customer"}
    if inv.get("payment"):          # the Stripe ids are for the admin copy; the link only shows the state
        inv["payment"] = {k: inv["payment"][k] for k in ("provider", "state") if k in inv["payment"]}
    return inv


def _gone(ctx: AppContext, job: dict, request: Request):
    msg = (f"The {ctx.settings.retention_hours:g} hours have passed and the mix has been deleted. We keep no "
           "backup, so it cannot be restored. A new mix is a new order. Your invoice is kept.")
    if "text/html" in request.headers.get("accept", ""):
        return site_page(SITE / "expired" / "index.html", 410, HOURS=f"{ctx.settings.retention_hours:g}", JOB=job["id"])
    return JSONResponse({"detail": msg, "expired": True, "expires_at": job.get("expires_at")}, status_code=410)


def router(ctx: AppContext) -> APIRouter:
    manager, settings = ctx.manager, ctx.settings
    r = APIRouter()

    @r.get("/api/jobs/{job_id}")
    def job_status(job_id: str):
        return public_job(job_or_404(ctx, job_id))

    @r.get("/api/jobs/{job_id}/shape")
    def job_shape(job_id: str, http: Request):
        """The finished mix's coarse band levels for the Ready page (``shape.py``), as stored when the mix was rendered:
        this reads the job record and never decodes audio. Only to the account that placed the order (anyone else gets the
        same 404 as a job that does not exist), only while the mix is there."""
        job = job_or_404(ctx, job_id)
        account = ctx.accounts.account_for(http)
        if account is None:
            raise HTTPException(401, "Please sign in.")
        if (job.get("order") or {}).get("account_id") != account["id"]:
            raise HTTPException(404, "No such mix.")
        if job.get("expired"):
            raise HTTPException(410, "This mix is no longer available.")
        if job.get("status") != "done":
            raise HTTPException(404, "The mix is not ready.")
        stored = (job.get("result") or {}).get("mix_shape")
        if not stored:          # a ready mix whose shape could not be read: nothing to draw, and not an error
            return Response(status_code=204, headers={"Cache-Control": "private, no-store"})
        return JSONResponse(stored, headers={"Cache-Control": "private, no-store"})

    @r.get("/api/me/mixes")
    def my_mixes(http: Request):
        account = ctx.accounts.account_for(http)
        if not account:
            raise HTTPException(401, "Please sign in.")
        return JSONResponse({"mixes": [public_job(j) for j in jobs_of(manager, account)]})

    @r.post("/api/jobs/{job_id}/withdraw")
    def job_withdraw(job_id: str, http: Request):
        """A10: a change to an order needs the account that placed it; the job link alone only views it."""
        job = job_or_404(ctx, job_id)
        account = ctx.accounts.account_for(http)
        if account is None:
            raise HTTPException(401, "Please sign in to the account that placed this order.")
        if (job.get("order") or {}).get("account_id") != account["id"]:
            raise HTTPException(403, "Only the account that placed this order can withdraw it.")
        try:
            return public_job(manager.withdraw(job_id))
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from None

    @r.get("/api/jobs/{job_id}/mix.mp3")
    def job_mix(job_id: str, request: Request, download: int = 0):
        job = job_or_404(ctx, job_id)
        if job.get("expired"):
            return _gone(ctx, job, request)
        p = manager.mix_path(job_id)
        if p is None:
            raise HTTPException(409, "The mix is not ready yet.")
        return FileResponse(p, media_type="audio/mpeg", filename=f"sonobolt-mix-{job_id[:8]}.mp3",
                            content_disposition_type="attachment" if download else "inline")

    @r.get("/download/{token}", include_in_schema=False)
    def download(token: str, request: Request):
        job = manager.job_for_token(token)
        if job is None:
            raise HTTPException(404, "No mix at this link. Check that the link is complete.")
        if job.get("expired") or (job.get("delivery") or {}).get("token_cancelled_at"):          # D3: a cancelled link
            return _gone(ctx, job, request)
        p = manager.mix_path(job["id"])
        if p is None:
            raise HTTPException(404, "No mix at this link. Check that the link is complete.")
        if _starts_a_play(request.headers.get("range")):
            notices.record_download(manager, job["id"])
        return FileResponse(p, media_type="audio/mpeg", filename=f"sonobolt-mix-{job['id'][:8]}.mp3",
                            headers={"Referrer-Policy": "no-referrer", "X-Robots-Tag": "noindex",
                                     "Cache-Control": "private, no-store, no-transform"})

    @r.get("/api/jobs/{job_id}/invoice")
    def job_invoice(job_id: str):
        return _invoice_or_404(ctx, job_id)

    @r.get("/api/jobs/{job_id}/invoice.html", include_in_schema=False)
    def job_invoice_html(job_id: str):
        return HTMLResponse(render_html(_invoice_or_404(ctx, job_id), settings.retention_hours))

    return r
