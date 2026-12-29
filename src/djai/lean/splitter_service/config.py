"""The service's settings, all from the environment. It will not start without a key."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from .. import ModelError

MIN_KEY = 24


@dataclass(frozen=True)
class Config:
    key: str
    work: Path = Path("/tmp/splitter")
    max_bytes: int = 200 * 1024 * 1024
    max_seconds: float = 900.0
    max_windows: int = 20
    max_waiting: int = 4          # jobs queued or running
    max_uploads: int = 4          # bodies being received at once (they hold no queue place yet)
    upload_seconds: float = 300.0 # a body not complete by then is refused
    max_kept: int = 8             # finished jobs whose parts are still on disk
    keep_seconds: float = 900.0   # parts not collected are deleted after this

    @classmethod
    def from_env(cls, env=os.environ) -> "Config":
        key = env.get("SPLITTER_KEY", "")
        if len(key) < MIN_KEY:
            raise ModelError(f"SPLITTER_KEY must be set, at least {MIN_KEY} characters")
        got = {"key": key}
        if env.get("SPLITTER_WORK"):
            got["work"] = Path(env["SPLITTER_WORK"])
        for name, kind in (("max_bytes", int), ("max_seconds", float), ("max_windows", int), ("max_waiting", int),
                           ("max_uploads", int), ("upload_seconds", float),
                           ("max_kept", int), ("keep_seconds", float)):
            if env.get("SPLITTER_" + name.upper()):
                got[name] = kind(env["SPLITTER_" + name.upper()])
        return cls(**got)
