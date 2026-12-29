"""The DJ's drill: one task for every control he has, marked by measurement on made-up sounds. Run again after each
upgrade: ``python tests/dj_drill/run.py --help``."""
from __future__ import annotations

import importlib
import pkgutil


def all_tasks() -> list:
    """Every task of every ``tasks_*`` module, in module order."""
    out = []
    for m in sorted(m.name for m in pkgutil.iter_modules(__path__) if m.name.startswith("tasks_")):
        out += importlib.import_module(f"{__name__}.{m}").TASKS
    return out
