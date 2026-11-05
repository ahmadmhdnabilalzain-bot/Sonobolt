"""What a customer does with a job once it exists: watch it, withdraw it, download the mix, read the invoice."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse

from .. import auth
from ..context import AppContext, job_or_404
from ..invoices import render_html
from ..views import public_job

GONE_HTML = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Mix no longer available</title>
<style>body{{font:15px/1.5 system-ui,sans-serif;background:#0b0d12;color:#e9ecf3;display:grid;place-items:center;
min-height:100vh;margin:0}}main{{max-width:520px;padding:24px}}a{{color:#22d3ee}}</style></head>
<body><main><h1>This mix is no longer available</h1><p>{msg}</p>
<p><a href="/api/jobs/{job_id}/invoice.html">View the invoice</a> · <a href="/">Make a new mix</a></p></main></body></html>"""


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
    return {k: v for k, v in named_invoice(ctx, job_id).items() if k != "customer"}


def _gone(ctx: AppContext, job: dict, request: Request):
    msg = (f"The {ctx.settings.retention_hours:g} hours have passed and the mix has been deleted. We keep no "
           "backup, so it cannot be restored. A new mix is a new order. Your invoice is kept.")
    if "text/html" in request.headers.get("accept", ""):
        return HTMLResponse(GONE_HTML.format(msg=msg, job_id=job["id"]), status_code=410)
    return JSONResponse({"detail": msg, "expired": True, "expires_at": job.get("expires_at")}, status_code=410)


def router(ctx: AppContext) -> APIRouter:
    manager, settings = ctx.manager, ctx.settings
    r = APIRouter()

    @r.get("/api/jobs/{job_id}")
    def job_status(job_id: str):
        return public_job(job_or_404(ctx, job_id))

    @r.get("/api/me/mixes")
    def my_mixes(http: Request):
        user = auth.current_user(http)
        if not user:
            raise HTTPException(401, "Please sign in.")
        return JSONResponse({"mixes": [public_job(j) for j in manager.jobs_for(user)]},
                            headers={"Cache-Control": "no-store"})

    @r.post("/api/jobs/{job_id}/withdraw")
    def job_withdraw(job_id: str):
        job_or_404(ctx, job_id)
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
        return FileResponse(p, media_type="audio/mpeg", filename=f"djai-mix-{job_id[:8]}.mp3",
                            content_disposition_type="attachment" if download else "inline")

    @r.get("/api/jobs/{job_id}/lyric_video.mp4")
    def job_video(job_id: str, request: Request, download: int = 0):
        job = job_or_404(ctx, job_id)
        if job.get("expired"):
            return _gone(ctx, job, request)
        p = manager.video_path(job_id)
        if p is None:
            raise HTTPException(409, "There is no lyric video for this mix yet.")
        return FileResponse(p, media_type="video/mp4", filename=f"lyric-video-{job_id[:8]}.mp4",
                            content_disposition_type="attachment" if download else "inline")

    @r.get("/download/{token}/video", include_in_schema=False)
    def download_video(token: str, request: Request):
        job = manager.job_for_token(token)
        if job is None:
            raise HTTPException(404, "No video at this link. Check that the link is complete.")
        if job.get("expired"):
            return _gone(ctx, job, request)
        p = manager.video_path(job["id"])
        if p is None:
            raise HTTPException(404, "No video at this link. Check that the link is complete.")
        return FileResponse(p, media_type="video/mp4", filename=f"lyric-video-{job['id'][:8]}.mp4",
                            headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer",
                                     "X-Robots-Tag": "noindex"})

    @r.get("/download/{token}", include_in_schema=False)
    def download(token: str, request: Request):
        job = manager.job_for_token(token)
        if job is None:
            raise HTTPException(404, "No mix at this link. Check that the link is complete.")
        if job.get("expired"):
            return _gone(ctx, job, request)
        p = manager.mix_path(job["id"])
        if p is None:
            raise HTTPException(404, "No mix at this link. Check that the link is complete.")
        return FileResponse(p, media_type="audio/mpeg", filename=f"mix-{job['id'][:8]}.mp3",
                            headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer",
                                     "X-Robots-Tag": "noindex"})

    @r.get("/api/jobs/{job_id}/invoice")
    def job_invoice(job_id: str):
        return _invoice_or_404(ctx, job_id)

    @r.get("/api/jobs/{job_id}/invoice.html", include_in_schema=False)
    def job_invoice_html(job_id: str):
        return HTMLResponse(render_html(_invoice_or_404(ctx, job_id), settings.retention_hours),
                            headers={"Cache-Control": "no-cache"})

    return r
