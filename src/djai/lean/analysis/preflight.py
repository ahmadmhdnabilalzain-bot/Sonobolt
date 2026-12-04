"""Source-file preflight (bpm-detectors study 2, via the coordinator). Reads the SOURCE file *before*
``audio_io.load``, because ``load`` turns mono into stereo and throws away FFmpeg's stderr.

``preflight(path)`` decodes at the file's own channel count and rate and reports, as **flags, not gates**:

* channels: ``mono_source``, ``dual_mono`` (identical channels), ``anti_phase`` (one channel the inverse of the
  other, so a mono fold-down cancels), ``silent_channel`` (one channel below the floor while the other is not);
* edges: ``lead_s`` / ``tail_s`` from ``audit.silence_report`` (same -70 dBFS floor, one constant), ``edge_silence``
  (either at least ``EDGE_SILENCE_S``), ``abrupt_end`` (the last 20 ms is still within 6 dB of the level of the
  preceding seconds and above -50 dBFS: cut, not faded);
* decode: ``truncated`` if FFmpeg wrote any error to stderr or the decoded duration is short of the container's by
  more than ``max(0.25 s, 0.1 %)``; ``ffmpeg_errors`` holds the first lines (no paths are recorded).

Limits: thresholds are conventions; an intentional hard cut or a mono-by-design file trips a flag that is information,
not an error. Long files are decoded whole; for a multi-hour upload cap with ``max_s``.
"""
from __future__ import annotations

import json
import subprocess

import numpy as np

from .audit import FLOOR_DBFS, silence_report

EDGE_SILENCE_S = 0.5
ABRUPT_LEVEL_DBFS = -50.0
ABRUPT_DROP_DB = 6.0
DUAL_MONO_DB = -90.0
ANTI_PHASE_DB = -60.0
TRUNC_S, TRUNC_FRAC = 0.25, 0.001


def _db(v: float) -> float:
    return float(10 * np.log10(v + 1e-20))


def _rms_db(x: np.ndarray) -> float:
    return _db(float(np.mean(np.square(x, dtype=np.float64)))) if len(x) else -200.0


def probe(path) -> dict:
    cmd = ["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
           "stream=channels,sample_rate,duration:format=duration", "-of", "json", str(path)]
    d = json.loads(subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=60).stdout)
    s = (d.get("streams") or [{}])[0]

    def num(v):
        try:
            return float(v)
        except (TypeError, ValueError):
            return None
    return {"channels": int(s.get("channels") or 0), "rate": int(float(s.get("sample_rate") or 0)),
            "duration_s": num((d.get("format") or {}).get("duration")) or num(s.get("duration"))}


def decode_native(path, *, max_s: float | None = None) -> tuple[np.ndarray, int, list[str]]:
    """``(samples (frames, channels) float32, rate, stderr lines)`` at the file's own channels and rate."""
    info = probe(path)
    ch, rate = max(1, info["channels"]), info["rate"] or 44100
    cmd = ["ffmpeg", "-v", "error", "-i", str(path), *(["-t", str(max_s)] if max_s else []),
           "-f", "f32le", "-acodec", "pcm_f32le", "-"]
    p = subprocess.run(cmd, capture_output=True)
    raw = p.stdout[:len(p.stdout) // (4 * ch) * (4 * ch)]
    x = np.frombuffer(raw, dtype="<f4").reshape(-1, ch).copy()
    err = [ln.strip()[:160] for ln in p.stderr.decode("utf-8", "replace").splitlines() if ln.strip()]
    return x, rate, [ln.replace(str(path), "<file>") for ln in err]


def channel_flags(x: np.ndarray, floor_db: float = FLOOR_DBFS) -> dict:
    ch = x.shape[1] if x.ndim == 2 else 1
    out = {"channels": ch, "mono_source": ch == 1, "dual_mono": False, "anti_phase": False, "silent_channel": False}
    if ch < 2:
        return out
    l, r = x[:, 0].astype(np.float64), x[:, 1].astype(np.float64)
    ll, rr = _rms_db(l), _rms_db(r)
    out["silent_channel"] = (ll > floor_db) != (rr > floor_db)
    if max(ll, rr) > floor_db and not out["silent_channel"]:
        out["dual_mono"] = _rms_db(l - r) < DUAL_MONO_DB
        out["anti_phase"] = not out["dual_mono"] and _rms_db(l + r) < ANTI_PHASE_DB and _rms_db(l - r) > floor_db
    return out


def abrupt_end(x: np.ndarray, rate: int) -> bool:
    m = x.mean(axis=1) if x.ndim == 2 else x
    n = int(0.02 * rate)
    if len(m) < rate:
        return False
    last = _rms_db(m[-n:])
    before = _rms_db(m[-int(3 * rate):-n]) if len(m) > 3 * rate else _rms_db(m[:-n])
    return bool(last > ABRUPT_LEVEL_DBFS and last >= before - ABRUPT_DROP_DB)


def preflight(path, *, max_s: float | None = None) -> dict:
    """The flags block for one source file (see module doc). Raises ``RuntimeError`` if it cannot be probed."""
    try:
        info = probe(path)
        x, rate, err = decode_native(path, max_s=max_s)
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        raise RuntimeError(f"preflight failed: {type(exc).__name__}") from exc
    dur = len(x) / rate if rate else 0.0
    sil = silence_report(x, rate)
    cont = info["duration_s"]
    short = bool(cont and max_s is None and dur < cont - max(TRUNC_S, TRUNC_FRAC * cont))
    out = {**channel_flags(x), "sample_rate": rate, "decoded_s": round(dur, 3),
           "container_s": None if cont is None else round(cont, 3),
           "lead_s": sil["lead_s"], "tail_s": sil["tail_s"], "rms_floor_dbfs": sil["rms_floor_dbfs"],
           "edge_silence": bool(sil["lead_s"] >= EDGE_SILENCE_S or sil["tail_s"] >= EDGE_SILENCE_S),
           "abrupt_end": abrupt_end(x, rate) if sil["tail_s"] < EDGE_SILENCE_S else False,
           "truncated": bool(err or short), "short_decode": short, "ffmpeg_errors": err[:3],
           "kind": "flags, not gates"}
    return out


def build(ctx) -> dict:
    """Record block ``preflight`` from the flags ``analyze.analyze`` stored in ``analysis.json`` before decoding the
    source (the record has no path to the source). Error text is reduced to a count."""
    from .schema import status_block
    pf = (ctx.caches.get("analysis") or {}).get("preflight")
    if not isinstance(pf, dict) or "channels" not in pf:
        return status_block("not_run", "source preflight not stored in analysis.json")
    out = {k: v for k, v in pf.items() if k != "ffmpeg_errors"}
    out["ffmpeg_error_count"] = len(pf.get("ffmpeg_errors") or [])
    return out
