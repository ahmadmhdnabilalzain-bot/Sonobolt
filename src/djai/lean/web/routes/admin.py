"""Internal routes, open only with ``X-Admin-Token`` (``Settings.admin_token``): reviews, holds, strikes, resends."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from .. import mail
from ..compliance import clean_text
from ..context import AppContext, job_or_404
from ..health import Readiness
from ..guards import FailureLockout, real_client_ip, tokens_equal
from ..invoices import render_html
from ..retention import ip_hash
from ..util import event
from .mixes import named_invoice


class HoldIn(BaseModel):
    hold: bool
    note: str = ""


class ReviewIn(BaseModel):
    approve: bool
    note: str = ""


class StrikeIn(BaseModel):
    notice: str = ""
    note: str = ""


class TakedownIn(BaseModel):
    notice: str = ""
    note: str = ""
    files: list[str] = []          # SHA-256 of the files the notice names; empty = every file of the job


def _require_admin(ctx: AppContext, request: Request, lockout: FailureLockout) -> None:
    """The token, compared in constant time. 5 wrong tries from one address lock it out for 15 minutes (429, even
    with the right token: the lock must not tell a guesser when it hit), and the lockout is logged."""
    token = ctx.settings.admin_token
    if not token:
        raise HTTPException(404, "Not found.")
    client, now = real_client_ip(request, ctx.settings), ctx.manager.clock()
    wait = lockout.locked(client, now)
    if wait:
        raise HTTPException(429, "Too many failed attempts. Try again later.", headers={"Retry-After": str(int(wait) + 1)})
    if not tokens_equal(request.headers.get("x-admin-token", ""), token):
        if lockout.fail(client, now):
            event("admin_lockout", client=ip_hash(client, ctx.manager.data)[:16], failures=lockout.limit,
                  minutes=lockout.lockout_s / 60)
        raise HTTPException(403, "Forbidden.")
    lockout.succeed(client)


def router(ctx: AppContext) -> APIRouter:
    manager, strikes = ctx.manager, ctx.strikes
    r = APIRouter()
    lockout = FailureLockout()
    readiness = Readiness(manager, ctx.settings)

    def admin(request: Request) -> None:
        _require_admin(ctx, request, lockout)

    @r.get("/api/admin/health", include_in_schema=False)
    def admin_health(request: Request):
        admin(request)
        return readiness.check()

    @r.get("/api/admin/jobs/{job_id}", include_in_schema=False)
    def admin_job(job_id: str, request: Request):
        admin(request)
        return job_or_404(ctx, job_id)

    @r.post("/api/admin/jobs/{job_id}/resend", include_in_schema=False)
    def admin_resend(job_id: str, request: Request):
        admin(request)
        job_or_404(ctx, job_id)
        try:
            return {"delivery": mail.resend(manager, job_id).get("delivery")}
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from None

    @r.get("/api/admin/reviews", include_in_schema=False)
    def admin_reviews(request: Request):
        admin(request)
        return {"reviews": manager.reviews()}

    @r.get("/api/admin/jobs/{job_id}/invoice.html", include_in_schema=False)
    def admin_invoice_html(job_id: str, request: Request):
        admin(request)
        return HTMLResponse(render_html(named_invoice(ctx, job_id), ctx.settings.retention_hours),
                            headers={"Cache-Control": "no-store"})

    @r.post("/api/admin/jobs/{job_id}/hold", include_in_schema=False)
    def admin_hold(job_id: str, body: HoldIn, request: Request):
        admin(request)
        job_or_404(ctx, job_id)
        return {"legal_hold": manager.set_hold(job_id, body.hold, clean_text(body.note, 500))}

    @r.get("/api/admin/notices", include_in_schema=False)
    def admin_notices(request: Request):
        admin(request)
        return {"notices": ctx.notices.read()}

    @r.get("/api/admin/strikes", include_in_schema=False)
    def admin_strikes(request: Request):
        admin(request)
        return {"strikes": strikes.active()}

    @r.post("/api/admin/jobs/{job_id}/strike", include_in_schema=False)
    def admin_strike(job_id: str, body: StrikeIn, request: Request):
        admin(request)
        email = (named_invoice(ctx, job_id).get("customer") or {}).get("email")
        if not email:
            raise HTTPException(409, "This job holds no email to record a strike against.")
        account = ctx.accounts.by_email(email.casefold()) if ctx.accounts else None
        strike = strikes.add(email, manager.clock(), job_id=job_id, notice=clean_text(body.notice, 40),
                             note=clean_text(body.note, 500), phone=(account or {}).get("phone", ""))
        return {"strike": strike, "refused": strikes.refused(email)}

    @r.post("/api/admin/strikes/{strike_id}/remove", include_in_schema=False)
    def admin_strike_remove(strike_id: str, body: StrikeIn, request: Request):
        admin(request)
        if not strikes.remove(strike_id, manager.clock(), clean_text(body.note, 500)):
            raise HTTPException(404, "No such strike.")
        return {"removed": strike_id}

    @r.post("/api/admin/jobs/{job_id}/takedown", include_in_schema=False)
    def admin_takedown(job_id: str, body: TakedownIn, request: Request):
        admin(request)
        job_or_404(ctx, job_id)
        try:
            job = manager.take_down(job_id, notice=clean_text(body.notice, 40), note=clean_text(body.note, 500),
                                    files=[clean_text(h, 64).lower() for h in body.files[:500]],
                                    blocklist=ctx.blocklist)
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from None
        return {"takedown": manager._jobs[job_id].get("takedown"), "status": job.get("status")}

    @r.get("/api/admin/blocks", include_in_schema=False)
    def admin_blocks(request: Request):
        admin(request)
        return {"blocks": ctx.blocklist.read()}

    @r.post("/api/admin/blocks/{block_id}/remove", include_in_schema=False)
    def admin_block_remove(block_id: str, body: StrikeIn, request: Request):
        admin(request)
        if block_id not in {r.get("id") for r in ctx.blocklist.read()}:
            raise HTTPException(404, "No such block.")
        ctx.blocklist.append({"removes": block_id, "time": manager.clock(), "note": clean_text(body.note, 500)})
        return {"removed": block_id}

    @r.post("/api/admin/jobs/{job_id}/review", include_in_schema=False)
    def admin_review(job_id: str, body: ReviewIn, request: Request):
        admin(request)
        job_or_404(ctx, job_id)
        try:
            return manager.resolve_review(job_id, approve=body.approve, note=clean_text(body.note, 500))
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from None

    return r
