"""What every route group shares: the settings, the job manager and the compliance records."""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from fastapi import HTTPException
from fastapi.responses import HTMLResponse

from . import compliance, pricing, sitepage
from .jobs import JobManager, Settings

if TYPE_CHECKING:
    from .accounts import Accounts


@dataclass
class AppContext:
    settings: Settings
    manager: JobManager
    notices: compliance.JsonLog
    strikes: compliance.Strikes
    notice_limit: compliance.RateLimit        # takedown notices per client
    job_limit: compliance.RateLimit           # orders per client
    read_limit: compliance.RateLimit          # quote and parse answers per client
    blocklist: compliance.JsonLog              # B8: SHA-256 of files named in upheld notices
    accounts: "Accounts | None" = None          # accounts.py: who is signed in (A1)


def page(content: str, status: int = 200) -> HTMLResponse:
    """A page made from the site's ``doc`` template (``compliance.page``). Its policy allows the template's own
    script only (``sitepage.doc_csp``), whatever text was filled in."""
    return HTMLResponse(content, status_code=status,
                        headers={**compliance.PAGE_HEADERS, "Content-Security-Policy": sitepage.doc_csp()})


def job_or_404(ctx: AppContext, job_id: str) -> dict:
    try:
        ctx.manager.job_dir(job_id)
    except KeyError:
        raise HTTPException(404, "No such mix.") from None
    job = ctx.manager.get(job_id)
    if job is None:
        raise HTTPException(404, "No such mix.")
    return job


def quote_for(ctx: AppContext, preset: str, song_seconds, clean: bool) -> dict:
    """``pricing.order_quote`` for these songs (``estimate`` and ``quote``); a request the pricing rules refuse
    (unknown preset, clean while hidden, a mix over the longest we make) becomes a 400."""
    try:
        return pricing.order_quote(preset, song_seconds, clean, min_minutes=ctx.settings.min_minutes,
                                   max_minutes=ctx.settings.max_minutes)
    except pricing.PricingError as exc:
        raise HTTPException(400, str(exc)) from None
