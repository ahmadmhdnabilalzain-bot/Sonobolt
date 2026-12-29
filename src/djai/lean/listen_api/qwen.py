"""Qwen3.8-Omni-Flash through Alibaba Cloud Model Studio's OpenAI-compatible chat (DJAI-564).

Request shape, from the maker's Qwen-Omni page as quoted by a search on 27 December 2026 (the page itself could not be
opened): a streamed chat completion with an ``input_audio`` part holding a ``data:audio/wav;base64,...`` address, the
base64 under 10 MB. Audio is sent mono at 16 kHz, which is what the model resamples to (arXiv 2609.25611).

``DJAI_QWEN_API_KEY`` holds the key and ``DJAI_QWEN_ENDPOINT`` the workspace's ``.../compatible-mode/v1`` address; neither
has a default, so the region is a choice somebody made. **Never run against the live service**: tests use a fake one, and
the field names, the token counts and the prices are to be confirmed on the first allowed call.
"""
from __future__ import annotations

import base64
import io
import json
import os
from urllib.parse import urlsplit

import numpy as np
import requests
import soundfile as sf
import soxr

from . import Heard, ListenerFailed, ListenerOff, allowed

MODEL = "qwen3.8-omni-flash"
KEY_ENV, ENDPOINT_ENV = "DJAI_QWEN_API_KEY", "DJAI_QWEN_ENDPOINT"
RATE = 16000
MAX_BASE64 = 10 * 1024 * 1024
# The highest figures found, USD per million tokens (audio in, text out). Others found were far lower (0.15 and 0.47).
PRICE_IN, PRICE_OUT = 3.81, 1.87
TOKENS_PER_SECOND, MAX_OUTPUT_TOKENS = 25, 1500          # 25 is the older models' rate; 7 is quoted for newer ones
# ``max_tokens`` does NOT bound what is billed: live replies were about 5,000 output tokens, nearly all reasoning, under a
# max_tokens of 1,500. So the worst cost ASSUMES at most this many output tokens (not a documented limit of the service).
# A reply that costs more than was reserved stops the run (``song_budget.Ledger``).
WORST_OUTPUT_TOKENS = 16_000
TIMEOUT_S = 180


def _url() -> tuple[str, str]:
    key, base = os.environ.get(KEY_ENV, "").strip(), os.environ.get(ENDPOINT_ENV, "").strip().rstrip("/")
    if not key or not base:
        raise ListenerOff(f"no key or no address: set {KEY_ENV} and {ENDPOINT_ENV}")
    parts = urlsplit(base)
    local = parts.hostname in ("127.0.0.1", "localhost")
    theirs = parts.scheme == "https" and (parts.hostname or "").endswith(".aliyuncs.com")
    if not (local or theirs):
        raise ListenerOff(f"{ENDPOINT_ENV} is not an https address of the maker")
    return key, f"{base}/chat/completions"


class Qwen:
    name = "qwen"

    def worst_cost_usd(self, seconds: float, prompt: str) -> float:
        tokens_in = seconds * TOKENS_PER_SECOND + len(prompt.encode())    # a text token holds at least one byte
        return (tokens_in * PRICE_IN + WORST_OUTPUT_TOKENS * PRICE_OUT) / 1e6

    def hear(self, mono, rate: int, prompt: str) -> Heard:
        allowed(self.name)                               # also here: no caller reaches the wire around the switch
        key, url = _url()
        piece = np.clip(soxr.resample(np.asarray(mono, np.float32), rate, RATE), -1, 1)
        out = io.BytesIO()
        sf.write(out, piece, RATE, format="WAV", subtype="PCM_16")
        data = base64.b64encode(out.getvalue()).decode()
        if len(data) >= MAX_BASE64:
            raise ListenerOff("the file is too long to send whole")
        audio = {"type": "input_audio", "input_audio": {"data": f"data:audio/wav;base64,{data}", "format": "wav"}}
        body = {"model": MODEL, "messages": [{"role": "user", "content": [audio, {"type": "text", "text": prompt}]}],
                "modalities": ["text"], "max_tokens": MAX_OUTPUT_TOKENS, "stream": True,
                "stream_options": {"include_usage": True}}
        try:
            text, model, usage = self._once(url, key, body)
        except requests.RequestException as exc:                # never the request or the key in the message
            raise ListenerFailed(f"connection failed ({type(exc).__name__})", 1) from None
        except (ValueError, KeyError, IndexError, TypeError, AttributeError):
            raise ListenerFailed("the answer could not be read", 1) from None
        try:
            tokens_in, tokens_out = int(usage["prompt_tokens"]), int(usage["completion_tokens"])
        except (KeyError, TypeError, ValueError):
            return Heard(text, model, 1, 0, 0, None)
        return Heard(text, model, 1, tokens_in, tokens_out, (tokens_in * PRICE_IN + tokens_out * PRICE_OUT) / 1e6)

    @staticmethod
    def _once(url: str, key: str, body: dict) -> tuple[str, str, dict]:
        with requests.Session() as session:
            session.trust_env = urlsplit(url).hostname not in ("127.0.0.1", "localhost")
            # no redirects: a 307 or 308 would send the audio on to whatever host the answer names
            with session.post(url, json=body, headers={"Authorization": f"Bearer {key}"}, timeout=TIMEOUT_S,
                              stream=True, allow_redirects=False) as response:
                if response.status_code != 200:
                    raise ValueError(f"status {response.status_code}")
                text, model, usage, done = [], "", None, False
                for line in response.iter_lines():
                    if not line.startswith(b"data:"):
                        continue
                    chunk = line[5:].strip()
                    if chunk == b"[DONE]":
                        done = True
                        break
                    event = json.loads(chunk)
                    model = event.get("model") or model
                    usage = event.get("usage") or usage
                    for choice in event.get("choices") or []:
                        text.append(choice.get("delta", {}).get("content") or "")
        if not done or model != MODEL or not "".join(text).strip():
            raise ValueError("cut off, empty, or from another model")
        return "".join(text), model, usage
