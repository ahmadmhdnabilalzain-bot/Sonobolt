"""The one door from the intro builder to a model (DJAI-564, 541).

Audio goes to the listener of ``listen_api`` (Qwen, or Google with ``DJAI_LISTENER=google``) under its switches and the money stop of ``song_budget.Ledger``;
words go to the DJ agent's files (``written``). No other request leaves the intro path.

The listener takes one file a question, so several clips are joined with a short silence and the prompt says so. A heard
answer is kept in ``<out>/heard``: asking the same again (a later run, after the DJ answered) costs nothing.

Limits: the listener has not been measured on these questions.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
from collections.abc import Callable
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path

import numpy as np
import soundfile as sf

from . import ear_audit, listen_api, written
from .listen_api import google, qwen
from .song_budget import Ledger

MODEL = qwen.MODEL              # Qwen's; ``model_name()`` gives the chosen listener's
GAP_S = 1.5                     # silence between joined clips
MAX_FILE_S = 180.0              # one question's audio; with the next line it bounds a request's worst cost
MAX_PROMPT_BYTES = 20_000
LEDGER = "spend.json"
JOINED = ("\n\nOnly one file can be attached, so the {n} recordings are in one file, in order, with {gap:g} s of silence "
          "between them: recording 1 is before the first silence, recording 2 after it.")


def song_key(path: Path) -> str:
    with open(path, "rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()[:12]


def _chosen():
    """The adapter ``DJAI_LISTENER`` names; Qwen's otherwise, which refuses unless it is the one named."""
    return google if os.environ.get(listen_api.NAME_ENV, "").strip() == google.Google.name else qwen


def model_name() -> str:
    return _chosen().MODEL


def _listener() -> listen_api.Listener:
    return google.Google() if _chosen() is google else qwen.Qwen()


def worst_request_usd() -> float:
    """The most one request of this door can cost."""
    return _listener().worst_cost_usd(MAX_FILE_S, "x" * MAX_PROMPT_BYTES)


def _joined(wavs: list[bytes], prompt: str) -> tuple[np.ndarray, int, str]:
    clips, rates = zip(*(sf.read(io.BytesIO(w), dtype="float32") for w in wavs))
    if len(set(rates)) != 1:
        raise ear_audit.EarUnavailable("the clips are not at one sample rate", {"attempts": 0})
    rate = rates[0]
    gap = np.zeros(int(GAP_S * rate), np.float32)
    mono = np.concatenate([part for clip in clips for part in (gap, clip)][1:])
    return mono, rate, prompt + (JOINED.format(n=len(wavs), gap=GAP_S) if len(wavs) > 1 else "")


class Door:
    """One song's door. ``out``: the run's folder. Without both caps no audio is sent."""

    def __init__(self, out: str | Path, key: str, label: str, song_cap_usd: float = 0.0, run_cap_usd: float = 0.0,
                 over_goes_on: bool = False):
        self.out, self.label = Path(out), label
        self.ledger = Ledger(self.out / LEDGER, key, song_cap_usd, run_cap_usd, over_goes_on)
        self.listener = _listener()
        self._counted: set[str] = set()                 # answers whose cost this door has already reported

    def words(self, question: str, check: Callable[[dict], dict]) -> dict:
        return written.ask(self.out / written.FOLDER, self.label, question, check)

    def ask(self, model: str, wav: bytes | list[bytes], prompt: str, tries: int = ear_audit.MAX_CALLS,
            read: Callable[[dict], dict] = ear_audit._answer, tag: str = "") -> tuple[dict, dict]:
        """One question about one or more WAV clips, in the shape ``ear_audit.listen`` calls: ``(answer, usage)``.
        ``model`` is the caller's label; the listener's model is what answers. ``tag`` is never sent: the same audio and
        question under another tag is asked (and paid) again. Raises ``ear_audit.EarUnavailable``."""
        wavs = [wav] if isinstance(wav, bytes) else list(wav)
        parts = [model_name().encode(), prompt.encode(), *wavs, *([tag.encode()] if tag else [])]
        digest = hashlib.sha256(b"\0".join(parts)).hexdigest()
        kept = self.out / "heard" / f"{digest}.json"
        if kept.exists():
            saved = json.loads(kept.read_text(encoding="utf-8"))
            paid = {} if digest not in self._counted else {"cost_usd": 0.0}
            self._counted.add(digest)
            return read(_chat(saved["text"])), {**saved["usage"], **paid}
        mono, rate, prompt = _joined(wavs, prompt)
        if len(mono) > MAX_FILE_S * rate or len(prompt.encode()) > MAX_PROMPT_BYTES:
            raise ear_audit.EarUnavailable("the audio or the question is longer than a request may be", {"attempts": 0})
        try:
            heard = listen_api.listen(self.listener, mono, rate, prompt, self.ledger, tries=tries,
                                      accept=lambda text: read(_chat(text)))
        except listen_api.ListenerOff as exc:
            raise ear_audit.EarUnavailable(str(exc), {"attempts": 0, "cost_usd": 0.0}) from exc
        except listen_api.ListenerFailed as exc:
            raise ear_audit.EarUnavailable(str(exc), {"attempts": exc.requests, "cost_usd": exc.cost_usd}) from exc
        usage = {"attempts": heard.requests, "prompt_tokens": heard.input_tokens,
                 "total_tokens": heard.input_tokens + heard.output_tokens, "cost_usd": heard.cost_usd}
        kept.parent.mkdir(parents=True, exist_ok=True)
        kept.write_text(json.dumps({"text": heard.text, "usage": usage}), encoding="utf-8")
        self._counted.add(digest)
        return read(_chat(heard.text)), usage

    def limited(self, calls: int = ear_audit.MAX_CALLS) -> Limited:
        return Limited(self, calls)


class Limited:
    """``Door.ask`` for one ``ear_audit.verify``: ``calls`` requests in all; ``cost_usd`` adds up."""

    def __init__(self, door: Door, calls: int):
        self.door, self.left, self.cost_usd = door, calls, 0.0

    def __call__(self, model: str, wav: bytes, prompt: str) -> tuple[dict, dict]:
        try:
            if self.left < 1:
                raise ear_audit.EarUnavailable("no request left for this file", {"attempts": 0})
            answer, usage = self.door.ask(model, wav, prompt, tries=self.left)
        except ear_audit.EarUnavailable as exc:
            self._count(exc.usage)
            raise
        self._count(usage)
        return answer, usage

    def _count(self, usage: dict) -> None:
        self.left -= int(usage.get("attempts", 0))
        self.cost_usd = round(self.cost_usd + (usage.get("cost_usd") or 0.0), 5)


def _chat(text: str) -> dict:
    return {"choices": [{"message": {"content": text}}]}


_OPEN: ContextVar[Door | None] = ContextVar("intro_door", default=None)


def current() -> Door:
    door = _OPEN.get()
    if door is None:
        raise ear_audit.EarUnavailable("no listening door is open", {"attempts": 0})
    return door


@contextmanager
def opened(door: Door):
    token = _OPEN.set(door)
    try:
        yield door
    finally:
        _OPEN.reset(token)
