"""The job's stem step: ``splitter.mega``, our own splitter. It must be safe to call twice, because a failed step is
retried once and a job can resume after a restart."""
from __future__ import annotations

from pathlib import Path
from typing import Callable

from .. import splitter

Log = Callable[[str], None]
Progress = Callable[[float], None]


def separate(source: Path, track_dir: Path, duration_s: float, *, log: Log, progress: Progress) -> dict:
    splitter.mega(source, track_dir / "stems", log=log, progress=progress)
    progress(1.0)
    return {"stems": "mega"}


def seconds_needed(audio_s: float) -> float | None:
    """How long the splitter takes on this server; None on a GPU, where nothing has been measured."""
    from djai.lean import stems_local      # deferred: the web layer must not load the audio stack at import
    return stems_local.seconds_needed(audio_s)
