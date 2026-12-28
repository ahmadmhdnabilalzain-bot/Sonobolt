"""A built intro kept on disk, so that it can be heard later without building it again, until it is decided.

A decided song (approved or rejected, DJAI-655) loses the kept build (hundreds of MB) and gets a mark, so that it is not
built again without being asked.

Limit: a pickle of the engine's own objects, to be read only from a folder this machine wrote, by the same code.
"""
from __future__ import annotations

import json
import os
import pickle
from pathlib import Path

NAME = "built.pkl"
DECIDED = "decided.json"


def save(work: Path, state: dict) -> None:
    work.mkdir(parents=True, exist_ok=True)
    part = work / f"{NAME}.part"
    part.write_bytes(pickle.dumps(state, protocol=pickle.HIGHEST_PROTOCOL))
    os.replace(part, work / NAME)


def drop(work: Path) -> None:
    """A new build starts: what an earlier one kept or decided is no longer this song's."""
    for name in (NAME, f"{NAME}.part", DECIDED):
        (work / name).unlink(missing_ok=True)


def load(work: Path) -> dict:
    """Raises ``FileNotFoundError`` when the song was not built."""
    return pickle.loads((work / NAME).read_bytes())


def close(work: Path, song: str, decision: str) -> None:
    """The song (``song``: a digest of its file) is decided: mark it, then delete the kept build."""
    work.mkdir(parents=True, exist_ok=True)
    (work / DECIDED).write_text(json.dumps({"song": song, "decision": decision}), encoding="utf-8")
    for name in (NAME, f"{NAME}.part"):
        (work / name).unlink(missing_ok=True)


def decided(work: Path, song: str) -> str | None:
    """The decision on this very file, or None."""
    try:
        found = json.loads((work / DECIDED).read_text(encoding="utf-8"))
        return found["decision"] if found["song"] == song else None
    except (OSError, ValueError, KeyError, TypeError):
        return None
