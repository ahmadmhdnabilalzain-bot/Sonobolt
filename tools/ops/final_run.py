"""The final run: every song of a list built, measured and judged by ONE engine commit, on as many machines as wanted.

    python tools/ops/final_run.py run OUT --songs 1-99 --share 3/10 --commit <sha> [--approved 123=<sha256>] [--no-dj]
    python tools/ops/final_run.py list --songs 1-99 --share 3/10        which numbers that share holds; nothing is fetched
    python tools/ops/final_run.py table OUT [OUT ...]                   what is finished, by number

One song at a time: its recording and its six parts are fetched from the private draft releases, checked against their
digests, built (``song_check.engine``), read by the sheet for a file that is wanted as the same track with an intro
(``intro_only``). With a fault it is recorded and left: nobody mends a single song here. Without one the DJ judges it in
his usual round, which may order repairs, within ``--cap-usd`` a song and ``--most-usd`` a machine. Then the parts and the
builds are deleted and the next song comes.

**Who takes which.** ``--share i/n``: the numbers in order, every n-th from the i-th on. Ten machines with the same list
and 1/10 to 10/10 cover it without overlap.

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
import shutil
import subprocess
import sys
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for _name, _value in (("OMP_NUM_THREADS", "2"), ("HF_HUB_OFFLINE", "1")):     # as the approved files were built
    os.environ.setdefault(_name, _value)
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tools/stemtrain"), str(ROOT / "tools/stemtrain/jobs")]

REPO = "ahmadmhdnabilalzain-bot/sonobolt"
SONGS, PARTS, INDEX = "djai-private-intro-test-inputs", "djai-private-stems-resplit-mega53-20261228", "intro-inputs.json"
FREE_GB, TRIES = 6.0, 3
# variables that may be set: they name the doors of the DJ and of his listener and where models lie, and change no sample of a build
HARMLESS = {"DJAI_DJ_MODEL", "DJAI_DJ_VIA", "DJAI_ALIGN_WEIGHTS", "DJAI_PANNS_DIR", "DJAI_CLAP_DIR", "DJAI_EARS_PYLIB", "DJAI_STEM_WEIGHTS", "DJAI_DATA", "DJAI_WORK",
            "DJAI_LISTENER", "DJAI_EAR_AUDIT", "DJAI_QWEN_API_KEY", "DJAI_QWEN_ENDPOINT"}
ERROR, FAULTS, APPROVED, OWNER = "error", "faults", "approved", "owner"
SILENT = "the DJ gave no answer"
REFUSED, NO_ROOM, STOPPED = 2, 3, 4


class Refused(Exception):
    """Not to be started like this; the text holds no name."""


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
def numbers(told: str) -> list[int]:
    """``"1-3,7"`` -> 1 2 3 7, each once, in order."""
    out: set[int] = set()
    for part in filter(None, (p.strip() for p in told.replace(" ", ",").split(","))):
        first, _, last = part.partition("-")
        a, b = int(first), int(last or first)
        if not 1 <= a <= b:
            raise ValueError(f"{part} is no range of song numbers")
        out.update(range(a, b + 1))
    if not out:
        raise ValueError("no song numbers")
    return sorted(out)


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


def engine_commit(wanted: str, git: Callable[..., str] = _git, environ: dict[str, str] | None = None) -> str:
    """The full commit of this checkout, when it is the wanted one and untouched."""
    head = git("rev-parse", "HEAD")
    if len(wanted) < 7 or not head.startswith(wanted.lower()):
        raise Refused(f"this checkout is {head[:12]}, not the commit of the run")
    if dirty := git("status", "--porcelain", "--untracked-files=all", "--", "src", "tools"):
        raise Refused(f"{len(dirty.splitlines())} changed or new file(s) in src or tools: the engine is not that commit")
    if switches := sorted(k for k in (os.environ if environ is None else environ) if k.startswith("DJAI_") and k not in HARMLESS):
        raise Refused(f"set, and may change a build: {', '.join(switches)}")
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
            path = self._fetch(self._of(SONGS)[INDEX], work / INDEX)
            self._index = {int(e["order"]): e for e in json.loads(path.read_text(encoding="utf-8"))["files"]}
            path.unlink()
        return self._index

    def original_name(self, number: int, work: Path) -> str:
        return self.index(work)[number]["filename"]

    def fetch(self, number: int, work: Path) -> tuple[Path, Path]:
        """``(recording, folder of the measuring parts)``, the two played files above that folder. The recording keeps its original name: the build takes its random
        seed from it, and the approved files were built so."""
        import song_folder
        entry = self.index(work).get(number)
        parts = self._of(PARTS).get(f"batch__{number:02d}-song.zip")
        if entry is None or parts is None:
            raise OSError("the recording or its parts are not in the private releases")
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
    return {**record, "report": reports.get(str(record["file"]), first)}


def put_away(number: int, said: dict, original: str, out: Path, approved: str = "") -> str | None:
    """``approved``: the only bytes that may count as finished, when the owner approved this song. The file, its report under the original's name and the DJ's record, to ``finished`` or ``held``. Its sha256."""
    here = Path(said["file"]) if said.get("file") else None
    good = bool(said["verdict"]["counts"]) and here is not None and here.is_file() and approved in ("", sha256(here))
    folder, name = out / ("finished" if good else "held"), f"{number:02d}"
    folder.mkdir(exist_ok=True)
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
    work, folder = out / "work" / f"{number:02d}", out / "build" / f"{number:02d}"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    folder.mkdir(parents=True, exist_ok=True)
    try:
        recording, parts = store.fetch(number, work)
        said = judged(number, recording, parts, folder, ask, spent, cap_usd, approved.get(number, ""), ears(number) if ears is not None else None)
        if any(r.get("no_answer") for r in said["rounds"]):       # a file he did not judge is not done
            raise LookupError(SILENT)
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
        record = Record(number, ERROR, commit, why=SILENT if str(exc) == SILENT else type(exc).__name__, tools=tools)
        shutil.rmtree(folder, ignore_errors=True)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    record.minutes, record.usd = round((time.monotonic() - started) / 60, 1), round(spent() - paid, 4)
    wrong = number in approved and record.outcome != ERROR and record.sha256 != approved[number]
    if wrong:
        record.why, record.counts = "NOT the bytes the owner approved: held", False
    note(out, record)
    if wrong and test:
        raise Stop(f"song {number}: {record.why} ({(record.sha256 or 'no file')[:12]} here)", STOPPED)
    return record


def told(r: Record) -> str:
    return (f"{r.song:>3}  {r.outcome}{' by the owner' if r.by == OWNER else ''}  {(r.sha256 or '-')[:12]}  {r.minutes:g} min  ${r.usd:.2f}" + (f"  heard: {r.leads} leads, {r.confirmed} confirmed, ${r.listen_usd:.3f}" if r.heard else "  not heard" if r.by == "DJ" else "") + (f"  faults: {', '.join(r.faults)}" if r.faults else "")
            + (f"  repairs: {', '.join(r.repairs)}" if r.repairs else "") + (f"  {r.why}" if r.why else ""))


def go(songs: list[int], out: Path, commit: str, store, ask, spent: Callable[[], float], *, cap_usd: float, most_usd: float, least_free: float, approved: dict[int, str],
       tools: dict[str, str], tests: tuple[int, ...] = (), ears: Callable[[int], object] | None = None, room: Callable[[Path], float] = free_gb, judged: Callable = judge, say: Callable[[str], None] = print) -> None:
    silent = 0
    before = sum(r.usd for n in songs if (r := record_of(out, n)))            # what this folder's songs cost when it ran before
    for number in songs:
        done = record_of(out, number)
        if done is not None and done.outcome != ERROR:
            continue
        if room(out) < least_free:
            raise Stop(f"less than {least_free:g} GB free: stopped before song {number}", NO_ROOM)
        if ask is not None and before + spent() + cap_usd > most_usd:
            raise Stop(f"the next song could pass ${most_usd:g} on this machine: stopped before song {number}", STOPPED)
        record = one(number, out, commit, store, ask, spent, cap_usd=cap_usd, tools=tools, approved=approved, judged=judged, test=number in tests, ears=ears)
        say(told(record))
        silent = silent + 1 if record.why == SILENT else 0
        if silent == 2:
            raise Stop("the DJ gave no answer for two songs in a row", STOPPED)


# ------------------------------------------------------------------ the command
def table(folders: list[Path]) -> tuple[str, bool]:
    """All records by number, and whether they fit together: one commit, no number finished in two folders."""
    rows = [r for f in folders for p in sorted((f / "records").glob("*.json")) if (r := record_of(f, int(p.stem)))]
    lines = [told(r) for r in sorted(rows, key=lambda r: r.song)]
    commits, twice = {r.commit for r in rows}, sorted({r.song for r in rows if sum(x.song == r.song for x in rows) > 1})
    differ = [n for n in twice if len({r.sha256 for r in rows if r.song == n}) > 1]
    kinds = {o: sum(r.outcome == o for r in rows) for o in sorted({r.outcome for r in rows})}
    if moved := sorted({r.song for r in rows if r.why.startswith("NOT the bytes")}):
        lines.append(f"approved by the owner and other bytes here: {', '.join(map(str, moved))}")
    if deaf := sorted({r.song for r in rows if r.by == "DJ" and not r.heard}):
        lines.append(f"judged by the DJ but NOT HEARD: {', '.join(map(str, deaf))}")
    lines.append(f"{len({r.song for r in rows})} songs: " + ", ".join(f"{n} {o}" for o, n in kinds.items()) + f"; ${sum(r.usd for r in rows):.2f} and ${sum(r.listen_usd for r in rows):.2f} for listening, {sum(r.minutes for r in rows) / 60:.1f} machine hours")
    if len(commits) > 1:
        lines.append(f"NOT ONE ENGINE: {', '.join(c[:12] for c in sorted(commits))}")
    if differ:
        lines.append(f"other bytes on two machines: {', '.join(map(str, differ))}")
    return "\n".join(lines), len(commits) <= 1 and not differ


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="final_run", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="what", required=True)
    for name in ("run", "list"):
        p = sub.add_parser(name)
        if name == "run":
            p.add_argument("out", type=Path)
        p.add_argument("--songs", required=True, help="store numbers, as 1-40,57,60-99, or a file that holds them")
        p.add_argument("--share", default="1/1", help="i/n: this machine takes every n-th number from the i-th on")
        p.add_argument("--also", default="", help="numbers this machine builds first, whatever its share: an approved song, as a test of the machine")
        if name == "run":
            p.add_argument("--commit", required=True, help="the engine commit of the run")
            p.add_argument("--approved", action="append", default=[], metavar="NUMBER=SHA256", help="a file the owner approved: other bytes are held and reported, and stop the run when the song is in --also")
            p.add_argument("--cap-usd", type=float, default=0.50, help="most the DJ may cost for one song (default %(default)s)")
            p.add_argument("--most-usd", type=float, help="most he may cost on this machine; needed unless --no-dj")
            p.add_argument("--most-listen-usd", type=float, default=0.70, help="most the listener may cost on this machine, kept in OUT over every start (default %(default)s)")
            p.add_argument("--no-listen", action="store_true", help="nobody listens: every song then counts as not heard")
            p.add_argument("--free-gb", type=float, default=FREE_GB)
            p.add_argument("--no-dj", action="store_true", help="build and measure only: no question, no cost, nothing approved")
    p = sub.add_parser("table")
    p.add_argument("outs", nargs="+", type=Path)
    return ap


def wanted(args) -> list[int]:
    text = Path(args.songs).read_text(encoding="utf-8").replace("\n", ",") if Path(args.songs).is_file() else args.songs
    first = numbers(args.also) if args.also else []
    return [*first, *(n for n in share(numbers(text), args.share) if n not in first)]


def main(argv: list[str] | None = None) -> int:
    ap = parser()
    args = ap.parse_args(argv)
    if args.what == "table":
        text, fits = table(args.outs)
        print(text)
        return 0 if fits else 1
    try:
        songs = wanted(args)
        approved = approvals(args.approved) if args.what == "run" else {}
    except ValueError as exc:
        ap.error(str(exc))
    if args.what == "list":
        print(f"{len(songs)} songs: {', '.join(map(str, songs))}")
        return 0
    try:
        commit = engine_commit(args.commit)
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
    except Refused as exc:
        print(f"refused: {exc}")
        return REFUSED
    try:
        go(songs, args.out, commit, Store(), ask, spent, cap_usd=args.cap_usd, most_usd=args.most_usd or 0.0, least_free=args.free_gb, approved=approved, tools=tool_versions(), tests=tuple(numbers(args.also)) if args.also else (), ears=ears)
    except Stop as exc:
        print(f"STOPPED: {exc}")
        return exc.code
    text, fits = table([args.out])
    print(text)
    return 0 if fits and not any(r.outcome == ERROR for n in songs if (r := record_of(args.out, n))) else 1


if __name__ == "__main__":
    raise SystemExit(main())
