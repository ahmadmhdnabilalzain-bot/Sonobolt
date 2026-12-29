"""The two ways to the DJ's model, one interface: the command line client, or the API with a key (DJAI-569).

``ask(brief, sheet) -> answer``, and ``ask.spent`` holds what every call cost. ``DJAI_DJ_VIA``: ``client`` (default; the
signed-in ``claude`` command, ``booth.dj.closed_book``) or ``api`` (the key in ``ANTHROPIC_API_KEY``, read only from the
environment; without it nothing is called). Either way no tool, no file, no web, and an answer by any other model does
not count (DJAI-542), so no fallback model is named.
"""
from __future__ import annotations

import logging
import os
from collections.abc import Callable

log = logging.getLogger("djai.lean.structure.dj_doors")

VIA, KEY = "DJAI_DJ_VIA", "ANTHROPIC_API_KEY"
USD_PER_M = {"input": 4.0, "output": 20.0}          # list price of the pinned model, 28 Dec 2026
MAX_TOKENS, TIMEOUT_S = 16000, 600


def _record(spent: list, tokens_in: int, tokens_out: int, usd: float) -> None:
    spent.append({"tokens_in": tokens_in, "tokens_out": tokens_out, "usd": round(usd, 4)})
    log.info("the DJ: %d tokens in, %d out, $%.4f", tokens_in, tokens_out, usd)


class ClientDoor:
    def __init__(self, model: str):
        self.model, self.spent = model, []

    def __call__(self, brief: str, sheet: str) -> str:
        from ..booth.dj import closed_book      # deferred: the booth imports this package

        def used(said: dict) -> None:
            u = said.get("usage") or {}
            tokens_in = sum(u.get(k) or 0 for k in ("input_tokens", "cache_creation_input_tokens",
                                                    "cache_read_input_tokens"))
            _record(self.spent, tokens_in, u.get("output_tokens") or 0, said.get("total_cost_usd") or 0.0)

        return closed_book(self.model, used=used)(brief, sheet)


class ApiDoor:
    def __init__(self, model: str, key: str, make: Callable | None = None):
        self.model, self.spent = model, []
        self._key, self._make = key, make

    def __call__(self, brief: str, sheet: str) -> str:
        make = self._make
        if make is None:
            import anthropic      # deferred: only this door needs it

            make = anthropic.Anthropic
        client = make(api_key=self._key, timeout=TIMEOUT_S)
        said = client.messages.create(model=self.model, max_tokens=MAX_TOKENS, system=brief,
                                      output_config={"effort": "high"}, messages=[{"role": "user", "content": sheet}])
        tokens_in, tokens_out = said.usage.input_tokens, said.usage.output_tokens
        _record(self.spent, tokens_in, tokens_out,                                  # paid for even when refused
                (tokens_in * USD_PER_M["input"] + tokens_out * USD_PER_M["output"]) / 1e6)
        if said.model != self.model or said.stop_reason != "end_turn":
            raise RuntimeError(f"no usable answer ({said.stop_reason})")
        return "".join(block.text for block in said.content if block.type == "text")


def door(model: str) -> ClientDoor | ApiDoor | None:
    """The way in the environment asks for; None, with a warning, when it cannot be used."""
    via = os.environ.get(VIA, "client").strip().lower()
    if via == "client":
        return ClientDoor(model)
    if via != "api":
        log.warning("%s is neither client nor api: the DJ is not asked", VIA)
        return None
    key = os.environ.get(KEY, "").strip()
    if not key:
        log.warning("%s is api and %s is not set: the DJ is not asked", VIA, KEY)
        return None
    return ApiDoor(model, key)
