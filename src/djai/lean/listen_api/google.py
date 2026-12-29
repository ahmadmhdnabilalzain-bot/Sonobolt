"""Google's Gemini 4 Carbon through the OpenAI-compatible chat of the Gemini API (``ear_audit.ENDPOINT``).

Model: ``gemini-4-carbon``, which Google calls its strongest reasoning model and lists with audio input. It is chosen on
that general standing: NO audio benchmark comparing it with Google's other models was found. Neon and Hydrogen are
cheaper; Gemini 4 Live is a streaming voice model with another interface.

This endpoint because it takes the key as ``Authorization: Bearer`` (where the proxy puts the real one) and the audit
already sends ``input_audio`` through it (``ear_audit.ask_gemini``).

Read on 29 December 2026 as search results quoting these pages; NONE was opened (ai.google.dev is not reachable from the
session that wrote this), so all of it is to be confirmed on the first allowed call:
  https://aistudio.google.com/docs/models and https://aistudio.google.com/docs/deprecations (names, audio input)
  https://aistudio.google.com/learn/gemini-4-carbon-developer-guide (US$4 in, US$20 out per million from 1 December 2026)
  https://cloud.google.com/model-garden/pricing (one input price for text and audio; thinking is billed as output)
  https://aistudio.google.com/docs/openai (``reasoning_effort`` is the thinking level; thinking cannot be turned off)
  https://docs.cloud.google.com/gemini/platform/models/gemini/4-carbon (levels low, medium, high)
  https://discuss.ai.google.dev/t/gemini-max-tokens/98124 (a forum reply, not documentation: ``max_tokens`` is a hard
  cap on thinking and answer together) and https://aistudio.google.com/docs/whats-new-gemini-4-carbon
  (``maxOutputTokens`` caps both; Google advises 32,768 or more, far over the cap here)
  https://ai.google.dev/gemini-api/docs/tokens (32 audio tokens a second; the Cloud audio page says 25; 32 is assumed)

Output is billed as ``total_tokens - prompt_tokens``, so thinking that ``completion_tokens`` leaves out is counted. A
reply cut off at the cap is paid and is no answer. HTTP 429 (too many requests, not billed) is waited out. ``DJAI_GEMINI_API_KEY`` holds the key (behind a proxy that puts in the
real one, any value). **Never run against the live service**: tests use a stand-in.
"""
from __future__ import annotations

import base64
import math
import os
import time

import requests

from .. import ear_audit
from . import Heard, ListenerFailed, ListenerOff, allowed

MODEL = "gemini-4-carbon"
URL = ear_audit.ENDPOINT
TOKENS_PER_SECOND = 32
MAX_OUTPUT_TOKENS, REASONING_EFFORT = 2048, "low"       # thinking and answer together; thinking counts as output
TIMEOUT_S = 180
RATE_WAITS_S = (15, 30, 60, 60)                        # between tries of one request while the service says 429


def _cost(tokens_in: int, tokens_out: int) -> float:
    price_in, price_out = ear_audit.PRICES[MODEL]
    return (tokens_in * price_in + tokens_out * price_out) / 1e6


class Google:
    name = "google"

    def worst_cost_usd(self, seconds: float, prompt: str) -> float:
        tokens_in = math.ceil(seconds * TOKENS_PER_SECOND) + len(prompt.encode())    # a text token holds at least one byte
        return _cost(tokens_in, MAX_OUTPUT_TOKENS)

    def hear(self, mono, rate: int, prompt: str) -> Heard:
        allowed(self.name)                               # also here: no caller reaches the wire around the switch
        key = os.environ.get(ear_audit.KEY_ENV, "").strip()
        if not key:
            raise ListenerOff(f"no key: set {ear_audit.KEY_ENV}")
        wav = ear_audit.wav_bytes(mono, rate, 0.0, len(mono) / rate + 1.0)
        audio = {"type": "input_audio", "input_audio": {"data": base64.b64encode(wav).decode(), "format": "wav"}}
        body = {"model": MODEL, "messages": [{"role": "user", "content": [{"type": "text", "text": prompt}, audio]}],
                "max_tokens": MAX_OUTPUT_TOKENS, "reasoning_effort": REASONING_EFFORT}
        try:
            # no redirects: a 307 or 308 would send the audio on to whatever host the answer names
            for wait in (*RATE_WAITS_S, None):
                response = requests.post(URL, json=body, headers={"Authorization": f"Bearer {key}"},
                                         timeout=TIMEOUT_S, allow_redirects=False)
                if response.status_code != 429 or wait is None:
                    break
                time.sleep(wait)
            if response.status_code != 200:
                raise ListenerFailed(f"HTTP {response.status_code}", 1)
            data = response.json()
            model = str(data.get("model") or MODEL).removeprefix("models/")
            if model != MODEL and not model.startswith(f"{MODEL}-"):
                raise ListenerFailed("the answer came from another model", 1)
            choice = data["choices"][0]
            text = str(choice["message"].get("content") or "")
            if choice.get("finish_reason") != "stop":
                text = ""                                # cut off or blocked: paid, and no answer
        except requests.RequestException as exc:         # never the request or the key in the message
            raise ListenerFailed(f"connection failed ({type(exc).__name__})", 1) from None
        except (ValueError, KeyError, IndexError, TypeError, AttributeError):
            raise ListenerFailed("the answer could not be read", 1) from None
        try:
            usage = data["usage"]
            tokens_in = int(usage["prompt_tokens"])
            tokens_out = int(usage["total_tokens"]) - tokens_in
            if tokens_out <= 0:
                raise ValueError("no output count")
        except (KeyError, TypeError, ValueError):
            return Heard(text, model, 1, 0, 0, None)
        return Heard(text, model, 1, tokens_in, tokens_out, _cost(tokens_in, tokens_out))
