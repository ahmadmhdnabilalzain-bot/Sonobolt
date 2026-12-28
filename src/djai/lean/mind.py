"""The mind of the set and join steps: their questions in words alone go through ``think`` (DJAI-541). The intro builder
does not use it: its questions go to files (``intro_ear``, ``written``).

The words go to the same model as the audio, under the same sending switch, tries and timeouts. Each request's tokens and cost are logged.

Limits: no second provider yet, so no model is pinned here and the reported model of an answer is not checked. The cost is
the token count at the list price kept in ``ear_audit.PRICES``, not an invoice; an unpriced model logs no cost.
"""

from __future__ import annotations

import logging
from collections.abc import Callable

from . import ear_audit

log = logging.getLogger(__name__)


def think(prompt: str, read: Callable[[dict], dict], **limits) -> tuple[dict, dict]:
    """``(answer, usage)`` of one question in words, ``answer`` as ``read`` parses it. ``limits``: ``tries``, ``wait_s``,
    ``timeout_s``. Raises ``ear_audit.EarUnavailable``."""
    model = ear_audit.MODEL
    try:
        answer, usage = ear_audit.ask_gemini(model, None, prompt, read=read, **limits)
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
