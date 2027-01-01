"""A listening model behind one maker-neutral door (DJAI-563, 564).

A ``Listener`` takes mono audio and a question in words and gives back text with what it used. Makers differ only in
their adapter (``qwen``, ``google``). What may leave the machine is decided here, for all of them: nothing unless a listener is
named (``DJAI_LISTENER``), the audit's sending switch allows it (``ear_audit.sending_allowed``, DJAI-476), and a money
cap set by the caller still covers each request at its worst. At most ``ear_audit.MAX_CALLS`` requests go out for one
question.

Limits: the cap is worked from assumed prices and token counts, so it is a brake, not the bill.
"""
from __future__ import annotations

import os
from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import Protocol

from .. import ear_audit

NAME_ENV = "DJAI_LISTENER"          # which adapter may send; unset: none does


class ListenerOff(RuntimeError):
    """Nothing was sent, and why."""


class ListenerFailed(RuntimeError):
    """Something was sent and no usable answer came back. ``requests``: how many went out; ``cost_usd``: charged."""

    def __init__(self, reason: str, requests: int, cost_usd: float = 0.0):
        super().__init__(reason)
        self.requests, self.cost_usd = requests, cost_usd


@dataclass(frozen=True)
class Heard:
    text: str
    model: str                      # as the service named it
    requests: int
    input_tokens: int
    output_tokens: int
    cost_usd: float | None          # at the adapter's assumed (highest published) prices; None: no usage named


class Listener(Protocol):
    name: str

    def worst_cost_usd(self, seconds: float, prompt: str) -> float:
        """The most one request for this file can cost."""

    def hear(self, mono, rate: int, prompt: str) -> Heard:
        """One file, one question, one request. Raises ``ListenerOff`` (nothing sent) or ``ListenerFailed``."""


class Money(Protocol):
    def reserve(self, worst_usd: float) -> float:
        """Charge the worst before a request. Raises ``ListenerOff``."""

    def settle(self, reserved: float, usd: float, sent: bool = True, confirmed: bool = True) -> None:
        """Replace the reservation by what was spent; ``confirmed`` False: no cost was named, ``usd`` is the worst."""


class Budget:
    """Money a run may spend, in this process only. Zero, the default, sends nothing."""

    def __init__(self, cap_usd: float = 0.0):
        self.cap_usd, self.spent_usd = float(cap_usd), 0.0

    def reserve(self, worst_usd: float) -> float:
        if self.spent_usd + worst_usd > self.cap_usd:
            raise ListenerOff(f"the spending cap of US${self.cap_usd:g} does not cover another listen")
        self.spent_usd += worst_usd
        return worst_usd

    def settle(self, reserved: float, usd: float, sent: bool = True, confirmed: bool = True) -> None:
        self.spent_usd += usd - reserved


def allowed(name: str) -> None:
    """Raise ``ListenerOff`` unless this adapter may send audio."""
    if os.environ.get(NAME_ENV, "").strip() != name:
        raise ListenerOff(f"this listener is off: {NAME_ENV} is not {name!r}")
    ok, reason = ear_audit.sending_allowed()
    if not ok:
        raise ListenerOff(reason)


def listen(listener: Listener, mono, rate: int, prompt: str, budget: Money, *, tries: int = ear_audit.MAX_CALLS,
           accept: Callable[[str], object] | None = None) -> Heard:
    """The only way to use a listener: switch, then for each request the cap, then send. A request that was sent and
    failed, or answered without usage, is charged at its worst. ``accept`` raises on a text that is not the answer."""
    allowed(listener.name)
    worst = listener.worst_cost_usd(len(mono) / rate, prompt)
    sent, spent, reason = 0, 0.0, "no answer"
    while sent < tries:
        try:
            held = budget.reserve(worst)
        except ListenerOff as exc:
            if not sent:
                raise
            reason = f"{reason}; {exc}"
            break
        try:
            heard = listener.hear(mono, rate, prompt)
        except ListenerOff:
            budget.settle(held, 0.0, sent=False)
            raise
        except ListenerFailed as exc:
            sent, spent, reason = sent + 1, spent + worst, str(exc)
            continue
        cost = worst if heard.cost_usd is None else heard.cost_usd
        budget.settle(held, cost, confirmed=heard.cost_usd is not None)
        sent, spent = sent + 1, spent + cost
        try:
            if accept is not None:
                accept(heard.text)
        except (ValueError, KeyError, IndexError, TypeError, AttributeError):
            reason = "the answer was not the form asked for"
            continue
        return replace(heard, requests=sent, cost_usd=spent)
    raise ListenerFailed(reason, sent, spent)
