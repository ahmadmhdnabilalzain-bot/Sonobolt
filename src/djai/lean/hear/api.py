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
    "perceive": ("perceive", {"audio", "start", "end", "windows", "hop", "names"}),
    "judge": ("taste", {"audio", "joins", "start", "end", "windows", "names"}),
    "stems": ("stems", {"audio", "stems", "truth", "start", "end", "names"}),
}
FUNCTION = {"judge": "judge", "stems": "judge_stems"}      # op -> function name where it differs from the op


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
        fn = getattr(import_module("." + module, __package__), FUNCTION.get(op, op))
        if op == "find":
            text, clips = params.pop("text", ""), [_audio(c) for c in params.pop("clips", [])]
            return jsonable(fn(text, clips, **params))
        audio = params.pop("audio", None)
        if audio is None:
            raise HearError("Missing 'audio'.")
        if op == "stems":
            parts = params.pop("stems", None)
            if not isinstance(parts, dict) or not parts:
                raise HearError("'stems' must map stem names (vocals, drums, bass, melody) to audio.")
            truth = params.pop("truth", None)
            truth = {k: _audio(v) for k, v in truth.items()} if isinstance(truth, dict) else None
            return jsonable(fn(_audio(audio), {k: _audio(v) for k, v in parts.items()}, truth=truth, **params))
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
