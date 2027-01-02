"""Made tracks kept from one render to the next: in memory, and on disk for the next process (a revision is a new run).

A track is found by a hash of all that went into it. On disk it is only kept when that can be told again another day: the
song is a folder (told apart by its files' sizes and times) and the instrument is this code's own, whose fingerprint (every
source and data file that makes sound, and which synthesizer is installed) is part of the name, so that a changed instrument
is made anew. The folder is outside
the checkout: ``DJAI_PRODUCER_CACHE``, else ``~/.cache/djai/producer_tracks``; ``off`` keeps nothing on disk.
"""
from __future__ import annotations

import hashlib
import os
from collections import OrderedDict
from functools import lru_cache
from pathlib import Path

import numpy as np
import scipy

from . import surge_door
from .render_track import Built

LEAN = Path(__file__).resolve().parents[1]
MAKES_SOUND = ("producer/**/*.py", "producer/**/*.json", "producer/**/*.toml", "daw/*.py", "booth/fx_*.py", "booth/song.py",
               "stretch.py", "mastering.py")
NOT_SOUND = ("checks.py", "checks_steps.py", "gate.py", "voice_out.py", "agent.py", "__main__.py")    # judge or call, never make
MEMORY_BYTES, DISK_BYTES = 1_200_000_000, 4_000_000_000


@lru_cache(maxsize=1)
def fingerprint() -> str:
    """What the sound is made with, as it is on this machine now."""
    said = hashlib.sha256(f"{np.__version__} {scipy.__version__}".encode())
    for path in sorted(p for pattern in MAKES_SOUND for p in LEAN.glob(pattern) if p.name not in NOT_SOUND):
        said.update(path.relative_to(LEAN).as_posix().encode())
        said.update(path.read_bytes())
    # a sound that plays on Surge XT, or a rack that takes other layers with it, is another sound without it
    pin = surge_door.home() / "pin"
    said.update(f"surge {surge_door.ready()} {pin.read_text() if surge_door.ready() and pin.is_file() else ''}".encode())
    return said.hexdigest()


def folder() -> Path | None:
    asked = os.environ.get("DJAI_PRODUCER_CACHE")
    if asked is None:
        return Path.home() / ".cache" / "djai" / "producer_tracks"
    return None if asked.strip().lower() in ("", "off") else Path(asked)


class Cache:
    """The longest unused are dropped first: in memory past ``budget`` bytes, on disk past ``disk_budget``. ``folder``:
    None keeps nothing on disk."""

    def __init__(self, budget: int = MEMORY_BYTES, folder: Path | None = None, disk_budget: int = DISK_BYTES):
        self.budget, self.size, self.kept = budget, 0, OrderedDict()
        self.folder, self.disk_budget = None if folder is None else Path(folder), disk_budget

    def get(self, key: str, lasting: bool = False) -> Built | None:
        if key in self.kept:
            self.kept.move_to_end(key)
            return self.kept[key][0]
        if not (lasting and self.folder):
            return None
        path = self.folder / f"{key}.npz"
        try:
            with np.load(path, allow_pickle=False) as d:
                loud = float(d["loud"])
                built = Built(int(d["start"]), int(d["length"]), d["runs"], d["data"], None if np.isnan(loud) else loud, d["bands"],
                              tuple(str(s) for s in d["said"]))
            os.utime(path)
        except (OSError, ValueError, KeyError):       # not there, or half a file of an interrupted run: it is made again
            return None
        self._hold(key, built, None)
        return built

    def put(self, key: str, built: Built, owner=None, lasting: bool = False) -> None:
        """``owner``: held with the track so that an identity made from ``id`` stays its own."""
        self._hold(key, built, owner)
        if not (lasting and self.folder):
            return
        part = self.folder / f"{key}.{os.getpid()}.part"
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            with open(part, "wb") as f:
                np.savez(f, start=built.start, length=built.length, runs=built.runs, data=built.data, bands=built.bands,
                         loud=np.nan if built.loud is None else built.loud, said=np.array(built.said, dtype=str))
            os.replace(part, self.folder / f"{key}.npz")
            self._prune()
        except OSError:                                # a full or read-only disk costs time later, nothing of the remix now
            part.unlink(missing_ok=True)

    def _hold(self, key: str, built: Built, owner) -> None:
        if key in self.kept or built.nbytes > self.budget:
            return
        self.kept[key] = (built, owner)
        self.size += built.nbytes
        while self.size > self.budget:
            self.size -= self.kept.popitem(last=False)[1][0].nbytes

    def _prune(self) -> None:
        files = sorted(((p.stat().st_mtime, p.stat().st_size, p) for p in self.folder.glob("*.npz")), reverse=True)
        total = 0
        for _, size, path in files:
            total += size
            if total > self.disk_budget:
                path.unlink(missing_ok=True)
