"""Payment routes (payments.py): Stripe's webhook, and the way back to an unpaid order's checkout page."""
from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException, Request
from fastapi.concurrency import run_in_threadpool

from ..context import AppContext, job_or_404
from ..payments import SignatureError

log = logging.getLogger(__name__)
NOT_PAYABLE = "This order cannot be paid any more. Please place a new order."


def router(ctx: AppContext) -> APIRouter:
    r = APIRouter()

    @r.post("/api/stripe/webhook", include_in_schema=False)
    async def stripe_webhook(http: Request):
        """Stripe's signed events. 400: the signature or body is wrong (Stripe will not retry a 4xx forever, and a
        forged call learns nothing). 500: not handled, so Stripe retries it for days; the event id is only recorded
        after the handler succeeded. The handler keeps no state in memory: everything is in the job and the event
        marker files, so any instance that owns the data folder can take the retry."""
        payments = ctx.manager.payments
        if payments is None:
            raise HTTPException(404, "Not found.")
        body = await http.body()
        try:
            return await run_in_threadpool(payments.handle, body, http.headers.get("stripe-signature", ""))
        except (SignatureError, ValueError):          # ValueError: not JSON
            raise HTTPException(400, "Invalid webhook.") from None
        except Exception as exc:          # noqa: BLE001 - logged by type only; Stripe will retry
            log.error("stripe webhook not handled: %s", type(exc).__name__)
            raise HTTPException(500, "Webhook not handled.") from None

    @r.post("/api/jobs/{job_id}/pay")
    def job_pay(job_id: str, http: Request):
        """The checkout link of an order still waiting for its payment, for the account that placed it (the page
        reopens it after a reload; the job link alone is only for viewing)."""
        job = job_or_404(ctx, job_id)
        payments = ctx.manager.payments
        account = ctx.accounts.account_for(http)
        if account is None:
            raise HTTPException(401, "Please sign in to the account that placed this order.")
        if (job.get("order") or {}).get("account_id") != account["id"]:
            raise HTTPException(403, "Only the account that placed this order can pay for it.")
        url = payments.checkout_url(job_id) if payments is not None and job.get("status") == "awaiting_payment" else None
        if not url:
            raise HTTPException(409, NOT_PAYABLE)
        return {"checkout_url": url}

    return r
