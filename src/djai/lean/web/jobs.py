"""Background mix jobs for the web app: one worker thread, JSON-persisted state.

Layout under ``DATA_DIR`` (env ``DJAI_DATA``, default ``./djai-data``)::

    jobs/<job id>/             everything of one job; nothing is shared between jobs (ledger
                               DJAI-064, docs/legal/LEGAL-BRIEF.md 1.6 row 7), so the same
                               song in two jobs is separated and analysed twice
        job.json               persisted state (status, stages, log, result)
        uploads/<safe name>    the client's original files, unchanged
        songs/<NN>.<ext>       hard link (or copy) of the upload     (filesystem-safe ids)
        work/tracks/<NN>/      analysis work dir of one song         (layout setplan expects)
            mvsep/<role>.mp3   provider stems (only with MVSEP_ENABLED=1)
            stems/ beats.json asr*.json analysis*.json profile.json  (engine files)
            structure.json lyrics_ref.json     (sections; LRCLIB lyrics when found)
        work/critic/           critic reports (they quote lyrics, so they go with the audio)
        out/                   mix.mp3, mix_report.json, set_plan.json, and the render's scratch

``retention.delete_songs`` (DJAI-157) removes all but job.json, attestation.json, the out/ records and
the mix once the mix is verified, and the mix too when the job fails.

Song ids are ``01``, ``02``, ... (upload order). ``setplan.song_profile`` only
accepts numeric ids and ``cli.render_songs`` keys work dirs by ``path.stem``, so
numeric stems satisfy both; display titles come from the original filenames.

Stages: upload -> stems -> analysis -> planning -> rendering. Only one job runs
at a time (the engine needs every CPU of a small box); others wait in a queue.

Reliability (DJAI-120): one process owns ``DATA_DIR`` (``worker.lock``, freed by the OS when it
dies). A job that was running when the process died resumes once at the first unfinished song
step, then fails with a void invoice. A failed step is retried once unless the input is at
fault (``ValueError``). If a job goes silent for ``job_stall_s`` the process exits so that its
supervisor restarts it. ``event`` writes the operations log: JSON lines on stderr.

The analysis stage runs the CLI sequence (``cli analyze``, ``upgrade --promote``,
``structure``). When upgrade or structure fails the song keeps what it had (v1 grid,
``djedit.derive_structure``) and ``result["analysis_fallbacks"]`` says so.

DJ mixes use the DJ-edit song format (DJAI-069, ``cli.render_songs(style="djedit")``);
the song count for the requested length uses the DJ-edit lengths
(``cli.played_minutes(style="djedit")``). After rendering, the engine's ears
(``djai.lean.ears.critique``) review the mix: score/verdict/top findings are stored
internally as ``job["review"]`` (never served) and summarised for the client as
``job["quality"]``. A "reject" verdict, any blocking finding (or a check that could not run) puts the job
in status ``review`` -- not delivered, invoice not finalized -- until
``JobManager.resolve_review`` approves (-> done) or declines (-> failed, invoice void);
see ``Settings.hold_rejected`` / ``hold_unchecked`` / ``quality_check``.

Orders (DJAI-064, DJAI-067): every job carries ``preset`` ("dj" | "full"), ``clean``
(DJ only, hidden while ``pricing.CLEAN_AVAILABLE`` is False), ``order`` (customer,
rights acceptance, quote, song-count estimate) and an invoice in ``DATA_DIR/invoices/``,
issued with the quote and finalized for the delivered mix length when the job is done. Finished jobs get ``expires_at``;
``retention.py`` deletes what is left of their audio after that.
"""
from __future__ import annotations

import io
import contextlib
import json
import hmac
import logging
import os
import queue
import re
import shutil
import sys
import tempfile
import threading
import time
import traceback
import uuid
from pathlib import Path
from typing import Callable

from . import deletion_log, mail, pricing, retention, self_audit, stems
from .deletion_log import LOG_FILE, DeletionLog
from .deletion_log import iso as deletion_iso
from .engine import LeanEngine
from .invoices import InvoiceStore, operator, public_summary
from .pipeline import JobError, JobRun, JobStopped
from .quality import quality_summary
from .request_parse import parse_request
from .settings import Settings
from .views import customer_state
from .util import LOG, atomic_write_json, display_title, event, json_safe

STAGES = ("upload", "stems", "analysis", "planning", "rendering")
STAGE_LABELS = {"upload": "Upload", "stems": "Stems", "analysis": "Analysis",
                "planning": "Planning", "rendering": "Rendering"}
JOB_ID_RE = re.compile(r"[0-9a-f]{32}")
log = logging.getLogger(__name__)          # not "djai.jobs": that one is the JSON operations log
LOG_LIMIT = 400
MAX_ATTEMPTS = 2                               # the first run and one resume after a restart
DISK_PER_UPLOAD_BYTE = 30                      # stems (WAV) and mix per byte of MP3, measured on real songs
DISK_PER_SONG = 450 * 1024 ** 2                # one song's stems: 320 to 430 MB on the 3 songs of the 5 Nov job
DISK_PER_MIX_MINUTE = 120 * 1024 ** 2          # mix.wav 21 MB, decks about 42, decoded check copy 21, signals 11 per round
RESTARTED = ("The server restarted twice while this mix was being made, so we stopped trying. Nothing is "
             "owed for it. Please press Create mix again.")
WITHDRAWN = "You withdrew this order. Nothing is owed for it."
TAKEN_DOWN = ("We stopped this job after a copyright notice (Terms 12.2). Nothing is owed for it. Write to "
              "support@sonobolt.com about it.")
# All a job link serves once the audio is gone. The rest stays on disk as the order record.
EXPIRED_VIEW = ("id", "status", "created_at", "finished_at", "expires_at", "expired", "audio_deleted",
                "retention_hours", "invoice")


def park_lyric_text(out: Path, work: Path) -> None:
    """Retention keeps the non-audio files of ``out/`` for years, but critic reports quote
    lyrics: they move to ``work/critic`` (deleted with the audio), and the first words
    leave ``mix_report.json``."""
    dest = work / "critic"
    dest.mkdir(parents=True, exist_ok=True)
    for f in [*out.glob("critique.*"), *out.glob("revise_log.json"), *out.glob("round_*")]:
        shutil.move(str(f), str(dest / f.name))
    rp = out / "mix_report.json"
    if rp.exists():
        rep = json.loads(rp.read_text())
        for t in rep.get("tracks") or []:
            for c in (t.get("djedit") or {}).get("first_words") or []:
                c.pop("first_word", None)
        atomic_write_json(rp, rep)


# ---------------------------------------------------------------- stdout capture

class _StdoutRouter(io.TextIOBase):
    """Routes ``print`` output of the worker thread into the running job's log."""

    def __init__(self, base):
        self.base = base
        self.sinks: dict[int, Callable[[str], None]] = {}
        self.buf: dict[int, str] = {}

    def write(self, s: str) -> int:
        tid = threading.get_ident()
        sink = self.sinks.get(tid)
        if sink is None:
            return self.base.write(s)
        data = self.buf.get(tid, "") + s
        *lines, rest = data.split("\n")
        self.buf[tid] = rest
        for line in lines:
            if line.strip():
                sink(line)
        return len(s)

    def flush(self):
        try:
            self.base.flush()
        except Exception:
            pass

    def isatty(self):
        return False

# ---------------------------------------------------------------- manager
class JobManager:
    def __init__(self, settings: Settings | None = None, engine=None, clock: Callable[[], float] | None = None):
        self.settings = settings or Settings()
        self.engine = engine or LeanEngine(self.settings.revise_rounds)
        self.clock = clock or time.time
        self.data = Path(self.settings.data_dir).absolute()
        self.jobs_dir = self.data / "jobs"
        self.deletions = DeletionLog(self.data / LOG_FILE, clock=lambda: self.clock())          # D1: the evidence
        deletion_log.ACTIVE = self.deletions          # for code with no manager at hand (``deletion_log.log_deletion``)
        self._saved_tmp: tuple | None = None
        self.invoices = InvoiceStore(self.data / "invoices", clock=lambda: self.clock(), seller=operator(self.settings))
        self._cleanup: retention.CleanupThread | None = None
        self._jobs: dict[str, dict] = {}
        self._lock = threading.RLock()
        self._queue: "queue.Queue[str | None]" = queue.Queue()
        self._pending: list[str] = []
        self._thread: threading.Thread | None = None
        self._router: _StdoutRouter | None = None
        self.current: str | None = None
        self._beat = time.monotonic()          # last sign of life of the running job
        self._data_lock = None
        self._exit = os._exit
        self.record_logs: list = []            # takedown and strike logs, for their retention timer
        self._mail_busy: set[str] = set()      # jobs with a send in progress
        self._mail_unsaved: set[str] = set()   # jobs whose delivery record has yet to reach the disk
        self.payments = None                   # payments.Payments when Stripe keys are set (app.py); else no payment

    # ---------------------------------------------------------- lifecycle
    def _own_data_dir(self) -> None:
        """No two workers on one job: a second process on this folder stops here. The OS frees the lock when
        the owner dies, however it dies.
        ponytail: one machine; per-job claims if several machines ever share a volume."""
        f = open(self.data / "worker.lock", "a+")
        try:
            if os.name == "nt":
                import msvcrt      # deferred: Windows only; the module does not exist elsewhere
                f.seek(1 << 30)          # a locked byte past the end: the file itself stays readable
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl      # deferred: POSIX only; the module does not exist on Windows
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            f.close()
            raise RuntimeError(f"another worker already owns {self.data}") from None
        self._data_lock = f

    def _own_numba_cache(self) -> None:
        """A numba cache shared between processes crashed the engine with access violations (DJAI-120).
        Before any heavy import; the folders of earlier processes are dead, as this one owns ``data``."""
        base = self.data / "numba-cache"
        mine = base / f"worker-{os.getpid()}"
        for old in base.glob("worker-*"):
            if old != mine:
                shutil.rmtree(old, ignore_errors=True)
        mine.mkdir(parents=True, exist_ok=True)
        os.environ["NUMBA_CACHE_DIR"] = str(mine)

    def _own_tempdir(self) -> None:
        """D6: every temporary file of this process lands in ``DATA_DIR/tmp``: on the volume the backups leave out, and
        in reach of the sweep and the self-audit. Undone by ``stop``."""
        tmp = self.data / "tmp"
        tmp.mkdir(parents=True, exist_ok=True)
        self._saved_tmp = (tempfile.tempdir, {k: os.environ.get(k) for k in self_audit.TMP_VARS})
        tempfile.tempdir = str(tmp)
        os.environ.update({k: str(tmp) for k in self_audit.TMP_VARS})

    def _restore_tempdir(self) -> None:
        if self._saved_tmp is not None:
            tempfile.tempdir, env = self._saved_tmp
            for k, v in env.items():
                os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
            self._saved_tmp = None

    def _check_runtime(self) -> None:
        """D6, D7: check what the code can check about where audio may land. Development warns; production refuses."""
        blocking, warnings = self_audit.runtime_problems(self.data, os.environ.get("TMPDIR"))
        for w in warnings:
            log.warning("deletion proof: %s", w)
        if blocking and self.settings.production:
            raise RuntimeError("DJAI_PRODUCTION=1, but audio could be kept outside the deletion sweep: "
                               + "; ".join(blocking))
        for b in blocking:
            log.warning("deletion proof (refused in production): %s", b)

    @contextlib.contextmanager
    def _job_tmp(self, job: dict):
        """D6: while a job runs, child processes (separator, FFmpeg) get ``TMPDIR`` inside the job's own ``work/``,
        which ``delete_songs`` removes with the rest. ``tempfile`` in this process stays on ``DATA_DIR/tmp``: its
        directory is shared with the web threads, whose uploads must not land in one customer's job folder.
        ponytail: a Python-level temp file of the worker (the critic's decoded mix) is covered by the sweep and
        the audit, not by the job folder."""
        tmp = self.job_dir(job["id"]) / "work" / "tmp"
        tmp.mkdir(parents=True, exist_ok=True)
        saved = {k: os.environ.get(k) for k in self_audit.TMP_VARS}
        os.environ.update({k: str(tmp) for k in saved})
        try:
            yield tmp
        finally:
            for k, v in saved.items():
                os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)

    def alive(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def disk_ok(self, incoming_bytes: int = 0, *, songs: int = 0, minutes: float = 0.0) -> bool:
        """Is there room for this upload, or for a job of this many songs and this length? A guess per
        song and per minute: an 8 h DJ mix peaks near 155 GB, whatever bitrate its uploads have."""
        need = incoming_bytes * DISK_PER_UPLOAD_BYTE + songs * DISK_PER_SONG + minutes * DISK_PER_MIX_MINUTE
        return shutil.disk_usage(self.data).free - need >= self.settings.min_free_gb * 1024 ** 3

    def check_stall(self) -> None:
        """Run by the cleanup thread. A thread cannot be killed, so the process exits and its supervisor
        restarts it; the job then resumes or fails, and it cannot hang forever."""
        if self.current and time.monotonic() - self._beat > self.settings.job_stall_s:
            event("job_stalled", job=self.current, stage=self._jobs[self.current].get("stage"))
            self._exit(70)

    def start(self) -> None:
        self.data.mkdir(parents=True, exist_ok=True)
        if not LOG.handlers:
            handler = logging.StreamHandler()
            handler.setFormatter(logging.Formatter("%(message)s"))
            LOG.addHandler(handler)
            LOG.setLevel(logging.INFO)
        stems.backend()
        deletion_log.ACTIVE = self.deletions          # this app's log is the one engine code and other modules write to
        self._check_runtime()          # first: it reads the environment as the operator left it, before we set TMPDIR
        self._own_tempdir()
        self._own_data_dir()
        self._own_numba_cache()
        self.jobs_dir.mkdir(parents=True, exist_ok=True)
        self._load_existing()
        if not isinstance(sys.stdout, _StdoutRouter):
            self._router = _StdoutRouter(sys.stdout)
            sys.stdout = self._router
        else:
            self._router = sys.stdout
        self._thread = threading.Thread(target=self._worker, name="djai-worker", daemon=True)
        self._thread.start()
        if self.settings.cleanup_interval_s > 0:
            self._cleanup = retention.CleanupThread(self, self.settings.cleanup_interval_s)
            self._cleanup.start()

    def cleanup_expired(self, now: float | None = None) -> list[str]:
        """Delete the audio of finished jobs past their expiry (also run periodically), then reconcile payments."""
        purged = retention.cleanup_expired(self, now)
        if self.payments is not None:
            self.payments.sweep()
        return purged

    def stop(self, timeout: float = 5.0) -> None:
        if self._cleanup is not None:
            self._cleanup.stop(timeout)
        self._queue.put(None)
        if self._thread:
            self._thread.join(timeout)
        self._restore_tempdir()
        if deletion_log.ACTIVE is self.deletions:
            deletion_log.ACTIVE = None
        if self._data_lock is not None:
            self._data_lock.close()
            self._data_lock = None
        if self._router is not None and sys.stdout is self._router and not self._router.sinks:
            sys.stdout = self._router.base

    def _load_existing(self) -> None:
        found = []
        for p in sorted(self.jobs_dir.glob("*/job.json")):
            try:
                job = json.loads(p.read_text())
            except (OSError, ValueError):
                continue
            if not JOB_ID_RE.fullmatch(str(job.get("id", ""))):
                continue
            self._jobs[job["id"]] = job
            if job.get("status") == "running":
                if job.get("stop"):
                    self._fail(job, job["stop"]["message"], job["stop"]["reason"])
                elif int(job.get("attempts") or 1) < MAX_ATTEMPTS:
                    job["status"] = "queued"
                    self._log(job, "the server restarted; resuming this mix")
                    event("job_resumed", job=job["id"], stage=job.get("stage"))
                else:
                    self._fail(job, RESTARTED, "the mix could not be made")
            if job.get("status") in ("done", "failed") and job.get("expires_at") is None:
                job["expires_at"] = retention.expires_at(job, self.settings.retention_hours)
            # an interruption between "done"/"failed" and the invoice update is repaired here
            if job.get("status") == "done":
                inv = self.invoices.get(job["id"])
                if inv and inv.get("billing") == "quoted" and inv.get("status") != "void":
                    self._finalize_invoice(job)
            elif job.get("status") == "failed":
                self.invoices.void(job["id"], "the mix could not be made")
            retention.delete_songs(self, job)          # a kill in the middle of it: finished here
            if job.get("status") == "queued":
                found.append(job)
        for job in sorted(found, key=lambda j: j.get("created_at", 0)):
            self._pending.append(job["id"])
            self._queue.put(job["id"])

    # ---------------------------------------------------------- creation
    def new_job_id(self) -> str:
        return uuid.uuid4().hex

    def job_dir(self, job_id: str) -> Path:
        if not JOB_ID_RE.fullmatch(job_id or ""):
            raise KeyError(job_id)
        return self.jobs_dir / job_id

    def queue_full(self) -> bool:
        with self._lock:
            return len(self._pending) >= self.settings.max_queue

    def submit(self, job_id: str, files: list[dict], *, minutes: float | None, request_text: str,
               preset: str = "dj", clean: bool = False, order: dict | None = None,
               awaiting_payment: bool = False) -> dict:
        """``files``: [{"filename" (original), "stored" (safe name in uploads/), "sha256", "bytes"}].

        ``order``: {"customer": {name, email}, "rights": {...}, "quote": pricing.quote(...),
        "estimate": pricing.estimate_songs(...)}; when it carries a quote an invoice is issued.
        ``awaiting_payment``: stored but not queued; ``begin`` queues it once the payment hold is confirmed."""
        songs, seen = [], {}
        for f in files:
            if f["sha256"] in seen:
                continue
            seen[f["sha256"]] = True
            sid = f"{len(songs) + 1:02d}"
            songs.append({"id": sid, "title": display_title(f["filename"]), "filename": f["filename"],
                          "stored": f["stored"], "sha256": f["sha256"], "bytes": f["bytes"],
                          "ext": os.path.splitext(f["stored"])[1].lower(), "status": "pending"})
        titles = {s["id"]: s["title"] for s in songs}
        parsed = parse_request(request_text, titles)
        dup = len(files) - len(songs)
        now = self.clock()
        order = dict(order or {})
        job = {"id": job_id, "status": "awaiting_payment" if awaiting_payment else "queued", "stage": "upload",
               "created_at": now, "updated_at": now,
               "minutes_requested": minutes if minutes else parsed.get("minutes"),
               "preset": preset, "preset_label": pricing.PRESETS[preset]["label"],
               "clean": {"requested": bool(clean), "status": "requested" if clean else "not requested",
                         "note": ("Clean audio processing is a later feature; this mix is rendered "
                                  "from the songs as uploaded.") if clean else ""},
               "order": order, "invoice": None,
               "request": parsed, "songs": songs,
               "stages": {s: {"state": "pending", "progress": 0.0, "detail": ""} for s in STAGES},
               "log": [], "result": None, "error": None}
        job["stages"]["upload"] = {"state": "done", "progress": 1.0,
                                   "detail": f"{len(songs)} song(s) received"}
        line = f"received {len(songs)} song(s)" + (f" ({dup} duplicate upload(s) ignored)" if dup else "")
        job["log"].append(f"{time.strftime('%H:%M:%S')} {line}")
        for u in parsed["understood"]:
            job["log"].append(f"{time.strftime('%H:%M:%S')} request: {u}")
        job["log"].append(f"{time.strftime('%H:%M:%S')} preset: {job['preset_label']}"
                          + (", clean mix requested (processing not available yet)" if clean else ""))
        if order.get("quote"):
            inv = self.invoices.create(job_id, customer=order.get("customer") or {}, quote=order["quote"])
            job["invoice"] = public_summary(inv)
            job["log"].append(f"{time.strftime('%H:%M:%S')} invoice {inv['number']}: "
                              f"AED {inv['total_amount']}, {inv['status_note']}")
        with self._lock:
            self._jobs[job_id] = job
            self._save(job)
            if not awaiting_payment:
                self._pending.append(job_id)
        if awaiting_payment:
            event("job_awaiting_payment", job=job_id, preset=preset, songs=len(songs))
            return self.get(job_id)
        self._queue.put(job_id)
        event("job_queued", job=job_id, preset=preset, songs=len(songs), minutes=job["minutes_requested"])
        return self.get(job_id)

    def begin(self, job_id: str) -> bool:
        """The payment hold is confirmed: queue the job (the only way out of ``awaiting_payment`` but failing).
        False when it is not waiting any more."""
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None or job.get("status") != "awaiting_payment":
                return False
            job["status"] = "queued"
            self._pending.append(job_id)
            self._log(job, "payment confirmed; the mix is queued")
        self._queue.put(job_id)
        event("job_queued", job=job_id, preset=job.get("preset"), songs=len(job["songs"]),
              minutes=job["minutes_requested"])
        return True

    def set_payment(self, job_id: str, **fields) -> dict:
        """Update the job's payment record and mirror its Stripe ids and state onto the invoice (payments.py)."""
        with self._lock:
            job = self._jobs[job_id]
            pay = job.setdefault("order", {}).setdefault("payment", {})
            pay.update(provider="stripe", updated_at=self.clock(), **fields)
            if pay.get("status") != "awaiting":
                pay.pop("checkout_url", None)          # only an open session has a URL worth keeping
            inv = self.invoices.set_payment(job_id, pay)
            if inv:
                job["invoice"] = public_summary(inv)
            self._save(job)
            return dict(pay)

    def job_for_key(self, fingerprint: str) -> dict | None:
        """The live job an order key (``routes.orders``: the account and its ``Idempotency-Key``, hashed) made."""
        with self._lock:
            for job in self._jobs.values():
                if (job.get("order") or {}).get("idempotency") == fingerprint and job.get("status") != "failed":
                    return self.get(job["id"])
        return None

    # ---------------------------------------------------------- reading
    def get(self, job_id: str) -> dict | None:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                return None
            out = json.loads(json.dumps(json_safe(job)))
            for s in out.get("songs", []):
                for k in [k for k in s if k.startswith("_")]:
                    s.pop(k)
            out.pop("review", None)                  # internal critic record, never served
            for k in ("token_sha256", "token_cancelled_marker"):
                (out.get("delivery") or {}).pop(k, None)
            rights = (out.get("order") or {}).get("rights")
            if isinstance(rights, dict):
                rights.pop("ip_hash", None)          # stored, never served
            (out.get("order") or {}).pop("customer", None)          # the link is a bearer link: no name, no email
            now = self.clock()
            exp = retention.expires_at(job, self.settings.retention_hours)
            out["expires_at"] = exp
            out["expired"] = retention.is_expired(job, now, self.settings.retention_hours)
            out["audio_deleted"] = bool(job.get("audio_deleted_at"))
            out["retention_hours"] = self.settings.retention_hours
            inv = self.invoices.get(job_id)
            if inv:
                out["invoice"] = public_summary(inv)
            # number of jobs that run before this one (0 = next)
            out["queue_position"] = (self._pending.index(job_id) if job.get("status") == "queued"
                                     and job_id in self._pending else None)
            if out["expired"]:
                return {k: out.get(k) for k in EXPIRED_VIEW}
            blank = {"state": "pending", "progress": 0.0, "detail": ""}
            stages = {s: {**blank, **((out.get("stages") or {}).get(s) or {})} for s in STAGES}
            out["stages"] = stages
            out["stage_list"] = [{"name": s, "label": STAGE_LABELS[s], **stages[s]} for s in STAGES]
            out["progress"] = round(sum(float(stages[s]["progress"] or 0) for s in STAGES) / len(STAGES), 4)
            return out

    def job_for_token(self, token: str) -> dict | None:
        """The job a download link belongs to, as ``get`` shows it."""
        h = mail.token_hash(token)
        with self._lock:
            for job in self._jobs.values():
                d = job.get("delivery") or {}
                known, cancelled = d.get("token_sha256", ""), d.get("token_cancelled_marker", "")
                if (known and hmac.compare_digest(known, h)) or (
                        cancelled and hmac.compare_digest(cancelled, retention.cancelled_marker(h))):
                    return self.get(job["id"])
        return None

    def jobs_for(self, email: str) -> list[dict]:
        """A customer's jobs, newest first."""
        with self._lock:
            mine = [j["id"] for j in self._jobs.values()
                    if ((j.get("order") or {}).get("customer") or {}).get("email", "").casefold() == email.casefold()]
            mine.sort(key=lambda i: self._jobs[i].get("created_at") or 0, reverse=True)
            return [self.get(i) for i in mine]

    def is_expired(self, job_id: str) -> bool:
        job = self._jobs.get(job_id)
        return bool(job) and retention.is_expired(job, self.clock(), self.settings.retention_hours)

    def mix_path(self, job_id: str) -> Path | None:
        job = self._jobs.get(job_id)
        if not job or job.get("status") != "done" or self.is_expired(job_id):
            return None
        p = self.job_dir(job_id) / "out" / "mix.mp3"
        return p if p.is_file() else None

    # ---------------------------------------------------------- state updates
    def _save(self, job: dict) -> None:
        d = self.jobs_dir / job["id"]
        d.mkdir(parents=True, exist_ok=True)
        self._beat = time.monotonic()
        job["updated_at"] = self.clock()
        atomic_write_json(d / "job.json", job)

    def _log(self, job: dict, msg: str) -> None:
        with self._lock:
            job["log"].append(f"{time.strftime('%H:%M:%S')} {msg}")
            if len(job["log"]) > LOG_LIMIT:
                job["log"] = job["log"][:20] + ["…"] + job["log"][-(LOG_LIMIT - 21):]
            self._save(job)

    def _stage(self, job: dict, stage: str, *, state: str | None = None, progress: float | None = None,
               detail: str | None = None) -> None:
        if job.get("stop"):
            raise JobStopped
        with self._lock:
            st = job["stages"][stage]
            if state:
                st["state"] = state
                if state == "running":
                    job["stage"] = stage
            if progress is not None:
                st["progress"] = round(max(st["progress"] if state != "running" else 0.0,
                                           min(1.0, float(progress))), 4)
            if detail is not None:
                st["detail"] = detail
            self._save(job)

    # ---------------------------------------------------------- worker
    def _worker(self) -> None:
        while True:
            job_id = self._queue.get()
            if job_id is None:
                return
            try:
                self._run_one(job_id)
            except Exception as exc:          # even saving can fail (a full disk): the only worker must live on
                event("worker_error", job=job_id, error=type(exc).__name__)

    def _run_one(self, job_id: str) -> None:
        job = self._jobs.get(job_id)
        with self._lock:          # checked under the lock: a withdrawal just now has deleted the songs
            if job is None or job.get("status") != "queued":
                if job_id in self._pending:
                    self._pending.remove(job_id)
                return
            self.current = job_id
            job["status"] = "running"
            job["started_at"] = self.clock()
            job["attempts"] = int(job.get("attempts") or 0) + 1
            self._save(job)
        event("job_started", job=job_id, attempt=job["attempts"])
        tid = threading.get_ident()
        if self._router is not None:
            self._router.sinks[tid] = lambda line, j=job: self._on_output(j, line)
        try:
            try:
                with self._job_tmp(job):
                    self._run(job)
            finally:                      # a failed revise round leaves reports too
                self._park_lyric_text(job)
                retention.prehash(self, job)          # off the lock, so the deletion under it is quick (also if the job failed)
            if job.get("stop"):
                raise JobStopped
            if (job.get("review") or {}).get("held"):
                with self._lock:               # not delivered; the invoice keeps the quote
                    job["status"] = "review"
                    job["review_requested_at"] = self.clock()
                    self._log(job, "held for an internal quality review before delivery")
                    retention.delete_songs(self, job)          # in the same step: no reader sees "held" first
            else:
                self._deliver(job)
        except JobStopped:
            self._fail(job, job["stop"]["message"], job["stop"]["reason"])
        except Exception as exc:          # every failure is reported, never silent
            # an engine's own message can hold paths or lyrics: job.json outlives the audio
            msg = str(exc) if isinstance(exc, JobError) else (
                f"Something went wrong while making this mix ({type(exc).__name__}). Nothing is owed for it.")
            self._fail(job, msg, "the mix could not be made")
            tb = traceback.format_exc()
            try:
                (self.job_dir(job["id"]) / "error.txt").write_text(tb)
            except OSError:
                pass
        finally:
            if self._router is not None:
                self._router.sinks.pop(tid, None)
                self._router.buf.pop(tid, None)
            retention.delete_songs(self, job)          # here: the failed step's traceback no longer holds its files
            if job.get("status") == "done" and (job.get("delivery") or {}).get("attempts") == 0:
                mail.attempt(self, job)          # published just now, by this retry: its first send
            with self._lock:
                self.current = None
                if job_id in self._pending:
                    self._pending.remove(job_id)

    def _fail(self, job: dict, msg: str, void_reason: str) -> None:
        """The one way a job fails: clear message, its audio deleted at once, the invoice void. ``expires_at``
        is how long the job page still shows the message and ``error.txt`` lives."""
        with self._lock:
            job["status"] = "failed"
            job.pop("songs_deleted_at", None)          # the mix they left behind goes now
            job["error"] = msg
            job["error_type"] = void_reason          # all of the error ``purge_job_audio`` keeps (C5)
            job["finished_at"] = self.clock()
            job["expires_at"] = job["finished_at"] + self.settings.retention_hours * 3600
            (job.get("stages") or {}).get(job.get("stage"), {})["state"] = "failed"
            if job["id"] in self._pending:
                self._pending.remove(job["id"])
            inv = self.invoices.void(job["id"], void_reason)          # under the lock: no reader sees it unpaid
            if inv:
                job["invoice"] = public_summary(inv)
            self._log(job, "FAILED: " + msg)
            if self.current != job["id"]:              # else the worker is still unwinding: ``_run_one`` does it
                retention.delete_songs(self, job)
        event("job_failed", job=job["id"], stage=job.get("stage"), void=bool(inv))
        pay = (job.get("order") or {}).get("payment") or {}
        if self.payments is not None and pay.get("status") in ("awaiting", "authorized", "captured", "capture_failed"):
            self.payments.background(self.payments.release, job["id"])          # Terms 10.5: nothing is owed, so nothing is held

    def stop_job(self, job: dict, message: str, reason: str) -> None:
        """Fail a job now, or at its next step when the worker is on it."""
        with self._lock:
            if job.get("status") == "running":
                job["stop"] = {"message": message, "reason": reason}
                self._save(job)
            else:          # includes "delivering": not ready yet, so it fails now
                self._fail(job, message, reason)

    def withdraw(self, job_id: str) -> dict:
        """Terms 10.10: until the mix is ready, as its page shows it (C12: the same ``customer_state``), the
        customer can withdraw and owes nothing. A confirmation email follows (C6)."""
        with self._lock:
            job = self._jobs[job_id]
            if customer_state(job) == "ready":
                raise ValueError("This mix is ready, so it can no longer be withdrawn.")
            if job.get("status") != "failed":
                job["withdrawn_at"] = self.clock()
                self.stop_job(job, WITHDRAWN, "withdrawn by the customer")
            elif not job.get("withdrawn_at"):
                raise ValueError("This mix has already stopped, and nothing is owed for it.")
            else:
                return self.get(job_id)          # withdrawn before: no second email
        event("job_withdrawn", job=job_id)
        threading.Thread(target=mail.send_withdrawn, args=(self, job), daemon=True).start()
        return self.get(job_id)

    def take_down(self, job_id: str, *, notice: str, note: str, files: list[str] | None, blocklist) -> dict:
        """B8, Copyright Policy 5, Terms 12.2: on a valid notice, stop the job, delete its audio and mix, end its
        download link, link the notice, and put the named files' SHA-256 on the block list (all the job's files
        unless ``files`` names some). The hashes come from ``attestation.json``, which keeps them."""
        evidence = json.loads((self.job_dir(job_id) / retention.ATTESTATION_FILE).read_text(encoding="utf-8"))
        hashes = list(dict.fromkeys(evidence.get("files_sha256") or []))
        if files:
            unknown = [h for h in files if h not in hashes]
            if unknown:
                raise ValueError(f"{len(unknown)} of these hashes are not files of this job.")
            hashes = list(dict.fromkeys(files))
        now = self.clock()
        with self._lock:
            job = self._jobs[job_id]
            job["takedown"] = {"at": now, "notice": notice, "note": note, "files_sha256": hashes}
            if job.get("delivery"):          # the emailed link stops working, and no new one is sent (D3)
                retention.cancel_token(self, job, now, "takedown")
                if job["delivery"].get("state") == "pending":
                    job["delivery"]["state"] = "cancelled"
            if job.get("status") not in retention.FINISHED:
                self.stop_job(job, TAKEN_DOWN, "stopped after a copyright notice")
            if job.get("status") != "running":
                job["expires_at"] = min(float(job.get("expires_at") or now), now)
                retention.purge_job_audio(self, job, now)
            self._save(job)
        for h in hashes:
            blocklist.append({"id": "B-" + uuid.uuid4().hex[:16], "time_utc": time.strftime(
                "%Y-%m-%dT%H:%M:%SZ", time.gmtime(now)), "sha256": h, "job_id": job_id, "notice": notice})
        event("job_taken_down", job=job_id, files=len(hashes))
        return self.get(job_id)

    def set_hold(self, job_id: str, hold: bool, note: str = "") -> dict | None:
        with self._lock:
            job = self._jobs[job_id]
            if hold:
                job["legal_hold"] = {"at": self.clock(), "note": note}
                self.deletions.event("hold_set", job_id)          # D11: why audio may outlive its time (no note: free text)
            elif (held := job.pop("legal_hold", None)):
                self.deletions.event("hold_lifted", job_id, since=deletion_iso(held.get("at") or 0))
                # audio that was due while the hold lasted goes for this reason (the deletion log's ``reason``)
                job["hold_lifted_overdue"] = bool(
                    (job.get("status") in retention.SETTLED and not job.get("songs_deleted_at"))
                    or retention.is_expired(job, self.clock(), self.settings.retention_hours))
            self._save(job)
            return job.get("legal_hold")

    def _step(self, job: dict, name: str, fn, *args, song: str | None = None):
        """Run one step: timed in the log, and retried once unless the input is at fault (a ``ValueError``
        gives the same answer twice). Every step only rewrites its own song's or the job's working files."""
        for attempt in (1, 2):
            t0 = time.monotonic()
            done = dict(job=job["id"], step=name, song=song, attempt=attempt)
            try:
                out = fn(*args)
            except Exception as exc:
                event("step", **done, seconds=round(time.monotonic() - t0, 1), ok=False, error=type(exc).__name__)
                if attempt == 2 or isinstance(exc, (ValueError, JobError)):
                    raise
                self._log(job, f"{name} failed ({type(exc).__name__}); trying once more")
            else:
                event("step", **done, seconds=round(time.monotonic() - t0, 1), ok=True)
                return out

    def _park_lyric_text(self, job: dict) -> None:
        jd = self.job_dir(job["id"])
        try:
            park_lyric_text(jd / "out", jd / "work")
        except Exception as exc:              # noqa: BLE001 - the mix itself is fine
            self._log(job, f"could not move the critic reports ({type(exc).__name__})")

    def _deliver(self, job: dict) -> None:
        if job.get("stop"):
            raise JobStopped
        self._finalize_invoice(job)          # final before the job reports "done"
        if self.payments is not None:
            try:
                self.payments.settle(job["id"])          # capture the delivered amount; never undoes the render
            except Exception as exc:          # noqa: BLE001 - recorded by settle itself; the sweep retries
                self._log(job, f"payment could not be settled ({type(exc).__name__}); it is retried")
        with self._lock:
            # Terms 9.1: the songs go as the mix is ready. Until they are gone the job is "delivering", which
            # a customer sees as "composing", and no email is owed. ``delete_songs`` makes it "done" in the same
            # locked step when it succeeds; if it fails, the worker's ``finally``, the next start and every
            # cleanup run try again and publish it then.
            job["status"] = "delivering"
            self._save(job)
            retention.delete_songs(self, job)
        if job["status"] == "done":
            mail.attempt(self, job)

    def _publish(self, job: dict) -> None:
        """The songs are gone: now, and not before, the mix is ready and its link is owed (caller holds the
        lock; only ``retention.delete_songs`` calls this)."""
        job["status"] = "done"
        job["finished_at"] = self.clock()
        # ponytail: sent on completion; once checkout exists, queue this when the invoice is paid
        if ((job.get("order") or {}).get("customer") or {}).get("email"):
            mail.queue(job, job["finished_at"])
        else:
            job["expires_at"] = job["finished_at"] + self.settings.retention_hours * 3600
        self._save(job)
        event("job_done", job=job["id"], seconds=round(job["finished_at"] - job["created_at"], 1),
              delivered_s=(job.get("result") or {}).get("duration_s"))

    # ---------------------------------------------------------- quality gate

    def reviews(self) -> list[dict]:
        """Jobs waiting for an internal quality review (internal: includes the review)."""
        with self._lock:
            held = [j for j in self._jobs.values() if j.get("status") == "review"]
            return [json.loads(json.dumps(json_safe(
                {"id": j["id"], "created_at": j.get("created_at"), "review_requested_at": j.get("review_requested_at"),
                 "preset": j.get("preset"), "customer": (j.get("order") or {}).get("customer"),
                 "duration": (j.get("result") or {}).get("duration"), "review": j.get("review"),
                 "mix": str(self.job_dir(j["id"]) / "out" / "mix.mp3")})))
                for j in sorted(held, key=lambda j: j.get("review_requested_at") or 0)]

    def resolve_review(self, job_id: str, *, approve: bool, note: str = "") -> dict:
        """Internal decision on a held mix: approve -> delivered (invoice finalized for
        the delivered length); decline -> failed (invoice void)."""
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                raise KeyError(job_id)
            if job.get("status") != "review":
                raise ValueError("this mix is not waiting for a review")
            review = job.setdefault("review", {})
            review["resolution"] = {"approved": bool(approve), "note": str(note or "")[:500], "at": self.clock()}
            job["quality"] = quality_summary(review, self.settings)
            self._save(job)
        if approve:
            self._log(job, "quality review: approved for delivery")
            self._deliver(job)
        else:
            self._log(job, "quality review: declined, not delivered")
            self._fail(job, "We could not make a mix from these songs that meets our quality standard. "
                            "You will not be charged for it.", "the mix did not pass the quality review")
        return self.get(job_id)

    def _finalize_invoice(self, job: dict) -> None:
        """DJAI-067: bill the delivered mix length (capped at the quote). A billing error
        never undoes a delivered mix; it is logged and the invoice keeps the quote."""
        dur = ((job.get("result") or {}).get("duration_s"))
        if dur is None:
            return
        try:
            inv = self.invoices.finalize(job["id"], float(dur))
        except Exception as exc:              # reported, never silent
            self._log(job, f"invoice could not be finalized ({type(exc).__name__}); it keeps the quote")          # D9: no text
            return
        if inv and inv.get("billing") == "final":
            with self._lock:
                job["invoice"] = public_summary(inv)
            self._log(job, f"invoice {inv['number']} finalized for {inv['delivered']['length']} delivered: "
                           f"AED {inv['total_amount']} (quoted AED {inv['quoted_total']}), {inv['status_note']}")

    def _on_output(self, job: dict, line: str) -> None:
        line = line.strip()
        m = re.match(r"prepared (\d+)/(\d+)", line)
        if m and job.get("stage") == "rendering":
            i, n = int(m.group(1)), int(m.group(2))
            self._stage(job, "rendering", progress=0.05 + 0.8 * i / n, detail=f"prepared {i} of {n} songs")
        if line[:1] in ('{', '}', '[', ']', '"'):          # the render's JSON report: on disk, and not for the client's page
            return
        if len(line) > 300:
            line = line[:300] + "…"
        self._log(job, line)

    # ---------------------------------------------------------- pipeline
    def _run(self, job: dict) -> None:
        JobRun(self, job).run()
