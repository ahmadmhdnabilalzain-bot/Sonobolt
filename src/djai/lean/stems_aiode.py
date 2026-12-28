"""Stems from Aiode's separator (a paid service), OFF unless ``DJAI_STEMS_BACKEND=aiode``.

``separate(mix, out)`` uploads the song as ``audio.wav`` (no title, artist or customer leaves), asks for vocals, drums
and bass, and writes ``drums``, ``bass``, ``vocals``, ``other`` (the free residual) and ``melody`` (``other`` + ``bass``,
as ``stems_local`` means it) as float WAVs, after checking that each part is as long as the song and that they add up
to it.

Fields as in the public documentation read on 27 December 2026 (build.aiode.com/app/documentation). No request has
been sent: tested with made-up answers only.

* Never paid twice: the idempotency key and the request id are written to ``out/aiode_job.json`` before and after the
  request is made; a later call with the same audio resumes that job.
* Refused: the key missing (``DJAI_AIODE_API_KEY``, never logged); a song under 3 s, over 10 minutes or an upload over
  200 MB; and, for customers' songs (the web app, or ``DJAI_PRODUCTION=1``), until ``DJAI_AIODE_IN_LEGAL_TEXTS=1`` says
  the legal texts name the service.
* Aiode keeps uploads and stems for 30 days, documents no way to delete them, and their links work without the key.

Limits: the cost printed before the call is an estimate from the public rate (10 tokens per stem-minute, at least 10
per request); a prompt that returns several stems is billed for each. The sum check's limit is a first choice.
"""
from __future__ import annotations

import json
import logging
import os
import tempfile
import time
import uuid
from collections.abc import Callable
from pathlib import Path

import numpy as np
import requests
import soundfile as sf

from . import SAMPLE_RATE, ModelError, splitter
from .audio_io import load
from .filehash import sha256_file

log_ = logging.getLogger(__name__)
HOST = "https://build-api.aiode.com"
KEY_ENV = "DJAI_AIODE_API_KEY"
PRODUCTION_ENV = "DJAI_PRODUCTION"
PROMPTS = ("vocals", "drums", "bass")
MIN_S, MAX_S, MAX_BYTES = 3.0, 600.0, 200 * 1000 * 1000
TOKENS_PER_STEM_MINUTE, MIN_TOKENS = 10.0, 10.0
TIMEOUT_S, TRANSFER_TIMEOUT_S = 60, 600
POLL_S, DEADLINE_S = 5.0, 30 * 60
TRIES, BACKOFF_S = 5, 4.0
RETRY = (429, 502, 503, 504)
DONE_BADLY = ("failed", "cancelled", "expired")
LENGTH_S = 0.05                  # a part may be this much longer or shorter than the song
SUM_DB = -20.0                   # what the parts leave of the song, against the song
STATE = "aiode_job.json"
OUT = ("drums", "bass", "vocals", "other", "melody")


class AiodeRefused(ModelError):
    """Not sent, or not to be had: the message says why in plain words."""


def production() -> bool:
    return os.environ.get(PRODUCTION_ENV, "").strip() not in ("", "0")


def expected_tokens(seconds: float) -> float:
    return round(max(MIN_TOKENS, TOKENS_PER_STEM_MINUTE * len(PROMPTS) * seconds / 60.0), 2)


class _Api:
    """Requests to Aiode with the key, retried only where their documentation says to."""

    def __init__(self, key: str, session, sleep: Callable[[float], None]):
        self.key, self.session, self.sleep = key, session, sleep

    def call(self, method: str, url: str, what: str, *, auth: bool = True, timeout: float = TIMEOUT_S, headers=None,
             **kwargs):
        if not url.startswith(HOST + "/"):
            raise AiodeRefused(f"Aiode {what}: the address is not on {HOST}")
        headers = {**(headers or {}), **({"Authorization": f"Bearer {self.key}"} if auth else {})}
        for attempt in range(TRIES):
            pause = BACKOFF_S * 2 ** attempt
            if hasattr(kwargs.get("data"), "seek"):
                kwargs["data"].seek(0)
            try:                                  # no redirects: the key and the song stay on this host
                got = self.session.request(method, url, headers=headers, timeout=timeout, allow_redirects=False, **kwargs)
            except requests.RequestException as exc:
                reason = type(exc).__name__          # never the text: it can hold the address or a header
            else:
                if got.status_code < 300:
                    return got
                try:
                    body = got.json()
                    reason = f"HTTP {got.status_code} {str(body.get('error'))[:60]} {str(body.get('message') or '')[:200]}"
                except (ValueError, AttributeError):
                    reason = f"HTTP {got.status_code}"
                if got.status_code not in RETRY:
                    raise AiodeRefused(f"Aiode {what} was refused: {reason.strip()}")
                after = str(got.headers.get("Retry-After", ""))
                pause = max(pause, min(float(after), 120.0)) if after.isdigit() else pause
            if attempt + 1 < TRIES:
                self.sleep(pause)
        raise ModelError(f"Aiode {what} failed {TRIES} times: {reason}")


def _write_state(path: Path, state: dict) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state), encoding="utf-8")
    os.replace(tmp, path)


def _upload(api: _Api, mix: np.ndarray) -> str:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "audio.wav"
        sf.write(str(path), mix, SAMPLE_RATE, subtype="PCM_24")
        if path.stat().st_size > MAX_BYTES:
            raise AiodeRefused(f"The song is too large for Aiode: {path.stat().st_size / 1e6:.0f} MB, the most is 200 MB.")
        with path.open("rb") as f:
            got = api.call("POST", f"{HOST}/v1/uploads", "upload", params={"filename": "audio.wav"}, data=f,
                           headers={"Content-Type": "audio/wav"}, timeout=TRANSFER_TIMEOUT_S)
    return str(got.json()["url"])


def _request(api: _Api, out: Path, mix: np.ndarray, digest: str, log: Callable) -> str:
    """The id of the job for this audio: the one already made, else a new one. Never two for one key."""
    path = out / STATE
    state = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    if state.get("audio") != digest:
        state = {}
    if state.get("request_id"):
        return state["request_id"]
    seconds = len(mix) / SAMPLE_RATE
    if not state:
        message = (f"Aiode: expected cost about {expected_tokens(seconds):g} tokens "
                   f"({len(PROMPTS)} stems, {seconds / 60:.2f} minutes, {TOKENS_PER_STEM_MINUTE:g} per stem-minute)")
        log(message)
        log_.info(message)
        state = {"audio": digest, "key": str(uuid.uuid4()), "audio_url": _upload(api, mix)}
        _write_state(path, state)                 # before the request: a lost reply is asked again under the same key
    got = api.call("POST", f"{HOST}/v1/music/stem-separation/requests", "request",
                   headers={"Idempotency-Key": state["key"]},
                   json={"audio_url": state["audio_url"], "mode": "custom", "prompts": list(PROMPTS)})
    request_id = str(got.json()["request_id"])
    _write_state(path, {"audio": digest, "key": state["key"], "request_id": request_id})
    return request_id


def _wait(api: _Api, out: Path, request_id: str, progress: Callable, clock: Callable[[], float]) -> dict:
    began = clock()
    while True:
        got = api.call("GET", f"{HOST}/v1/music/requests/{request_id}", "status").json()
        status = got.get("status")
        if status == "succeeded":
            return got["result"]
        if status in DONE_BADLY:
            (out / STATE).unlink(missing_ok=True)       # a failed job is not charged; the next call may try anew
            raise ModelError(f"Aiode could not separate the song: {status} {str(got.get('error_code') or '')[:60]}")
        if clock() - began > DEADLINE_S:
            raise ModelError(f"Aiode did not finish within {DEADLINE_S // 60} minutes; the job is kept and the next run "
                             "resumes it")
        progress(0.3)
        api.sleep(POLL_S)


def _parts(api: _Api, result: dict, frames: int) -> dict[str, np.ndarray]:
    """``{vocals, drums, bass, residual}``, each as long as the song."""
    files = {str(t["take_id"]): str(t["generated_audio_url"]) for t in result.get("takes", [])
             if t.get("generated_audio_url")}
    wanted: dict[str, list[str]] = {p: [] for p in (*PROMPTS, "residual")}
    for stem in result.get("stems", []):
        if stem.get("status") == "failed":
            raise ModelError(f"Aiode failed on the {str(stem.get('prompt'))[:20]}")
        if stem.get("status") == "ready" and stem.get("prompt") in wanted:
            wanted[stem["prompt"]].append(str(stem["name"]))
    if result.get("residual", {}).get("status") == "ready":
        wanted["residual"] = ["residual"]
    out = {}
    for part, names in wanted.items():
        total = np.zeros((frames, 2), np.float32)        # not found or silent: nothing of it in the song
        for name in names:
            if name not in files:
                raise ModelError(f"Aiode named a {part} stem and sent no file for it")
            got = api.call("GET", files[name], "download", auth=False, timeout=TRANSFER_TIMEOUT_S)
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "stem.wav"
                path.write_bytes(got.content)
                x = load(path, SAMPLE_RATE)
            if abs(len(x) - frames) > LENGTH_S * SAMPLE_RATE:
                raise ModelError(f"Aiode's {part} is {len(x) / SAMPLE_RATE:.2f} s for a song of {frames / SAMPLE_RATE:.2f} s")
            total[: len(x)] += x[:frames]
        out[part] = total
    return out


def separate(mix_path, out_dir, *, customer: bool | None = None, log: Callable = lambda m: None,
             progress: Callable = lambda f: None, session=None, sleep: Callable[[float], None] = time.sleep,
             clock: Callable[[], float] = time.monotonic) -> dict:
    """Writes the stems into ``out_dir`` and returns their paths. ``customer``: the song is a customer's (default: in
    production)."""
    out = Path(out_dir)
    paths = {k: out / f"{k}.wav" for k in OUT}
    if all(p.exists() for p in paths.values()):
        return paths
    if (production() if customer is None else customer) and not splitter.aiode_in_legal_texts():
        raise AiodeRefused("Customers' songs are not sent to Aiode until the legal texts name it "
                           f"({splitter.AIODE_LEGAL_ENV}=1).")
    key = os.environ.get(KEY_ENV, "").strip()
    if not key:
        raise AiodeRefused(f"No Aiode key: set {KEY_ENV}.")
    mix = load(mix_path, SAMPLE_RATE)
    seconds = len(mix) / SAMPLE_RATE
    if not MIN_S <= seconds <= MAX_S:
        raise AiodeRefused(f"Aiode takes songs of 3 seconds to 10 minutes; this one is {seconds / 60:.1f} minutes.")
    out.mkdir(parents=True, exist_ok=True)
    api = _Api(key, session or requests.Session(), sleep)
    request_id = _request(api, out, mix, sha256_file(Path(mix_path)), log)
    parts = _parts(api, _wait(api, out, request_id, progress, clock), len(mix))
    left = mix - sum(parts.values())
    left_db = 10 * np.log10(np.mean(np.square(left, dtype=np.float64)) / (np.mean(np.square(mix, dtype=np.float64)) + 1e-20)
                            + 1e-20)
    if left_db > SUM_DB:
        raise ModelError(f"Aiode's parts do not add up to the song: {left_db:.1f} dB is left over (limit {SUM_DB:g} dB)")
    log(f"Aiode: stems received; the parts add up to the song to {left_db:.0f} dB")
    stems = {"drums": parts["drums"], "bass": parts["bass"], "vocals": parts["vocals"], "other": parts["residual"],
             "melody": parts["residual"] + parts["bass"]}
    for name, x in stems.items():
        tmp = out / f".{name}.tmp.wav"
        sf.write(str(tmp), x, SAMPLE_RATE, subtype="FLOAT")
        os.replace(tmp, paths[name])
    progress(1.0)
    return paths
