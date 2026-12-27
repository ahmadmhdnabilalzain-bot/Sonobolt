"""Job groove-batch (tools/runpod/jobs.json, DJAI-518): stems and 8-bar groove intros for many songs in one pod run.

usage: PYTHONPATH=src python tools/stemtrain/jobs/groove_batch.py IN_DIR OUT_DIR WORK_DIR [--songs all|6,7] [--recipe cascade]
           [--deadline EPOCH] [--usd-per-hr X] [--rehearse]
       ... groove_batch.py --models OUT_JSON          # fetch the beat and lyric models and check the pod's tools

Stems are separated one song at a time in this process (the GPU, models loaded once: ``stems_local.RECIPES[--recipe]``);
each finished song's ``groove_build.build_song`` then runs in a child process (CPU: beat tracking and Whisper) while the
next song separates. Builds in parallel: ``builds_in_parallel`` (RAM and CPU of the pod's cgroup).

IN_DIR is the private draft release djai-private-intro-test-inputs (``intro-inputs.json``; songs as in stems-batch). A
``NN-*.zip`` of stems uploaded there (from an earlier run of this job or of stems-batch) is used instead of separating
again. OUT_DIR (-> a private draft release) gets, named by order number only:
  NN-stems.zip  NN-<slug>/{vocals,drums,bass,melody}.flac, the stems-batch layout
  NN-intro.mp3  the finished file with its tags
  NN-qa.json    the build report
  NN-build.log  the build's output, only when the build did not deliver a file
  batch.json    per song: status, failed file checks, seconds, ``words_missing``; ``remaining`` and ``failed``
Each is written as soon as it exists (atomically), so a run stopped by its deadline returns what finished; a song whose
MP3 and report are already in OUT_DIR is skipped. This process prints song numbers only: the workflow log is public, and
titles are in the file names, tags and reports. ``--rehearse``: one synthetic song made in WORK_DIR, stems separated for
its first seconds only (proves the models load and run), the intro built from its exact layers.

Limits: nobody has heard the files (``build_song(listen=False)``: the pod holds no key). Times and cost are not measured
on a GPU. A build that dies (e.g. out of memory) is reported in ``failed``, not retried.
"""
from __future__ import annotations

import argparse
import contextlib
import functools
import json
import os
import shutil
import signal
import subprocess
import sys
import threading
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import listen_render as LR  # noqa: E402

INDEX = "intro-inputs.json"
BUILD_GB = 8.0           # one build needs about 6 to 8 GB (Whisper large-v3-turbo, stems and several copies of the song)
STEMS_GB = 8.0           # kept for this process: model loading and one song's stems
BUILD_CPUS = 3           # fewer threads than this per build and parallel builds only slow each other
MIN_BUILD_S = 120.0      # no build is started with less time than this left
FIRST_STEMS_S = 150.0    # guess for one song's stems until one has been timed (deadline check only)
REHEARSE_STEMS_S = 6.0   # seconds of the synthetic song that go through the models on a CPU


# ------------------------------------------------------------------ the pod's size
def _read(path: str) -> str:
    try:
        return Path(path).read_text().strip()
    except OSError:
        return ""


def ram_limit_gb(read=_read) -> float:
    """The container's memory limit (cgroup v2, then v1), else the machine's memory."""
    total = next((int(x.split()[1]) * 1024 for x in read("/proc/meminfo").splitlines() if x.startswith("MemTotal:")), 0)
    for path in ("/sys/fs/cgroup/memory.max", "/sys/fs/cgroup/memory/memory.limit_in_bytes"):
        v = read(path)
        if v.isdigit() and 0 < int(v) < (total or 1 << 60):     # v1 writes a huge number when there is no limit
            return int(v) / 1e9
    return total / 1e9


def cpu_limit(read=_read) -> int:
    """CPUs this container may use: its cgroup quota, else the CPUs it is bound to."""
    have = len(os.sched_getaffinity(0))
    v2 = read("/sys/fs/cgroup/cpu.max").split()
    quota, period = (v2 if len(v2) == 2 else
                     (read("/sys/fs/cgroup/cpu/cpu.cfs_quota_us"), read("/sys/fs/cgroup/cpu/cpu.cfs_period_us")))
    if quota.isdigit() and period.isdigit() and int(period) > 0:
        return max(1, min(have, int(quota) // int(period)))
    return have


def builds_in_parallel(ram_gb: float, cpus: int) -> int:
    return max(1, min(int((ram_gb - STEMS_GB) // BUILD_GB), cpus // BUILD_CPUS))


# ------------------------------------------------------------------ the record
class Batch:
    """batch.json, rewritten after every change. Order numbers, check names and error types only: it is printed into a
    public log. ``remaining`` starts as every song, so a killed run still says what is left."""

    def __init__(self, out: Path, songs: list[int], usd_per_hr: float, **facts):
        self.out, self.songs, self.rate, self.facts = out, songs, usd_per_hr, facts
        self.rows: dict[int, dict] = {o: {"order": o, "status": "remaining"} for o in songs}
        self.started, self.lock = time.time(), threading.Lock()
        self.write()

    def set(self, order: int, **fields) -> None:
        with self.lock:
            self.rows[order].update(fields)
        self.write()

    def report(self) -> dict:
        rows = [self.rows[o] for o in self.songs]
        wall = time.time() - self.started
        done = [r["order"] for r in rows if r["status"] in ("ok", "ok_with_issues")]
        return {**self.facts, "songs_asked": self.songs, "done": done,
                "skipped_existing": [r["order"] for r in rows if r["status"] == "skipped"],
                "remaining": [r["order"] for r in rows if r["status"] == "remaining"],
                "failed": [{k: r.get(k) for k in ("order", "stage", "error")} for r in rows
                           if r["status"] in ("failed", "refused")],
                "per_song": rows, "wall_s": round(wall, 1), "est_usd_upper_bound": round(wall / 3600 * self.rate, 4),
                "est_usd_per_song_upper_bound": round(wall / 3600 * self.rate / max(1, len(done)), 4),
                "note": "upper bound: wall time of this script x the job's price ceiling plus disk; nobody has heard "
                        "these files"}

    def write(self) -> None:
        with self.lock:
            write_atomic(self.out / "batch.json", json.dumps(self.report(), indent=1))


def write_atomic(path: Path, text: str) -> None:
    part = path.with_name(path.name + ".part")
    part.write_text(text, encoding="utf-8")
    part.replace(path)


def copy_atomic(src: Path, dest: Path) -> None:
    part = dest.with_name(dest.name + ".part")
    shutil.copyfile(src, part)
    part.replace(dest)


def say(order: int, text: str) -> None:
    print(f"song {order}: {text}", flush=True)


# ------------------------------------------------------------------ stems
def cached_loader():
    """``stems_local.load_model`` that keeps each model: three loads for the run, not three a song."""
    from djai.lean import stems_local as L
    models: dict = {}

    def load(name, settings):
        if name not in models:
            models[name] = L.load_model(name, settings)
        return models[name]
    return load


def unzip_stems(archive: Path, dest: Path) -> None:
    """The four FLACs of a stems zip into ``dest``. Members are written by their expected names only (no zip-slip)."""
    with zipfile.ZipFile(archive) as z:
        by_name = {Path(n).name: n for n in z.namelist()}
        missing = [s for s in LR.STEMS if f"{s}.flac" not in by_name]
        if missing:
            raise ValueError(f"the stems zip lacks {', '.join(missing)}")
        dest.mkdir(parents=True, exist_ok=True)
        for stem in LR.STEMS:
            with z.open(by_name[f"{stem}.flac"]) as src, open(dest / f"{stem}.flac", "wb") as f:
                shutil.copyfileobj(src, f)


def make_stems(in_dir: Path, out: Path, work: Path, order: int, recipe: str, deadline: float | None, state: dict,
               separate, index: str, seconds: float | None) -> tuple[Path | None, str]:
    """(folder with the song's four stems, where they came from), separating only when no zip of them exists.
    (None, "deadline") when there is no time left to separate."""
    zipped, dest = out / f"{order:02d}-stems.zip", work / f"{order:02d}" / "stems"
    for source, archive in (("this run", zipped), *(("inputs", z) for z in sorted(in_dir.glob(f"{order:02d}-*.zip")))):
        if archive.is_file():
            unzip_stems(archive, dest)
            if archive != zipped:
                copy_atomic(archive, zipped)
            return dest, source
    zips = work / f"{order:02d}" / "zip"          # listen_render names the zip after the title: private work dir only
    batch = {"skipped": [], "remaining": [], "next_song_s": state["next_song_s"]}
    with open(work / f"{order:02d}" / "stems.log", "w", encoding="utf-8") as log, contextlib.redirect_stdout(log):
        LR.render(in_dir, work / f"{order:02d}" / "flac", "baseline", [], seconds, separate=separate,
                  wanted=((order, "batch", ""),), recipe=recipe, zip_dir=zips, deadline=deadline, batch=batch, index=index)
    state["next_song_s"] = batch["next_song_s"]
    if batch["remaining"]:
        return None, "deadline"
    made = next(zips.glob("*.zip"))
    unzip_stems(made, dest)
    copy_atomic(made, zipped)
    made.unlink()
    return dest, "separated"


# ------------------------------------------------------------------ one build
def build_one(song: Path, stems: Path, out_dir: Path) -> int:
    """The child process: the production build. No ear (the pod holds no key)."""
    from djai.lean import groove_build
    print(groove_build.format_build(groove_build.build_song(song, stems, out_dir, listen=False)))
    return 0


def run_child(args: list[str], log: Path, timeout: float, env: dict) -> int | None:
    """The exit code of ``args`` with all its output in ``log``; None when it was killed at ``timeout`` (with every
    process it started: ffmpeg, rubberband)."""
    with open(log, "w", encoding="utf-8") as f:
        p = subprocess.Popen(args, stdout=f, stderr=subprocess.STDOUT, env=env, start_new_session=True)
        try:
            return p.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            with contextlib.suppress(ProcessLookupError):
                os.killpg(p.pid, signal.SIGKILL)
            p.wait()
            return None


def failed_checks(rep: dict) -> list[str]:
    """Names of the file checks that did not pass (notes aside); a check that could not be judged is not a pass."""
    return sorted({c["name"] for c in rep.get("checks") or []
                   if not c.get("advisory") and not (c.get("passed") and c.get("judged", True))})


def words_missing(rep: dict) -> bool:
    """Whether the vocal stem could not be transcribed: the intro was then placed without any words."""
    return any("no words for the section map" in w or "transcription failed" in w for w in rep.get("warnings") or [])


def finish_build(order: int, song: Path, stems: Path, out: Path, work: Path, batch: Batch, deadline: float | None,
                 env: dict, child=run_child) -> None:
    """Build one song and put its MP3 and report into OUT_DIR. Never raises."""
    try:
        left = deadline - time.time() if deadline else 6 * 3600
        if left < MIN_BUILD_S:
            say(order, "not built: no time left (its stems are kept)")
            return
        build = work / f"{order:02d}" / "build"
        build.mkdir(parents=True, exist_ok=True)
        log, t0 = work / f"{order:02d}" / "build.log", time.time()
        code = child([sys.executable, str(Path(__file__).resolve()), "--build", str(song), str(stems), str(build)],
                     log, left, env)
        took = round(time.time() - t0, 1)
        if code is None:
            say(order, f"stopped at the deadline after {took} s (its stems are kept)")
            return
        qa = build / f"{song.stem}_qa.json"
        rep = json.loads(qa.read_text(encoding="utf-8")) if code == 0 and qa.is_file() else None
        if rep is None:
            copy_atomic(log, out / f"{order:02d}-build.log")
            batch.set(order, status="failed", stage="build", error=f"exit {code}", build_s=took)
            say(order, f"build failed (exit {code})")
            return
        checks = failed_checks(rep)
        if rep["status"] == "refused":
            copy_atomic(log, out / f"{order:02d}-build.log")
            batch.set(order, status="refused", stage="build", error="no file made", build_s=took)
        else:
            copy_atomic(Path(rep["output"]["path"]), out / f"{order:02d}-intro.mp3")
            batch.set(order, status=rep["status"], failed_checks=checks, build_s=took,
                      intro_bars=rep.get("intro_bars"), words_missing=words_missing(rep))
        copy_atomic(qa, out / f"{order:02d}-qa.json")
        say(order, f"{rep['status']} in {took} s; failed checks: {', '.join(checks) or 'none'}")
    except Exception as e:          # noqa: BLE001 -- the type only: a message may hold a title
        batch.set(order, status="failed", stage="build", error=type(e).__name__)
        say(order, f"failed ({type(e).__name__})")


# ------------------------------------------------------------------ the run
def run(in_dir: Path, out: Path, work: Path, songs: str = "all", recipe: str = "cascade", deadline: float | None = None,
        usd_per_hr: float = 0.82, index: str = INDEX, separate=None, child=run_child, seconds: float | None = None,
        stems_from: Path | None = None, ram_gb: float | None = None, cpus: int | None = None) -> int:
    """``stems_from``: build from this stems folder instead of the separated one (rehearsal only)."""
    out.mkdir(parents=True, exist_ok=True)
    orders = [w[0] for w in LR.batch_songs(in_dir, songs, index)]
    ram, cpus = ram_gb or ram_limit_gb(), cpus or cpu_limit()
    workers = builds_in_parallel(ram, cpus)
    batch = Batch(out, orders, usd_per_hr, recipe=recipe, ram_limit_gb=round(ram, 1), cpus=cpus,
                  builds_in_parallel=workers)
    print(f"{len(orders)} songs; RAM limit {ram:.1f} GB, {cpus} CPUs: {workers} build(s) in parallel", flush=True)
    threads = str(max(2, cpus // workers))
    src = str(HERE.parents[2] / "src")
    env = {**os.environ, "OMP_NUM_THREADS": threads, "MKL_NUM_THREADS": threads, "OPENBLAS_NUM_THREADS": threads,
           "PYTHONPATH": os.pathsep.join(filter(None, (src, os.environ.get("PYTHONPATH"))))}
    if separate is None:
        from djai.lean import stems_local as L
        separate = functools.partial(L.separate, model_loader=cached_loader())
    state = {"next_song_s": FIRST_STEMS_S}
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for order in orders:
            if (out / f"{order:02d}-intro.mp3").is_file() and (out / f"{order:02d}-qa.json").is_file():
                batch.set(order, status="skipped")
                say(order, "already built, skipped")
                continue
            stage = "inputs"
            try:
                (work / f"{order:02d}" / "input").mkdir(parents=True, exist_ok=True)
                found = LR.pick(in_dir, ((order, "batch", ""),), index)[0]
                # the build falls back on the file name when a tag is missing, as on the owner's machine
                name = next(f["filename"] for f in LR.load_index(in_dir, index)["files"] if f["order"] == order)
                song = work / f"{order:02d}" / "input" / Path(name).name
                if not song.exists():
                    song.symlink_to(found["path"].resolve())
                stage, t0 = "stems", time.time()
                stems, source = make_stems(in_dir, out, work, order, recipe, deadline, state, separate, index, seconds)
                if stems is None:
                    say(order, "not started: no time left")
                    continue
                stems_s = round(time.time() - t0, 1)
                batch.set(order, stems_s=stems_s, stems_from=source)
                say(order, f"stems ready ({source}, {stems_s} s)")
            except (Exception, SystemExit) as e:          # noqa: BLE001 -- the rest still run
                batch.set(order, status="failed", stage=stage, error=type(e).__name__)
                say(order, f"{stage} failed ({type(e).__name__})")
                continue
            pool.submit(finish_build, order, song, stems_from or stems, out, work, batch, deadline, env, child)
    batch.write()
    rep = batch.report()
    print(f"done {rep['done']}, remaining {rep['remaining']}, failed {[f['order'] for f in rep['failed']]}", flush=True)
    return 1 if rep["failed"] else 0


# ------------------------------------------------------------------ models and rehearsal
def fetch_models(out_json: Path) -> int:
    """Download the beat and lyric models once, before any build, and check what the build needs of the pod. The model
    names are the code's own (``beat_this`` final0, faster-whisper ``groove_build.WHISPER_MODEL``), with the package
    versions of constraints-lean.txt; neither model file has a pinned hash, so their sha256 is recorded here."""
    import torch
    from beat_this.inference import load_checkpoint
    from faster_whisper.utils import download_model

    from djai.lean import groove_build, lyrics_ref
    from djai.lean.filehash import sha256_file

    filters = subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True, check=True).stdout
    if "rubberband" not in filters:
        raise SystemExit("ffmpeg has no rubberband filter")
    usage = subprocess.run(["rubberband", "-h"], capture_output=True, text=True)
    if "--fine" not in usage.stdout + usage.stderr:          # Rubber Band 3: one_tempo calls it with -3
        raise SystemExit("rubberband 3 or newer is needed")
    load_checkpoint("final0", "cpu")
    whisper = Path(download_model(groove_build.WHISPER_MODEL))
    lyrics_ref.search_lrclib("Yesterday", "The Beatles", None)          # raises when lrclib.net cannot be reached
    files = [*Path(torch.hub.get_dir(), "checkpoints").glob("*final0*"), whisper / "model.bin"]
    write_atomic(out_json, json.dumps({"sha256": {f.name: sha256_file(f) for f in files}, "lrclib": "reached"}, indent=1))
    return 0


def rehearsal_song(work: Path) -> tuple[Path, Path]:
    """(inputs folder, exact-stems folder) of one synthetic song (djai.lean.intro_fixtures: no recording)."""
    import soundfile as sf

    from djai.lean.intro_fixtures import intro_case

    case = intro_case("dj_intro")
    in_dir, stems = work / "rehearsal-in", work / "rehearsal-stems"
    in_dir.mkdir(parents=True, exist_ok=True)
    stems.mkdir(parents=True, exist_ok=True)
    song = in_dir / "01-rehearsal.wav"
    sf.write(str(song), case.audio, case.rate, subtype="PCM_24")
    for name, layer in (("drums", "drums"), ("bass", "bass"), ("vocals", "vocal"), ("melody", "pad")):
        sf.write(str(stems / f"{name}.wav"), case.layers[layer], case.rate, subtype="FLOAT")
    write_atomic(in_dir / INDEX, json.dumps({"files": [{"order": 1, "filename": "Rehearsal - Synthetic.wav",
                                                        "sha256": LR.sha256(song), "asset": {"name": song.name}}]}))
    return in_dir, stems


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="*", type=Path, help="IN_DIR OUT_DIR WORK_DIR")
    ap.add_argument("--songs", default="all")
    ap.add_argument("--recipe", default="cascade")
    ap.add_argument("--deadline", type=float, default=None)
    ap.add_argument("--usd-per-hr", type=float, default=0.82)
    ap.add_argument("--rehearse", action="store_true")
    ap.add_argument("--models", type=Path, default=None, help="fetch the models, write their hashes here, and stop")
    ap.add_argument("--build", nargs=3, type=Path, metavar=("SONG", "STEMS", "OUT"), help="internal: one build")
    a = ap.parse_args(argv)
    if a.build:
        return build_one(*a.build)
    if a.models:
        return fetch_models(a.models)
    if len(a.paths) != 3:
        ap.error("give IN_DIR OUT_DIR WORK_DIR")
    in_dir, out, work = a.paths
    if a.recipe != "cascade":
        ap.error("groove-batch builds from the production recipe only: cascade")
    extra = {}
    if a.rehearse:
        in_dir, exact = rehearsal_song(work)
        a.songs, extra = "all", {"seconds": REHEARSE_STEMS_S, "stems_from": exact}
    return run(in_dir, out, work, a.songs, a.recipe, a.deadline, a.usd_per_hr, **extra)


if __name__ == "__main__":
    sys.exit(main())
