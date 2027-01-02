"""The final run: every song of a list built, measured and judged by ONE engine commit, on as many machines as wanted.

    python tools/ops/final_run.py run OUT --songs 1-99 --share 3/10 --commit <sha> [--approved 123=<sha256>] [--no-dj]
    python tools/ops/final_run.py list --songs 1-99 --share 3/10        which numbers that share holds; nothing is fetched
    python tools/ops/final_run.py table OUT [OUT ...] [--songs 1-99]    what is finished, by number, and of the wanted what is not
    python tools/ops/final_run.py check OUT --songs 1-99 --share 3/10   before a run: is every recording and every part there, and is this machine like the others
    python tools/ops/final_run.py pack OUT --out FILE.zip               this machine's finished songs under their own names (``intros pack``)
    python tools/ops/final_run.py reference FOLDER --approved 123=<sha256> --commit <sha>
                                                                        the numbers of an approved build, step by step, to say where another parts from it

One song at a time: its recording and its six parts are fetched from the private draft releases, checked against their
digests, built (``song_check.engine``), read by the sheet for a file that is wanted as the same track with an intro
(``intro_only``). With a fault it is recorded and left: nobody mends a single song here. Without one the DJ judges it in
his usual round, which may order repairs, within ``--cap-usd`` a song and ``--most-usd`` a machine. Then the parts and the
builds are deleted and the next song comes.

**Who takes which.** ``--share i/n``: the numbers in order, every n-th from the i-th on. Ten machines with the same list
and 1/10 to 10/10 cover it without overlap.

**A machine that stops.** Start it again with the same command: a recorded song is skipped. A song the run died on ``DEATHS`` times (a crash or a full memory ends the
whole process) is recorded as failed and passed over, so one song cannot stall a machine; ``OUT/trying/NN`` removed, it is tried again. A stop by hand does not count.
Why a song failed is in ``OUT/logs/NN.txt`` (private: it may hold a name). A machine that is lost for good loses OUT: send each finished file on as it comes.

**Where the files are.** ``OUT/finished``: ``NN-intro.mp3``, ``NN-qa.json`` and the record ``NN_checked.json`` of every song
the DJ approved, as ``intros pack OUT/finished --approvals OUT/finished`` reads them. ``OUT/held``: the same of all others.
``OUT/records/NN.json``: numbers only (outcome, sha256, faults, commit, minutes, dollars): these may be shown to anybody.
The reports in ``finished`` and ``held`` hold titles: OUT must lie outside the repository.

**It stops** (exit 3) under ``--free-gb`` of free disk, (exit 4) when a song named with both ``--also`` and
``--approved`` comes out as other bytes than the owner approved (the machine is not like the others) or the DJ cannot be asked any more, and refuses to start (exit 2) on a checkout that is not exactly ``--commit``, with changed
or new files in ``src``, with a ``DJAI_`` switch set that changes a build, or in a folder begun at another commit. Started
again it goes on: a recorded song is skipped, one that failed to be fetched or built (outcome ``error``) is tried again.

A file with exactly the bytes the owner approved is finished by his word (``by`` "owner", never in the DJ's name): its sheet is recorded, the DJ is not asked and orders nothing.
An approved song that is only in the share and comes out as other bytes is held and reported, whatever the DJ said of it; the run goes on.

Limits: words and lyrics are looked up over the network while building, so two machines can still choose another entry for
one song. The approved songs are the test of that: give one to every machine with ``--also``. Only numbers are printed.
"""
from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
import traceback
import urllib.request
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
os.environ["OMP_NUM_THREADS"] = "2"                  # as the approved files were built, whatever the machine had set (``gate.py`` too)
os.environ.setdefault("HF_HUB_OFFLINE", "1")
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tools/stemtrain"), str(ROOT / "tools/stemtrain/jobs")]

REPO = "ahmadmhdnabilalzain-bot/sonobolt"
SONGS, PARTS, INDEX = "djai-private-intro-test-inputs", "djai-private-stems-resplit-mega53-20261228", "intro-inputs.json"
FREE_GB, TRIES = 6.0, 3
# repairs no run may do without; ``--contains`` adds more, as the final commit once it is named
NEEDED = {"86f7d03f": "an approved file stays as it was (69)", "817be6f1": "a song with a grid fault gets the other grids"}
REFERENCES = ROOT / "tools/ops/approved"          # NN.json: the numbers of the build the owner approved, step by step
# variables that may be set: they name the doors of the DJ and of his listener and where models lie, and change no sample of a build
HARMLESS = {"DJAI_DJ_MODEL", "DJAI_DJ_VIA", "DJAI_ALIGN_WEIGHTS", "DJAI_PANNS_DIR", "DJAI_CLAP_DIR", "DJAI_EARS_PYLIB", "DJAI_STEM_WEIGHTS", "DJAI_DATA", "DJAI_WORK",
            "DJAI_LISTENER", "DJAI_EAR_AUDIT", "DJAI_QWEN_API_KEY", "DJAI_QWEN_ENDPOINT"}
ERROR, FAULTS, APPROVED, OWNER = "error", "faults", "approved", "owner"
SILENT = "the DJ gave no answer"
DIED, DEATHS = "the run died on it twice", 2
SAME = {130: 110}                    # one recording under two numbers: it is built once and packed under both names
NEEDED_GB = 12.0                     # of memory: a build takes up to about 9
BUILD_GB = 8.0                       # free before a song is started: one build takes about 7
LOCK = Path("/tmp/djai-final-run.lock")   # one for the machine, whatever OUT and TMPDIR are: one final run builds at a time
REFUSED, NO_ROOM, STOPPED = 2, 3, 4


class NotBuilt(Exception):
    """The build did not come to an end: the song is tried again at the next start."""


class Refused(Exception):
    """Not to be started like this; the text holds no name."""


class Missing(OSError):
    """An input is not in the private releases. The text holds no name, so the record may say it."""


class Stop(Exception):
    """The whole run ends here."""

    def __init__(self, why: str, code: int):
        super().__init__(why)
        self.code = code


@dataclass
class Record:
    song: int
    outcome: str
    commit: str
    sha256: str | None = None
    counts: bool = False
    by: str | None = None
    beat_one: str | None = None
    faults: list[str] = field(default_factory=list)
    open: list[str] = field(default_factory=list)
    repairs: list[str] = field(default_factory=list)
    bpm: float | None = None
    minutes: float = 0.0
    usd: float = 0.0
    heard: bool = False                  # did a listener hear this very file
    leads: int = 0                       # places the listener named, and how many of them a measurement confirmed
    confirmed: int = 0
    listen_usd: float = 0.0
    why: str = ""
    tools: dict[str, str] = field(default_factory=dict)


# ------------------------------------------------------------------ which songs
def listed(told: str) -> list[int]:
    """``"7,1-3,2"`` -> 7 1 2 3, each once, in the order written."""
    out: dict[int, None] = {}
    for part in filter(None, (p.strip() for p in told.replace(" ", ",").split(","))):
        first, _, last = part.partition("-")
        a, b = int(first), int(last or first)
        if not 1 <= a <= b:
            raise ValueError(f"{part} is no range of song numbers")
        out.update(dict.fromkeys(range(a, b + 1)))
    if not out:
        raise ValueError("no song numbers")
    return list(out)


def numbers(told: str) -> list[int]:
    """``"7,1-3"`` -> 1 2 3 7, each once, in order."""
    return sorted(listed(told))


def share(songs: list[int], told: str) -> list[int]:
    """``told``: ``"i/n"``, from 1."""
    i, _, n = told.partition("/")
    if not (i.isdigit() and n.isdigit() and 1 <= int(i) <= int(n)):
        raise ValueError(f"a share is i/n with i from 1 to n, not {told}")
    return sorted(songs)[int(i) - 1::int(n)]


def approvals(told: list[str]) -> dict[int, str]:
    out = {}
    for pair in told:
        number, _, digest = pair.partition("=")
        digest = digest.lower()
        if not number.isdigit() or len(digest) != 64 or set(digest) - set("0123456789abcdef"):
            raise ValueError("--approved is NUMBER=SHA256, all 64 digits")
        out[int(number)] = digest
    return out


# ------------------------------------------------------------------ may it start
def _git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, check=True).stdout.strip()


def engine_commit(wanted: str, git: Callable[..., str] = _git, environ: dict[str, str] | None = None, contains: tuple[str, ...] = ()) -> str:
    """The full commit of this checkout, when it is the wanted one, untouched and holding ``NEEDED`` and ``contains``."""
    head = git("rev-parse", "HEAD")
    if len(wanted) < 7 or not head.startswith(wanted.lower()):
        raise Refused(f"this checkout is {head[:12]}, not the commit of the run")
    if dirty := git("status", "--porcelain", "--untracked-files=all", "--", "src", "tools"):
        raise Refused(f"{len(dirty.splitlines())} changed or new file(s) in src or tools: the engine is not that commit")
    if switches := sorted(k for k in (os.environ if environ is None else environ) if k.startswith("DJAI_") and k not in HARMLESS):
        raise Refused(f"set, and may change a build: {', '.join(switches)}")
    for needed in (*NEEDED, *contains):
        try:
            git("merge-base", "--is-ancestor", needed, head)
        except subprocess.CalledProcessError:
            why = f" ({NEEDED[needed]})" if needed in NEEDED else ""
            raise Refused(f"this engine does not contain {needed[:8]}{why}") from None
    return head


def begun(out: Path, commit: str, asked: bool = True) -> None:
    """The folder belongs to one commit, and to runs with the DJ or to runs without him: a song he never saw would be skipped as done."""
    if ROOT == out.resolve() or ROOT in out.resolve().parents:
        raise Refused("OUT lies inside the repository: no audio and no title may lie there")
    out.mkdir(parents=True, exist_ok=True)
    note, commit = out / "commit", commit if asked else f"{commit} without the DJ"
    if note.is_file() and note.read_text().strip() != commit:
        raise Refused("this folder was begun at another commit, or with the DJ and now without him: take a new one")
    note.write_text(commit + "\n")


def tool_versions() -> dict[str, str]:
    """What makes the sound beside our own code: two machines that differ here may give other bytes."""
    import librosa
    import numpy
    import scipy
    import soxr
    found = {"numpy": numpy.__version__, "scipy": scipy.__version__, "librosa": librosa.__version__, "soxr": soxr.__version__, "threads": os.environ["OMP_NUM_THREADS"]}
    for name, args in (("ffmpeg", ["-version"]), ("rubberband", ["--version"])):
        try:
            ran = subprocess.run([name, *args], capture_output=True, text=True, check=False)
            found[name] = next(iter((ran.stdout + ran.stderr).strip().splitlines()), "?")[:60]
        except OSError:
            found[name] = "missing"
    return found


def free_gb(path: Path) -> float:
    return shutil.disk_usage(path).free / 1e9


def free_memory_gb(proc: Path = Path("/proc"), groups: Path = Path("/sys/fs/cgroup")) -> float:
    """What this run can still use: the kernel's MemAvailable, no more than any limit of its container leaves (cgroup 1 or 2), and what it holds already."""
    def kb(file: str, name: str) -> int:
        return next(int(line.split()[1]) for line in (proc / file).read_text().splitlines() if line.startswith(name + ":")) * 1024
    free = kb("meminfo", "MemAvailable")
    for line in (proc / "self/cgroup").read_text().splitlines():
        _, kind, where = line.split(":", 2)
        if kind not in ("memory", ""):
            continue
        base = groups / kind if kind else groups
        limits, used, cache = (("memory.limit_in_bytes", "memory.usage_in_bytes", "total_inactive_file") if kind else ("memory.max", "memory.current", "inactive_file"))
        folder = base / where.lstrip("/")
        while folder == base or base in folder.parents:
            try:
                limit, taken = (folder / limits).read_text().strip(), int((folder / used).read_text())
                if limit != "max":
                    stat = dict(x.split() for x in (folder / "memory.stat").read_text().splitlines())
                    free = min(free, int(limit) - taken + int(stat.get(cache, 0)))
            except (OSError, ValueError):
                pass
            folder = folder.parent
    return (free + kb("self/status", "VmRSS")) / 1e9


def machine_lock():
    """Held as long as the file is open: a second final run on this machine is refused, in whatever folder it works."""
    try:
        lock = open(LOCK, "a")                                    # noqa: SIM115 - held until the process ends
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        raise Refused("another final run works on this machine: one build takes about 7 GB") from None
    return lock


# ------------------------------------------------------------------ the private releases
class Store:
    """Recording and parts by number. Nothing of it is ever printed: the index holds file names."""

    def __init__(self, repo: str = REPO, run: Callable = subprocess.run):
        self.repo, self.run = repo, run
        self.assets: dict[str, dict[str, dict]] = {}
        self._index: dict[int, dict] | None = None

    def _json(self, path: str):
        for attempt in range(TRIES):
            ran = self.run(["gh", "api", path], capture_output=True, text=True)
            if ran.returncode == 0:
                return json.loads(ran.stdout)
            time.sleep(2 ** attempt)
        raise OSError("the private release could not be listed")

    def _of(self, release: str) -> dict[str, dict]:
        """Every asset of the release, page by page: the list inside a release is cut short."""
        if release not in self.assets:
            found = next((r for page in range(1, 6) for r in self._json(f"repos/{self.repo}/releases?per_page=100&page={page}") if release in (r["tag_name"], r["name"])), None)
            if found is None:
                raise OSError("a private release is not there, or this login may not see it")
            rows, page = [], 1
            while len(more := self._json(f"repos/{self.repo}/releases/{found['id']}/assets?per_page=100&page={page}")) == 100:
                rows, page = rows + more, page + 1
            self.assets[release] = {a["name"]: a for a in rows + more}
        return self.assets[release]

    def _fetch(self, asset: dict, to: Path) -> Path:
        part = to.with_name(to.name + ".part")
        for attempt in range(TRIES):
            with open(part, "wb") as f:
                ran = self.run(["gh", "api", "-H", "Accept: application/octet-stream", f"repos/{self.repo}/releases/assets/{asset['id']}"], stdout=f, stderr=subprocess.DEVNULL)
            if ran.returncode == 0 and part.stat().st_size == asset["size"] and (not asset.get("digest") or asset["digest"] == f"sha256:{sha256(part)}"):
                os.replace(part, to)
                return to
            part.unlink(missing_ok=True)
            time.sleep(2 ** attempt)
        raise OSError("a file of the private release did not arrive whole")

    def index(self, work: Path) -> dict[int, dict]:
        if self._index is None:
            path = self.names_file(work / INDEX)
            self._index = {int(e["order"]): e for e in json.loads(path.read_text(encoding="utf-8"))["files"]}
            path.unlink()
        return self._index

    def names_file(self, path: Path) -> Path:
        """The list of the recordings with their names, at ``path``: private."""
        return self._fetch(self._of(SONGS)[INDEX], path)

    def original_name(self, number: int, work: Path) -> str:
        return self.index(work)[number]["filename"]

    def fetch(self, number: int, work: Path) -> tuple[Path, Path]:
        """``(recording, folder of the measuring parts)``, the two played files above that folder. The recording keeps its original name: the build takes its random
        seed from it, and the approved files were built so."""
        import song_folder
        entry = self.index(work).get(number)
        parts = self._of(PARTS).get(f"batch__{number:02d}-song.zip")
        if entry is None or parts is None:
            raise Missing("the recording or its parts are not in the private releases")
        (work / "recording").mkdir()
        recording = work / "recording" / Path(entry["filename"]).name
        self._fetch(self._of(SONGS)[entry["asset"]["name"]], recording)
        if sha256(recording) != entry["sha256"]:
            raise OSError("the recording is not the one of the index")
        packed = self._fetch(parts, work / f"{number:02d}-song.zip")
        told = song_folder.build(packed, recording, work / "parts")
        packed.unlink()
        if not (told["lengths"] and told["sums"] and told["no_clipping"]):
            raise OSError("its parts do not add up to the recording")
        folder = work / "parts" / f"{number:02d}"
        for copy in folder.glob("song.*"):
            copy.unlink()
        return recording, folder / "measuring"


def sha256(path: Path) -> str:
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


# ------------------------------------------------------------------ where two builds of one song part
def _pick(said: dict, *keys: str) -> dict:
    return {k: said[k] for k in keys if k in said}


def build_steps(report: dict, tools: dict[str, str]) -> dict:
    """What a build read and decided, in the order it does: numbers and fixed words only, never a title or a lyric."""
    inputs, grid = report.get("inputs") or {}, report.get("one_tempo") or {}
    groove, finish = report.get("groove") or {}, report.get("finish") or {}
    mapped = next((str(t.get("reason") or "") for t in report.get("trace") or [] if t.get("stage") == "song_map"), "")
    said = mapped.partition("lyrics ")[2].split()[:1]
    return {"inputs": {"recording": inputs.get("recording"), "parts": sorted(v for k, v in inputs.items() if k != "recording")},
            "tools": dict(tools),
            "grid": {**_pick(grid, "bpm", "method", "ratio", "grid_moved_ms", "confidence"), "shift_beats": (grid.get("beat_one") or {}).get("shift_beats"),
                     "maps_tried": [m.get("map") for m in report.get("maps_tried") or []]},
            "sections": {**_pick(report, "entry_bar", "intro_bars"), "lyrics": said[0].strip(":;,") if said else None},
            "beat": {**_pick(report, "beat_added"), **_pick(groove, "segments"),
                     "runs": [_pick(r, "bars", "source", "pattern", "donor_bar", "kicks_moved", "kicks_left_out", "stops_s", "gain_db") for r in (groove.get("beat_under") or {}).get("runs") or []]},
            "finish": _pick(finish, "shape", "level", "bars_raised_db", "holes_filled", "first_beat_from", "end_cut_s", "loudness", "listener_ways")}


def _apart(a, b, at: str = "") -> list[str]:
    if isinstance(a, dict) and isinstance(b, dict):
        return [x for k in sorted({*a, *b}) for x in _apart(a.get(k), b.get(k), f"{at}.{k}" if at else k)]
    return [] if a == b else [at]


def first_difference(approved: dict, mine: dict) -> str:
    """The first step whose readings differ, with up to three of their names. The readings went through JSON in the reference."""
    mine = json.loads(json.dumps(mine, default=float))
    for step in mine:
        if found := _apart(approved.get(step), mine[step]):
            return f"{step} ({', '.join(found[:3])})"
    return "no step's readings: only the encoded bytes"


def parted(number: int, approved: str, report: dict, tools: dict[str, str]) -> str:
    try:
        kept = json.loads((REFERENCES / f"{number:02d}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        kept = {}
    if kept.get("sha256") != approved:
        return "no reference of the approved build"
    return "parted at " + first_difference(kept["steps"], build_steps(report, tools))


def take_reference(number: int, folder: Path, approved: str, commit: str, tools: dict[str, str]) -> Path:
    """``REFERENCES/NN.json`` from the build in ``folder`` whose file is exactly the approved one."""
    for mp3 in sorted(folder.glob("*.mp3")):
        if sha256(mp3) != approved:
            continue
        reports = sorted(folder.glob("*qa.json"))
        own = folder / mp3.name.replace("-intro.mp3", "-qa.json")
        if own not in reports and len(reports) != 1:
            break
        report = json.loads((own if own in reports else reports[0]).read_text(encoding="utf-8"))
        REFERENCES.mkdir(parents=True, exist_ok=True)
        path = REFERENCES / f"{number:02d}.json"
        path.write_text(json.dumps({"sha256": approved, "commit": commit, "steps": build_steps(report, tools)}, indent=1, default=float) + "\n", encoding="utf-8")
        return path
    raise Refused("not the approved bytes: no file here with its report has them")


# ------------------------------------------------------------------ one song
def judge(number: int, recording: Path, parts: Path, folder: Path, ask, spent: Callable[[], float], cap_usd: float, approved: str = "", ears=None) -> dict:
    """``ears``: ``hearing.Ears`` of this song. ``approved``: the bytes the owner approved: made at the first build, they need no other word. The song's round, or its first sheet alone when that has a fault. Returns ``song_check.loop``'s record, with ``report``, the report of the file it names."""
    from djai.lean import grid
    from djai.lean.song_check import engine, looks, loop, sheet

    seen: dict[str, sheet.Sheet] = {}
    reports: dict[str, dict] = {}
    name = f"{number:02d}"
    builder = engine.Builder(recording, parts, folder)

    def measure(report: dict) -> sheet.Sheet:
        path = str((report.get("output") or {}).get("path"))
        reports[path] = report
        if path not in seen:
            seen[path] = sheet.of_build(report, song=name, track=grid.estimate_beats, intro_only=True)
            (folder / f"sheet-{len(seen)}.txt").write_text(sheet.as_text(seen[path]) + "\n", encoding="utf-8")
        return seen[path]
    first = builder.build([])
    whole(first)
    found = measure(first)
    file = (first.get("output") or {}).get("path")
    if approved and file and Path(file).is_file() and sha256(Path(file)) == approved:
        verdict = {**loop.verdict(APPROVED, OWNER, file, found), "counts": True}
        record = {"song": name, "outcome": APPROVED, "by": OWNER, "why": "the owner approved exactly this file by ear", "file": file, "open": [],
                  "rounds": [{"actions": [], "sheet": loop._note(found), "answer": None}], "usd": 0.0, "verdict": verdict}
    elif found.faults() or not Path((first.get("output") or {}).get("path") or "").is_file():
        faults = [x.name for x in found.faults()]
        record = {"song": name, "outcome": FAULTS, "by": "measurement", "why": "", "file": file, "open": faults or [x.name for x in found.open() if x.name in ("file", "audio")],
                  "rounds": [{"actions": [], "sheet": loop._note(found), "answer": None}], "usd": 0.0, "verdict": loop.verdict(FAULTS, "measurement", file, found)}
    else:
        record = loop.check_song(name, builder, ask, measure, cap_usd=cap_usd, spent=spent, hear=None if ears is None else ears.hear,
                                 eyes=looks.Eyes(builder.song, None if ears is None else ears.hear))
    builder.close()
    return {**record, "report": whole(reports.get(str(record["file"]), first))}


def whole(report: dict) -> dict:
    """``build_song`` never raises: out of memory, or a child program killed, comes back as status "refused" with whatever it had written. Such a build is no
    result. Only the stage and the error's type are kept: its message may hold a name."""
    if report.get("status") != "refused":
        return report
    said = re.match(r"error in ([A-Za-z_ ]+): (\w+)", str(report.get("reason") or ""))
    raise NotBuilt(f"not built: error in {said[1]} ({said[2]})" if said else "not built: the build refused")


def drop_files(out: Path, number: int) -> None:
    """What an earlier try of this song left in ``finished`` or ``held``: without a record that counts it, it is no result."""
    for old in (out / d / f"{number:02d}{end}" for d in ("finished", "held") for end in ("-intro.mp3", "-qa.json", "_checked.json")):
        old.unlink(missing_ok=True)


def put_away(number: int, said: dict, original: str, out: Path, approved: str = "") -> str | None:
    """``approved``: the only bytes that may count as finished, when the owner approved this song. The file, its report under the original's name and the DJ's record, to ``finished`` or ``held``. Its sha256."""
    here = Path(said["file"]) if said.get("file") else None
    good = bool(said["verdict"]["counts"]) and here is not None and here.is_file() and approved in ("", sha256(here))
    folder, name = out / ("finished" if good else "held"), f"{number:02d}"
    folder.mkdir(exist_ok=True)
    drop_files(out, number)
    file = Path(said["file"]) if said.get("file") else None
    report = {**said["report"], "song": original}
    digest = None
    if file is not None and file.is_file():
        part = folder / f"{name}.part"
        shutil.copyfile(file, part)
        os.replace(part, folder / f"{name}-intro.mp3")
        digest = sha256(folder / f"{name}-intro.mp3")
        report["output"] = {**report["output"], "path": str(folder / f"{name}-intro.mp3"), "name": f"{name}-intro.mp3"}
    for path, content in ((folder / f"{name}-qa.json", report), (folder / f"{name}_checked.json", {k: v for k, v in said.items() if k not in ("report", "file")})):
        path.write_text(json.dumps(content, indent=1, ensure_ascii=False, default=float), encoding="utf-8")
    return digest


def record_of(out: Path, number: int) -> Record | None:
    try:
        return Record(**json.loads((out / "records" / f"{number:02d}.json").read_text(encoding="utf-8")))
    except (OSError, ValueError, TypeError):
        return None


def note(out: Path, record: Record) -> None:
    folder = out / "records"
    folder.mkdir(exist_ok=True)
    part = folder / f"{record.song:02d}.part"
    part.write_text(json.dumps(asdict(record), indent=1), encoding="utf-8")
    os.replace(part, folder / f"{record.song:02d}.json")


def one(number: int, out: Path, commit: str, store, ask, spent: Callable[[], float], *, cap_usd: float, tools: dict[str, str], approved: dict[int, str], judged: Callable = judge, test: bool = False, ears: Callable[[int], object] | None = None) -> Record:
    """``test``: this song tests the machine; other bytes than the approved end the run."""
    started, paid = time.monotonic(), spent()
    earlier = record_of(out, number)                 # a try that failed may have paid already: its money stays counted
    work, folder = out / "work" / f"{number:02d}", out / "build" / f"{number:02d}"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    drop_files(out, number)
    shutil.rmtree(folder, ignore_errors=True)        # what a stopped try left would be read back, not made: every song starts as on a new machine
    folder.mkdir(parents=True)
    report: dict = {}
    try:
        recording, parts = store.fetch(number, work)
        said = judged(number, recording, parts, folder, ask, spent, cap_usd, approved.get(number, ""), ears(number) if ears is not None else None)
        if any(r.get("no_answer") for r in said["rounds"]):       # a file he did not judge is not done
            raise LookupError(SILENT)
        report = said["report"]
        digest = put_away(number, said, store.original_name(number, work), out, approved.get(number, ""))
        sheet_now = said["rounds"][-1]["sheet"] if said["rounds"] else {"faults": [], "open": []}
        record = Record(number, said["outcome"], commit, digest, bool(said["verdict"]["counts"]), said["verdict"]["by"], said["verdict"]["beat_one"], sheet_now["faults"], list(said["open"]),
                        [a for a in (said["rounds"][-1]["actions"] if said["rounds"] else [])], said["report"].get("bpm"), tools=tools)
        heard = said.get("heard") or {}
        leads = heard.get("leads") or []
        record.heard, record.leads, record.confirmed, record.listen_usd = bool(heard.get("heard")), len(leads), sum(x["confirmed"] for x in leads), said.get("listen_usd", 0.0)
        for text in folder.glob("sheet-*.txt"):
            (out / "sheets").mkdir(exist_ok=True)
            shutil.copyfile(text, out / "sheets" / f"{number:02d}-{text.name}")
        shutil.rmtree(folder, ignore_errors=True)                # hundreds of MB, and the file is away
    except Exception as exc:  # noqa: BLE001 - the type only: a message may hold a name; the song is tried again when the run is started again
        why = str(exc) if str(exc) == SILENT or isinstance(exc, (Missing, NotBuilt)) else type(exc).__name__
        record = Record(number, ERROR, commit, why=why, tools=tools)
        (out / "logs").mkdir(exist_ok=True)
        (out / "logs" / f"{number:02d}.txt").write_text(traceback.format_exc(), encoding="utf-8")
        shutil.rmtree(folder, ignore_errors=True)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    record.minutes, record.usd = round((time.monotonic() - started) / 60, 1), round((earlier.usd if earlier else 0.0) + spent() - paid, 4)
    wrong = number in approved and record.outcome != ERROR and record.sha256 != approved[number]
    if wrong:
        record.why, record.counts = f"NOT the bytes the owner approved: held; {parted(number, approved[number], report, tools)}", False
    note(out, record)
    if wrong and test:
        raise Stop(f"song {number}: {record.why} ({(record.sha256 or 'no file')[:12]} here)", STOPPED)
    return record


def told(r: Record) -> str:
    return (f"{r.song:>3}  {r.outcome}{' by the owner' if r.by == OWNER else ''}  {(r.sha256 or '-')[:12]}  {r.minutes:g} min  ${r.usd:.2f}" + (f"  heard: {r.leads} leads, {r.confirmed} confirmed, ${r.listen_usd:.3f}" if r.heard else "  not heard" if r.by == "DJ" else "") + (f"  faults: {', '.join(r.faults)}" if r.faults else "")
            + (f"  repairs: {', '.join(r.repairs)}" if r.repairs else "") + (f"  {r.why}" if r.why else ""))


def stop_on_term() -> None:
    """A shutdown or a command's time limit (SIGTERM) is a stop by hand: no song is blamed for it. A crash or a full memory cannot be caught, and is."""
    def stop(*_):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, stop)


def go(songs: list[int], out: Path, commit: str, store, ask, spent: Callable[[], float], *, cap_usd: float, most_usd: float, least_free: float, approved: dict[int, str],
       tools: dict[str, str], tests: tuple[int, ...] = (), ears: Callable[[int], object] | None = None, room: Callable[[Path], float] = free_gb, memory: Callable[[], float] | None = None,
       judged: Callable = judge, say: Callable[[str], None] = print) -> None:
    silent = 0
    before = sum(r.usd for n in songs if (r := record_of(out, n)))            # what this folder's songs cost when it ran before
    for number in songs:
        done = record_of(out, number)
        if done is not None and done.outcome != ERROR:
            continue
        mark = out / "trying" / f"{number:02d}"                    # there until the song has its record: a process that dies leaves it
        tried = int(mark.read_text() or 1) if mark.is_file() else 0
        if tried >= DEATHS:
            drop_files(out, number)                               # what it was putting away when it died counts no more
            if done is None:                                      # said once; the song stays passed over until the mark is taken away
                note(out, Record(number, ERROR, commit, why=DIED, tools=tools))
                say(told(record_of(out, number)))
            continue
        if room(out) < least_free:
            raise Stop(f"less than {least_free:g} GB free: stopped before song {number}", NO_ROOM)
        if memory is not None and (free := memory()) < BUILD_GB:
            raise Stop(f"only {free:.0f} GB of memory free: another build or a test suite runs beside; stopped before song {number}", NO_ROOM)
        if ask is not None and before + spent() + cap_usd > most_usd:
            raise Stop(f"the next song could pass ${most_usd:g} on this machine: stopped before song {number}", STOPPED)
        mark.parent.mkdir(exist_ok=True)
        mark.write_text(str(tried + 1))
        try:
            record = one(number, out, commit, store, ask, spent, cap_usd=cap_usd, tools=tools, approved=approved, judged=judged, test=number in tests, ears=ears)
        except (Stop, KeyboardInterrupt):                         # the song did not bring the process down
            mark.unlink(missing_ok=True)
            raise
        mark.unlink(missing_ok=True)
        say(told(record))
        silent = silent + 1 if record.why == SILENT else 0
        if silent == 2:
            raise Stop("the DJ gave no answer for two songs in a row", STOPPED)


# ------------------------------------------------------------------ before a run
def inputs_missing(songs: list[int], store, work: Path) -> list[str]:
    """What the releases do not hold of these songs: a hole found now costs seconds, found by the run hours."""
    entries, recordings, parts = store.index(work), store._of(SONGS), store._of(PARTS)
    found = []
    for n in songs:
        if n not in entries:
            found.append(f"song {n}: not in the list of recordings")
            continue
        if entries[n]["asset"]["name"] not in recordings:
            found.append(f"song {n}: the recording is not in the private releases")
        if f"batch__{n:02d}-song.zip" not in parts:
            found.append(f"song {n}: its parts are not in the private releases")
    return found


def _installed(name: str) -> str | None:
    from importlib import metadata
    try:
        return metadata.version(name).split("+")[0]
    except metadata.PackageNotFoundError:
        return None


def other_versions(pins: Path, installed: Callable[[str], str | None] = _installed, names: tuple[str, ...] = ("numpy", "scipy", "librosa", "soxr", "soundfile", "pyloudnorm",
                   "torch", "torchaudio", "beat-this", "faster-whisper", "ctranslate2")) -> list[str]:
    """The libraries that make or read the sound and are not at the version the approved builds had (``constraints-lean.txt``)."""
    wanted = dict(line.split("#")[0].strip().split("==") for line in pins.read_text(encoding="utf-8").splitlines() if "==" in line.split("#")[0])
    found = []
    for name in (n for n in names if n in wanted):
        have = installed(name)
        if have != wanted[name]:
            found.append(f"{name} is {have}, the approved builds had {wanted[name]}" if have else f"{name} is not installed")
    return found


def machine_problems(out: Path) -> list[str]:
    """Why this machine could build other bytes than the others, or stop: tools, models, the words' source, memory and disk."""
    found = other_versions(ROOT / "constraints-lean.txt")
    for name, have in tool_versions().items():
        if have == "missing":
            found.append(f"{name} is not installed")
    try:
        from huggingface_hub import try_to_load_from_cache
        if not isinstance(try_to_load_from_cache("mobiuslabsgmbh/faster-whisper-large-v3-turbo", "model.bin"), str):
            found.append("the speech model is not complete: a build then gives needs_words and other bytes")
    except ImportError:
        found.append("huggingface_hub is not installed")
    if not (Path.home() / ".cache/torch/hub/checkpoints/beat_this-final0.ckpt").is_file():
        found.append("the beat tracker's model final0 is not here")
    try:
        urllib.request.urlopen(urllib.request.Request("https://lrclib.net/api/search?q=a", headers={"User-Agent": "final-run"}), timeout=20).close()
    except OSError:
        found.append("lrclib.net cannot be reached: lyrics would be missing and sections could come out other")
    memory = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 1e9
    if memory < NEEDED_GB:
        found.append(f"{memory:.0f} GB of memory: a build needs {NEEDED_GB:g}")
    if free_gb(out) < FREE_GB:
        found.append(f"less than {FREE_GB:g} GB of disk free")
    return found


def pack_share(out: Path, zipped: Path, store) -> str:
    """This machine's finished songs under their own names, as ``intros pack`` checks them. Says numbers only."""
    from djai.lean import intro_pack
    if ROOT == zipped.resolve() or ROOT in zipped.resolve().parents:
        raise Refused("the zip would lie inside the repository: it holds audio and names")
    if loose := sorted(n for p in (out / "finished").glob("*-intro.mp3") if (n := int(p.name.split("-")[0])) and not ((r := record_of(out, n)) and r.counts)):
        raise Refused(f"a file lies in finished without its record: {', '.join(map(str, loose))}; start the run again first")
    names = out / "work" / INDEX
    names.parent.mkdir(parents=True, exist_ok=True)
    try:
        store.names_file(names)
        listed = {e.number for e in intro_pack.read_names(names)}
        same = {n: m for n, m in SAME.items() if n in listed and m in listed}
        result = intro_pack.pack(out / "finished", out / "finished", names, zipped, same=same)
    finally:
        names.unlink(missing_ok=True)
    lines = intro_pack.report(result).splitlines()
    return "\n".join(line for line in lines if not line.startswith("missing")) + "\nsongs in: " + ", ".join(map(str, result.packed))


# ------------------------------------------------------------------ the command
def table(folders: list[Path], wanted: list[int] | None = None) -> tuple[str, bool]:
    """All records by number, and whether they fit together: one commit, one set of tools, no number with other bytes in two folders. ``wanted``: the numbers of
    the whole run, to say which are not finished and which nobody has built; ``SAME`` numbers are finished with their twin."""
    rows = [r for f in folders for p in sorted((f / "records").glob("*.json")) if (r := record_of(f, int(p.stem)))]
    lines = [told(r) for r in sorted(rows, key=lambda r: r.song)]
    commits, twice = {r.commit for r in rows}, sorted({r.song for r in rows if sum(x.song == r.song for x in rows) > 1})
    differ = [n for n in twice if len({r.sha256 for r in rows if r.song == n}) > 1]
    kinds = {o: sum(r.outcome == o for r in rows) for o in sorted({r.outcome for r in rows})}
    if moved := sorted({r.song for r in rows if r.why.startswith("NOT the bytes")}):
        lines.append(f"approved by the owner and other bytes here: {', '.join(map(str, moved))}")
    if deaf := sorted({r.song for r in rows if r.by == "DJ" and not r.heard}):
        lines.append(f"judged by the DJ but NOT HEARD: {', '.join(map(str, deaf))}")
    if failed := sorted((r.song, r.why) for r in rows if r.outcome == ERROR):
        lines.append("not built: " + "; ".join(f"{n} ({why.removeprefix('not built: ')})" for n, why in failed))
    lines.append(f"{len({r.song for r in rows})} songs: " + ", ".join(f"{n} {o}" for o, n in kinds.items()) + f"; ${sum(r.usd for r in rows):.2f} and ${sum(r.listen_usd for r in rows):.2f} for listening, {sum(r.minutes for r in rows) / 60:.1f} machine hours")
    if wanted:
        done, seen = {r.song for r in rows if r.counts}, {r.song for r in rows}
        need = [n for n in wanted if n not in SAME or SAME[n] not in wanted]
        lines.append(f"finished {len(done & set(need))} of {len(need)} wanted")
        for what, found in (("not finished", sorted(set(need) & seen - done)), ("not built yet", sorted(set(need) - seen))):
            if found:
                lines.append(f"{what}: {', '.join(map(str, found))}")
    unlike = sorted(k for k in {k for r in rows for k in r.tools} if len({r.tools[k] for r in rows if k in r.tools}) > 1)
    if unlike:
        lines.append(f"NOT ONE TOOLSET: {', '.join(unlike)} differ between the records")
    if len(commits) > 1:
        lines.append(f"NOT ONE ENGINE: {', '.join(c[:12] for c in sorted(commits))}")
    if differ:
        lines.append(f"other bytes on two machines: {', '.join(map(str, differ))}")
    return "\n".join(lines), len(commits) <= 1 and not differ and not unlike


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="final_run", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="what", required=True)
    for name in ("run", "list", "check"):
        p = sub.add_parser(name)
        if name != "list":
            p.add_argument("out", type=Path)
        p.add_argument("--songs", required=True, help="store numbers, as 1-40,57,60-99, or a file that holds them")
        p.add_argument("--share", default="1/1", help="i/n: this machine takes every n-th number from the i-th on")
        p.add_argument("--also", default="", help="numbers this machine builds first, whatever its share: an approved song, as a test of the machine")
        p.add_argument("--first", default="", help="of this machine's songs, build these first (after --also), in the order written: the longest ones")
        if name == "run":
            p.add_argument("--commit", required=True, help="the engine commit of the run")
            p.add_argument("--contains", action="append", default=[], metavar="SHA", help="a commit the engine must hold, beside the ones the tool names itself")
            p.add_argument("--approved", action="append", default=[], metavar="NUMBER=SHA256", help="a file the owner approved: other bytes are held and reported, and stop the run when the song is in --also")
            p.add_argument("--cap-usd", type=float, default=0.50, help="most the DJ may cost for one song (default %(default)s)")
            p.add_argument("--most-usd", type=float, help="most he may cost on this machine; needed unless --no-dj")
            p.add_argument("--most-listen-usd", type=float, default=0.70, help="most the listener may cost on this machine, kept in OUT over every start (default %(default)s)")
            p.add_argument("--no-listen", action="store_true", help="nobody listens: every song then counts as not heard")
            p.add_argument("--free-gb", type=float, default=FREE_GB)
            p.add_argument("--no-dj", action="store_true", help="build and measure only: no question, no cost, nothing approved")
    p = sub.add_parser("table")
    p.add_argument("outs", nargs="+", type=Path)
    p.add_argument("--songs", default="", help="the numbers of the whole run: says which are not finished and not built")
    p = sub.add_parser("reference")
    p.add_argument("folder", type=Path, help="a build folder: the file and its report")
    p.add_argument("--approved", required=True, metavar="NUMBER=SHA256")
    p.add_argument("--commit", required=True, help="the engine commit that built it")
    p = sub.add_parser("pack")
    p.add_argument("out", type=Path)
    p.add_argument("--out", dest="zipped", type=Path, required=True, help="the zip of this machine's finished songs; outside the repository")
    return ap


def wanted(args) -> list[int]:
    text = Path(args.songs).read_text(encoding="utf-8").replace("\n", ",") if Path(args.songs).is_file() else args.songs
    first = numbers(args.also) if args.also else []
    mine = share(numbers(text), args.share)
    slow = {n: at for at, n in enumerate(listed(args.first))} if args.first else {}
    return [*first, *(n for n in sorted(mine, key=lambda n: slow.get(n, len(slow))) if n not in first)]


def main(argv: list[str] | None = None) -> int:
    ap = parser()
    args = ap.parse_args(argv)
    if args.what == "table":
        text, fits = table(args.outs, numbers(args.songs) if args.songs else None)
        print(text)
        return 0 if fits else 1
    if args.what == "reference":
        try:
            (number, digest), = approvals([args.approved]).items()
            record = record_of(args.folder.parent, number)
            print(take_reference(number, args.folder, digest, args.commit, record.tools if record else tool_versions()))
        except (Refused, ValueError) as exc:
            print(f"refused: {exc}")
            return REFUSED
        return 0
    if args.what == "pack":
        try:
            print(pack_share(args.out, args.zipped, Store()))
        except (Refused, OSError, ValueError) as exc:
            print(f"refused: {exc}" if isinstance(exc, Refused) else f"not packed ({type(exc).__name__})")
            return REFUSED
        return 0
    try:
        songs = wanted(args)
        approved = approvals(args.approved) if args.what == "run" else {}
    except ValueError as exc:
        ap.error(str(exc))
    if args.what == "list":
        print(f"{len(songs)} songs: {', '.join(map(str, songs))}")
        return 0
    if args.what == "check":
        if ROOT == args.out.resolve() or ROOT in args.out.resolve().parents:
            print("refused: OUT lies inside the repository")
            return REFUSED
        args.out.mkdir(parents=True, exist_ok=True)
        found = machine_problems(args.out) + inputs_missing(songs, Store(), args.out)
        print("\n".join(found) if found else f"ready: {len(songs)} songs, every input is there and the machine is like the approved one")
        return 1 if found else 0
    try:
        commit = engine_commit(args.commit, contains=tuple(args.contains))
        begun(args.out, commit, not args.no_dj)
        ask, spent = None, lambda: 0.0
        if not args.no_dj:
            if args.most_usd is None:
                raise Refused("the DJ costs money: name --most-usd, or take --no-dj")
            from djai.lean.song_check import dj
            ask, spent = dj.from_environment()
            if ask is None:
                raise Refused("the DJ cannot be asked: his model or his door is not set")
        ears = None
        if not args.no_dj and not args.no_listen:
            from djai.lean.song_check import hearing
            if why := hearing.ready():
                raise Refused(f"nobody could listen: {why} (or take --no-listen)")
            ears = lambda number: hearing.from_environment(args.out / "listening.json", f"{number:02d}", run_usd=args.most_listen_usd, kept=args.out / "build" / f"{number:02d}" / "heard")  # noqa: E731
        lock = open(args.out / ".lock", "w")                      # noqa: SIM115 - held until the process ends
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise Refused("another run works in this folder") from None
        machine = machine_lock()                                  # noqa: F841 - held until the process ends
    except Refused as exc:
        print(f"refused: {exc}")
        return REFUSED
    stop_on_term()
    try:
        go(songs, args.out, commit, Store(), ask, spent, cap_usd=args.cap_usd, most_usd=args.most_usd or 0.0, least_free=args.free_gb, approved=approved, tools=tool_versions(), tests=tuple(numbers(args.also)) if args.also else (), ears=ears, memory=free_memory_gb)
    except Stop as exc:
        print(f"STOPPED: {exc}")
        return exc.code
    text, fits = table([args.out])
    print(text)
    return 0 if fits and not any(r.outcome == ERROR for n in songs if (r := record_of(args.out, n))) else 1


if __name__ == "__main__":
    raise SystemExit(main())
