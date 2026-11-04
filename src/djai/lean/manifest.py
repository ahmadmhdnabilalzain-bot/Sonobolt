"""What made a mix: code version, library versions, song analyses and settings (audit P4).

``mix.render`` writes this into ``mix_report.json`` under ``manifest``; ``cli.render_songs``
adds the songs and its own settings. With it, a finding on a mix can be replayed on the
same code. An image without git gets its commit from ``DJAI_BUILD_SHA``. Holds no clock
reading, so a repeat render stays byte-identical on one commit.
"""
from __future__ import annotations

import os
import platform
import subprocess
from functools import lru_cache
from importlib import metadata
from pathlib import Path

from .. import __version__

PACKAGES = ("numpy", "scipy", "librosa", "numba", "llvmlite", "soundfile", "soxr", "pyloudnorm",
            "demucs", "beat-this", "faster-whisper", "ctranslate2", "torch", "torchaudio")


def _run(*cmd: str) -> str | None:
    """A command's trimmed output, or None if it is missing or fails."""
    try:
        done = subprocess.run(cmd, capture_output=True, text=True, timeout=10, check=True)
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout.strip()


def code_version() -> dict:
    """``DJAI_BUILD_SHA``, else this checkout's git commit, else the package version."""
    built = os.environ.get("DJAI_BUILD_SHA")
    if built:
        return {"commit": built}
    here = str(Path(__file__).parent)
    commit = _run("git", "-C", here, "rev-parse", "HEAD")
    if not commit:
        return {"package_version": __version__}
    # a commit alone would misdescribe a mix rendered from edited code
    return {"commit": commit, "uncommitted_changes": bool(_run("git", "-C", here, "status", "--porcelain", "--", "."))}


@lru_cache(maxsize=1)
def dependency_versions() -> dict:
    """Python, FFmpeg (Rubber Band comes with it) and the installed audio and model packages."""
    versions = {"python": platform.python_version()}
    banner = _run("ffmpeg", "-version")
    versions["ffmpeg"] = banner.split()[2] if banner else None
    for name in PACKAGES:
        try:
            versions[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            pass
    return versions


def song_versions(record: dict) -> dict:
    """Which analysis one song's deck came from (an ``analysis.json`` record). No file hash:
    ``mix_report.json`` outlives the audio, and retention removes song fingerprints on purpose
    (``web/retention.py``)."""
    return {"analysis_version": record.get("version", 1),
            "stems_model": (record.get("stems") or {}).get("model"),
            "lyrics_model": (record.get("lyrics") or {}).get("model")}


def run_manifest(settings: dict) -> dict:
    return {"code": code_version(), "dependencies": dependency_versions(), "settings": settings}
