"""The figures ``standards.toml`` holds, for a module that cannot read them through ``standards`` (which imports the devices)."""
from __future__ import annotations

import tomllib
from functools import cache
from pathlib import Path


@cache
def _rows() -> dict:
    table = tomllib.loads(Path(__file__).with_name("standards.toml").read_text(encoding="utf-8"))
    return {row["id"]: row for row in table["standard"]}


def of(name: str, key: str) -> float:
    """``low`` or ``high`` of one standard."""
    return float(_rows()[name][key])
