"""A built intro kept on disk, so that it can be heard later without building it again.

Limit: a pickle of the engine's own objects, to be read only from a folder this machine wrote, by the same code.
"""
from __future__ import annotations

import os
import pickle
from pathlib import Path

NAME = "built.pkl"


def save(work: Path, state: dict) -> None:
    work.mkdir(parents=True, exist_ok=True)
    part = work / f"{NAME}.part"
    part.write_bytes(pickle.dumps(state, protocol=pickle.HIGHEST_PROTOCOL))
    os.replace(part, work / NAME)


def drop(work: Path) -> None:
    """A new build starts: what an earlier one kept is no longer this song's build."""
    (work / NAME).unlink(missing_ok=True)


def load(work: Path) -> dict:
    """Raises ``FileNotFoundError`` when the song was not built."""
    return pickle.loads((work / NAME).read_bytes())
