"""The one place that runs the stem splitter, for the command line (``analyze.separate``) and the web app.

It is our own, Mega53 (``splitter_service``): there is no other and nothing to switch. It writes ``drums``, ``bass``,
``other`` and ``vocals`` (``.wav``) under ``<stems>/htdemucs/mega/``; ``other`` is the song less the three.
"""
from __future__ import annotations

import os
import time
from collections.abc import Callable
from pathlib import Path

from . import SAMPLE_RATE, ModelError

FOLDER = "htdemucs"     # a path name only: prepared songs sit in folders of this name; nothing of that name runs
STEMS = ("drums", "bass", "other", "vocals")


def _quiet(_) -> None:
    pass


def mega(source: Path, stems: Path, *, log: Callable = _quiet, progress: Callable = _quiet) -> None:
    """Separates ``source`` into ``stems``. ``ModelError`` when the weights are missing or cannot be loaded."""
    folder = Path(stems) / FOLDER / "mega"
    if all((folder / f"{k}.wav").exists() for k in STEMS):
        return
    from . import stems_local      # deferred: the web layer must not load the audio stack at import
    from .audio_io import load, save_wav
    from .splitter_service import model, pipeline

    mix = load(source)                        # a bad file fails here; past it, a failure is ours
    try:
        sep = model.Separator()
    except Exception as exc:
        raise ModelError(f"the stem splitter's weights are missing or cannot be loaded: {exc}") from exc
    try:
        started, limit = time.perf_counter(), stems_local.inference_limit_s(len(mix) / SAMPLE_RATE)

        def tick(fraction: float) -> None:
            if time.perf_counter() - started > limit:
                raise ModelError(f"separation passed its limit of {limit:.0f} s")
            progress(0.9 * fraction)

        log(f"Stem separation on {sep.device}")
        heads = sep.heads
        sep.heads = lambda x: heads(x, tick)
        got = pipeline.split_span(sep, mix)
        folder.mkdir(parents=True, exist_ok=True)
        for k, part in {"drums": "drums", "bass": "bass", "other": "melody", "vocals": "vocals"}.items():
            save_wav(folder / f".{k}.tmp.wav", got[part])
            os.replace(folder / f".{k}.tmp.wav", folder / f"{k}.wav")
    except ModelError:
        raise
    except Exception as exc:
        raise ModelError(f"separation failed after the song was read ({type(exc).__name__}: {exc})") from exc
