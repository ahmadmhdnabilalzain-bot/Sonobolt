"""When the finished file breaks a grid limit, build it again on the next map (DJAI-538, 662).

The map is chosen on the remade song, but the sheet reads the encoded file with its intro, which does not exist then. So
the first choice is built as ever; only where the finished file breaks a limit are the other candidate maps of the grid
stage built into files, best first, and the first that breaks none is kept. Where none is clean the least broken is kept
and the report says what every candidate read. Nothing is remade in the grid stage, and no limit is moved.

A build that keeps its song at tempo for later repairs (``remade``, the DJ's round and ``final_run``) does the same while nothing is kept yet: every candidate keeps
its own song, and the kept candidate's becomes the one the repairs start from. Until then nothing lies in ``remade`` and no report says the build is done, so a run
that is stopped in between starts over.
"""
from __future__ import annotations

import functools
import json
import shutil
import tempfile
from collections.abc import Callable
from pathlib import Path

from . import remade

LIMITS = ("one_tempo", "grid_drift", "song_drift", "tempo_tag", "switch_timing", "bars_off")     # the sheet's grid checks


def _drawn(rep: dict) -> dict | None:
    """The sheet's own ``plain_grid`` of the finished file (``song_check.sheet``): where it is over its limit, or was not
    measured (``value`` None). An unsure line was read and found no damage, so a sure fault ranks behind it."""
    path = (rep.get("output") or {}).get("path")
    if not path or "beat1_s" not in rep or not Path(path).is_file():     # no finished file with a grid to read it on
        return None
    from . import tempo_grid
    from .song_check import plain, sheet          # deferred: the sheet is heavy and reads what a build made
    grid = tempo_grid.of_report(rep)
    line = next((x for x in sheet._elsewhere(rep, str(path), None if grid.one else grid.anchors[1].at_s) if x.name == "plain_grid"), None)
    if line is None or line.state in (sheet.OK, sheet.UNSURE):
        return None
    return {"name": "plain_grid", "value": line.value if line.state == sheet.FAULT else None, "limit": 1000 * plain.OFF_S}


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
    if drawn := _drawn(rep):
        out.append(drawn)
    return out


def better(a: list[dict], b: list[dict]) -> bool:
    """Whether the file with the open lines ``a`` (``faults``) is to be kept instead of the one with ``b``. Never both ways.

    A line that could not be read is not known: it is neither good nor bad, so the two are first compared only on the lines
    BOTH could read (a line that is no fault was read and counts 0): by how many limits each is out, summed, ``d`` apart.
    ``o`` is how many more lines ``a`` leaves open. Where the lower one also leaves no more open, it wins. Where the two
    disagree they are weighed, an open line counting as one line exactly at its limit: ``a`` wins where ``d + o < 0``.
    Level on the shared lines, or none shared: fewer open lines win, then fewer unread ones."""
    def unread(found: list[dict]) -> set[str]:
        return {f["name"] for f in found if not isinstance(f["value"], (int, float))}

    shared = {f["name"] for f in a + b} - unread(a) - unread(b)
    past_a, past_b = (sum(abs(f["value"]) / (f["limit"] or 1) for f in found if f["name"] in shared) for found in (a, b))
    d, o = past_a - past_b, len(a) - len(b)
    if abs(d) <= 1e-9:
        return (len(a), len(unread(a))) < (len(b), len(unread(b)))
    return d + (max(o, 0) if d < 0 else o) < 0


def best(build: Callable[[Callable | None, Path], dict], others: list, out_dir: Path, *, again: Callable[[], None] = lambda: None,
         lost: Callable[[Path], None] = lambda folder: None, won: Callable[[Path | None], None] = lambda folder: None, scratch: Path | None = None,
         told: Callable[[Callable[[list], bool]], None] = lambda cannot: None) -> dict:
    """``build(make, folder) -> report``: the whole build into ``folder``; ``make`` None is the grid stage's own choice
    (which fills ``others`` with ``(name, make)``), else the candidate to build instead. The report of the kept build,
    its files in ``out_dir``. A first build that breaks nothing is the only one. For a caller that keeps something of each build:
    ``again`` before the second one, ``lost(folder)`` for a candidate that is not kept, ``won(folder)`` for the one that is
    (None: the first), while its folder is still there. ``scratch``: where the candidates are built. ``told(cannot)``,
    before each candidate: ``cannot(checks)`` is True where a file with those lines open could not replace the one kept so
    far, however the rest came out (``better``: one more open line never helps), so that build may stop with ``not_built``."""
    out_dir = Path(out_dir)
    first = build(None, out_dir)
    found = faults(first)
    if not found or not others or all(f["value"] is None for f in found):      # nothing readable: another map cannot say more
        won(None)
        return first
    again()
    if scratch:
        scratch.mkdir(parents=True, exist_ok=True)
    tried = [("chosen", found, None)]
    with tempfile.TemporaryDirectory(dir=scratch) as tmp:
        kept, kept_found, kept_dir = first, found, None
        for name, make in list(others):
            folder = Path(tmp) / name
            folder.mkdir()
            told(lambda checks, held=kept_found: not better(faults({"checks": checks}), held))
            rep = build(make, folder)
            found = faults(rep)
            tried.append((name, found, rep.get("not_built")))
            out = folder
            if rep.get("output", {}).get("path") and better(found, kept_found):
                kept, kept_found, kept_dir, out = rep, found, folder, kept_dir
            if out is not None:                          # this one, or the one it beats: its files go before the next is built
                lost(out)
                shutil.rmtree(out, ignore_errors=True)
            if not found:
                break
        if kept_dir is not None:
            shutil.copytree(kept_dir, out_dir, dirs_exist_ok=True, ignore=shutil.ignore_patterns("*_qa.json"))   # written below, with its paths
            kept = _moved(kept, str(kept_dir), str(out_dir))
        won(kept_dir)
    kept["maps_tried"] = [{"map": name, "faults": read, **({"not_built": why} if why else {})} for name, read, why in tried]
    if kept_found:
        kept.setdefault("warnings", []).append(f"no map breaks no grid limit: {len(tried)} were {'tried' if any(why for *_, why in tried) else 'built'}, the least broken is kept")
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
    call is made twice) and starts from the first one's work folder. A build that reuses an earlier map (``replay``, a
    ``remade`` that already keeps a song, ``mend`` off) is left as it is."""

    @functools.wraps(build_song)
    def build(song_path, stems_dir, out_dir, **kwargs):
        keep = Path(kwargs["remade"]) if kwargs.get("remade") else None
        if kwargs.get("replay") or (keep and remade.holds(keep)) or not kwargs.get("mend", True):
            return build_song(song_path, stems_dir, out_dir, **kwargs)
        others: list = []
        stop: dict = {}
        work = f"{Path(song_path).stem}_work"
        name = f"{Path(song_path).stem}_qa.json"
        first = keep.with_name(f"{keep.name}.first") if keep else None        # not ``keep`` itself until it is the answer

        def own(folder: Path) -> Path:                                        # beside the build's folder, not in it: that one is copied whole
            return folder.with_name(f"{folder.name}.remade")

        def one(make: Callable | None, folder: Path) -> dict:
            mine = {} if keep is None else {"remade": first if make is None else own(folder)}
            if make is None:
                if first:
                    remade.drop(first)                                        # a stopped run's
                return build_song(song_path, stems_dir, folder, **{**kwargs, **mine}, grid_map=others)
            if (Path(out_dir) / work).is_dir():
                shutil.copytree(Path(out_dir) / work, folder / work, dirs_exist_ok=True)
            quiet = {**kwargs, "listen": False, "review": False, "decide": False}
            return build_song(song_path, stems_dir, folder, **{**quiet, **mine, **stop}, grid_map=make)

        def won(folder: Path | None) -> None:
            source = first if folder is None else own(folder)
            if source and remade.holds(source):                               # a refused build may have kept nothing
                remade.drop(keep)
                shutil.move(source, keep)
            if first:
                remade.drop(first)

        def again() -> None:                                                  # the first build's report must not pass for the answer
            if keep:
                (Path(out_dir) / name).unlink(missing_ok=True)

        rep = best(one, others, Path(out_dir), again=again, won=won, scratch=keep.parent if keep else None,
                   told=lambda cannot: stop.update(stop_if=cannot),
                   lost=lambda folder: remade.drop(own(folder)) if keep else None)
        if "maps_tried" in rep:          # the report file says what the returned report says
            (Path(out_dir) / name).write_text(json.dumps(rep, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
        return rep

    return build
