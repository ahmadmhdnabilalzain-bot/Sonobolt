"""The one place that runs the stem splitter, for the command line (``analyze.separate``) and the web app.

It is our own, Mega53: ``splitter_service.client.split_song``, on our server (``DJAI_SPLITTER_URL``) or in this process.
There is no other and nothing to switch. It writes ``drums``, ``bass``, ``other`` and ``vocals`` (``.wav``), with the
delivered ``instrumental`` and ``beat_bass``, under ``<stems>/htdemucs/mega/``.
"""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

FOLDER = "htdemucs"     # a path name only: prepared songs sit in folders of this name; nothing of that name runs
STEMS = ("drums", "bass", "other", "vocals")


def _quiet(_) -> None:
    pass


def mega(source: Path, stems: Path, *, log: Callable = _quiet, progress: Callable = _quiet) -> None:
    """Separates ``source`` into ``stems``. ``ModelError`` when the server or the weights are missing or fail."""
    folder = Path(stems) / FOLDER / "mega"
    if all((folder / f"{k}.wav").exists() for k in STEMS):      # a song prepared with four files is not split again
        return
    from .splitter_service import client      # deferred: the web layer must not load the audio stack at import

    client.split_song(source, folder, log=log, progress=progress)
