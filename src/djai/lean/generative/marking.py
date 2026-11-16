"""Puts the keyed mark (``watermark.py``) on a job's master, carrying the job's invoice number (DJAI-301).

Wiring: ``mix.render._master_files`` calls ``mark_master`` after the master limiter and before the MP3 encode. The job's runner
(``web.pipeline.JobRun.render``) names the invoice and the key through ``active``. Off by default (``DJAI_WATERMARK=1`` turns it on,
``DJAI_WATERMARK_STRENGTH`` sets the strength, default 0.05, which nobody has heard yet). With no request active (the command line,
the tests, a job with the setting off) ``mark_master`` does nothing and the render is what it was.

A failure to mark never fails the render or the delivery: the error is logged and the mix goes out unmarked. The WAV is marked in
place in blocks (memory stays flat for a long mix); a crash in the middle leaves valid audio that is partly marked. Marking costs
about 1.3 s of CPU per minute of audio (the 600 s test signal took 8 s), added to the render, not to a download.
After marking the true peak is held under the ceiling by the same clamp the master used.
"""
from __future__ import annotations

import contextlib
import contextvars
import logging
from dataclasses import dataclass, field

import numpy as np

from . import watermark as wm

log = logging.getLogger(__name__)
BLOCK_FRAMES = wm.CORE_FRAMES * wm.HOP        # about 95 s per block
CONTEXT = 4 * wm.HOP                           # audio either side of a block, so block edges are not signal edges
MIN_STRENGTH, MAX_STRENGTH = 0.01, 0.2         # a typo cannot turn a mark into a hiss


@dataclass
class MarkRequest:
    invoice: str
    strength: float = wm.STRENGTH
    key: bytes = field(default=b"", repr=False)     # never printed


_current: contextvars.ContextVar[MarkRequest | None] = contextvars.ContextVar("djai_mark_request", default=None)


@contextlib.contextmanager
def active(req: MarkRequest | None):
    token = _current.set(req)
    try:
        yield
    finally:
        _current.reset(token)


def request_for(settings, invoice_number: str | None, say=log.warning) -> MarkRequest | None:
    """A request when marking is switched on and possible, else None (with a logged reason, never an exception)."""
    if not getattr(settings, "watermark", False):
        return None
    try:
        if not invoice_number:
            raise ValueError("the job has no invoice number")
        wm.payload_for_invoice(invoice_number)
        key = wm.load_key()
        if not key:
            raise ValueError(f"no key ({wm.KEY_FILE_ENV} or {wm.KEY_ENV})")
        strength = float(getattr(settings, "watermark_strength", wm.STRENGTH))
        if not MIN_STRENGTH <= strength <= MAX_STRENGTH:
            raise ValueError(f"strength {strength} outside {MIN_STRENGTH}..{MAX_STRENGTH}")
        return MarkRequest(invoice_number, strength, key)
    except Exception as exc:           # reported, never fatal; the message carries no key
        say(f"watermark skipped: {type(exc).__name__}: {exc}")
        return None


def mark_file(wav, rate: int, key: bytes, job: int, strength: float, ceiling_dbtp: float) -> dict:
    """Mark a float32 stereo WAV in place, then hold its true peak under ``ceiling_dbtp``. Returns a small report."""
    from ..mix.buffer import open_wav_frames, release_pages, stream_master_limit
    mm = open_wav_frames(wav, "r+")
    n = len(mm)
    pattern = wm._pattern(key, job)
    for c in range(0, n, BLOCK_FRAMES):
        a, b = max(0, c - CONTEXT), min(n, c + BLOCK_FRAMES + CONTEXT)       # a is a multiple of HOP, so the pattern phase is a roll
        seg = np.asarray(mm[a:b], np.float32)
        out = np.empty_like(seg)
        pat = np.roll(pattern, -((a // wm.HOP) % wm.PERIOD), axis=0)
        for ch in range(seg.shape[1]):
            wm._embed_channel(seg[:, ch], out[:, ch], pat, strength)
        end = min(n, c + BLOCK_FRAMES)
        mm[c:end] = out[c - a:end - a]
        mm.flush()
        release_pages(mm)
    clamp = stream_master_limit(mm, rate, ceiling_dbtp)
    mm.flush()
    release_pages(mm)
    return {"marked": True, "strength": strength, "frames": n,
            "peak_clamp_max_reduction_db": clamp.get("max_gain_reduction_db"),
            "peak_clamp_fraction": clamp.get("fraction_limited")}


def mark_master(wav, rate: int, ceiling_dbtp: float) -> dict | None:
    """Called by the renderer between the master and the MP3 encode. None when no mark is requested; otherwise a report,
    ``{"marked": False, "error": ...}`` on failure. Never raises."""
    req = _current.get()
    if req is None:
        return None
    try:
        rep = mark_file(wav, rate, req.key, wm.payload_for_invoice(req.invoice), req.strength, ceiling_dbtp)
        log.info("watermark applied (strength %.3f)", req.strength)
        return rep
    except Exception as exc:       # a delivery is never lost to the mark
        log.error("watermark failed, delivering unmarked: %s: %s", type(exc).__name__, exc)
        return {"marked": False, "error": type(exc).__name__}
