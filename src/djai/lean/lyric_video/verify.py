"""What a finished lyric video is, measured from the file itself: format, real frame rate, audio against its source."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import numpy as np

_RATE = 48000


def probe(path: str | Path) -> dict:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                          "stream=codec_type,codec_name,profile,width,height,avg_frame_rate,r_frame_rate,nb_frames,"
                          "start_time,duration,has_b_frames,pix_fmt,color_space,sample_rate,channels,bit_rate:format=duration,"
                          "size:format_tags", "-of", "json", str(path)], capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def first_video_pts(path: str | Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "frame=pts_time",
                          "-read_intervals", "%+#1", "-of", "csv=p=0", str(path)], capture_output=True, text=True, check=True).stdout
    return float(out.strip().splitlines()[0].strip(","))


def decode_audio(path: str | Path, seconds: float | None = None) -> np.ndarray:
    """Mono float64, as a player gets it: after the container's start offset, edit lists honoured."""
    cmd = ["ffmpeg", "-v", "error", "-i", str(path), "-map", "a:0", "-vn"]
    if seconds:
        cmd += ["-t", str(seconds)]
    cmd += ["-ac", "1", "-ar", str(_RATE), "-f", "f64le", "pipe:1"]
    return np.frombuffer(subprocess.run(cmd, capture_output=True, check=True).stdout, np.float64)


def audio_against_source(video: str | Path, source: str | Path, seconds: float = 60.0) -> dict:
    """Offset (positive: the video's audio is late), level change, and how far the residual sits under the signal. An
    AAC encode is not byte-identical to its source; this says how close it is and that nothing processed the level."""
    a, b = decode_audio(video, seconds), decode_audio(source, seconds)
    n = min(len(a), len(b))
    a0, b0 = a[:n], b[:n]
    size = 2 ** int(np.ceil(np.log2(2 * n)))
    xc = np.fft.irfft(np.fft.rfft(a0, size) * np.conj(np.fft.rfft(b0, size)), size)
    lag = int(np.argmax(np.concatenate((xc[-_RATE // 4:], xc[:_RATE // 4])))) - _RATE // 4
    if lag >= 0:
        x, y = a0[lag:], b0[:n - lag]
    else:
        x, y = a0[:n + lag], b0[-lag:]
    gain = float(np.dot(x, y) / max(np.dot(y, y), 1e-12))
    res = x - y
    return {"offset_ms": round(lag / _RATE * 1000, 3), "gain_db": round(20 * np.log10(abs(gain) + 1e-12), 3),
            "residual_db": round(10 * np.log10((np.mean(res ** 2) + 1e-20) / (np.mean(y ** 2) + 1e-20)), 1),
            "seconds_compared": round(n / _RATE, 2)}


def frame_motion(path: str | Path, frame: tuple[int, int]) -> dict:
    """Per-frame change at full size on the luma plane. A 30 fps source doubled to 60 would change only on every other
    frame, so its odd and even steps would differ wildly and half its frames would be exact repeats."""
    w, h = frame
    proc = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(path), "-map", "v:0", "-f", "rawvideo", "-pix_fmt", "gray",
                             "pipe:1"], stdout=subprocess.PIPE, bufsize=w * h)
    size = w * h
    prev = None
    diffs = []
    while True:
        buf = proc.stdout.read(size)
        if len(buf) < size:
            break
        cur = np.frombuffer(buf, np.uint8)
        if prev is not None:
            diffs.append(float(np.mean(np.abs(cur.astype(np.int16) - prev.astype(np.int16)))))
        prev = cur
    proc.wait()
    d = np.asarray(diffs)
    return {"frames": len(d) + 1, "exact_repeats": int(np.sum(d == 0.0)), "mean_step": round(float(d.mean()), 4),
            "even_step": round(float(d[::2].mean()), 4), "odd_step": round(float(d[1::2].mean()), 4)}
