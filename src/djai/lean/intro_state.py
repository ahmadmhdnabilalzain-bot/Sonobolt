"""What is kept of a built intro, a few MB a song, until it is decided (DJAI-655).

``kept.json`` says how to build it again from its stems (the request, the tracked beats, the versions asked for), so no
song or stem array is stored. Beside it lie the mono FLACs the questions and the trap set need (``intro_keep``). A
decided song (approved or rejected) loses both and gets a mark, so that it is not built again without being asked.

Limit: the audio is 16-bit and mono; a rebuild needs the stems where they were.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np
import soundfile as sf

NOTE = "kept.json"
DECIDED = "decided.json"
AUDIO = ("clip", "vocals", "voice", "melody", "expected", "song")
WORK_SCRATCH = ("*.wav", "*.png", "*.npy", "built.pkl*")      # what a build or a listen leaves that nothing reads again


def _plain(value):
    return value.item() if isinstance(value, np.generic) else value.tolist() if isinstance(value, np.ndarray) else str(value)


def note(work: Path, meta: dict) -> None:
    work.mkdir(parents=True, exist_ok=True)
    part = work / f"{NOTE}.part"
    part.write_text(json.dumps(meta, default=_plain), encoding="utf-8")
    os.replace(part, work / NOTE)


def load(work: Path) -> dict:
    """Raises ``FileNotFoundError`` when the song was not built."""
    return json.loads((work / NOTE).read_text(encoding="utf-8"))


def put(work: Path, name: str, mono: np.ndarray | None, rate: int) -> None:
    work.mkdir(parents=True, exist_ok=True)
    path = work / f"{name}.flac"
    path.unlink(missing_ok=True)
    if mono is not None and len(mono):
        sf.write(path, np.clip(mono, -1.0, 1.0), rate, format="FLAC", subtype="PCM_16")


def audio(work: Path, name: str) -> tuple[np.ndarray, int] | None:
    path = work / f"{name}.flac"
    return sf.read(path, dtype="float32") if path.exists() else None


def tidy(work: Path) -> None:
    """The scratch audio and pictures under ``work`` go; reports and cached words stay."""
    for pattern in WORK_SCRATCH:
        for path in work.rglob(pattern):
            path.unlink(missing_ok=True)


def _forget(work: Path) -> None:
    for name in (NOTE, *(f"{a}.flac" for a in AUDIO)):
        (work / name).unlink(missing_ok=True)


def drop(work: Path) -> None:
    """A new build starts: what an earlier one kept or decided is no longer this song's."""
    _forget(work)
    (work / DECIDED).unlink(missing_ok=True)
    (work / "built.pkl").unlink(missing_ok=True)


def close(work: Path, song: str, decision: str) -> None:
    """The song (``song``: a digest of its file) is decided: mark it, then delete what was kept."""
    work.mkdir(parents=True, exist_ok=True)
    (work / DECIDED).write_text(json.dumps({"song": song, "decision": decision}), encoding="utf-8")
    _forget(work)
    tidy(work)


def decided(work: Path, song: str) -> str | None:
    """The decision on this very file, or None."""
    try:
        found = json.loads((work / DECIDED).read_text(encoding="utf-8"))
        return found["decision"] if found["song"] == song else None
    except (OSError, ValueError, KeyError, TypeError):
        return None
