"""The stem separator behind one function. ``DJAI_STEMS_BACKEND`` picks an entry of ``BACKENDS``.

A backend is ``fn(source, track_dir, duration_s, *, log, progress) -> {"stems": name, "mvsep_dir": folder or None}``:
it leaves ``track_dir/stems/htdemucs/<any>/{drums,bass,other,vocals}.wav``, which ``analyze.separate`` then
finds instead of running Demucs (or returns a folder that ``analyze.import_mvsep`` reads). It must be safe to
call twice, because a failed step is retried once and a job can resume after a restart. A new local model
is one function plus one line in ``BACKENDS``.

MVSEP stays off for customers (DJAI-110, 114, Terms 9.5): naming it does nothing without ``MVSEP_ENABLED=1``.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Callable

from . import mvsep

Log = Callable[[str], None]
Progress = Callable[[float], None]


def htdemucs(source: Path, track_dir: Path, duration_s: float, *, log: Log, progress: Progress) -> dict:
    from djai.lean.analyze import separate
    log("HTDemucs separation (local)")
    separate(source, track_dir)
    progress(1.0)
    return {"stems": "htdemucs", "mvsep_dir": None}


def _mvsep(source: Path, track_dir: Path, duration_s: float, *, log: Log, progress: Progress) -> dict:
    key = mvsep.api_key()
    if key:
        dest = track_dir / "mvsep"
        try:
            mvsep.MvsepClient(key).fetch_stems(source, dest, duration_s, log=log, progress=progress)
            return {"stems": "mvsep", "mvsep_dir": dest}
        except mvsep.MvsepRefused as exc:
            log(f"MVSEP not used ({exc}); separating locally with HTDemucs")
    return htdemucs(source, track_dir, duration_s, log=log, progress=progress)


def own(source: Path, track_dir: Path, duration_s: float, *, log: Log, progress: Progress) -> dict:
    """Our own separator (docs/OWN-STEMS-PLAN.md). Named only: never a default until its weights pass the plan's gates."""
    from djai.lean.stems_own import OwnStemsError
    from djai.lean.stems_own.infer import separate
    root = track_dir / "stems" / "htdemucs"           # analyze.separate takes the first match per stem: two sets could mix
    if root.exists() and any(d.name != "own" for d in root.iterdir()):
        raise OwnStemsError(f"{root} already holds another separator's stems")
    separate(source, root / "own", log=log, progress=progress)
    return {"stems": "own", "mvsep_dir": None}


BACKENDS = {"htdemucs": htdemucs, "mvsep": _mvsep, "own": own}


def backend():
    """The configured function; an unknown name raises, so a bad setting stops the server at start."""
    name = os.environ.get("DJAI_STEMS_BACKEND", "").strip().lower() or ("mvsep" if mvsep.api_key() else "htdemucs")
    if name not in BACKENDS:
        raise ValueError(f"DJAI_STEMS_BACKEND={name!r} is not one of {sorted(BACKENDS)}")
    return BACKENDS[name]
