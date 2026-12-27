"""One song's listening budget, shared by the DJ and the reviewer: the owner's account pays for each request.

Every request of both roles goes through ``SongBudget.ask``. It stops at ``LIMIT`` requests and counts the tokens the
answers report, a failed or broken answer's too.

Limits: the money is those token counts at ``ear_audit.PRICES``, the list price kept in code, not an invoice. A request
whose reply never arrived counts as a request with no tokens.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from . import ear_audit

LIMIT = 12                  # requests a song, DJ and reviewer together
REVIEWER_RESERVE = 4        # kept from the DJ for the reviewer: one comparison in both orders, and a second round
SPENT = "budget"


@dataclass
class SongBudget:
    limit: int = LIMIT
    requests: int = 0
    input_tokens: int = 0
    tokens: int = 0
    cost_usd: float = 0.0
    unpriced: bool = False                      # a model without a list price answered
    roles: dict = field(default_factory=dict)   # role -> requests
    refused: list = field(default_factory=list)  # roles turned away for lack of budget

    def left(self, reserve: int = 0) -> int:
        return max(0, self.limit - reserve - self.requests)

    def count(self, role: str, model: str, usage: dict) -> None:
        sent = int(usage.get("attempts", 0))
        used = {"input_tokens": int(usage.get("prompt_tokens") or 0), "tokens": int(usage.get("total_tokens") or 0)}
        self.requests += sent
        self.roles[role] = self.roles.get(role, 0) + sent
        self.input_tokens += used["input_tokens"]
        self.tokens += used["tokens"]
        cost = ear_audit.cost_usd(model, used)
        self.unpriced |= cost is None and used["tokens"] > 0
        self.cost_usd = round(self.cost_usd + (cost or 0.0), 5)

    def ask(self, role: str, model: str, wav, prompt: str, read, *, reserve: int = 0, tries: int | None = None,
            **limits) -> tuple:
        """``ear_audit.ask_gemini`` within the budget: ``(answer, usage)``. Raises ``ear_audit.EarUnavailable``."""
        left = self.left(reserve)
        if not left:
            self.refused.append(role)
            raise ear_audit.EarUnavailable(SPENT)
        try:
            answer, usage = ear_audit.ask_gemini(model, wav, prompt, read=read,
                                                 tries=min(tries or ear_audit.MAX_CALLS, left), **limits)
        except ear_audit.EarUnavailable as exc:
            self.count(role, model, exc.usage)
            raise
        self.count(role, model, usage)
        return answer, usage

    def account(self) -> dict:
        return {"requests": self.requests, "limit": self.limit, "by_role": dict(self.roles),
                "input_tokens": self.input_tokens, "tokens": self.tokens,
                "cost_usd": None if self.unpriced else self.cost_usd, "refused": list(self.refused)}
