"""Background mix jobs for the web app: one worker thread, JSON-persisted state.

Layout under ``DATA_DIR`` (env ``DJAI_DATA``, default ``./djai-data``)::

    cache/<sha256>/            analysis work dir of one recording (shared by all jobs)
        source.<ext>           canonical copy of the upload
        meta.json              duration, first filename
        mvsep/<role>.mp3       provider stems (only when MVSEP was used)
        stems/ beats.json asr*.json analysis.json profile.json   (engine cache)
    jobs/<job id>/
        job.json               persisted state (status, stages, log, result)
        uploads/<safe name>    the client's original files, unchanged
        songs/<NN>.<ext>       symlink -> cache/<sha>/source.<ext>  (filesystem-safe ids)
        work/tracks/<NN>       symlink -> cache/<sha>                (layout setplan expects)
        out/                   mix.mp3, mix_report.json, set_plan.json

Song ids are ``01``, ``02``, ... (upload order). ``setplan.song_profile`` only
accepts numeric ids and ``cli.render_songs`` keys work dirs by ``path.stem``, so
numeric stems satisfy both; display titles come from the original filenames.

Stages: upload -> stems -> analysis -> planning -> rendering. Only one job runs
at a time (the engine needs every CPU of a small box); others wait in a queue.

Orders (DJAI-064, DJAI-067): every job carries ``preset`` ("dj" | "full"), ``clean``
(DJ only, hidden while ``pricing.CLEAN_AVAILABLE`` is False), ``order`` (customer,
rights acceptance, quote, song-count estimate) and an invoice in ``DATA_DIR/invoices/``,
issued with the quote and finalized for the delivered mix length when the job is done. Finished jobs get ``expires_at``;
``retention.py`` deletes their audio after that.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
import os
import queue
import re
import shutil
import sys
import threading
import time
import traceback
import unicodedata
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from . import pricing, retention
from .invoices import InvoiceStore, public_summary
from .request_parse import parse_request

STAGES = ("upload", "stems", "analysis", "planning", "rendering")
STAGE_LABELS = {"upload": "Upload", "stems": "Stems", "analysis": "Analysis",
                "planning": "Planning", "rendering": "Rendering"}
ALLOWED_EXTENSIONS = (".mp3", ".wav", ".m4a", ".flac")
JOB_ID_RE = re.compile(r"[0-9a-f]{32}")
LOG_LIMIT = 400


def _env_float(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name, default))
    except ValueError:
        return default


@dataclass
class Settings:
    data_dir: Path = field(default_factory=lambda: Path(os.environ.get("DJAI_DATA", "./djai-data")))
    max_file_mb: float = field(default_factory=lambda: _env_float("DJAI_MAX_UPLOAD_MB", 100))
    # a 4 h DJ mix needs ≈110 songs (≈2.2 min each), a 4 h store set ≈70 full songs
    max_total_mb: float = field(default_factory=lambda: _env_float("DJAI_MAX_TOTAL_MB", 4000))
    max_files: int = field(default_factory=lambda: int(_env_float("DJAI_MAX_FILES", 150)))
    retention_hours: float = field(default_factory=lambda: _env_float("DJAI_RETENTION_HOURS", 48))
    cleanup_interval_s: float = field(default_factory=lambda: _env_float("DJAI_CLEANUP_INTERVAL_S", 600))
    trust_proxy: bool = field(default_factory=lambda: os.environ.get("DJAI_TRUST_PROXY") == "1")
    min_files: int = 2
    max_queue: int = field(default_factory=lambda: int(_env_float("DJAI_MAX_QUEUE", 10)))
    max_song_minutes: float = field(default_factory=lambda: _env_float("DJAI_MAX_SONG_MINUTES", 15))
    min_minutes: float = 1.0
    max_minutes: float = 360.0
    keep_intermediate: bool = field(default_factory=lambda: os.environ.get("DJAI_KEEP_INTERMEDIATE") == "1")

    @property
    def max_file_bytes(self) -> int:
        return int(self.max_file_mb * 1024 * 1024)

    @property
    def max_total_bytes(self) -> int:
        return int(self.max_total_mb * 1024 * 1024)


# ---------------------------------------------------------------- small helpers

def sanitize_filename(name: str, *, max_len: int = 120) -> str:
    """Safe single path component that keeps letters of any script, digits,
    spaces, ``.-_()``. Directory parts, control characters and leading dots go."""
    name = unicodedata.normalize("NFKC", str(name or ""))
    name = re.split(r"[\\/]", name)[-1]                        # basename on any OS
    name = "".join(c for c in name if unicodedata.category(c)[0] != "C")
    name = re.sub(r"[^\w\s.\-()\[\]&,'+]", "_", name, flags=re.UNICODE)
    m = re.search(r"\.([A-Za-z0-9]{1,5})$", name)
    ext = "." + m.group(1) if m else ""
    stem = name[: len(name) - len(ext)]
    stem = re.sub(r"\.{2,}", ".", re.sub(r"\s+", " ", stem)).strip(" .")
    name = stem + ext
    if len(name) > max_len:
        stem = stem[: max_len - len(ext)].rstrip(" .")
    if not stem.strip(" ._-"):
        stem = "song"
    return stem + ext


def display_title(filename: str) -> str:
    """Readable title from an upload name: ``01. Artist_-_Title (Official Video).mp3``
    -> ``Artist - Title``."""
    stem = os.path.splitext(re.split(r"[\\/]", unicodedata.normalize("NFKC", filename or ""))[-1])[0]
    stem = "".join(c for c in stem if unicodedata.category(c)[0] != "C")
    stem = stem.replace("_", " ")
    stem = re.sub(r"[\(\[][^)\]]*(official|video|audio|lyric|lyrics|visualizer|\bhd\b|\bhq\b)[^)\]]*[\)\]]",
                  "", stem, flags=re.I)
    stem = re.sub(r"^\s*\d{1,3}\s*[.\-)_:]\s*", "", stem)       # leading track number
    stem = re.sub(r"\s+", " ", stem).strip(" -.")
    return stem[:150] or "Untitled"


def sniff_audio(head: bytes, ext: str) -> bool:
    """Cheap container check of the first bytes against the claimed extension."""
    ext = ext.lower()
    if ext == ".wav":
        return head[:4] in (b"RIFF", b"RF64") and head[8:12] == b"WAVE"
    if ext == ".flac":
        return head[:4] == b"fLaC" or (head[:3] == b"ID3" and b"fLaC" in head)
    if ext == ".m4a":
        return head[4:8] == b"ftyp"
    if ext == ".mp3":
        return head[:3] == b"ID3" or (len(head) > 1 and head[0] == 0xFF and (head[1] & 0xE0) == 0xE0)
    return False


def json_safe(x):
    """Replace NaN/inf (setplan uses -inf for infeasible joints) so browsers can parse."""
    if isinstance(x, float):
        return x if math.isfinite(x) else None
    if isinstance(x, dict):
        return {str(k): json_safe(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [json_safe(v) for v in x]
    if isinstance(x, Path):
        return str(x)
    if hasattr(x, "item") and callable(x.item):          # numpy scalars
        try:
            return json_safe(x.item())
        except Exception:
            return str(x)
    return x


def atomic_write_json(path: Path, value) -> None:
    tmp = path.with_name(path.name + f".{threading.get_ident()}.tmp")
    tmp.write_text(json.dumps(json_safe(value), indent=1, ensure_ascii=False, allow_nan=False))
    os.replace(tmp, path)


def fmt_time(s: float | None) -> str:
    if s is None:
        return ""
    s = max(0, int(round(float(s))))
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    return f"{h}:{m:02d}:{sec:02d}" if h else f"{m}:{sec:02d}"


def _link_or_copy(src: Path, dst: Path) -> None:
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)


def _symlink(target: Path, link: Path) -> None:
    if link.is_symlink() or link.exists():
        if link.is_symlink() and Path(os.readlink(link)) == target:
            return
        if link.is_dir() and not link.is_symlink():
            shutil.rmtree(link)
        else:
            link.unlink()
    link.symlink_to(target)


# ---------------------------------------------------------------- engine adapter

class LeanEngine:
    """Thin adapter over ``djai.lean`` (heavy imports happen lazily, in the worker)."""

    def probe(self, path: Path) -> float:
        import subprocess
        out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                              "-of", "default=nw=1:nk=1", str(path)],
                             capture_output=True, text=True, timeout=60)
        try:
            return float(out.stdout.strip())
        except ValueError:
            raise ValueError("not a readable audio file") from None

    def separate(self, source: Path, cache_dir: Path, duration_s: float, *,
                 log: Callable[[str], None], progress: Callable[[float], None]) -> dict:
        from . import mvsep
        dest = cache_dir / "mvsep"
        if mvsep.stems_present(dest):
            return {"stems": "mvsep", "mvsep_dir": dest}
        key = mvsep.api_key()
        if key:
            try:
                mvsep.MvsepClient(key).fetch_stems(source, dest, duration_s, log=log, progress=progress)
                return {"stems": "mvsep", "mvsep_dir": dest}
            except mvsep.MvsepRefused as exc:
                log(f"MVSEP not used ({exc}); separating locally with HTDemucs")
        from djai.lean.analyze import separate
        log("HTDemucs separation (local CPU)")
        separate(source, cache_dir)
        progress(1.0)
        return {"stems": "htdemucs", "mvsep_dir": None}

    def analyze(self, source: Path, cache_dir: Path, mvsep_dir: Path | None) -> dict:
        from djai.lean.analyze import analyze
        return analyze(source, cache_dir, mvsep_dir=mvsep_dir)

    def profile(self, song_id: str, work_root: Path) -> dict:
        from djai.lean import setplan
        return setplan.song_profile(song_id, work_root)

    def played_minutes(self, record: dict) -> float:
        from djai.lean.cli import played_minutes
        return played_minutes(record)

    def render(self, songs: list[Path], work: Path, out: Path) -> dict:
        from djai.lean import cli
        cli.MVSEP_ROOT = None        # analyses are cached already; build_deck only reads them
        return cli.render_songs(argparse.Namespace(songs=songs, work=work, out=out, overlap=8,
                                                   style="chorus", ceiling=-3.0, mvsep_root=None))

    def render_full_songs(self, songs: list[Path], work: Path, out: Path) -> dict:
        """"Full songs" preset: ``cli.render_songs`` with every deck built by
        ``full_song_deck`` (whole song + generated 8-bar outro, next intro under it)."""
        from djai.lean import cli
        from djai.lean.mix import add_outro
        cli.MVSEP_ROOT = None
        orig = cli.build_deck

        def deck(path, work_dir, *, last, rate=None, save_prepared=None, outro=True, style="chorus"):
            return full_song_deck(path, work_dir, last=last, cli_mod=cli, build_deck=orig,
                                  add_outro=add_outro, rate=rate or cli.SAMPLE_RATE)
        with _patched(cli, build_deck=deck):
            return cli.render_songs(argparse.Namespace(songs=songs, work=work, out=out, overlap=8,
                                                       style="outro", ceiling=-3.0, mvsep_root=None))


# ---------------------------------------------------------------- "Full songs" decks

_PATCH_LOCK = threading.RLock()


class _patched:
    """Temporarily replace module attributes (the engine runs in one worker thread;
    the lock keeps two adapters from interleaving)."""

    def __init__(self, mod, **attrs):
        self.mod, self.attrs, self.saved = mod, attrs, {}

    def __enter__(self):
        _PATCH_LOCK.acquire()
        for k, v in self.attrs.items():
            self.saved[k] = getattr(self.mod, k)
            setattr(self.mod, k, v)
        return self

    def __exit__(self, *exc):
        for k, v in self.saved.items():
            setattr(self.mod, k, v)
        _PATCH_LOCK.release()
        return False


def song_end_cut_bar(bar_frames: list[int], mix, *, first_body_bar: int = 8, silence_db: float = -20.0,
                     min_body_bars: int = 16) -> int:
    """Prepared bar index where a full song hands over to its generated outro: the
    last complete bar of the song, moved back over trailing bars that are more than
    ``-silence_db`` dB below the song's median bar level (silence / the tail of a
    fade-out), never before ``first_body_bar + min_body_bars``."""
    import numpy as np
    bars = list(bar_frames)
    lens = np.diff(bars)
    body = lens[first_body_bar:] if len(lens) > first_body_bar else lens
    nominal = float(np.median(body)) if len(body) else 0.0
    k = len(bars) - 1
    if k > 0 and nominal and lens[-1] < 0.98 * nominal:     # partial final bar (song's real ending)
        k -= 1
    k = min(k, len(bars) - 1)

    def bar_db(i):
        seg = np.asarray(mix[bars[i - 1]:bars[i]], dtype=np.float64)
        return 10 * np.log10(np.mean(seg * seg) + 1e-12) if len(seg) else -120.0
    levels = [bar_db(i) for i in range(first_body_bar + 1, k + 1)]
    if not levels:
        return k
    ref = float(np.median(levels))
    floor = first_body_bar + min_body_bars
    while k > floor and bar_db(k) < ref + silence_db:
        k -= 1
    return k


def full_song_deck(path: Path, work: Path, *, last: bool, cli_mod, build_deck, add_outro, rate: int):
    """Deck that plays the whole song (DJAI-064 "Full songs").

    * ``cli.build_deck(last=True, outro=False)`` keeps the song to its real end; the
      analysis record is passed through with ``first_vocal_bar = 0`` so the generated
      8-bar intro leads into the song's first bar and its own intro is heard in full.
    * ``prepare_track`` is wrapped only to capture the timeline (intro loop) that
      ``mix.add_outro`` needs.
    * Not the last song: cut at the song's last complete bar (trailing silence/fade
      tail dropped, ``song_end_cut_bar``) and append the 8-bar outro from the intro
      loop; the next song's intro plays under that outro. The tempo meets the next
      song's only across the outro (ramp in the 16 bars before it).
    """
    captured = {}
    orig_prepare, orig_analyze = cli_mod.prepare_track, cli_mod.analyze

    def prepare(*a, **kw):
        pcm, tl = orig_prepare(*a, **kw)
        captured["tl"] = tl
        return pcm, tl

    def analyze(*a, **kw):
        rec = dict(orig_analyze(*a, **kw))
        rec["first_vocal_bar_original"] = rec.get("first_vocal_bar")
        rec["first_vocal_bar"] = 0
        return rec
    with _patched(cli_mod, prepare_track=prepare, analyze=analyze):
        deck, rec = build_deck(path, work, last=True, outro=False)
    deck.info.pop("exit", None)
    deck.info["preset"] = "full"
    if last:
        deck.info["exit"] = {"policy": "full_song_to_end"}
        return deck, rec
    tl = captured.get("tl")
    if tl is None:
        raise ValueError(f"{Path(path).name}: intro timeline unavailable; cannot add an outro")
    cut_bar = song_end_cut_bar(deck.bar_frames, deck.mix)
    end_src = int(tl["cue_bar_source"]) + cut_bar - 8
    add_outro(deck, tl, end_src, rate)
    deck.info["tempo_hold_bar"] = cut_bar          # meet tempo only across the outro
    deck.info["exit"] = {"policy": "full_song_outro", "source_bar": end_src, "prepared_cut_bar": cut_bar,
                         "style": "outro"}
    return deck, rec


def _plan_order(profiles, **kw):
    from djai.lean import setplan
    return setplan.plan_order(profiles, **kw)


def plan_set(profiles: list[dict], played: dict[str, float], *, shape: str, start: str | None,
             end: str | None, minutes: float | None, plan_order=_plan_order) -> dict:
    """``cli.run_set`` planning step as a function: order by setplan, then take songs
    in planned order until ``minutes`` is reached -- keeping a requested last song.

    Returns ``{"order", "plan", "dropped", "estimated_minutes"}``."""
    profs = list(profiles)
    if shape == "as_given":          # setplan keeps input order; honour fixed songs by moving them
        if start:
            profs.sort(key=lambda p: p["id"] != start)
        if end:
            profs.sort(key=lambda p: p["id"] == end)
    res = plan_order(profs, energy_shape=shape, start=start, end=end)
    order = list(res["order"])
    dropped = []
    if minutes:
        chosen, total = [], 0.0
        for sid in order:
            chosen.append(sid)
            total += played[sid]
            if total >= minutes:
                break
        if end and end in order and end not in chosen and len(chosen) >= 2:
            # keep the requested closer: replan the shortened set with it fixed last
            sub = [p for p in profs if p["id"] in set(chosen[:-1]) | {end}]
            res2 = plan_order(sub, energy_shape=shape, start=start if start in {p["id"] for p in sub} else None,
                              end=end)
            if len(res2["order"]) >= 2:
                res, chosen = res2, list(res2["order"])
        dropped = [{"id": sid, "reason": f"not needed for the requested {minutes:g} minutes"}
                   for sid in order if sid not in chosen]
        order = chosen
    est = sum(played[s] for s in order)
    return {"order": order, "plan": res, "dropped": dropped, "estimated_minutes": round(est, 2)}


def build_tracklist(report: dict, order: list[str], songs: dict[str, dict],
                    profiles: dict[str, dict] | None = None) -> dict:
    """Tracklist with output times from ``mix_report.json`` events."""
    profiles = profiles or {}
    ev = report.get("events") or []
    enter = {e["deck"]: float(e["output_s"]) for e in ev if e.get("event") == "enter"}
    exits = {e["deck"]: e for e in ev if e.get("event") == "exit_after_chorus2"}
    tracks_info = {t.get("name"): t for t in report.get("tracks") or []}
    duration = float(report.get("duration_s") or 0.0)
    names = [t.get("name") for t in report.get("tracks") or []] or list(order)
    rows, transitions = [], []
    for i, sid in enumerate(names):
        info = songs.get(sid, {})
        prof = profiles.get(sid, {})
        start = enter.get(sid, 0.0 if i == 0 else None)
        ex = exits.get(sid)
        end = float(ex["output_s"]) if ex else duration
        prev = exits.get(names[i - 1]) if i else None
        solo_from = float(prev["output_s"]) if prev else start
        bpm = tracks_info.get(sid, {}).get("bpm", prof.get("bpm"))
        rows.append({"position": i + 1, "id": sid, "title": info.get("title", sid),
                     "filename": info.get("filename"),
                     "start_s": start, "start": fmt_time(start),
                     "solo_from_s": solo_from, "end_s": end, "end": fmt_time(end),
                     "bpm": round(float(bpm), 1) if bpm is not None else None,
                     "key": prof.get("camelot"), "energy": prof.get("energy")})
        if ex and i + 1 < len(names):
            a = float(ex.get("overlap_start_s", enter.get(names[i + 1], end)))
            transitions.append({"from": sid, "to": names[i + 1],
                                "from_title": info.get("title", sid),
                                "to_title": songs.get(names[i + 1], {}).get("title", names[i + 1]),
                                "start_s": a, "end_s": end, "start": fmt_time(a), "end": fmt_time(end),
                                "length_s": round(end - a, 2)})
    return {"duration_s": duration, "duration": fmt_time(duration), "tracklist": rows,
            "transitions": transitions}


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

class JobError(Exception):
    """A user-facing failure (message is shown on the page)."""


class JobManager:
    def __init__(self, settings: Settings | None = None, engine=None, clock: Callable[[], float] | None = None):
        self.settings = settings or Settings()
        self.engine = engine or LeanEngine()
        self.clock = clock or time.time
        self.data = Path(self.settings.data_dir).absolute()
        self.jobs_dir = self.data / "jobs"
        self.cache_dir = self.data / "cache"
        self.invoices = InvoiceStore(self.data / "invoices", clock=lambda: self.clock())
        self._cleanup: retention.CleanupThread | None = None
        self._jobs: dict[str, dict] = {}
        self._lock = threading.RLock()
        self._queue: "queue.Queue[str | None]" = queue.Queue()
        self._pending: list[str] = []
        self._thread: threading.Thread | None = None
        self._router: _StdoutRouter | None = None
        self.current: str | None = None

    # ---------------------------------------------------------- lifecycle
    def start(self) -> None:
        self.jobs_dir.mkdir(parents=True, exist_ok=True)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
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
        """Delete the audio of finished jobs past their expiry (also run periodically)."""
        return retention.cleanup_expired(self, now)

    def stop(self, timeout: float = 5.0) -> None:
        if self._cleanup is not None:
            self._cleanup.stop(timeout)
        self._queue.put(None)
        if self._thread:
            self._thread.join(timeout)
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
            if job.get("status") == "running":
                job["status"] = "failed"
                job["error"] = ("The server restarted while this mix was being made. Please press "
                                "Create mix again; finished song analyses are cached.")
                job["log"] = (job.get("log") or []) + [f"{time.strftime('%H:%M:%S')} interrupted by restart"]
                job["finished_at"] = job.get("finished_at") or job.get("updated_at") or self.clock()
                atomic_write_json(p, job)
            if job.get("status") in ("done", "failed") and job.get("expires_at") is None:
                job["expires_at"] = retention.expires_at(job, self.settings.retention_hours)
            self._jobs[job["id"]] = job
            # an interruption between "done"/"failed" and the invoice update is repaired here
            if job.get("status") == "done":
                inv = self.invoices.get(job["id"])
                if inv and inv.get("billing") == "quoted" and inv.get("status") != "void":
                    self._finalize_invoice(job)
            elif job.get("status") == "failed":
                self.invoices.void(job["id"], "the mix could not be made")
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
               preset: str = "dj", clean: bool = False, order: dict | None = None) -> dict:
        """``files``: [{"filename" (original), "stored" (safe name in uploads/), "sha256", "bytes"}].

        ``order``: {"customer": {name, email}, "rights": {...}, "quote": pricing.quote(...),
        "estimate": pricing.estimate_songs(...)}; when it carries a quote an invoice is issued."""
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
        job = {"id": job_id, "status": "queued", "stage": "upload", "created_at": now, "updated_at": now,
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
                              f"US${inv['total_usd']}, {inv['status_note']}")
        with self._lock:
            self._jobs[job_id] = job
            self._save(job)
            self._pending.append(job_id)
        self._queue.put(job_id)
        return self.get(job_id)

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
            rights = (out.get("order") or {}).get("rights")
            if isinstance(rights, dict):
                rights.pop("ip_hash", None)          # stored, never served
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
            return out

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
            job = self._jobs.get(job_id)
            if job is None or job.get("status") != "queued":
                with self._lock:
                    if job_id in self._pending:
                        self._pending.remove(job_id)
                continue
            with self._lock:
                self.current = job_id
                job["status"] = "running"
                job["started_at"] = self.clock()
                self._save(job)
            tid = threading.get_ident()
            if self._router is not None:
                self._router.sinks[tid] = lambda line, j=job: self._on_output(j, line)
            try:
                self._run(job)
                self._finalize_invoice(job)          # final before the job reports "done"
                with self._lock:
                    job["status"] = "done"
                    job["finished_at"] = self.clock()
                    job["expires_at"] = job["finished_at"] + self.settings.retention_hours * 3600
                    self._save(job)
            except Exception as exc:          # every failure is reported, never silent
                msg = str(exc) if isinstance(exc, (JobError, ValueError)) else f"{type(exc).__name__}: {exc}"
                with self._lock:
                    job["status"] = "failed"
                    job["error"] = msg
                    job["finished_at"] = self.clock()
                    job["expires_at"] = job["finished_at"] + self.settings.retention_hours * 3600
                    st = job["stages"].get(job.get("stage"), {})
                    st["state"] = "failed"
                self._log(job, "FAILED: " + msg)
                inv = self.invoices.void(job["id"], "the mix could not be made")
                if inv:
                    with self._lock:
                        job["invoice"] = public_summary(inv)
                        self._save(job)
                tb = traceback.format_exc()
                try:
                    (self.job_dir(job["id"]) / "error.txt").write_text(tb)
                except OSError:
                    pass
            finally:
                if self._router is not None:
                    self._router.sinks.pop(tid, None)
                    self._router.buf.pop(tid, None)
                with self._lock:
                    self.current = None
                    if job_id in self._pending:
                        self._pending.remove(job_id)

    def _finalize_invoice(self, job: dict) -> None:
        """DJAI-067: bill the delivered mix length (capped at the quote). A billing error
        never undoes a delivered mix; it is logged and the invoice keeps the quote."""
        dur = ((job.get("result") or {}).get("duration_s"))
        if dur is None:
            return
        try:
            inv = self.invoices.finalize(job["id"], float(dur))
        except Exception as exc:              # reported, never silent
            self._log(job, f"invoice could not be finalized ({type(exc).__name__}: {exc}); it keeps the quote")
            return
        if inv and inv.get("billing") == "final":
            with self._lock:
                job["invoice"] = public_summary(inv)
            self._log(job, f"invoice {inv['number']} finalized for {inv['delivered']['length']} delivered: "
                           f"US${inv['total_usd']} (quoted US${inv['quoted_total_usd']}), {inv['status_note']}")

    def _on_output(self, job: dict, line: str) -> None:
        line = line.strip()
        m = re.match(r"prepared (\d+)/(\d+)", line)
        if m and job.get("stage") == "rendering":
            i, n = int(m.group(1)), int(m.group(2))
            self._stage(job, "rendering", progress=0.05 + 0.8 * i / n, detail=f"prepared {i} of {n} songs")
        if len(line) > 300:
            line = line[:300] + "…"
        self._log(job, line)

    # ---------------------------------------------------------- pipeline
    def _run(self, job: dict) -> None:
        jd = self.job_dir(job["id"])
        songs_dir, tracks, out = jd / "songs", jd / "work" / "tracks", jd / "out"
        for d in (songs_dir, tracks, out):
            d.mkdir(parents=True, exist_ok=True)
        eng = self.engine
        songs = job["songs"]
        full = job.get("preset") == "full"
        if full and not callable(getattr(eng, "render_full_songs", None)):
            raise JobError("The Full songs preset is not available on this server yet.")
        ok = lambda: [s for s in songs if s["status"] != "refused"]       # noqa: E731

        def refuse(s, why):
            s["status"], s["error"] = "refused", why
            self._log(job, f"skipping “{s['title']}”: {why}")

        # ---- upload: canonical cache copy, duration check, job links
        n = len(songs)
        for i, s in enumerate(songs):
            cdir = self.cache_dir / s["sha256"]
            cdir.mkdir(parents=True, exist_ok=True)
            src = cdir / f"source{s['ext']}"
            if not src.exists():
                _link_or_copy(jd / "uploads" / s["stored"], src)
            meta_p = cdir / "meta.json"
            meta = json.loads(meta_p.read_text()) if meta_p.exists() else {}
            if "duration_s" not in meta:
                try:
                    meta = {"duration_s": float(eng.probe(src)), "first_filename": s["filename"]}
                except Exception as exc:
                    refuse(s, f"could not read the audio ({exc})")
                    continue
                atomic_write_json(meta_p, meta)
            s["duration_s"] = round(meta["duration_s"], 2)
            s["cached"] = (cdir / "analysis.json").exists()
            if meta["duration_s"] > self.settings.max_song_minutes * 60:
                refuse(s, f"longer than {self.settings.max_song_minutes:g} minutes")
                continue
            if meta["duration_s"] < 45:
                refuse(s, "shorter than 45 seconds")
                continue
            _symlink(src, songs_dir / f"{s['id']}{s['ext']}")
            _symlink(cdir, tracks / s["id"])
            self._stage(job, "upload", progress=(i + 1) / n)
        self._need(ok(), "after checking the files")
        cached = sum(1 for s in ok() if s.get("cached"))
        self._log(job, f"{len(ok())} song(s) ready" + (f", {cached} already analysed (cache)" if cached else ""))

        # ---- stems
        self._stage(job, "stems", state="running", progress=0.0)
        todo = ok()
        for i, s in enumerate(todo):
            cdir = self.cache_dir / s["sha256"]
            base = i / len(todo)
            if s.get("cached"):
                s["stems"] = "cached"
            else:
                self._stage(job, "stems", detail=f"song {i + 1} of {len(todo)}: {s['title']}")
                try:
                    r = eng.separate(cdir / f"source{s['ext']}", cdir, s["duration_s"],
                                     log=lambda m: self._log(job, m),
                                     progress=lambda f, b=base: self._stage(
                                         job, "stems", progress=b + f / len(todo)))
                    s["stems"] = r["stems"]
                    s["_mvsep_dir"] = str(r["mvsep_dir"]) if r.get("mvsep_dir") else None
                except Exception as exc:
                    refuse(s, f"stem separation failed ({type(exc).__name__})")
                    continue
            self._stage(job, "stems", progress=(i + 1) / len(todo))
        self._need(ok(), "after stem separation")
        self._stage(job, "stems", state="done", progress=1.0, detail="")

        # ---- analysis
        self._stage(job, "analysis", state="running", progress=0.0)
        recs = {}
        todo = ok()
        for i, s in enumerate(todo):
            cdir = self.cache_dir / s["sha256"]
            self._stage(job, "analysis", detail=f"song {i + 1} of {len(todo)}: {s['title']}")
            try:
                mdir = s.pop("_mvsep_dir", None)
                rec = eng.analyze(cdir / f"source{s['ext']}", cdir, Path(mdir) if mdir else None)
            except Exception as exc:
                refuse(s, f"analysis failed ({type(exc).__name__}: {str(exc)[:120]})")
                continue
            recs[s["id"]] = rec
            occ = (rec.get("chorus") or {}).get("occurrences") or []
            s["bpm"] = round(float(rec.get("grid", {}).get("bpm", 0.0)), 1) or None
            s["choruses"] = len(occ)
            s["status"] = "analysed"
            if not occ and not full:          # Full songs play to their end: no chorus needed
                refuse(s, "no chorus found, so there is no place to mix out of it")
                continue
            self._stage(job, "analysis", progress=(i + 1) / len(todo))
        self._need(ok(), "after analysis")
        self._stage(job, "analysis", state="done", progress=1.0, detail="")

        # ---- planning
        self._stage(job, "planning", state="running", progress=0.0)
        by_id = {s["id"]: s for s in ok()}
        profiles = []
        for i, s in enumerate(ok()):
            try:
                prof = dict(eng.profile(s["id"], jd / "work"))
            except Exception as exc:
                refuse(s, f"key/energy profile failed ({type(exc).__name__})")
                continue
            prof["id"], prof["title"] = s["id"], s["title"]   # cached profiles may carry another job's id
            s["key"], s["energy"] = prof.get("camelot"), prof.get("energy")
            profiles.append(prof)
            self._stage(job, "planning", progress=0.8 * (i + 1) / len(by_id))
        self._need(profiles, "after profiling")
        req = job["request"]
        ids = {p["id"] for p in profiles}
        start = req.get("start") if req.get("start") in ids else None
        end = req.get("end") if req.get("end") in ids else None
        for which, val in (("start", req.get("start")), ("end", req.get("end"))):
            if val and val not in ids:
                self._log(job, f"requested {which} song is not usable; ignoring that request")
        if start and start == end:
            end = None
        minutes = job.get("minutes_requested")
        if full:     # the whole song plays; its intro overlaps the previous outro
            played = {sid: float(by_id[sid]["duration_s"]) / 60.0 for sid in ids}
        else:
            played = {sid: float(eng.played_minutes(recs[sid])) for sid in ids}
        if minutes:
            est = pricing.estimate_songs(job.get("preset", "dj"), minutes, len(ids), list(played.values()))
            job["estimate_after_analysis"] = est
            if not est["enough"]:
                self._log(job, f"the usable songs cover ≈{est['covered_minutes']:.0f} of {minutes:g} min: "
                               f"upload ≈{est['more']} more songs for the full length")
        planned = plan_set(profiles, played, shape=req.get("shape", "build"), start=start, end=end,
                           minutes=minutes)
        plan = planned["plan"]
        for u in plan.get("unplaced") or []:
            if u["id"] in by_id:
                by_id[u["id"]]["status"] = "unplaced"
                by_id[u["id"]]["error"] = u.get("reason")
        for d in planned["dropped"]:
            by_id[d["id"]]["status"] = "not_used"
            by_id[d["id"]]["error"] = d["reason"]
        order = planned["order"]
        if len(order) < 2:
            raise JobError("Fewer than two of these songs can be blended (tempos more than 10 BPM apart"
                           " or no chorus found). Add songs with closer tempos.")
        atomic_write_json(out / "set_plan.json", {"order": order, "plan": plan,
                                                  "requested": {"shape": req.get("shape"), "start": start,
                                                                "end": end, "minutes": minutes}})
        self._log(job, "order: " + " → ".join(by_id[s]["title"] for s in order))
        self._stage(job, "planning", state="done", progress=1.0,
                    detail=f"{len(order)} songs, ≈{planned['estimated_minutes']:.0f} min")

        # ---- rendering (drop a song the renderer refuses and try again, at most 3 times)
        self._stage(job, "rendering", state="running", progress=0.02, detail="preparing intros")
        report = None
        for attempt in range(4):
            paths = [songs_dir / f"{sid}{by_id[sid]['ext']}" for sid in order]
            try:
                report = (eng.render_full_songs if full else eng.render)(paths, tracks, out)
                break
            except ValueError as exc:
                bad = next((sid for sid in order if re.match(rf"^\s*{sid}(\.\w+)?\b", str(exc))
                            or f"{sid}→" in str(exc) or f"→{sid}" in str(exc)), None)
                if bad is None or attempt == 3 or len(order) <= 2:
                    raise JobError(f"Rendering failed: {exc}") from None
                by_id[bad]["status"], by_id[bad]["error"] = "refused", f"renderer: {exc}"
                order = [s for s in order if s != bad]
                self._log(job, f"renderer refused {by_id[bad]['title']} ({exc}); retrying without it")
        rp = out / "mix_report.json"
        if rp.exists():
            report = json.loads(rp.read_text())
        if not (out / "mix.mp3").is_file() or report is None:
            raise JobError("Rendering finished without producing mix.mp3")
        for sid in order:
            by_id[sid]["status"] = "in_mix"
        prof_by = {p["id"]: p for p in profiles}
        result = build_tracklist(report, order, by_id, prof_by)
        result.update(download_url=f"/api/jobs/{job['id']}/mix.mp3",
                      minutes_requested=minutes, order=order, preset=job.get("preset", "dj"),
                      clean=(job.get("clean") or {}).get("status", "not requested"),
                      shape=req.get("shape"), start=start, end=end,
                      skipped=[{"id": s["id"], "title": s["title"], "reason": s.get("error")}
                               for s in songs if s["status"] in ("refused", "unplaced", "not_used")],
                      master=report.get("master"))
        if minutes and result["duration_s"] < minutes * 60 * 0.85:
            per = (sum(played[s] for s in order) / len(order)) if order else None
            more = math.ceil((minutes - result["duration_s"] / 60) / per) if per else None
            result["note"] = (f"The mix is {result['duration']} long, shorter than the requested "
                              f"{minutes:g} minutes: every usable song is in it. Upload "
                              + (f"≈{more} more songs" if more else "more songs") + " for a longer mix.")
        if not self.settings.keep_intermediate:
            shutil.rmtree(out / "decks", ignore_errors=True)
            for pat in ("mix.wav", "prepared_*.wav", "vocal_tracks.npy", "deck_envelopes.npz"):
                for f in out.glob(pat):
                    f.unlink(missing_ok=True)
        with self._lock:
            job["result"] = result
        self._stage(job, "rendering", state="done", progress=1.0, detail=result["duration"])
        self._log(job, f"mix ready: {result['duration']}, {len(order)} songs")

    def _need(self, items, when: str) -> None:
        if len(items) < self.settings.min_files:
            raise JobError(f"Fewer than {self.settings.min_files} usable songs {when}; a mix needs at least two.")
