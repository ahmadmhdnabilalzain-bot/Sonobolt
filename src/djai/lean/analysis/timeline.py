"""Timeline contract and hot-start padding (BUILD-LIST items 2 and 3).

**Item 2, encoder delay / playback lead** (sources 360 F13, 356 F18, 359 F11). The beat grid is measured on the
ffmpeg decode of a file. ffmpeg trims the MP3 encoder delay (using the LAME/Info header); a browser decoder may
not. ``playback_lead_ms`` is how much *later* than the analysis timeline a decoder that does **not** trim
would put every event, so the site can add it to the grid overlay when its decoder is known not to trim.

Rules (from ``ffprobe`` stream ``start_time``; own implementation of the published idea):

* lossless (PCM, FLAC, ALAC, ...) -> 0;
* MP3 whose ``start_time`` is above 1 ms (a LAME/Xing/Info header carries the delay) -> ``start_time`` plus one
  frame (1152 samples, 576 below 32 kHz): the delay itself plus the frame that holds the header, which a
  non-trimming decoder renders as silence;
* MP3 with ``start_time`` 0 (no gapless header; ffmpeg and a naive decoder agree) -> 0;
* other lossy codecs -> the container ``start_time`` (priming), else 0. Browser behaviour for these is not
  measured here; the block says so;
* ``start_time`` missing or ``N/A`` -> 0 with ``gapless_info`` null and a warning (an explicit assumption in the
  record, not a silent default).

**Item 3, hot-start padding** (sources 360 F7, 349 G8). A frame-based tracker that starts from zero state can
swallow a kick at sample 0; Mix and Intros cuts start at full level, so that is the normal case for them. If the
mean absolute level of the first 10 ms is above 0.005, ``PAD_MS`` of silence is prepended before tracking and the
beats are mapped back afterwards (pad subtracted, beats inside the pad dropped, a beat landing up to an eighth of
a beat before 0 clamped to 0). Tracks that fade in are not padded. The half-beat check
(``beat_grid.half_beat_check``) reads the original audio, never the padded copy, so the pad cannot inflate its
gating ratio.

Limits: the lead figures follow the container's own header; which browsers trim is not measured here. The
padding rule's threshold is a published constant, not tuned on our songs.
"""
from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from .schema import status_block

LOSSLESS = ("pcm_", "flac", "alac", "wavpack", "tta", "ape")
GAPLESS_MIN_MS = 1.0
HOT_LEVEL = 0.005
HOT_WINDOW_S = 0.010
PAD_MS = 50.0
CLAMP_BEAT_FRAC = 1.0 / 8.0


# ------------------------------------------------------------------------------------ playback lead
def frame_samples(codec: str, rate: int | None) -> int:
    """Samples per MP3 frame (MPEG-1 layer III 1152, MPEG-2/2.5 576)."""
    return 576 if rate and rate < 32000 else 1152


def lead_from_probe(probe: dict) -> dict:
    """The timeline block from parsed ``ffprobe -of json -show_entries stream=...`` output (pure, so canned
    probe output can be tested)."""
    streams = [s for s in (probe or {}).get("streams", []) if isinstance(s, dict)]
    s = streams[0] if streams else {}
    codec = str(s.get("codec_name") or "unknown")
    try:
        rate = int(s.get("sample_rate")) if s.get("sample_rate") not in (None, "N/A") else None
    except (TypeError, ValueError):
        rate = None
    warnings: list[str] = []
    start_ms = None
    raw = s.get("start_time")
    if raw not in (None, "N/A", ""):
        try:
            start_ms = float(raw) * 1000.0
        except (TypeError, ValueError):
            warnings.append("start_time unreadable")
    else:
        warnings.append("start_time missing: lead assumed 0 (decoder assumed to trim)")
    frame_ms = frame_samples(codec, rate) / rate * 1000.0 if rate else None
    gapless = False if codec.startswith(LOSSLESS) else (None if start_ms is None else start_ms > GAPLESS_MIN_MS)
    assumption = None
    if codec.startswith(LOSSLESS):
        lead = 0.0
        assumption = "lossless: no encoder delay"
    elif start_ms is None:
        lead = 0.0
        assumption = "no start_time: the decoder is assumed to trim, lead 0"
    elif codec == "mp3":
        if gapless and frame_ms is not None:
            lead = start_ms + frame_ms
        else:
            lead = 0.0
            assumption = "mp3 without a gapless header: ffmpeg and a plain decoder agree"
    else:
        lead = max(start_ms, 0.0)
        assumption = f"{codec}: lead taken from the container start_time; decoder behaviour not measured"
    block = {"analysis_decoder": "ffmpeg", "codec": codec, "sample_rate": rate,
             "start_time_ms": None if start_ms is None else round(start_ms, 3),
             "frame_ms": None if frame_ms is None else round(frame_ms, 3), "gapless_info": gapless,
             "playback_lead_ms": round(lead, 3), "assumption": assumption, "warnings": warnings}
    return block


def probe(path: str | Path) -> dict:
    """Run ffprobe on ``path`` (first audio stream); raises ``RuntimeError`` if it cannot."""
    cmd = ["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
           "stream=codec_name,sample_rate,start_time", "-of", "json", str(path)]
    try:
        out = subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=60).stdout
        return json.loads(out)
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        raise RuntimeError(f"ffprobe failed: {type(exc).__name__}") from exc


def playback_lead_ms(path: str | Path) -> dict:
    """``lead_from_probe(probe(path))``: ``{"playback_lead_ms", "gapless_info", "codec", ...}``."""
    return lead_from_probe(probe(path))


def analysis_to_playback_s(t_s, lead_ms: float):
    """A time on the analysis (ffmpeg) timeline as the time a non-trimming decoder plays it."""
    return np.asarray(t_s, float) + lead_ms / 1000.0 if not np.isscalar(t_s) else float(t_s) + lead_ms / 1000.0


def build(ctx) -> dict:
    """Record block ``timeline`` for the delivered file; a status block when there is no file to probe."""
    path = getattr(ctx, "audio_path", None)
    if path is None or not Path(path).is_file():
        return status_block("not_run", "no audio file given to probe")
    try:
        return playback_lead_ms(path)
    except RuntimeError as exc:
        return status_block("failed", str(exc))


# ------------------------------------------------------------------------------------ hot start
def is_hot_start(x: np.ndarray, rate: int, *, level: float = HOT_LEVEL, window_s: float = HOT_WINDOW_S) -> bool:
    """True if the mean absolute level of the first ``window_s`` is above ``level`` (audio already running)."""
    y = np.asarray(x, np.float64)
    y = y.mean(axis=1) if y.ndim == 2 else y
    n = max(1, int(round(window_s * rate)))
    return bool(len(y) and np.abs(y[:n]).mean() > level)


def pad_hot_start(x: np.ndarray, rate: int, *, pad_ms: float = PAD_MS, force: bool | None = None
                  ) -> tuple[np.ndarray, float]:
    """``(audio, pad_s)``: ``pad_ms`` of silence prepended when the start is hot (or ``force``), else unchanged
    and 0.0."""
    hot = is_hot_start(x, rate) if force is None else force
    if not hot:
        return x, 0.0
    n = int(round(pad_ms * 1e-3 * rate))
    pad = np.zeros((n,) + np.shape(x)[1:], dtype=np.asarray(x).dtype)
    return np.concatenate([pad, np.asarray(x)], axis=0), n / rate


def unpad_beats(times: np.ndarray, pad_s: float, period_s: float) -> tuple[np.ndarray, dict]:
    """Map beat (or downbeat) times of the padded audio back: subtract the pad, drop times more than an eighth of
    a beat before 0, clamp those between that and 0 to 0 (the track starts on the beat)."""
    t = np.asarray(times, float) - pad_s
    tol = CLAMP_BEAT_FRAC * period_s
    dropped = int((t < -tol).sum())
    clamped = int(((t < 0) & (t >= -tol)).sum())
    t = t[t >= -tol]
    return np.maximum(t, 0.0), {"dropped": dropped, "clamped": clamped}


def estimate_beats_hot_start(path: str | Path, estimate=None, *, rate: int | None = None) -> tuple[np.ndarray, np.ndarray, dict]:
    """The ``grid.estimate_beats`` wrapper: ``estimate(path) -> (beats, downbeats)`` is run on the file, or, when
    it starts hot, on a copy with 50 ms of silence prepended (a temporary WAV, deleted afterwards).

    Returns ``(beats, downbeats, info)``; ``info`` is the record's ``hot_start`` block:
    ``{"padded", "pad_ms", "level", "dropped_beats", "clamped_beats"}``. ``estimate`` defaults to
    ``grid.estimate_beats``."""
    import soundfile as sf

    from .. import audio_io
    if estimate is None:
        from ..grid import estimate_beats as estimate
    rate = rate or audio_io.SAMPLE_RATE
    x = audio_io.load(path, rate)
    level = float(np.abs(x.mean(axis=1)[:max(1, int(HOT_WINDOW_S * rate))]).mean()) if len(x) else 0.0
    info = {"padded": False, "pad_ms": 0.0, "level": round(level, 5), "dropped_beats": 0, "clamped_beats": 0}
    if not is_hot_start(x, rate):
        b, d = estimate(str(path))
        return np.asarray(b, float), np.asarray(d, float), info
    padded, pad_s = pad_hot_start(x, rate, force=True)
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td) / "padded.wav"
        sf.write(str(tmp), padded, rate, subtype="FLOAT")
        b, d = estimate(str(tmp))
    b, d = np.asarray(b, float), np.asarray(d, float)
    period = float(np.median(np.diff(b))) if len(b) > 1 else 0.5
    nb, ib = unpad_beats(b, pad_s, period)
    nd, idn = unpad_beats(d, pad_s, period)
    info.update(padded=True, pad_ms=round(pad_s * 1000, 3), dropped_beats=ib["dropped"],
                clamped_beats=ib["clamped"])
    return nb, nd, info
