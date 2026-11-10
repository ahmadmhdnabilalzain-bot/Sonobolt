"""What the background senders share (``alerts.py`` for the operator, ``notices.py`` for the customer): the shape and
retry rule of a message that is owed, and the thread that works through them.

An owed message is a dict in a job record (or the alert book) with a ``state``: pending, sent, skipped, summarized or
gave_up. A failed send is retried ``MAX_TRIES`` times with growing waits; the senders make one attempt per tick while
the mail server is down."""
from __future__ import annotations

import threading
from typing import Callable

MAX_TRIES = 5
RETRY_S = (60, 300, 900, 3600)


def new_entry(**fields) -> dict:
    """A message owed: pending, never tried, due at once."""
    return {"state": "pending", "tries": 0, "next_at": 0, **fields}


def record_failure(entry: dict, now: float) -> str:
    """Note a failed send: wait longer before the next try, or give up. Returns the entry's new state."""
    entry["tries"] += 1
    entry["next_at"] = now + RETRY_S[min(entry["tries"], len(RETRY_S)) - 1]
    return "gave_up" if entry["tries"] >= MAX_TRIES else "pending"


class Ticker:
    """Calls ``tick`` at start and then every ``interval_s`` seconds on its own thread, so one sender's slow mail server
    never delays another. An interval of 0 runs nothing: tests call the tick themselves."""

    def __init__(self, name: str, interval_s: float, tick: Callable[[], object]):
        self.name, self.interval_s, self.tick = name, float(interval_s), tick
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self.interval_s > 0:
            self._thread = threading.Thread(target=self._loop, name=f"djai-{self.name}", daemon=True)
            self._thread.start()

    def _loop(self) -> None:
        while True:
            self.tick()
            if self._stop.wait(self.interval_s):
                return

    def stop(self, timeout: float = 5.0) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout)
