"""Uploads are untrusted: ffprobe says what a file is before ffmpeg decodes it. Only plain audio containers, only the
local file itself (no playlists, no addresses), and never more samples than the length limit."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import numpy as np

from .. import SAMPLE_RATE, ModelError

FORMATS = "wav,mp3,flac,ogg,mov,aac,aiff"                   # demuxer names; mov covers mp4 and m4a
SAFE = ["-protocol_whitelist", "file", "-format_whitelist", "wav,mp3,flac,ogg,mov,mp4,m4a,3gp,3g2,mj2,aac,aiff"]
TIMEOUT_S = 120


class BadAudio(ModelError):
    """The upload is not audio this service takes. The message carries no file or tag text."""


def probe(path: Path, max_seconds: float) -> float:
    """The duration in seconds, or BadAudio."""
    cmd = ["ffprobe", "-v", "error", *SAFE, "-show_entries", "format=format_name,duration:stream=codec_type",
           "-of", "json", str(path)]
    try:
        out = subprocess.run(cmd, check=True, capture_output=True, timeout=TIMEOUT_S).stdout
        info = json.loads(out)
        names = info["format"]["format_name"].split(",")
        seconds = float(info["format"]["duration"])
        audio = any(s.get("codec_type") == "audio" for s in info.get("streams", []))
    except (subprocess.SubprocessError, OSError, ValueError, KeyError):
        raise BadAudio("this is not a readable audio file") from None
    if not audio or not set(names) & set(FORMATS.split(",")):
        raise BadAudio("only wav, mp3, flac, ogg, m4a, aac and aiff audio is accepted")
    if not 0 < seconds <= max_seconds:
        raise BadAudio(f"the audio is longer than the limit of {max_seconds:.0f} s")
    return seconds


def decode(path: Path, max_seconds: float) -> np.ndarray:
    """(frames, 2) float32 at 44.1 kHz."""
    probe(path, max_seconds)
    cmd = ["ffmpeg", "-v", "error", "-nostdin", *SAFE, "-i", str(path), "-map", "0:a:0", "-t", str(max_seconds + 1),
           "-f", "f32le", "-acodec", "pcm_f32le", "-ac", "2", "-ar", str(SAMPLE_RATE), "-"]
    try:
        raw = subprocess.run(cmd, check=True, capture_output=True, timeout=TIMEOUT_S * 3).stdout
    except (subprocess.SubprocessError, OSError):
        raise BadAudio("the audio could not be decoded") from None
    x = np.frombuffer(raw, dtype="<f4").reshape(-1, 2).copy()
    if not len(x) or len(x) > max_seconds * SAMPLE_RATE:       # a header may understate the length
        raise BadAudio(f"the audio is empty or longer than the limit of {max_seconds:.0f} s")
    if not np.isfinite(x).all():
        raise BadAudio("the audio holds values that are not numbers")
    return x
