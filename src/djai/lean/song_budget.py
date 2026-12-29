"""One song's listening budget: how many requests, and how much money.

``SongBudget`` counts the requests of the DJ and the reviewer on one song and stops them at ``LIMIT``; it counts the
tokens and cost the answers report, a failed one's too. ``Ledger`` is the money stop: a cap in US$ per song and one for
the whole run, kept in a file so that every process and every later step of the run sees what was spent. Before each
paid request its worst cost is reserved under a lock and refused if it does not fit; the reply's cost replaces the
reservation, and a request that failed or whose reply names no usage stays charged at the worst, as does one whose
process died or was stopped by its caller. Those stay listed under the song's ``unconfirmed_usd`` (booked at the worst,
no cost confirmed). A reply that cost more than its reservation is listed under ``over_worst`` and stops every further
request of the run (``stopped``) until ``allow_again`` (``--accept-overrun``). Without both caps nothing is sent.

Limits: the money is token counts at the prices kept in code, not an invoice. "The run" is the folder that holds the
ledger. ``SONG_REQUESTS`` counts per song in that file, across runs.
"""
from __future__ import annotations

import fcntl
import json
import os
from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

from . import ear_audit, listen_api

LIMIT = 12                  # requests a song, DJ and reviewer together
REVIEWER_RESERVE = 4        # kept from the DJ for the reviewer: one comparison in both orders, and a second round
SONG_REQUESTS = 16          # every paid request of a song, the check of the finished MP3 included
SPENT = "budget"


class Ledger:
    """The money stop of one song within a run, in ``path`` (JSON, shared by all songs of the run)."""

    def __init__(self, path: str | Path, song: str, song_cap_usd: float = 0.0, run_cap_usd: float = 0.0,
                 over_goes_on: bool = False):
        """``over_goes_on``: a reply dearer than its reservation is recorded and does not stop the run; later requests
        then reserve at least what it cost, and the caps still hold."""
        self.over_goes_on = over_goes_on
        self.path, self.song = Path(path), song
        self.song_cap, self.run_cap = float(song_cap_usd or 0.0), float(run_cap_usd or 0.0)

    @contextmanager
    def _open(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(f"{self.path}.lock", "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            try:
                data = json.loads(self.path.read_text()) if self.path.exists() else {"run_usd": 0.0, "songs": {}}
                entry = data["songs"].setdefault(self.song, {"usd": 0.0, "requests": 0})
            except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
                raise listen_api.ListenerOff(f"the spending record {self.path.name} cannot be read") from exc
            yield data, entry
            part = self.path.with_name(f"{self.path.name}.part")
            part.write_text(json.dumps(data, indent=1))
            os.replace(part, self.path)

    def reserve(self, worst_usd: float) -> float:
        """Charge ``worst_usd`` before the request goes out. Raises ``ListenerOff`` when it does not fit."""
        if not (self.song_cap > 0 and self.run_cap > 0):
            raise listen_api.ListenerOff("no spending cap was given (--song-cap-usd and --run-cap-usd): nothing is sent")
        with self._open() as (data, entry):
            if data.get("stopped"):
                raise listen_api.ListenerOff(
                    "the run is stopped: a reply cost more than was reserved for it (over_worst in the spending record); "
                    "check the bill, then --accept-overrun")
            if self.over_goes_on:
                worst_usd = max([worst_usd, *(o["cost_usd"] for o in data.get("over_worst", []))])
            for name, spent, cap in (("song", entry["usd"], self.song_cap), ("run", data["run_usd"], self.run_cap)):
                if not spent + worst_usd <= cap:
                    raise listen_api.ListenerOff(
                        f"the {name}'s spending cap of US${cap:g} does not cover another request "
                        f"(spent US${spent:.4f}, this one at worst US${worst_usd:.4f})")
            if entry["requests"] >= SONG_REQUESTS:
                raise listen_api.ListenerOff(f"the song has had its {SONG_REQUESTS} paid requests")
            entry["usd"] += worst_usd
            entry["requests"] += 1
            data["run_usd"] += worst_usd
            entry.setdefault("unconfirmed_usd", []).append(worst_usd)     # until a cost is confirmed
        return worst_usd

    def settle(self, reserved: float, usd: float, sent: bool = True, confirmed: bool = True) -> None:
        """Replace a reservation by what the request cost; ``sent`` False: it never left. ``confirmed`` False: ``usd`` is
        the worst, not a cost the service named."""
        with self._open() as (data, entry):
            if confirmed and reserved in entry.get("unconfirmed_usd", []):
                entry["unconfirmed_usd"].remove(reserved)
            if usd > reserved + 1e-9:
                data.setdefault("over_worst", []).append({"song": self.song, "reserved_usd": reserved, "cost_usd": usd})
                data["stopped"] = data.get("stopped", False) or not self.over_goes_on
            entry["usd"] += usd - reserved
            data["run_usd"] += usd - reserved
            entry["requests"] -= 0 if sent else 1


def allow_again(path: str | Path) -> None:
    """Somebody has looked at the overrun: requests may go out again. The record of it stays."""
    if Path(path).exists():
        with Ledger(path, "")._open() as (data, _entry):
            data.pop("stopped", None)
            data["songs"].pop("", None)


@dataclass
class SongBudget:
    limit: int = LIMIT
    requests: int = 0
    input_tokens: int = 0
    tokens: int = 0
    cost_usd: float = 0.0
    unpriced: bool = False                      # a model without a price answered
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
        cost = usage["cost_usd"] if "cost_usd" in usage else ear_audit.cost_usd(model, used)
        self.unpriced |= cost is None and used["tokens"] > 0
        self.cost_usd = round(self.cost_usd + (cost or 0.0), 5)

    def ask(self, role: str, model: str, send: Callable[[int], tuple], *, reserve: int = 0,
            tries: int | None = None) -> tuple:
        """``send(tries)`` within the request limit: ``(answer, usage)``. Raises ``ear_audit.EarUnavailable``."""
        left = self.left(reserve)
        if not left:
            self.refused.append(role)
            raise ear_audit.EarUnavailable(SPENT)
        try:
            answer, usage = send(min(tries or ear_audit.MAX_CALLS, left))
        except ear_audit.EarUnavailable as exc:
            self.count(role, model, exc.usage)
            raise
        self.count(role, model, usage)
        return answer, usage

    def account(self) -> dict:
        return {"requests": self.requests, "limit": self.limit, "by_role": dict(self.roles),
                "input_tokens": self.input_tokens, "tokens": self.tokens,
                "cost_usd": None if self.unpriced else self.cost_usd, "refused": list(self.refused)}
