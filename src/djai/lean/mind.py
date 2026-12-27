"""The mind: every question asked in words alone (which entries fit, how to rank, what to plan) goes through ``think``
(DJAI-541). Questions with audio go to the ears, ``ear_audit.ask_gemini``, as before.

The split changes no behaviour: the words still go to the same model, under the same sending switch, tries, timeouts and
song budget. Each request's tokens and cost are logged.

Limits: no second provider yet, so no model is pinned here and the reported model of an answer is not checked. The cost is
the token count at the list price kept in ``ear_audit.PRICES``, not an invoice; an unpriced model logs no cost.
"""

from __future__ import annotations

import logging
from collections.abc import Callable

from . import ear_audit

log = logging.getLogger(__name__)


def think(prompt: str, read: Callable[[dict], dict], *, budget=None, role: str = "dj", reserve: int = 0,
          **limits) -> tuple[dict, dict]:
    """``(answer, usage)`` of one question in words, ``answer`` as ``read`` parses it. ``limits``: ``tries``, ``wait_s``,
    ``timeout_s``. ``budget``: the song's ``SongBudget``; ``role`` and ``reserve`` count only with it. Raises
    ``ear_audit.EarUnavailable``."""
    model = ear_audit.MODEL
    try:
        if budget is None:
            answer, usage = ear_audit.ask_gemini(model, None, prompt, read=read, **limits)
        else:
            answer, usage = budget.ask(role, model, None, prompt, read, reserve=reserve, **limits)
    except ear_audit.EarUnavailable as exc:
        _record(model, exc.usage, f"no answer: {exc}")
        raise
    _record(model, usage, "answered")
    return answer, usage


def _record(model: str, usage: dict, outcome: str) -> None:
    used = {"input_tokens": int(usage.get("prompt_tokens") or 0), "tokens": int(usage.get("total_tokens") or 0)}
    cost = ear_audit.cost_usd(model, used)
    log.info("words to %s: %s; %d requests, %d tokens in, %d in all, %s", model, outcome, int(usage.get("attempts") or 0),
             used["input_tokens"], used["tokens"], "cost unknown" if cost is None else f"{cost:.4f} USD")
