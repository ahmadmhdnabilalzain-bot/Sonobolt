"""One pure entry point for every listening operation: ``handle(op, params) -> dict``.

This is what an authenticated HTTP endpoint will call (shape in docs/hear/README.md). It is not wired to the web app.
It validates the operation and its parameter names, runs it, and returns JSON-safe data: either the result dict or
``{"error": {"code": ..., "message": ...}}``. It never raises for bad user input, never logs audio or paths, and
opens no network connection.
"""
from __future__ import annotations

import logging
from importlib import import_module

import numpy as np

from . import models
from .audio import HearError
from .words import jsonable

log = logging.getLogger(__name__)

# op -> (module, allowed parameter names). An audio value is a path, or {"array": [...], "rate": N} for audio the HTTP
# layer already decoded; uploads stay in a private temp directory the HTTP layer deletes afterwards.
OPS = {
    "describe": ("describe", {"audio", "tags", "events", "energy", "start", "end", "names"}),
    "timeline": ("timeline", {"audio", "per", "window_s", "tags", "start", "end", "names"}),
    "compare": ("compare", {"audio", "refs", "tags", "top", "names"}),
    "realness": ("realness", {"audio", "start", "end", "names"}),
    "find": ("find", {"text", "clips", "backend", "top", "names"}),
}


def _audio(x):
    """A path stays a path; {'array': [...], 'rate': N} becomes an (ndarray, rate) pair."""
    if isinstance(x, dict):
        if set(x) != {"array", "rate"}:
            raise HearError("An audio object needs exactly 'array' and 'rate'.")
        return np.asarray(x["array"], dtype=np.float32), int(x["rate"])
    return x


def handle(op: str, params: dict | None = None) -> dict:
    params = dict(params or {})
    if op not in OPS:
        return {"error": {"code": "unknown_op", "message": f"Unknown operation. Choose one of {sorted(OPS)}."}}
    module, allowed = OPS[op]
    extra = sorted(set(params) - allowed)
    if extra:
        return {"error": {"code": "unknown_parameter", "message": f"Unknown parameter(s): {', '.join(extra)}."}}
    try:
        fn = getattr(import_module("." + module, __package__), op)
        if op == "find":
            text, clips = params.pop("text", ""), [_audio(c) for c in params.pop("clips", [])]
            return jsonable(fn(text, clips, **params))
        audio = params.pop("audio", None)
        if audio is None:
            raise HearError("Missing 'audio'.")
        if op == "compare":
            refs = params.pop("refs", [])
            refs = [_audio(c) for c in ([refs] if isinstance(refs, str) else refs)]
            return jsonable(fn(_audio(audio), refs, **params))
        return jsonable(fn(_audio(audio), **params))
    except (HearError, models.BackendUnavailable) as exc:
        return {"error": {"code": "bad_audio" if isinstance(exc, HearError) else "backend_unavailable",
                          "message": str(exc)}}
    except (ValueError, TypeError) as exc:
        return {"error": {"code": "bad_request", "message": str(exc)}}
    except Exception:                                   # the caller gets a stable code, the log gets the traceback
        log.exception("hear %s failed", op)
        return {"error": {"code": "internal", "message": "The listener failed on this audio."}}
