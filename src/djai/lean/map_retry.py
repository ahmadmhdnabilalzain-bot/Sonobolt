"""When the finished file breaks a grid limit, build it again on the next map (DJAI-538, 662).

The map is chosen on the remade song, but the sheet reads the encoded file with its intro, which does not exist then. So
the first choice is built as ever; only where the finished file breaks a limit are the other candidate maps of the grid
stage built into files, best first, and the first that breaks none is kept. Where none is clean the least broken is kept
and the report says what every candidate read. Nothing is remade in the grid stage, and no limit is moved.
"""
from __future__ import annotations

import functools
import json
import shutil
import tempfile
from collections.abc import Callable
from pathlib import Path

LIMITS = ("one_tempo", "grid_drift", "song_drift", "tempo_tag", "switch_timing", "bars_off")     # the sheet's grid checks


def faults(rep: dict) -> list[dict]:
    """The grid limits a finished build breaks: ``{"name", "value", "limit"}``, bars off among them. A check that could
    not be judged counts too: not known is never clean."""
    out = []
    for check in rep.get("checks") or []:
        if check.get("name") in LIMITS and (not check.get("passed") or check.get("judged") is False):
            out.append({"name": check["name"], "value": check.get("value"), "limit": check.get("limit")})
    off = (((rep.get("one_tempo") or {}).get("bar_check") or {}).get("off")) or []
    if off and not any(check.get("name") == "bars_off" for check in rep.get("checks") or []):     # the file's own reading wins
        out.append({"name": "bars_off", "value": len(off), "limit": 0})
    return out


def _how_bad(found: list[dict]) -> tuple[int, int, float]:
    """Lower is better: readings that could not be taken, then faults, then how far past the limits. Not known has no size,
    so it is counted first: a file that could not be read never beats one that was."""
    unread = sum(not isinstance(f["value"], (int, float)) for f in found)
    over = sum(abs(f["value"]) - f["limit"] for f in found
               if isinstance(f["value"], (int, float)) and isinstance(f["limit"], (int, float)))
    return unread, len(found), float(over)


def best(build: Callable[[Callable | None, Path], dict], others: list, out_dir: Path) -> dict:
    """``build(make, folder) -> report``: the whole build into ``folder``; ``make`` None is the grid stage's own choice
    (which fills ``others`` with ``(name, make)``), else the candidate to build instead. The report of the kept build,
    its files in ``out_dir``. A first build that breaks nothing is the only one."""
    out_dir = Path(out_dir)
    first = build(None, out_dir)
    found = faults(first)
    if not found or not others or all(f["value"] is None for f in found):      # nothing readable: another map cannot say more
        return first
    tried = [("chosen", found)]
    with tempfile.TemporaryDirectory() as tmp:
        kept, kept_bad, kept_dir = first, _how_bad(found), None
        for name, make in list(others):
            folder = Path(tmp) / name
            folder.mkdir()
            rep = build(make, folder)
            found = faults(rep)
            tried.append((name, found))
            if rep.get("output", {}).get("path") and _how_bad(found) < kept_bad:
                kept, kept_bad, kept_dir = rep, _how_bad(found), folder
            if not found:
                break
        if kept_dir is not None:
            shutil.copytree(kept_dir, out_dir, dirs_exist_ok=True)
            kept = _moved(kept, str(kept_dir), str(out_dir))
    kept["maps_tried"] = [{"map": name, "faults": read} for name, read in tried]
    if kept_bad[1]:
        kept.setdefault("warnings", []).append(f"no map breaks no grid limit: {len(tried)} were built, the least broken is kept")
    return kept


def _moved(value, old: str, new: str):
    """The report with every path under ``old`` written under ``new``."""
    if isinstance(value, dict):
        return {k: _moved(v, old, new) for k, v in value.items()}
    if isinstance(value, list):
        return [_moved(v, old, new) for v in value]
    return value.replace(old, new) if isinstance(value, str) else value


def on_grid_faults(build_song: Callable) -> Callable:
    """``groove_build.build_song`` wrapped: ``best`` over its grid stage's candidate maps. Its ``grid_map`` argument is the
    list the first build fills, then each candidate's ``make``. A later build hears, reviews and decides nothing (no paid
    call is made twice) and starts from the first one's work folder. A build that reuses an earlier map (``replay``,
    ``remade``, ``mend`` off) is left as it is."""

    @functools.wraps(build_song)
    def build(song_path, stems_dir, out_dir, **kwargs):
        if kwargs.get("replay") or kwargs.get("remade") or not kwargs.get("mend", True):
            return build_song(song_path, stems_dir, out_dir, **kwargs)
        others: list = []
        work = f"{Path(song_path).stem}_work"

        def one(make: Callable | None, folder: Path) -> dict:
            if make is None:
                return build_song(song_path, stems_dir, folder, **kwargs, grid_map=others)
            if (Path(out_dir) / work).is_dir():
                shutil.copytree(Path(out_dir) / work, folder / work, dirs_exist_ok=True)
            quiet = {**kwargs, "listen": False, "review": False, "decide": False}
            return build_song(song_path, stems_dir, folder, **quiet, grid_map=make)

        rep = best(one, others, Path(out_dir))
        if "maps_tried" in rep:          # the report file says what the returned report says
            name = f"{Path(song_path).stem}_qa.json"
            (Path(out_dir) / name).write_text(json.dumps(rep, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
        return rep

    return build
