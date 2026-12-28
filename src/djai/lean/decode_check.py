"""Is a file undecodable, or did we fail to decode it? (DJAI-658: a good song is never refused for our own failure.)

A file counts as bad only when every one of ``ATTEMPTS`` tries fails on it and the fault is not ours:

* FFmpeg names the data as bad every time; or
* it fails some other way (a message not listed, a time-out) while the same FFmpeg, on the same machine just after,
  makes and decodes a clip known to be good (``_machine_works``).

A process killed by a signal, a full machine, or a decoder that cannot do the good clip either is ours:
``DecodeFault``, never a refusal. So one bad file never costs a customer the whole mix."""
from __future__ import annotations

import re
import subprocess
import tempfile
import time
from pathlib import Path

ATTEMPTS, PAUSE_S = 3, 2.0                  # tries, and the pause before the next one (growing)
CANARY_TIMEOUT_S = 60
# what FFmpeg and FFprobe say about the data itself: enough on its own
BAD_DATA = re.compile(r"invalid data found when processing input|does not contain any stream|moov atom not found"
                      r"|failed to find two consecutive mpeg audio frames|header missing", re.IGNORECASE)
OUR_FAULT = re.compile(r"cannot allocate memory|out of memory|resource temporarily unavailable|no space left"
                       r"|too many open files|input/output error|permission denied", re.IGNORECASE)


class DecodeFault(RuntimeError):
    """We could not decode the file just now; nothing is known against it."""


class BadAudio(ValueError):
    """The file's data is bad: the decoder says so, or it fails on this file alone."""


def _machine_works() -> bool:
    """Does FFmpeg, here and now, make a second of sine wave into a WAV and decode it back?"""
    try:
        with tempfile.TemporaryDirectory() as tmp:
            clip = str(Path(tmp, "good.wav"))
            for cmd in (["ffmpeg", "-v", "error", "-nostdin", "-f", "lavfi", "-i", "sine=duration=1", clip],
                        ["ffmpeg", "-v", "error", "-nostdin", "-i", clip, "-f", "null", "-"]):
                if subprocess.run(cmd, capture_output=True, timeout=CANARY_TIMEOUT_S).returncode != 0:
                    return False
    except (subprocess.TimeoutExpired, OSError, MemoryError):
        return False
    return True


def run(cmd: list[str], *, timeout: float) -> subprocess.CompletedProcess:
    """``cmd`` (FFmpeg or FFprobe on one file, ``-v error``) until it succeeds; else ``BadAudio`` or ``DecodeFault``
    (module doc)."""
    ours = unclear = None
    for attempt in range(ATTEMPTS):
        if attempt:
            time.sleep(PAUSE_S * attempt)
        try:
            done = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=timeout)
        except subprocess.TimeoutExpired:
            unclear = "it does not finish decoding"
            continue
        except (OSError, MemoryError) as exc:
            ours = type(exc).__name__
            continue
        if done.returncode == 0:
            return done
        said = done.stderr or ""
        # a negative code: killed by a signal; 255: FFmpeg's own answer to one
        if done.returncode < 0 or done.returncode == 255 or OUR_FAULT.search(said):
            ours = f"exit {done.returncode}"
        elif not BAD_DATA.search(said):
            unclear = "the decoder cannot read it"
    if not ours and unclear and not _machine_works():
        ours = "it fails on a good clip too"
    if ours:
        raise DecodeFault(f"the decoder did not finish ({ours})")       # no path, no FFmpeg text: job.json keeps it
    raise BadAudio(f"not a decodable audio file: {unclear}" if unclear else "not a decodable audio file")


def audio_seconds(path: str | Path, *, timeout: float = 120) -> float:
    """The seconds of audio the decoder yields (0 for none): decoded to nothing, which runs far faster than real time."""
    done = run(["ffmpeg", "-v", "error", "-nostdin", "-i", str(path), "-vn", "-f", "null", "-progress", "pipe:1",
                "-nostats", "-"], timeout=timeout)
    times = [int(line.split("=")[1]) for line in done.stdout.splitlines()
             if line.startswith("out_time_us=") and line.split("=")[1].lstrip("-").isdigit()]
    return max(times, default=0) / 1e6
