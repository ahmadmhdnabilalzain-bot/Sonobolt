"""A listening model behind one maker-neutral door (DJAI-563, 564).

A ``Listener`` takes mono audio and a question in words and gives back text with what it used. Makers differ only in
their adapter (``qwen``). What may leave the machine is decided here, for all of them: nothing unless a listener is
named (``DJAI_LISTENER``), the audit's sending switch allows it (``ear_audit.sending_allowed``, DJAI-476), and a money
cap set by the caller still covers the call at its worst. At most ``ear_audit.MAX_CALLS`` requests go out for one file.

Limits: the cap is worked from assumed prices and token counts, so it is a brake, not the bill.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Protocol

from .. import ear_audit

NAME_ENV = "DJAI_LISTENER"          # which adapter may send; unset: none does


class ListenerOff(RuntimeError):
    """Nothing was sent, and why."""


class ListenerFailed(RuntimeError):
    """Something was sent and no usable answer came back. ``requests``: how many went out."""

    def __init__(self, reason: str, requests: int):
        super().__init__(reason)
        self.requests = requests


@dataclass(frozen=True)
class Heard:
    text: str
    model: str                      # as the service named it
    requests: int
    input_tokens: int
    output_tokens: int
    cost_usd: float                 # at the adapter's assumed (highest published) prices


class Listener(Protocol):
    name: str

    def worst_cost_usd(self, seconds: float, prompt: str) -> float:
        """The most one request for this file is expected to cost."""

    def hear(self, mono, rate: int, prompt: str) -> Heard:
        """One file, one question. Raises ``ListenerOff`` or ``ListenerFailed``."""


class Budget:
    """Money a run may spend. Zero, the default, sends nothing."""

    def __init__(self, cap_usd: float = 0.0):
        self.cap_usd, self.spent_usd = float(cap_usd), 0.0

    def require(self, worst_usd: float) -> None:
        if self.spent_usd + worst_usd > self.cap_usd:
            raise ListenerOff(f"the spending cap of US${self.cap_usd:g} does not cover another listen")

    def charge(self, usd: float) -> None:
        self.spent_usd += usd


def allowed(name: str) -> None:
    """Raise ``ListenerOff`` unless this adapter may send audio."""
    if os.environ.get(NAME_ENV, "").strip() != name:
        raise ListenerOff(f"this listener is off: {NAME_ENV} is not {name!r}")
    ok, reason = ear_audit.sending_allowed()
    if not ok:
        raise ListenerOff(reason)


def listen(listener: Listener, mono, rate: int, prompt: str, budget: Budget) -> Heard:
    """The only way to use a listener: switch, then cap, then send; what was sent is charged even when it failed."""
    allowed(listener.name)
    worst = listener.worst_cost_usd(len(mono) / rate, prompt)
    budget.require(worst * ear_audit.MAX_CALLS)
    try:
        heard = listener.hear(mono, rate, prompt)
    except ListenerFailed as exc:
        budget.charge(worst * exc.requests)
        raise
    budget.charge(heard.cost_usd)
    return heard
