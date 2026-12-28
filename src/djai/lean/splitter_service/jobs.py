"""One job at a time, a bounded queue, and time-based cleaning. The upload is deleted when its job ends, whatever
happened; the parts when they are collected or after ``keep_seconds``. Logs carry job ids and numbers only."""
from __future__ import annotations

import logging
import queue
import shutil
import threading
import time
import uuid
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

from . import media, pipeline
from .config import Config

log = logging.getLogger("splitter")


BUSY = "the splitter is busy; try again in a few minutes"


class Full(Exception):
    """No room for another job."""


@dataclass
class Job:
    id: str
    folder: Path
    windows: list | None = None
    stems: bool = False               # also the measuring files (our own engine; never a customer)
    state: str = "receiving"          # receiving, queued, running, done, failed
    error: str | None = None
    report: dict = field(default_factory=dict)
    ended: float | None = None

    @property
    def upload(self) -> Path:
        return self.folder / "upload"

    @property
    def result(self) -> Path:
        return self.folder / "parts.zip"


class Jobs:
    def __init__(self, cfg: Config, make_separator, clock=time.monotonic, sweep_every: float = 15.0):
        self.cfg, self.make, self.clock, self.every = cfg, make_separator, clock, sweep_every
        self.jobs: dict[str, Job] = {}
        self.lock = threading.Lock()
        self.queue: queue.Queue = queue.Queue()
        self.stop = threading.Event()
        self.ready, self.broken = threading.Event(), False
        self.threads: list = []

    def start(self) -> None:
        shutil.rmtree(self.cfg.work, ignore_errors=True)          # nothing survives a restart
        self.cfg.work.mkdir(parents=True, mode=0o700)
        self.threads = [threading.Thread(target=f, daemon=True) for f in (self._work, self._sweep)]
        for t in self.threads:
            t.start()

    def close(self) -> None:
        self.stop.set()
        self.queue.put(None)
        for t in self.threads:
            t.join(timeout=10)
        shutil.rmtree(self.cfg.work, ignore_errors=True)

    # ---- the web layer's calls
    def _refusal(self) -> str | None:
        """Why no further job can be queued now; call with the lock held."""
        if self.broken:
            return "the model did not load; the service cannot take jobs"
        waiting = sum(j.state in ("queued", "running") for j in self.jobs.values())
        kept = sum(j.state == "done" for j in self.jobs.values())
        if waiting >= self.cfg.max_waiting or kept >= self.cfg.max_kept:
            return BUSY
        return None

    def receive(self, windows: list | None, stems: bool = False) -> Job:
        """A folder for an upload. No queue place yet; how many bodies arrive at once is bounded on its own."""
        with self.lock:
            receiving = sum(j.state == "receiving" for j in self.jobs.values())
            why = self._refusal() or (BUSY if receiving >= self.cfg.max_uploads else None)
            if why:
                raise Full(why)
            jid = uuid.uuid4().hex
            job = self.jobs[jid] = Job(jid, self.cfg.work / jid, windows, stems)
        job.folder.mkdir(mode=0o700)
        return job

    def submit(self, job: Job) -> None:
        """The upload is complete: take a queue place, or refuse (the caller drops the job)."""
        with self.lock:
            why = self._refusal()
            if why:
                raise Full(why)
            job.state = "queued"
        self.queue.put(job.id)

    def get(self, jid: str) -> Job | None:
        with self.lock:
            return self.jobs.get(jid)

    def drop(self, jid: str) -> bool:
        """Forget a job and delete its files. A running job cannot be dropped."""
        with self.lock:
            job = self.jobs.get(jid)
            if job is None or job.state == "running":
                return False
            del self.jobs[jid]
        shutil.rmtree(job.folder, ignore_errors=True)
        return True

    # ---- the two threads
    def expire(self) -> None:
        now = self.clock()
        with self.lock:
            old = [j.id for j in self.jobs.values() if j.ended is not None and now - j.ended >= self.cfg.keep_seconds]
        for jid in old:
            self.drop(jid)

    def _sweep(self) -> None:
        while not self.stop.wait(self.every):
            self.expire()

    def _work(self) -> None:
        try:
            sep = self.make()                                      # the model, loaded once
        except Exception as e:      # noqa: BLE001
            self.broken = True
            log.error("model did not load: %s", type(e).__name__)
            sep = None
        self.ready.set()
        while (jid := self.queue.get()) is not None and not self.stop.is_set():
            with self.lock:
                job = self.jobs.get(jid)
                if job is None:
                    continue
                job.state = "running"
            self._run(sep, job)

    def _run(self, sep, job: Job) -> None:
        out = job.folder / "out"
        try:
            if sep is None:
                raise media.ModelError("the model did not load")
            mix = media.decode(job.upload, self.cfg.max_seconds)
            length = len(mix) / media.SAMPLE_RATE
            if any(not 0 <= a < min(b, length) for a, b in job.windows or []):
                raise media.BadAudio("a window lies outside the audio")
            job.report = pipeline.split_job(sep, mix, out, job.windows, job.stems)
            with zipfile.ZipFile(job.result, "w", zipfile.ZIP_STORED) as z:
                for f in sorted(out.rglob("*.wav")):
                    z.write(f, f.relative_to(out).as_posix())
            state = "done"
        except media.BadAudio as e:
            state, job.error = "failed", str(e)
        except Exception as e:      # noqa: BLE001 -- the type only: a message may quote a name
            state, job.error = "failed", "the split failed"
            log.error("job %s failed: %s", job.id, type(e).__name__)
        finally:
            job.upload.unlink(missing_ok=True)
            shutil.rmtree(out, ignore_errors=True)
        job.ended = self.clock()
        job.state = state                                          # last: the files are already as they will stay
        log.info("job %s %s in %s s", job.id, state, job.report.get("seconds", "-"))
