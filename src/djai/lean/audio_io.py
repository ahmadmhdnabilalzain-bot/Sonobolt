"""Audio decode/encode helpers (FFmpeg + soundfile)."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import numpy as np
import soundfile as sf

from . import SAMPLE_RATE


def to_mono(x: np.ndarray) -> np.ndarray:
    """Channel mean as float32; a mono signal passes through."""
    x = np.asarray(x, dtype=np.float32)
    return x.mean(axis=1) if x.ndim == 2 else x


def load(path: str | Path, rate: int = SAMPLE_RATE) -> np.ndarray:
    """Decode any FFmpeg-readable file to float32 stereo (frames, 2)."""
    path = Path(path)
    if path.suffix.lower() == ".wav":
        data, sr = sf.read(str(path), dtype="float32", always_2d=True)
        if sr == rate:
            return _stereo(data)
    cmd = ["ffmpeg", "-v", "error", "-i", str(path), "-f", "f32le", "-acodec", "pcm_f32le",
           "-ac", "2", "-ar", str(rate), "-"]
    raw = subprocess.run(cmd, check=True, capture_output=True).stdout
    return np.frombuffer(raw, dtype="<f4").reshape(-1, 2).copy()


def _stereo(data: np.ndarray) -> np.ndarray:
    if data.shape[1] == 1:
        data = np.repeat(data, 2, axis=1)
    return np.ascontiguousarray(data[:, :2], dtype=np.float32)


def save_wav(path: str | Path, pcm: np.ndarray, rate: int = SAMPLE_RATE) -> None:
    sf.write(str(path), pcm, rate, subtype="FLOAT")


# DJAI-272: the delivered file names no tool or version. No metadata is copied from the input, and the bitexact flags keep
# the muxer's "encoder" tag (TSSE "Lavf<version>") and the codec's version string out. The 4-byte "Lavf" vendor mark in
# the LAME/Info header stays: it is what tells a decoder the encoder delay, so without it the mix would not line up.
MP3_CLEAN = ["-map_metadata", "-1", "-fflags", "+bitexact", "-flags:a", "+bitexact"]


def encode_mp3(wav: str | Path, mp3: str | Path, bitrate: str = "320k") -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(wav), *MP3_CLEAN, "-codec:a", "libmp3lame",
                    "-b:a", bitrate, str(mp3)], check=True)


def decode_to_wav(src: str | Path, wav: str | Path) -> None:
    """Decode a file (an MP3, say) to a float32 WAV; FFmpeg trims the encoder delay, so it lines up with the source."""
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-c:a", "pcm_f32le", "-f", "wav", str(wav)],
                   check=True)


def _ebur128(path: str | Path, options: str) -> list[str]:
    """Report lines of FFmpeg's ebur128 filter. The per-frame log goes to ``verbose`` (hidden here): ``quiet`` only exists
    since FFmpeg 6, and older ones then report a peak of -inf, which would pass every ceiling."""
    done = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-map", "0:a:0", "-af",
                           f"ebur128={options}framelog=verbose", "-f", "null", "-"], capture_output=True, text=True)
    if done.returncode:
        raise RuntimeError(f"FFmpeg could not measure the loudness: {done.stderr.strip()[-300:]}")
    return [line.strip() for line in done.stderr.splitlines()]


def true_peak_dbtp(path: str | Path) -> float:
    """EBU R128 true peak of a file via FFmpeg's ebur128 filter."""
    lines = _ebur128(path, "peak=true:")
    for i, line in enumerate(lines):
        if line.startswith("True peak:"):
            for nxt in lines[i + 1:i + 3]:
                if nxt.startswith("Peak:"):
                    return float(nxt.split()[1])
    raise RuntimeError("FFmpeg did not report a true peak")


def integrated_lufs(path: str | Path) -> float:
    for line in _ebur128(path, ""):
        if line.startswith("I:"):
            return float(line.split()[1])
    raise RuntimeError("FFmpeg did not report integrated loudness")


def write_json(path: str | Path, value) -> None:
    Path(path).write_text(json.dumps(value, indent=1, ensure_ascii=False))
