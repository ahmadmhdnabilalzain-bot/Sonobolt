"""Delete audio the engine made, through the deletion log when the web app is running.

The customer web app keeps a hash-chained log of every file it deletes (``web/deletion_log.py``, docs/legal/
DELETION-PROOF.md). The engine's own temporary audio (the critic's decoded mix, a revise round's decks and arrays) is
deleted by engine code, so it calls here instead of ``shutil``. Outside the web app there is no log and this is a plain
delete. The engine does not import the web package: the log is found only if the app has already loaded it.
"""
from __future__ import annotations

import logging
import os
import shutil
import sys
import weakref
from pathlib import Path

log = logging.getLogger(__name__)
_warned = False


def discard(path: str | Path, *, kind: str = "work", ignore_errors: bool = True) -> None:
    """Remove a file or folder; log each file really gone as ``temp_discarded`` when the app's log is active."""
    global _warned
    path = Path(path)
    mod = sys.modules.get("djai.lean.web.deletion_log")
    try:
        if mod is not None and mod.ACTIVE is not None:
            mod.log_deletion(path, "temp_discarded", kind=kind)
        else:
            if path.is_dir() and not path.is_symlink():
                shutil.rmtree(path)
            else:
                path.unlink(missing_ok=True)
            if os.environ.get("DJAI_PRODUCTION") == "1" and not _warned:          # fails open, but not silently
                _warned = True
                log.warning("deletion log not active; engine temp deletions unlogged")
    except OSError:
        if not ignore_errors:
            raise


class ScratchDir:
    """A temporary folder (``tempfile.mkdtemp``) that is discarded through ``discard`` when this object is dropped or
    ``cleanup`` is called: what ``tempfile.TemporaryDirectory`` does, with the deletion logged."""

    def __init__(self, prefix: str):
        import tempfile          # deferred: the temp folder is set at run time (DATA_DIR/tmp)
        self.name = tempfile.mkdtemp(prefix=prefix)
        self._finalizer = weakref.finalize(self, discard, self.name, kind="temp")

    def cleanup(self) -> None:
        self._finalizer()
