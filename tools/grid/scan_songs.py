"""Read many songs of the private store without building them: one JSON line per song, numbers only.

    /opt/djai/bin/python tools/grid/scan_songs.py WORK NUMBERS [--jobs 2]

NUMBERS like ``18,53-150``, read in the order given. WORK lies outside the repository; ``WORK/scan.jsonl`` holds the lines,
``WORK/logs`` may hold file names and stays private. A stopped run, started again with the same command, goes on with the
songs that have no good line. Set up the machine with ``bash tools/ops/setup_env.sh`` first; it needs the private releases.

The engine is the final head, made in ``WORK/tree`` (``src/`` is 16815e2a98d8), two tempos off. Each song: the count and
the map choice as the build makes them, the parts laid on each candidate map by plain resampling (their times, not their
sound), then the readings that need no render: one_tempo and plain_grid on the remade song, song_drift, the bars off,
lines_on_beat, the count's place, gate B's slip check and map_moves, the entry bar, the silent bars before it, and the tempo the drums
and bass hold by window (``tempo``, ``loose``). Where one_tempo, plain_grid, song_drift or a bar off fails, the other maps are read in the
order of ``map_retry`` and chosen by its ``better`` (``maps_tried``, ``first``: what the first map read). NOT read: grid_drift,
tempo_tag, switch_timing (they need the finished file), and the DJ's repairs. Parts the run fetched are removed after the
song. About 9 min a song, more where other maps are read; memory about 23 MB a second of song (6 to 9 GB), so a second song
runs beside the first only where both fit the container's limit.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import time
import traceback
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
BASE, MERGED = "c6b19c0e", ("4cb93f29", "adb6a621", "4de0a993", "89a3ca5a", "735fb391")
ENGINE = "16815e2a98d8"                    # how ``git write-tree --prefix=src/`` starts on the final head
EDITS = (("ours is not None and hits:         #", "ours is not None and struck:       #"), ("for hit in hits)", "for hit in struck)"))
SLIP = "2a207f5a:src/djai/lean/slip_profile.py"
UNEVEN = "3f418698:src/djai/lean/uneven.py"       # gate B's map_moves: bar lines the map moves and the drummer does not
BRANCHES = ("main", "claude/two-tempo-20270101", "claude/stretch-start-20270102", "claude/spread-choice-20270102", "claude/intro-maker-20270102",
            "claude/gate-b-20270101")
MB_A_SECOND, MB_BASE, MB_KEPT = 23, 800, 1500      # a song's peak (measured: 6.2 GB at 279 s, over 8.4 GB at 379 s); kept for the rest
FETCH = ("import sys; sys.path.insert(0, sys.argv[1]); import gate; from pathlib import Path; "
         "gate.inputs(Path(sys.argv[2]), int(sys.argv[3]))")
ALIKE, SAME = (1.0, 2 / 3, 3 / 4, 4 / 3, 3 / 2), 0.015
HALF_WINDOW_S, SHORT_BARS = 5, 16
PLAIN_LIMIT_MS = 25.0
GRID_READINGS = ("one_tempo", "plain_grid", "song_drift")


# ------------------------------------------------------------------ what is read off the parts, plain numbers
def opening(mono: np.ndarray, edges: np.ndarray, entry: int) -> dict:
    """The bars before the entry, on the map's bar lines (``edges``, samples): which lie more than 30 dB under the median
    of those above -60 dBFS."""
    level = [10 * np.log10(np.mean(mono[int(edges[k]):int(edges[k + 1])] ** 2) + 1e-20) for k in range(entry)
             if int(edges[k + 1]) <= len(mono)]
    heard = [x for x in level if x > -60]
    if not heard:
        return {"bars_before_entry": len(level), "silent": list(range(len(level))), "sounding": 0}
    silent = [k for k, x in enumerate(level) if x < float(np.median(heard)) - 30]
    return {"bars_before_entry": len(level), "silent": silent, "sounding": len(level) - len(silent)}


def _alike(bpm: float, main: float) -> bool:
    return any(abs(bpm / main / ratio - 1.0) <= SAME for ratio in ALIKE)


def loose_end(tempo: dict) -> dict:
    """``leaves_s``: the middle of the last 10 s window at the song's main tempo (the one held longest), where more than one
    window's length follows it. ``short_last_bars``: the length of a last stretch under 16 bars."""
    stretches = tempo.get("stretches") or []
    out = {"leaves_s": None, "short_last_bars": None}
    if not stretches:
        return out
    main = max(stretches, key=lambda s: sum(t - f + 1 for bpm, f, t in stretches if _alike(bpm, s[0])))[0]
    last = max(t for bpm, f, t in stretches if _alike(bpm, main))
    if tempo["length_s"] - HALF_WINDOW_S - last > 2 * HALF_WINDOW_S:
        out["leaves_s"] = last
    bpm, start, end = stretches[-1]
    bars = (end - start + HALF_WINDOW_S) * bpm / 240
    if len(stretches) > 1 and bars < SHORT_BARS:
        out["short_last_bars"] = round(bars, 1)
    return out


def faults_of(row: dict) -> list[dict]:
    """The grid limits a finished build would break, as ``map_retry.faults`` counts them: not known is never clean."""
    out = []
    for name in GRID_READINGS:
        read = row.get(name) or {}
        if read.get("state") in ("fault", "not known"):
            out.append({"name": name, "value": read.get("value") if read["state"] == "fault" else None,
                        "limit": read.get("limit", PLAIN_LIMIT_MS)})
    if row.get("bars_off"):
        out.append({"name": "bars_off", "value": row["bars_off"], "limit": 0})
    return out


def retries(found: list[dict]) -> bool:
    """Whether the build would go on to another map: something failed that was measured."""
    return any(f["value"] is not None for f in found)


# ------------------------------------------------------------------ the run that may be stopped
def numbers(text: str) -> list[int]:
    out: list[int] = []
    for part in text.split(","):
        first, _, last = part.strip().partition("-")
        out += range(int(first), int(last or first) + 1)
    return list(dict.fromkeys(out))


def _row(work: Path, number: int) -> dict | None:
    try:
        return json.loads((work / "rows" / f"{number}.jsonl").read_text().splitlines()[-1])
    except (OSError, ValueError, IndexError):
        return None


def to_do(work: Path, wanted: list[int]) -> list[int]:
    return [n for n in wanted if (row := _row(work, n)) is None or "error" in row or row.get("read_on") != ENGINE]


def gather(work: Path) -> None:
    held = sorted(int(p.stem) for p in (work / "rows").glob("*.jsonl"))
    lines = [json.dumps(row) + "\n" for n in held if (row := _row(work, n))]
    (work / "scan.jsonl.part").write_text("".join(lines))
    os.replace(work / "scan.jsonl.part", work / "scan.jsonl")


def next_song(queue: list[int], need, running: list[int], budget: int) -> int | None:
    """Alone, the first in the queue whatever it needs; beside others, the first that fits in what they leave."""
    if not running:
        return queue[0] if queue else None
    left = budget - sum(need(n) for n in running)
    return next((n for n in queue if need(n) <= left), None)


def limit_mb(cgroup: str, root: Path, total_mb: int) -> int:
    """The memory this process may use: the container's limit (``/proc/self/cgroup`` under ``/sys/fs/cgroup``) where it
    is under the machine's."""
    for line in cgroup.splitlines():
        _, controllers, path = line.split(":", 2)
        if controllers not in ("", "memory"):
            continue
        held = root / controllers / path.lstrip("/") / ("memory.max" if not controllers else "memory.limit_in_bytes")
        try:
            total_mb = min(total_mb, int(held.read_text()) // 2**20)
        except (OSError, ValueError):
            pass
    return total_mb


def tally(rows: list[dict]) -> dict:
    """The songs so far in numbers, by cause: never by song. ``no_good_map``: the kept map still fails a measured grid
    reading; ``cannot_say``: none fails and one could not be read."""
    out: dict = {"read": 0, "not_read": 0, "clean": 0, "no_good_map": 0, "cannot_say": 0, "causes": {}, "not_known": {}}
    for row in rows:
        if "error" in row:
            out["not_read"] += 1
            continue
        out["read"] += 1
        found = faults_of(row)
        bad = [f["name"] for f in found if f["value"] is not None]
        for name in [f["name"] for f in found if f["value"] is None]:
            out["not_known"][name] = out["not_known"].get(name, 0) + 1
        out["no_good_map" if bad else "cannot_say" if found else "clean"] += 1
        loose = row.get("loose") or {}
        for name in [*bad, *(["map_moves"] if (row.get("map_moves") or {}).get("verdict") == "fault" else []),
                     *(["loose_end"] if loose.get("leaves_s") or loose.get("short_last_bars") else [])]:
            out["causes"][name] = out["causes"].get(name, 0) + 1
    return out


def first_of(readings: dict) -> dict:
    """What the first map read, and how it moves: the signs a failing first map may show."""
    return {k: readings.get(k) for k in ("map", "bars_off", "runs", "tempo_range", "max_speed_pct", *GRID_READINGS)}


# ------------------------------------------------------------------ one song, in its own process
def engine_line(tree: Path, loaded: str, commit: str, src: str) -> str:
    """The first line of every scan: which engine reads. Stops where it is not the tree's, or the tree not the final head."""
    home = Path(tree).resolve() / "src"
    if home not in Path(loaded).resolve().parents or not src.startswith(ENGINE):
        raise SystemExit(f"not the intended engine: {Path(loaded).parent} src {src[:12]}, wanted {home} src {ENGINE}")
    return f"engine {Path(loaded).parent} commit {commit[:8]} src {src[:12]}"


def beside(name: str, path: Path):
    """``djai.lean.<name>`` from a file of another branch: its own imports read the loaded engine."""
    spec = importlib.util.spec_from_file_location(f"djai.lean.{name}", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def engine_of(src: Path) -> str:
    """``djai`` from ``src`` and from nowhere else: the tools beside this file put the checkout's own engine first on the path,
    so the tree's is loaded before any of them."""
    src = Path(src).resolve()
    sys.path.insert(0, str(src))
    import djai
    if src not in Path(djai.__file__).resolve().parents:
        raise RuntimeError("another engine is already loaded")
    return djai.__file__
def _told(check) -> dict:
    return {"state": "not known" if not check.judged else "ok" if check.passed else "fault",
            "value": None if check.value is None else round(float(check.value), 2), "limit": check.limit}


def read_song(work: Path, number: int) -> dict:
    tree = work / "tree"
    print(engine_line(tree, engine_of(tree / "src"), _git("rev-parse", "HEAD", where=tree), _engine(tree)), flush=True)
    sys.path.insert(1, str(work / "deps"))
    import slip_profile
    from scipy.signal import resample_poly

    from djai.lean import SAMPLE_RATE, bar_mend, file_check, grid, groove_build as g, groove_loop, map_retry, one_tempo, played_cuts, pulse, song_repair, two_tempo
    from djai.lean.groove_types import BEATS
    from djai.lean.song_check import plain, sheet

    one_tempo.VARISPEED_MAX = 1e9          # every bent map is read by resampling: its times, not its sound
    uneven = beside("uneven", work / "deps/uneven.py")
    out, clock, last = {"n": number}, {}, [time.monotonic()]

    def lap(name):
        clock[name] = round(time.monotonic() - last[0], 1)
        last[0] = time.monotonic()
    song_path, stems_dir = work / "in" / f"S{number}.mp3", work / "stems" / f"S{number}"
    trace, warnings = [], []
    mix, stems = g.load_audio(song_path, g.find_stems(stems_dir))
    stems = g.level_stems(mix, stems, trace, warnings)
    times, downs = g._track(song_path, None, trace, warnings)
    lap("load_track")
    groups: list[list[tuple[float, float]]] = []
    if len(stems["drums"]) >= 2 * two_tempo.WIN_S * SAMPLE_RATE:
        for at, bpm in two_tempo._windows(stems["drums"], SAMPLE_RATE, stems["bass"]):
            if groups and pulse.same_tempo(bpm, float(np.median([b for _, b in groups[-1]])), SAME):
                groups[-1].append((at, bpm))
            else:
                groups.append([(at, bpm)])
    out["tempo"] = {"length_s": round(len(mix) / SAMPLE_RATE, 1),
                    "stretches": [[round(float(np.median([b for _, b in k])), 2), round(k[0][0]), round(k[-1][0])] for k in groups]}
    out["loose"] = loose_end(out["tempo"])
    lap("tempo")
    cuts = played_cuts.read(stems_dir, mix, stems["vocals"])

    def counted(made):
        witnesses = {"stems": {name: made.stems.pop(name) for name in cuts or () if name in made.stems}}
        return g._count_chosen(made, witnesses)

    def readings(song) -> dict:
        got: dict = {}
        rate, bpm, beat = song.rate, float(song.bpm), 60.0 / float(song.bpm)
        report = song.report
        got.update(bpm=round(bpm, 2), bars=int(song.bars), map=(report.get("pulse") or {}).get("map"),
                   count_moved=(report.get("count_chosen") or {}).get("sixteenths"), runs=report.get("runs"),
                   tempo_range=report.get("local_bpm_range"), max_speed_pct=report.get("max_speed_change_pct"),
                   bars_off=len((report.get("bar_check") or {}).get("off") or []))
        whole = np.asarray(song.mix, float).mean(axis=1)
        mono = resample_poly(whole, 1, rate // 22050)
        got["one_tempo"] = _told(file_check.check_tempo(mono, bpm)[0])
        drawn = plain.read_grid(resample_poly(whole, plain.RATE, rate), bpm)
        got["plain_grid"] = ({"state": "not known"} if drawn is None or not drawn.judged else
                             {"state": "fault" if drawn.off else "ok", "value": round(float(drawn.worst_ms), 1), "bars_off": len(drawn.off)})
        got["song_drift"] = _told(g.song_drift(song, record=stems["drums"]))
        voice = song_repair.sung(song.stems["vocals"], rate)
        rest = int(sheet.REST_BEATS * 100 * beat)
        starts = [int(k) + 1 for k in np.flatnonzero(voice[1:] & ~voice[:-1]) if k > rest and not voice[k + 1 - rest:k + 1].any()]
        got["lines_on_beat"] = {"state": "not known", "places": len(starts)}
        if len(starts) >= sheet.MIN_LINES:
            line = sheet._on_beats([(k / 100 - song.beat0 / rate) / beat for k in starts], "starts", "")
            got["lines_on_beat"] = {"state": {sheet.OK: "ok", sheet.FAULT: "fault"}.get(line.state, "unsure"), "value": line.value, "places": len(starts)}
        place = report.get("count_place") or {}
        got["count_place"] = {"state": place.get("state"), "sixteenths": place.get("sixteenths")}
        edges = song.beat0 + np.arange(song.bars + 1) * BEATS * beat * rate
        slip = slip_profile.read(mono, 22050, edges / rate)
        got["slip"] = {k: slip.get(k) for k in ("verdict", "bar", "sixteenths")}
        matched = groove_loop.match_stems(song)[0]
        got["entry_bar"] = int(groove_loop._entry(matched, groove_loop.features(matched), None)["entry_bar"])
        got["opening"] = opening(whole, edges, got["entry_bar"])
        clock = report.get("source_map") or []
        moved = uneven.moves(stems["drums"].mean(axis=1), SAMPLE_RATE, clock) if clock else {"verdict": "not known", "off": [], "read": 0}
        got["map_moves"] = {k: moved[k] for k in ("verdict", "off", "read")}
        got["source_map"] = clock
        return got

    others: list = []
    song = counted(bar_mend.remake_mended(mix, stems, times, downs, SAMPLE_RATE, extra=cuts, track=grid.estimate_beats, others=others))
    lap("count_map")
    kept = readings(song)
    del song
    lap("readings")
    found, tried = faults_of(kept), []
    if retries(found) and others:
        out["first"] = first_of(kept)
        held, tried = found, [["chosen", [f["name"] for f in found]]]
        for name, make in others:
            other = readings(counted(make()))
            found = faults_of(other)
            tried.append([name, [f["name"] for f in found]])
            if map_retry.better(found, held):
                kept, held = other, found
            if not found:
                break
        lap("other_maps")
    out.update(kept, maps_tried=tried, read_on=ENGINE, seconds=clock)
    return out


def one(work: Path, number: int) -> None:
    started = time.monotonic()
    try:
        row = read_song(work, number)
    except Exception as exc:  # noqa: BLE001 - the line says which error; a title could stand in its text, so only its kind
        traceback.print_exc()
        row = {"n": number, "error": type(exc).__name__, "at": traceback.extract_tb(exc.__traceback__)[-1].name}
    row["minutes"] = round((time.monotonic() - started) / 60, 1)
    part = work / "rows" / f"{number}.part"
    part.write_text(json.dumps(row) + "\n")
    os.replace(part, work / "rows" / f"{number}.jsonl")


# ------------------------------------------------------------------ the songs side by side
def _git(*args: str, where: Path = ROOT) -> str:
    return subprocess.run(["git", "-C", str(where), *args], capture_output=True, text=True, check=True).stdout.strip()


def _engine(tree: Path) -> str:
    return _git("write-tree", "--prefix=src/", where=tree) if tree.is_dir() else ""


def prepare(work: Path) -> Path:
    """The final head and gate B's check, made once in ``work``."""
    for name in ("rows", "logs", "deps", "fetched", "tmp"):
        (work / name).mkdir(parents=True, exist_ok=True)
    tree = work / "tree"
    if not _engine(tree).startswith(ENGINE):
        _git("fetch", "-q", "origin", *BRANCHES)
        if tree.is_dir():
            _git("worktree", "remove", "--force", str(tree))
        _git("worktree", "add", "-q", "--detach", str(tree), BASE)
        for commit in MERGED:
            _git("-c", "user.name=scan", "-c", "user.email=scan@localhost", "merge", "-q", "--no-ff", "--no-edit", commit, where=tree)
        layer = tree / "src/djai/lean/beat_layer.py"
        code = layer.read_text()
        for old, new in EDITS:
            if code.count(old) != 1:
                raise SystemExit("beat_layer.py is not as the final head's two words expect")
            code = code.replace(old, new)
        layer.write_text(code)
        _git("add", "src/djai/lean/beat_layer.py", where=tree)
        if not _engine(tree).startswith(ENGINE):
            raise SystemExit(f"the engine did not come out as {ENGINE}")
    for commit in (SLIP, UNEVEN):
        if subprocess.run(["git", "-C", str(ROOT), "cat-file", "-e", commit], capture_output=True, check=False).returncode:
            _git("fetch", "-q", "origin", *BRANCHES)
        (work / "deps" / Path(commit.partition(":")[2]).name).write_text(_git("show", commit) + "\n")
    return tree


def _clean(work: Path, number: int) -> None:
    """The parts of a song this run fetched (``fetched/N`` says so), and what it left behind."""
    shutil.rmtree(work / "tmp" / str(number), ignore_errors=True)
    shutil.rmtree(work / "fetch" / str(number), ignore_errors=True)
    if (work / "fetched" / str(number)).is_file():
        (work / "in" / f"S{number}.mp3").unlink(missing_ok=True)
        shutil.rmtree(work / "stems" / f"S{number}", ignore_errors=True)
        (work / "fetched" / str(number)).unlink()


def _fetch(work: Path, number: int) -> bool:
    """The recording and parts, in a process of their own (as ``gate`` fetches them)."""
    if (work / "in" / f"S{number}.mp3").is_file() and (work / "stems" / f"S{number}").is_dir():
        return True
    (work / "fetched" / str(number)).touch()
    with open(work / "logs" / f"{number}.fetch.log", "w") as log:
        return not subprocess.run([sys.executable, "-c", FETCH, str(ROOT / "tools/ops"), str(work), str(number)], stdout=log, stderr=log,
                                  check=False).returncode


def _need(work: Path, number: int, budget: int) -> int:
    """The memory the song may take; the whole budget where its length cannot be told, so it runs alone."""
    import soundfile
    try:
        return int(MB_BASE + MB_A_SECOND * soundfile.info(work / "in" / f"S{number}.mp3").duration) if _fetch(work, number) else budget
    except (OSError, RuntimeError):
        return budget


def _start(work: Path, tree: Path, number: int) -> dict:
    tmp = work / "tmp" / str(number)
    tmp.mkdir(parents=True, exist_ok=True)
    _fetch(work, number)                  # a song that did not arrive ends with its own error line
    env = {**os.environ, "DJAI_TWO_TEMPOS": "0", "OMP_NUM_THREADS": "2", "HF_HUB_OFFLINE": "1", "TMPDIR": str(tmp), "PYTHONPATH": str(tree / "src")}
    log = open(work / "logs" / f"{number}.log", "w")
    proc = subprocess.Popen([sys.executable, "-W", "ignore", str(Path(__file__).resolve()), str(work), str(number), "--one"],
                            cwd=tree, env=env, stdout=log, stderr=log)
    return {"n": number, "proc": proc, "log": log, "at": time.monotonic()}


def run(work: Path, wanted: list[int], jobs: int) -> int:
    """``jobs`` songs side by side; a second one only where both fit the memory this process may use."""
    tree = prepare(work)
    print(engine_line(tree, str(tree / "src/djai/__init__.py"), _git("rev-parse", "HEAD", where=tree), _engine(tree)), flush=True)
    queue, running, alone, tried = to_do(work, wanted), [], set(), set()
    total = next(int(x.split()[1]) // 1024 for x in Path("/proc/meminfo").read_text().splitlines() if x.startswith("MemTotal:"))
    budget = limit_mb(Path("/proc/self/cgroup").read_text(), Path("/sys/fs/cgroup"), total) - MB_KEPT
    needs: dict[int, int] = {}

    def need(n: int) -> int:
        if n not in needs:
            needs[n] = _need(work, n, budget)
        return needs[n]
    print(f"{len(queue)} of {len(wanted)} songs to read; {budget} MB for them", flush=True)
    try:
        while queue or running:
            held = [job["n"] for job in running]
            if queue and (not running or (len(running) < jobs and not alone.intersection(held)
                                          and time.monotonic() - running[-1]["at"] > 60)):
                number = next_song([n for n in queue[:3] if not running or n not in alone], need, held, budget)
                if number is not None:
                    queue.remove(number)
                    running.append(_start(work, tree, number))
            time.sleep(3)
            for job in [j for j in running if j["proc"].poll() is not None]:
                running.remove(job)
                job["log"].close()
                n = job["n"]
                row = _row(work, n)
                if (row is None or "error" in row) and n not in tried:       # killed for memory, or a passing fault: once more, alone
                    tried.add(n)
                    alone.add(n)
                    queue.append(n)
                else:
                    _clean(work, n)
                gather(work)
                said = "no line" if row is None else row.get("error") or "read"
                print(f"{n} {said} {(time.monotonic() - job['at']) / 60:.1f} min; {len(queue)} left; disk free "
                      f"{shutil.disk_usage(work).free // 2**30} GB", flush=True)
    finally:
        for job in running:
            job["proc"].kill()
    return 1 if to_do(work, wanted) else 0


def main(argv: list[str]) -> int:
    ask = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ask.add_argument("work", type=Path)
    ask.add_argument("numbers")
    ask.add_argument("--jobs", type=int, default=2)
    ask.add_argument("--one", action="store_true", help=argparse.SUPPRESS)
    told = ask.parse_args(argv)
    work = told.work.resolve()
    if work == ROOT or ROOT in work.parents:
        print("WORK must lie outside the repository")
        return 2
    if told.one:
        one(work, int(told.numbers))
        return 0
    return run(work, numbers(told.numbers), told.jobs)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
