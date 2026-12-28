"""The one place that names the stem splitter, for the command line (``analyze.separate``) and the web app
(``web.stems``).

``DJAI_STEMS_BACKEND`` chooses by name; unset, each path keeps its own default (command line: ``htdemucs``; web:
``local``, or ``mvsep`` with its key). Every splitter here writes the same files, ``drums``, ``bass``, ``other`` and
``vocals`` (``.wav``), under ``<stems>/htdemucs/<folder>/``, which is where ``analyze.separate`` looks.
MVSEP is not one of them: the web app has it as its own backend and the command line takes its stems with
``--mvsep-root``.
"""
from __future__ import annotations

import os
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

from . import ModelError

ENV = "DJAI_STEMS_BACKEND"
AIODE_LEGAL_ENV = "DJAI_AIODE_IN_LEGAL_TEXTS"      # "1": the legal texts name Aiode, so customers' songs may go to it
STEMS = ("drums", "bass", "other", "vocals")


def chosen(default: str) -> str:
    """The configured name, or ``default``."""
    return os.environ.get(ENV, "").strip().lower() or default


def aiode_in_legal_texts() -> bool:
    return os.environ.get(AIODE_LEGAL_ENV, "").strip() == "1"


def command_line_name() -> str:
    """The command line's splitter. It has no MVSEP backend (``--mvsep-root``), so that name leaves its default."""
    name = chosen("htdemucs")
    return "htdemucs" if name == "mvsep" else name


def _quiet(_) -> None:
    pass


def htdemucs(source: Path, stems: Path, *, log: Callable = _quiet, progress: Callable = _quiet) -> None:
    subprocess.run([sys.executable, "-m", "demucs", "-n", "htdemucs", "-j", "2", "-o", str(stems), str(source)],
                   check=True)


def local(source: Path, stems: Path, *, log: Callable = _quiet, progress: Callable = _quiet) -> None:
    """``stems_local``; ``other`` is its melody (bass and the rest) less its bass."""
    from . import stems_local      # deferred: the web layer must not load the audio stack at import
    import soundfile as sf

    folder = stems / "htdemucs" / "local"
    if all((folder / f"{k}.wav").exists() for k in STEMS):
        return
    log("Local stem separation")
    r = stems_local.separate(source, folder, log=log, progress=progress)
    try:
        melody, rate = sf.read(str(r["melody"]), dtype="float32", always_2d=True)
        bass = sf.read(str(r["bass"]), dtype="float32", always_2d=True)[0]
        tmp, other = folder / ".other.tmp.wav", melody - bass     # the check above trusts any other.wav it finds
        sf.write(str(tmp), other, rate, subtype="FLOAT")
        if sf.info(str(tmp)).frames != len(other):
            raise OSError("other.wav came out short")
        os.replace(tmp, folder / "other.wav")
    except Exception as exc:       # the song was read long ago: not its fault
        raise ModelError(f"could not write other.wav ({type(exc).__name__}: {exc})") from exc


def mega(source: Path, stems: Path, *, log: Callable = _quiet, progress: Callable = _quiet) -> None:
    """Our own server's splitter (``splitter_service``, Mega53 alone). ``vocals`` and ``other`` (the melody) are its
    parts. The engine reads drums and bass apart, so those two are the model's measuring heads: they are for reading
    the grid and the kick, and the four files do NOT add up to the song."""
    folder = stems / "htdemucs" / "mega"
    if all((folder / f"{k}.wav").exists() for k in STEMS):
        return
    from .audio_io import load, save_wav      # deferred, as above
    from .splitter_service import model, pipeline

    mix = load(source)                        # a bad file fails here; past it, a failure is ours
    try:
        log("Mega53 stem separation")
        got = pipeline.split_span(model.Separator(), mix, measuring=True)
        folder.mkdir(parents=True, exist_ok=True)
        for k, part in {"drums": "measuring/drums", "bass": "measuring/bass", "other": "melody", "vocals": "vocals"}.items():
            save_wav(folder / f".{k}.tmp.wav", got[part])
            os.replace(folder / f".{k}.tmp.wav", folder / f"{k}.wav")
    except ModelError:
        raise
    except Exception as exc:
        raise ModelError(f"separation failed after the song was read ({type(exc).__name__}: {exc})") from exc


def aiode(source: Path, stems: Path, *, log: Callable = _quiet, progress: Callable = _quiet,
          customer: bool | None = None) -> None:
    """A paid service (``stems_aiode``); off unless it is named."""
    from . import stems_aiode      # deferred: pulls the audio stack
    stems_aiode.separate(source, stems / "htdemucs" / "aiode", log=log, progress=progress, customer=customer)


SPLITTERS = {"htdemucs": htdemucs, "local": local, "mega": mega, "aiode": aiode}


def split(name: str, source: Path, stems: Path, *, log: Callable = _quiet, progress: Callable = _quiet) -> None:
    """Separates ``source`` into ``stems`` with the splitter ``name``."""
    if name not in SPLITTERS:
        raise ValueError(f"{ENV}={name!r} is not one of {sorted(SPLITTERS)}")
    SPLITTERS[name](Path(source), Path(stems), log=log, progress=progress)
