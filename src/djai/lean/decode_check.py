"""Is a file undecodable, or did we fail to decode it? (DJAI-658: a good song is never refused for our own failure.)

A file counts as bad only when every one of ``ATTEMPTS`` tries ends with FFmpeg itself saying the data is bad. A
killed or timed-out process, a full machine, or anything else it says is ours: ``DecodeFault``, never a refusal."""
from __future__ import annotations

import re
import subprocess
import time
from pathlib import Path

ATTEMPTS, PAUSE_S = 3, 2.0                  # tries, and the pause before the next one (growing)
# what FFmpeg and FFprobe say about the data itself; anything not listed is not held against the file
BAD_DATA = re.compile(r"invalid data found when processing input|does not contain any stream|moov atom not found"
                      r"|failed to find two consecutive mpeg audio frames|header missing", re.IGNORECASE)
OUR_FAULT = re.compile(r"cannot allocate memory|out of memory|resource temporarily unavailable|no space left"
                       r"|too many open files|input/output error|permission denied", re.IGNORECASE)


class DecodeFault(RuntimeError):
    """We could not decode the file just now; nothing is known against it."""


class BadAudio(ValueError):
    """FFmpeg says, on every try, that the file's data is bad."""


def run(cmd: list[str], *, timeout: float) -> subprocess.CompletedProcess:
    """``cmd`` (FFmpeg or FFprobe on one file, ``-v error``) until it succeeds. ``BadAudio`` when every try ends in a
    verdict on the data, ``DecodeFault`` when any try failed for a reason of ours and none succeeded."""
    ours = None
    for attempt in range(ATTEMPTS):
        if attempt:
            time.sleep(PAUSE_S * attempt)
        try:
            done = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=timeout)
        except (subprocess.TimeoutExpired, OSError, MemoryError) as exc:
            ours = type(exc).__name__
            continue
        if done.returncode == 0:
            return done
        said = done.stderr or ""
        # a negative code: killed by a signal; 255: FFmpeg's own answer to one
        if done.returncode < 0 or done.returncode == 255 or OUR_FAULT.search(said) or not BAD_DATA.search(said):
            ours = f"exit {done.returncode}"
    if ours:
        raise DecodeFault(f"the decoder did not finish ({ours})")       # no path, no FFmpeg text: job.json keeps it
    raise BadAudio("not a decodable audio file")


def audio_seconds(path: str | Path, *, timeout: float = 120) -> float:
    """The seconds of audio the decoder yields (0 for none): decoded to nothing, which runs far faster than real time."""
    done = run(["ffmpeg", "-v", "error", "-nostdin", "-i", str(path), "-vn", "-f", "null", "-progress", "pipe:1",
                "-nostats", "-"], timeout=timeout)
    times = [int(line.split("=")[1]) for line in done.stdout.splitlines()
             if line.startswith("out_time_us=") and line.split("=")[1].lstrip("-").isdigit()]
    return max(times, default=0) / 1e6
