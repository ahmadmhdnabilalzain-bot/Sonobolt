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

import argparse
import io
import json
import hmac
import logging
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

from .. import ModelError
from . import mail, pricing, retention, stems
from .invoices import InvoiceStore, public_summary
from .request_parse import parse_request

STAGES = ("upload", "stems", "analysis", "planning", "rendering")
STAGE_LABELS = {"upload": "Upload", "stems": "Stems", "analysis": "Analysis",
                "planning": "Planning", "rendering": "Rendering", "video": "Lyric video"}
VIDEO_FILE = "lyric_video.mp4"
LYRIC_SOURCES = ("reference", "listen")
ALLOWED_EXTENSIONS = (".mp3", ".wav", ".m4a", ".flac")
AUDIO_FORMATS = {"mp3", "wav", "flac", "m4a"}   # ffprobe's format names for ALLOWED_EXTENSIONS
JOB_ID_RE = re.compile(r"[0-9a-f]{32}")
LOG_LIMIT = 400
LYRIC_CRITICS = ("phrase", "phrase_start")     # their notes quote sung words and lines
MAX_ATTEMPTS = 2                               # the first run and one resume after a restart
STEMS_SHARE_OF_AGE = 0.9                       # of the job age limit; the rest is for analysis to delivery. Provisional
DISK_PER_UPLOAD_BYTE = 30                      # stems (WAV) and mix per byte of MP3, measured on real songs
DISK_PER_SONG = 450 * 1024 ** 2                # one song's stems: 320 to 430 MB on the 3 songs of the 5 Nov job
DISK_PER_MIX_MINUTE = 120 * 1024 ** 2          # mix.wav 21 MB, decks about 42, decoded check copy 21, signals 11 per round
RESTARTED = ("The server restarted twice while this mix was being made, so we stopped trying. Nothing is "
             "owed for it. Please press Create mix again.")
WITHDRAWN = "You withdrew this order. Nothing is owed for it."
LOG = logging.getLogger("djai.jobs")
WINDOWS_DEVICES = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(10)), *(f"LPT{i}" for i in range(10))}
# All a job link serves once the audio is gone. The rest stays on disk as the order record.
EXPIRED_VIEW = ("id", "status", "created_at", "finished_at", "expires_at", "expired", "audio_deleted",
                "retention_hours", "invoice")


def event(name: str, **fields) -> None:
    """One JSON line for operators: ids, stages, times, counts and error types. Never titles, file names,
    customer details or engine messages, which can quote lyrics."""
    LOG.info(json.dumps({"time": round(time.time(), 3), "event": name, **fields}, default=str))


def _env_float(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name, default))
    except ValueError:
        return default


@dataclass
class Settings:
    data_dir: Path = field(default_factory=lambda: Path(os.environ.get("DJAI_DATA", "./djai-data")))
    max_file_mb: float = field(default_factory=lambda: _env_float("DJAI_MAX_UPLOAD_MB", 100))
    # an 8 h DJ mix needs ≈220 songs (≈2.2 min each), an 8 h full-songs mix ≈140 songs
    max_total_mb: float = field(default_factory=lambda: _env_float("DJAI_MAX_TOTAL_MB", 8000))
    max_files: int = field(default_factory=lambda: int(_env_float("DJAI_MAX_FILES", 250)))
    retention_hours: float = field(default_factory=lambda: _env_float("DJAI_RETENTION_HOURS", 24))
    mail_hold_hours: float = field(default_factory=lambda: _env_float("DJAI_MAIL_HOLD_HOURS", 72))
    mail_dryrun: Path | None = field(default_factory=lambda: os.environ.get("DJAI_MAIL_DRYRUN") or None)
    public_url: str = field(default_factory=lambda: os.environ.get("DJAI_PUBLIC_URL", ""))
    # one render: the critic checks, it doesn't steer (ENGINE-PLAN section 2). A reject holds the mix for a person (_check_quality)
    revise_rounds: int = field(default_factory=lambda: int(_env_float("DJAI_REVISE_ROUNDS", 0)))
    cleanup_interval_s: float = field(default_factory=lambda: _env_float("DJAI_CLEANUP_INTERVAL_S", 600))
    trust_proxy: bool = field(default_factory=lambda: os.environ.get("DJAI_TRUST_PROXY") == "1")
    min_files: int = 2
    max_queue: int = field(default_factory=lambda: int(_env_float("DJAI_MAX_QUEUE", 10)))
    jobs_per_hour: int = field(default_factory=lambda: int(_env_float("DJAI_JOBS_PER_HOUR", 20)))
    job_stall_s: float = field(default_factory=lambda: _env_float("DJAI_JOB_STALL_S", 7200))
    max_job_age_hours: float = field(default_factory=lambda: _env_float("DJAI_MAX_JOB_AGE_HOURS", 96))
    min_free_gb: float = field(default_factory=lambda: _env_float("DJAI_MIN_FREE_GB", 5))
    allowed_origins: list[str] = field(default_factory=lambda: [
        o.strip().rstrip("/") for o in os.environ.get("DJAI_ALLOWED_ORIGINS", "").split(",") if o.strip() not in ("", "*")])
    max_song_minutes: float = field(default_factory=lambda: _env_float("DJAI_MAX_SONG_MINUTES", 15))
    min_minutes: float = 1.0
    max_minutes: float = 480.0          # always one file, never segments
    keep_intermediate: bool = field(default_factory=lambda: os.environ.get("DJAI_KEEP_INTERMEDIATE") == "1")
    # quality gate (ears critic) -- the app runs unattended, so a mix the critic rejects
    # (or that could not be checked) is held for an internal review instead of delivered
    quality_check: bool = field(default_factory=lambda: os.environ.get("DJAI_QUALITY_CHECK", "1") != "0")
    hold_rejected: bool = field(default_factory=lambda: os.environ.get("DJAI_HOLD_REJECTED", "1") != "0")
    hold_unchecked: bool = field(default_factory=lambda: os.environ.get("DJAI_HOLD_UNCHECKED", "1") != "0")
    admin_token: str = field(default_factory=lambda: os.environ.get("DJAI_ADMIN_TOKEN", ""))
    legal_dir: Path = field(default_factory=lambda: Path(
        os.environ.get("DJAI_LEGAL_DIR") or Path(__file__).resolve().parents[4] / "docs" / "legal"))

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
    if not stem.strip(" ._-") or stem.split(".")[0].upper() in WINDOWS_DEVICES:
        stem = "song"
    return stem + ext


def display_title(filename: str) -> str:
    """Readable title from an upload name: ``01. Artist_-_Title (HD).mp3``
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
    for attempt in range(40):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:       # Windows: a reader (scanner, indexer) has the file open for a moment
            if attempt == 39:
                raise
            time.sleep(0.05)


def fmt_time(s: float | None) -> str:
    if s is None:
        return ""
    s = max(0, int(round(float(s))))
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    return f"{h}:{m:02d}:{sec:02d}" if h else f"{m}:{sec:02d}"


def _link_or_copy(src: Path, dst: Path) -> None:
    if dst.exists():              # a resumed job
        return
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)


# ---------------------------------------------------------------- engine adapter

class LeanEngine:
    """Thin adapter over ``djai.lean`` (heavy imports happen lazily, in the worker)."""

    before_local = None     # the job's check, for when MVSEP refuses a song

    def __init__(self, revise_rounds: int = 0):
        self.revise_rounds = max(0, int(revise_rounds))

    def probe(self, path: Path) -> float:
        import subprocess
        out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration,format_name",
                              "-of", "json", str(path)], capture_output=True, text=True, timeout=60)
        try:
            fmt = json.loads(out.stdout)["format"]
            # ffmpeg trusts the content, not the name: a playlist behind an ID3 header must go no further
            if not set(fmt["format_name"].split(",")) & AUDIO_FORMATS:
                raise ValueError
            return float(fmt["duration"])
        except (KeyError, ValueError):
            raise ValueError("not a readable audio file") from None

    def separate(self, source: Path, track_dir: Path, duration_s: float, *,
                 log: Callable[[str], None], progress: Callable[[float], None]) -> dict:
        fn = stems.backend()
        extra = {"before_local": self.before_local} if fn is stems._mvsep and self.before_local else {}
        return fn(source, track_dir, duration_s, log=log, progress=progress, **extra)

    def stems_seconds(self, audio_s: float, falling_back: bool = False) -> float | None:
        return stems.seconds_needed(audio_s, falling_back)

    def verify_mix(self, mix: Path, duration_s: float | None) -> None:
        """Raises ``ValueError`` unless ffprobe reads the delivery file at the length the render reports. The
        songs are deleted on this answer. ``render`` has already decoded the whole file for its true peak."""
        got = self.probe(mix)
        if duration_s is not None and abs(got - float(duration_s)) > max(2.0, 0.01 * float(duration_s)):
            raise ValueError(f"the mix plays {got:.1f} s, not the {float(duration_s):.1f} s rendered")

    def analyze(self, source: Path, track_dir: Path, mvsep_dir: Path | None) -> dict:
        from djai.lean.analyze import analyze
        return analyze(source, track_dir, mvsep_dir=mvsep_dir)

    def upgrade(self, source: Path, track_dir: Path) -> dict:
        """``upgrade tracks/NN --promote`` (DJAI-062: tempo curve, voted beat 1): v2 becomes
        the canonical ``analysis.json``, which is returned."""
        from djai.lean.upgrade import promote_v2, upgrade_analysis
        promote_v2(track_dir, upgrade_analysis(track_dir, mix_path=source))
        return json.loads((track_dir / "analysis.json").read_text())

    def structure(self, track_dir: Path) -> dict:
        """``structure tracks/NN`` (DJAI-070/077/078: LRCLIB lyrics when found, else ASR
        only). A record the DJ edit cannot plan (no chorus,
        corrupt file) is removed so that the render uses ``djedit.derive_structure``."""
        from djai.lean import cli, djedit
        from djai.lean.structure import run_track
        path = track_dir / "structure.json"
        try:
            if not path.exists():
                run_track(track_dir)
            rec = json.loads((track_dir / "analysis.json").read_text())
            words = djedit.load_words(track_dir, rec)
            st = djedit.load_structure(track_dir, rec, words)
            djedit.plan_edit(st, rec, cli.grid_of(rec), words=words)
        except Exception:
            path.unlink(missing_ok=True)
            raise
        return st

    def music(self, track_dir: Path) -> Path:
        from djai.lean.music import ensure_analysis
        return ensure_analysis(track_dir)

    def profile(self, song_id: str, work_root: Path) -> dict:
        from djai.lean import setplan
        return setplan.song_profile(song_id, work_root)

    def played_minutes(self, record: dict, work_dir: Path | None = None) -> float:
        """Minutes a song occupies in a DJ mix in the DJ-edit format (DJAI-069:
        intro + chorus copy + verse 1 .. mix-out chorus, ``cli.played_minutes(style="djedit")``).
        Falls back to the chorus-2 formula when the edit cannot be planned."""
        from djai.lean.cli import played_minutes
        try:
            return played_minutes(record, style="djedit", work_dir=work_dir)
        except Exception:                 # noqa: BLE001 - an estimate must not fail the job
            return played_minutes(record)

    def render(self, songs: list[Path], work: Path, out: Path) -> dict:
        """"DJ mix" preset: every song in the DJ-edit format (DJAI-069, ``style="djedit"``), with
        ``revise_rounds`` self-review rounds. ``revise_render`` keeps a round only if it scores
        higher, so a worse round is never the output; the report on disk is the delivered round's."""
        from djai.lean import cli
        cli.MVSEP_ROOT = None        # analyses exist already; build_deck only reads them
        args = argparse.Namespace(songs=songs, work=work, out=out, overlap=8, style="djedit", ceiling=-3.0,
                                  mvsep_root=None, revise=self.revise_rounds)
        if not self.revise_rounds:
            return cli.render_songs(args)
        from djai.lean.revise_loop import revise_render
        revise_render(args)
        return json.loads((Path(out) / "mix_report.json").read_text())

    def critique(self, out: Path, work_dirs: list[Path]) -> dict:
        """The engine's ears (``djai.lean.ears.critique``) on the rendered mix; writes
        ``out/critique.json`` + ``critique.md``."""
        cj, log, mp3 = Path(out) / "critique.json", Path(out) / "revise_log.json", Path(out) / "mix.mp3"
        if cj.is_file() and log.is_file() and mp3.is_file() and cj.stat().st_mtime >= mp3.stat().st_mtime:
            try:      # the revise loop already judged this very render (its best round)
                return json.loads(cj.read_text())
            except ValueError:
                pass
        from djai.lean.ears import critique
        return critique(out, work_dirs=[str(w) for w in work_dirs])

    def lyric_video(self, out: Path, tracks: Path, *, mode: str, image: Path | None, titles: dict[str, str],
                    progress: Callable[[float], None], should_stop: Callable[[], bool]) -> dict:
        """The lyric video of the finished mix; returns its counts-only report (no lyric text)."""
        from djai.lean.lyric_video import make_lyric_video
        return make_lyric_video(out, tracks, mode=mode, image=image, titles=titles, output=out / VIDEO_FILE,
                                progress=progress, should_stop=should_stop)

    def render_full_songs(self, songs: list[Path], work: Path, out: Path, *,
                          revise: int | None = None) -> dict:
        """"Full songs" preset (``fullsongs``): whole songs, the first from its own start,
        the last to its own end, joined through own (clean) or generated intros/outros,
        with an ending fader ride; ``revise`` self-review rounds (default
        ``revise_rounds``) through ``revise_loop.revise_render``."""
        from .fullsongs import render_full_songs
        n = self.revise_rounds if revise is None else int(revise)
        return render_full_songs(songs, work, out, revise=max(0, n))


# ---------------------------------------------------------------- "Full songs" decks
# (rules and the revise-loop hook live in ``fullsongs``; re-exported for callers/tests)
from .fullsongs import (_PATCH_LOCK, _patched, full_song_deck,  # noqa: E402,F401
                        song_end_cut_bar)


def _plan_order(profiles, **kw):
    from djai.lean import setplan
    return setplan.plan_order(profiles, **kw)


def _bpm_ok(a: dict, b: dict) -> bool:
    from djai.lean.setplan import bpm_feasible
    return bpm_feasible(float(a["bpm"]), float(b["bpm"]))


def opener_hook(profiles: list[dict]) -> str | None:
    """The ``start_high`` hook: the second most energetic song opens (the most
    energetic one stays for the peak). None for fewer than three songs."""
    if len(profiles) < 3:
        return None
    return sorted(profiles, key=lambda p: (-float(p["energy"]), p["id"]))[1]["id"]


def plan_shape(profiles: list[dict], *, shape: str, start: str | None, end: str | None,
               open_high: bool = False, plan_order=_plan_order) -> dict:
    """``setplan.plan_order`` for the client's shape. ``open_high`` ("start high, end
    calm", no single setplan shape): a high-energy opener -- the requested first song,
    else ``opener_hook`` -- followed by the other songs planned as ``shape`` (low_end),
    the first of them within the 10 BPM limit of the opener."""
    profs = list(profiles)
    hook = (start or opener_hook(profs)) if open_high and shape != "as_given" else None
    if hook is None or hook == end or len(profs) < 3:
        return plan_order(profs, energy_shape=shape, start=start, end=end)
    by_id = {p["id"]: p for p in profs}
    rest = [p for p in profs if p["id"] != hook]
    res = plan_order(rest, energy_shape=shape, start=None, end=end)
    if not res["order"] or not _bpm_ok(by_id[hook], by_id[res["order"][0]]):
        res = None
        near = sorted((p for p in rest if p["id"] != end and _bpm_ok(by_id[hook], p)),
                      key=lambda p: (float(p["energy"]), p["id"]))
        for p in near[:3]:            # the calmest songs that can follow the opener
            r = plan_order(rest, energy_shape=shape, start=p["id"], end=end)
            if r["order"] and r["order"][0] == p["id"]:
                res = r
                break
    if res is None:                   # no clean split: plan everything with the opener fixed
        out = dict(plan_order(profs, energy_shape=shape, start=hook, end=end))
        out["opener"] = {"id": hook, "requested": hook == start, "policy": "fixed start"}
        return out
    out = dict(res)
    out["order"] = [hook] + list(res["order"])
    out["titles"] = [by_id[i].get("title") for i in out["order"]]
    out["start"] = hook
    out["opener"] = {"id": hook, "requested": hook == start,
                     "policy": "requested first song" if hook == start else
                     "second most energetic song opens (start_high hook)",
                     "metrics_scope": f"metrics/transitions cover the {shape} part after the opener"}
    unplaced = [u for u in res.get("unplaced") or [] if u["id"] != hook]
    out["unplaced"] = unplaced
    return out


def tempo_cut_notes(report: dict, by_id: dict) -> list[str]:
    """Plain-language client notes for the render's tempo cuts (``mix_report.tempo_cuts``):
    songs too far apart in tempo to blend, joined by an echo-out and a clean drop."""
    from ..mix.report import CLIENT_WORDS
    out = []
    for c in report.get("tempo_cuts") or []:
        a = (by_id.get(c["from"]) or {}).get("title", c["from"])
        b = (by_id.get(c["to"]) or {}).get("title", c["to"])
        when = f" at {fmt_time(float(c['cut_s']))}" if c.get("cut_s") is not None else ""
        if c.get("technique", "tempo_cut") != "tempo_cut":     # the transition chooser's pick, not a forced cut
            out.append(f"\"{a}\" hands over to \"{b}\"{when}: {CLIENT_WORDS.get(c['technique'], c['technique'])}.")
            continue
        bpm = (f" ({c['exit_bpm']:.0f} -> {c['entry_bpm']:.0f} BPM)"
               if c.get("exit_bpm") and c.get("entry_bpm") else "")
        out.append(f"\"{a}\" and \"{b}\" are too far apart in tempo to blend{bpm}, so{when} the first "
                   "song echoes out and the next one drops in cleanly on the beat: a tempo change, "
                   "the way DJs switch tempo.")
    return out


def _even_pick(order: list[str], played: dict[str, float], minutes: float) -> list[str]:
    """Fewest songs, spread evenly over the planned order (first and last kept),
    whose played minutes reach ``minutes``: a shortened set keeps the whole energy
    curve (calm start, peak, calm ending) instead of only its first part."""
    n = len(order)
    for k in range(2, n + 1):
        idx = sorted({round(i * (n - 1) / (k - 1)) for i in range(k)})
        pick = [order[i] for i in idx]
        if sum(played[s] for s in pick) >= minutes:
            return pick
    return list(order)


def plan_set(profiles: list[dict], played: dict[str, float], *, shape: str, start: str | None,
             end: str | None, minutes: float | None, open_high: bool = False,
             plan_order=_plan_order) -> dict:
    """``cli.run_set`` planning step as a function: order by setplan for the client's
    shape, then, when ``minutes`` needs fewer songs, keep a subset spread evenly over
    the planned order (fixed first/last songs kept) and re-plan it, so the shortened
    set still has the requested energy curve. 'as_given' (and a subset the 10 BPM
    rule cannot chain) takes songs in planned order instead, keeping a requested
    last song.

    Returns ``{"order", "plan", "dropped", "estimated_minutes"}``."""
    profs = list(profiles)
    if shape == "as_given":          # setplan keeps input order; honour fixed songs by moving them
        if start:
            profs.sort(key=lambda p: p["id"] != start)
        if end:
            profs.sort(key=lambda p: p["id"] == end)

    def run(ps, s, e):
        ids = {p["id"] for p in ps}
        return plan_shape(ps, shape=shape, start=s if s in ids else None, end=e if e in ids else None,
                          open_high=open_high, plan_order=plan_order)
    res = run(profs, start, end)
    order = list(res["order"])
    dropped = []
    if minutes and sum(played[s] for s in order) > minutes:
        chosen = None
        if shape != "as_given":
            pick = _even_pick(order, played, minutes)
            if len(pick) < len(order):
                res2 = run([p for p in profs if p["id"] in set(pick)], start, end)
                if len(res2["order"]) == len(pick):
                    res, chosen = res2, list(res2["order"])
        if chosen is None:
            chosen, total = [], 0.0
            for sid in order:
                chosen.append(sid)
                total += played[sid]
                if total >= minutes:
                    break
            if end and end in order and end not in chosen and len(chosen) >= 2:
                # keep the requested closer: replan the shortened set with it fixed last
                sub = [p for p in profs if p["id"] in set(chosen[:-1]) | {end}]
                res2 = run(sub, start, end)
                if len(res2["order"]) >= 2:
                    res, chosen = res2, list(res2["order"])
            elif len(chosen) < len(order):
                res = dict(res, order=chosen)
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


# ---------------------------------------------------------------- quality (ears) summary

# what each critic listens for, in words a client understands
QUALITY_TOPICS = {
    "beats": "the beats of two songs drift slightly apart during a blend",
    "phrase": "a cut lands a little off the beat or clips a word",
    "clash": "two songs' vocals or basslines overlap for a moment",
    "levels": "the volume changes noticeably between songs",
    "fx": "a transition effect is louder or quieter than ideal",
    "intro": "an intro does not sound fully clean",
    "transition": "a transition does not flow musically from one song to the next",
    "learned": "the overall sound could be cleaner",
}
QUALITY_METHOD = ("Checked automatically by our listening software; the rating is an estimate, "
                  "not a human listening test.")
TOP_FINDINGS = 5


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


def review_from_critique(rep: dict, now: float) -> dict:
    """Internal record of one ``ears.critique`` report (kept in job.json, not served),
    without the notes that quote lyrics (those stay in ``work/critic``)."""
    fd = [{**f, "note": f.get("title")} if f.get("critic") in LYRIC_CRITICS else f
          for f in rep.get("findings") or []]
    keys = ("critic", "code", "time_s", "timestamp", "severity", "title", "note")
    failed = sorted(k for k in (rep.get("errors") or {}) if not k.endswith("_trace"))
    return {"status": "incomplete" if failed else "checked", "checked_at": now,          # a crashed critic heard nothing
            "score": rep.get("score"), "verdict": rep.get("verdict"), "score_limits": rep.get("score_limits"),
            "blocking": int(rep.get("blocking") or 0),
            "worst_severity": rep.get("worst_severity"), "counts": rep.get("counts") or {},
            "findings_total": len(fd), "top_findings": [{k: f.get(k) for k in keys} for f in fd[:TOP_FINDINGS]],
            "critic_errors": failed,
            "elapsed_s": rep.get("elapsed_s")}


def _rating_label(score: float) -> str:
    return ("Excellent" if score >= 9 else "Very good" if score >= 8 else "Good" if score >= 6
            else "Fair" if score >= 4 else "Below our usual standard")


def quality_summary(review: dict | None, settings: Settings | None = None) -> dict:
    """Client-facing quality summary of ``job["review"]``: no critic names, codes,
    severities or verdict words."""
    review = review or {}
    st = review.get("status")
    res = review.get("resolution") or {}
    if review.get("held") and not res:
        why = ("Our automatic listening check flagged parts of this mix" if st == "checked"
               else "Our automatic listening check could not finish on this mix")
        return {"status": "in_review", "headline": "Quality review",
                "summary": f"{why}, so a member of our team is reviewing it before it is delivered. "
                           "This page updates when it is ready.", "notes": []}
    if res.get("approved"):
        return {"status": "approved", "headline": "Checked by our team",
                "summary": "A member of our team listened to this mix and approved it.", "notes": [],
                "method": "Human review after an automatic listening check."}
    if st != "checked":
        return {"status": "not_checked", "headline": "Not checked",
                "summary": "This mix was not checked by our automatic listening software.", "notes": []}
    score = float(review.get("score") or 0.0)
    verdict = review.get("verdict")
    notes, seen = [], set()
    if verdict != "pass":
        for f in review.get("top_findings") or []:
            topic = QUALITY_TOPICS.get(f.get("critic"))
            if not topic or f.get("critic") in seen:
                continue
            seen.add(f.get("critic"))
            when = f"Around {fmt_time(f['time_s'])}" if f.get("time_s") is not None else "Across the mix"
            notes.append(f"{when}: {topic}.")
            if len(notes) == 3:
                break
    summary = {"pass": "Our automatic listening check found no noticeable problems in the blends.",
               "revise": "Our automatic listening check found moments in this mix that a careful "
                         "listener may hear."}.get(
        verdict, "Our automatic listening check rated this mix below our usual standard.")
    return {"status": "checked", "headline": _rating_label(score), "rating": round(score, 1), "out_of": 10,
            "summary": summary, "notes": notes, "method": QUALITY_METHOD}


# ---------------------------------------------------------------- what the customer sees
# Owner, 5 Nov 2026: the process stays private. State and overall percent only; the detail is for admins.
# Stage shares are the time a real job spends in each (5 Nov e2e, DJ mix and full songs averaged).
STAGE_SHARE = {"upload": 0.01, "stems": 0.20, "analysis": 0.57, "planning": 0.01, "rendering": 0.21}
VIDEO_SHARE = 0.25         # of a job that asked for a lyric video: the other stages shrink to make room


def job_stages(job: dict) -> tuple:
    """A lyric video is one more stage, only on the jobs that asked for it."""
    return (*STAGES, "video") if (job.get("lyric_video") or {}).get("requested") else STAGES
MACHINERY = re.compile(r"stem|model|critic|render|analy[sz]|demucs|whisper|mvsep|separat|profil|plann|\w*(?:Error|"
                       r"Exception|Timeout)\b|traceback|\.py\b|\.mp3\b", re.I)
GENERIC_FAILURE = "Something went wrong on our side. Your invoice is void and you owe nothing."
HELD = ("Our automatic check flagged parts of this mix, so a member of our team is listening before it goes "
        "further. They hear it only to judge its quality.")


def customer_state(job: dict) -> str:
    status = job.get("status")
    if status in ("done", "failed", "review"):
        return {"done": "ready", "failed": "failed", "review": "held"}[status]
    return "uploading" if status == "queued" or job.get("stage") == "upload" else "composing"


def left_out_notes(songs: list[dict]) -> list[str]:
    """Songs a customer should know about, without how the engine came to leave them out."""
    def why(s):
        err = str(s.get("error") or "")
        if err.startswith(("longer than", "shorter than")):
            return err
        return "the file could not be read" if err.startswith("could not read") else "it could not be used"
    return [f"\"{s['title']}\" is not in the mix: {why(s)}." for s in songs if s.get("status") in ("refused", "unplaced")]


def public_tracks(job: dict) -> list[dict]:
    """One line per track, from analysis on: nulls until planning has the key and energy."""
    def energy(v):
        return None if v is None else round(min(1.0, max(0.0, float(v))), 2)
    return [{"title": s.get("title"), "bpm": s.get("bpm"), "camelot": s.get("key"), "key": s.get("key_name"),
             "energy": energy(s.get("energy"))}
            for s in job.get("songs") or [] if s.get("bpm") and s.get("status") not in ("refused", "unplaced")]


def public_job(job: dict) -> dict:
    """The customer's view of ``JobManager.get``: nothing about how the mix is made."""
    state = customer_state(job)
    expired = bool(job.get("expired"))
    out = {"id": job["id"], "state": state, "percent": 100 if state == "ready" else 0, "tracks": [], "notes": [],
           "message": None, "created_at": job.get("created_at"), "expires_at": job.get("expires_at"),
           "expired": expired, "retention_hours": job.get("retention_hours"), "invoice": job.get("invoice"),
           "emailed": (job.get("delivery") or {}).get("state") == "sent", "withdrawn": bool(job.get("withdrawn_at")),
           "mix": None}
    if expired:
        return out
    if state != "ready":
        stages = job.get("stages") or {}
        with_video = "video" in job_stages(job)
        shares = {k: share * (1 - VIDEO_SHARE) for k, share in STAGE_SHARE.items()} | {"video": VIDEO_SHARE} \
            if with_video else STAGE_SHARE
        out["percent"] = min(99, round(100 * sum(share * float((stages.get(k) or {}).get("progress") or 0)
                                                 for k, share in shares.items())))
    out["tracks"] = public_tracks(job)
    result = job.get("result") or {}
    notes = [result["length_note"]] if result.get("length_note") else []
    out["notes"] = notes + (result.get("transition_notes") or left_out_notes(job.get("songs") or []))
    if state == "failed":
        error = str(job.get("error") or "")
        out["message"] = GENERIC_FAILURE if not error or MACHINERY.search(error) else error
    elif state == "held":
        out["message"] = HELD
    elif state == "ready":
        out["mix"] = {"duration": result.get("duration"), "duration_s": result.get("duration_s"),
                      "url": result.get("download_url")}
        video = job.get("lyric_video") or {}
        if video.get("status") == "ready":
            out["video"] = {"url": f"/api/jobs/{job['id']}/{VIDEO_FILE}"}
        elif video.get("status") == "failed":
            out["notes"] = [*out["notes"], "The lyric video could not be made this time. Your mix is ready."]
    return out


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


class JobStopped(BaseException):
    """``job["stop"]`` was set (withdrawn, or too old): leaves the engine's own ``except Exception``."""


class JobManager:
    def __init__(self, settings: Settings | None = None, engine=None, clock: Callable[[], float] | None = None):
        self.settings = settings or Settings()
        self.engine = engine or LeanEngine(self.settings.revise_rounds)
        self.clock = clock or time.time
        self.data = Path(self.settings.data_dir).absolute()
        self.jobs_dir = self.data / "jobs"
        self.invoices = InvoiceStore(self.data / "invoices", clock=lambda: self.clock())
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

    # ---------------------------------------------------------- lifecycle
    def _own_data_dir(self) -> None:
        """No two workers on one job: a second process on this folder stops here. The OS frees the lock when
        the owner dies, however it dies.
        ponytail: one machine; per-job claims if several machines ever share a volume."""
        f = open(self.data / "worker.lock", "a+")
        try:
            if os.name == "nt":
                import msvcrt
                f.seek(1 << 30)          # a locked byte past the end: the file itself stays readable
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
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
        """Delete the audio of finished jobs past their expiry (also run periodically)."""
        return retention.cleanup_expired(self, now)

    def stop(self, timeout: float = 5.0) -> None:
        if self._cleanup is not None:
            self._cleanup.stop(timeout)
        self._queue.put(None)
        if self._thread:
            self._thread.join(timeout)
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
               lyric_video: dict | None = None) -> dict:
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
        if lyric_video:
            job["lyric_video"] = {"requested": True, "status": "requested", **lyric_video}
            job["stages"]["video"] = {"state": "pending", "progress": 0.0, "detail": ""}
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
                              f"US${inv['total_amount']}, {inv['status_note']}")
        with self._lock:
            self._jobs[job_id] = job
            self._save(job)
            self._pending.append(job_id)
        self._queue.put(job_id)
        event("job_queued", job=job_id, preset=preset, songs=len(songs), minutes=job["minutes_requested"])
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
            out.pop("review", None)                  # internal critic record, never served
            (out.get("delivery") or {}).pop("token_sha256", None)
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
            names = job_stages(out)
            stages = {s: {**blank, **((out.get("stages") or {}).get(s) or {})} for s in names}
            out["stages"] = stages
            out["stage_list"] = [{"name": s, "label": STAGE_LABELS[s], **stages[s]} for s in names]
            out["progress"] = round(sum(float(stages[s]["progress"] or 0) for s in names) / len(names), 4)
            return out

    def job_for_token(self, token: str) -> dict | None:
        """The job a download link belongs to, as ``get`` shows it."""
        h = mail.token_hash(token)
        with self._lock:
            for job in self._jobs.values():
                known = (job.get("delivery") or {}).get("token_sha256", "")
                if known and hmac.compare_digest(known, h):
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

    def video_path(self, job_id: str) -> Path | None:
        """The lyric video of a delivered mix: it goes with the mix, at the same moment."""
        if self.mix_path(job_id) is None:
            return None
        p = self.job_dir(job_id) / "out" / VIDEO_FILE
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
                self._run(job)
            finally:                      # a failed revise round leaves reports too
                self._park_lyric_text(job)
            if job.get("stop"):
                raise JobStopped
            if (job.get("review") or {}).get("held"):
                with self._lock:               # not delivered; the invoice keeps the quote
                    job["status"] = "review"
                    job["review_requested_at"] = self.clock()
                    self._log(job, "held for an internal quality review before delivery")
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

    def stop_job(self, job: dict, message: str, reason: str) -> None:
        """Fail a job now, or at its next step when the worker is on it."""
        with self._lock:
            if job.get("status") == "running":
                job["stop"] = {"message": message, "reason": reason}
                self._save(job)
            else:
                self._fail(job, message, reason)

    def withdraw(self, job_id: str) -> dict:
        """Terms 10.10: until delivery the customer can withdraw, and owes nothing."""
        with self._lock:
            job = self._jobs[job_id]
            if job.get("status") == "done":
                raise ValueError("This mix has been delivered, so it can no longer be withdrawn.")
            if job.get("status") != "failed":
                job["withdrawn_at"] = self.clock()
                self.stop_job(job, WITHDRAWN, "withdrawn by the customer")
            elif not job.get("withdrawn_at"):
                raise ValueError("This mix has already stopped, and nothing is owed for it.")
        event("job_withdrawn", job=job_id)
        return self.get(job_id)

    def set_hold(self, job_id: str, hold: bool, note: str = "") -> dict | None:
        with self._lock:
            job = self._jobs[job_id]
            if hold:
                job["legal_hold"] = {"at": self.clock(), "note": note}
            else:
                job.pop("legal_hold", None)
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
        with self._lock:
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
        mail.attempt(self, job)

    # ---------------------------------------------------------- quality gate
    def _check_quality(self, job: dict, out: Path, tracks: Path) -> dict:
        """Run the engine's ears on the render; decide whether the mix is held."""
        now = self.clock()
        if not self.settings.quality_check:
            return {"status": "skipped", "checked_at": now, "held": False,
                    "reason": "quality check turned off (DJAI_QUALITY_CHECK=0)"}
        fn = getattr(self.engine, "critique", None)
        rep, err = None, None
        if not callable(fn):
            err = "this engine has no critic"
        else:
            try:
                rep = self._step(job, "critic", fn, out, [tracks])
            except Exception as exc:          # reported, never silent
                err = type(exc).__name__      # the type only: job.json outlives the audio
        if rep is None:
            review = {"status": "error", "checked_at": now, "error": err}
            self._log(job, f"quality check could not run ({err})")
            hold = self.settings.hold_unchecked
        else:
            review = review_from_critique(rep, now)
            self._log(job, f"quality check: {review['score']}/10 ({review['verdict']}), "
                           f"{review['findings_total']} note(s)")
            # ENGINE-PLAN: a blocking finding holds the mix whatever the score; the engine renders once, so it is never re-rendered
            bad = review["verdict"] == "reject" or review["blocking"] > 0
            hold = (bad and self.settings.hold_rejected) or (review["status"] == "incomplete" and self.settings.hold_unchecked)
        review["held"] = bool(hold)
        if hold:
            review["hold_reason"] = ("quality check could not run" if rep is None or review["status"] == "incomplete"
                                     else "critic verdict reject" if review["verdict"] == "reject" else "critic blocking finding")
        return review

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
            self._log(job, f"invoice could not be finalized ({type(exc).__name__}: {exc}); it keeps the quote")
            return
        if inv and inv.get("billing") == "final":
            with self._lock:
                job["invoice"] = public_summary(inv)
            self._log(job, f"invoice {inv['number']} finalized for {inv['delivered']['length']} delivered: "
                           f"US${inv['total_amount']} (quoted US${inv['quoted_total']}), {inv['status_note']}")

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
    def _refine_analysis(self, job: dict, s: dict, source: Path, cdir: Path, rec: dict,
                         fallbacks: list[dict]) -> tuple[dict, dict | None]:
        """Upgrade + structure of one song -> (record, structure or None). A failure keeps
        what the song had and is noted; only the error type is kept, as an engine message
        could quote lyrics."""
        def attempt(step, *args):
            fn = getattr(self.engine, step, None)
            if not callable(fn):
                return None
            try:
                return self._step(job, step, fn, *args, song=s["id"])
            except Exception as exc:          # noqa: BLE001 - must not fail the job
                fallbacks.append({"id": s["id"], "title": s["title"], "step": step,
                                  "error": type(exc).__name__})
                self._log(job, f"“{s['title']}”: {step} failed ({type(exc).__name__}); "
                               "using the basic analysis for it")
                return None
        rec = attempt("upgrade", source, cdir) or rec
        st = attempt("structure", cdir)
        if job.get("preset") != "full":     # the chooser's hook, chords and key: without them its moves that need them don't play
            attempt("music", cdir)
        return rec, st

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
        if not self.disk_ok(songs=len(songs), minutes=float(job.get("minutes_requested") or 0)):
            raise JobError("The server is short of disk space, so this mix could not be made. Nothing is owed "
                           "for it. Please try again later.")
        ok = lambda: [s for s in songs if s["status"] != "refused"]       # noqa: E731

        def refuse(s, why):
            s["status"], s["error"] = "refused", why
            self._log(job, f"skipping “{s['title']}”: {why}")

        def source(s):
            return songs_dir / f"{s['id']}{s['ext']}"

        # ---- upload: duration check, the job's working copies
        n = len(songs)
        for i, s in enumerate(songs):
            upload = jd / "uploads" / s["stored"]
            if s["status"] == "refused":      # a resumed job keeps what it found
                continue
            try:
                duration = float(self._step(job, "probe", eng.probe, upload, song=s["id"]))
            except Exception as exc:          # the type only, unless it is the engine's plain verdict
                refuse(s, f"could not read the audio ({exc if isinstance(exc, ValueError) else type(exc).__name__})")
                continue
            s["duration_s"] = round(duration, 2)
            if duration > self.settings.max_song_minutes * 60:
                refuse(s, f"longer than {self.settings.max_song_minutes:g} minutes")
                continue
            if duration < 45:
                refuse(s, "shorter than 45 seconds")
                continue
            _link_or_copy(upload, source(s))
            (tracks / s["id"]).mkdir(exist_ok=True)
            self._stage(job, "upload", progress=(i + 1) / n)
        self._need(ok(), "after checking the files")
        self._log(job, f"{len(ok())} song(s) ready")
        self._refuse_if_too_slow(job, ok())

        # ---- stems
        self._stage(job, "stems", state="running", progress=0.0)
        eng.before_local = lambda: self._refuse_if_too_slow(job, ok(), falling_back=True)
        todo = ok()
        for i, s in enumerate(todo):
            base = i / len(todo)
            if s.get("stems"):                # a resumed job: this song's stems are finished
                continue
            self._stage(job, "stems", detail=f"song {i + 1} of {len(todo)}: {s['title']}")
            try:
                r = self._step(job, "stems", lambda b=base: eng.separate(
                    source(s), tracks / s["id"], s["duration_s"], log=lambda m: self._log(job, m),
                    progress=lambda f: self._stage(job, "stems", progress=b + f / len(todo))), song=s["id"])
                s["stems"] = r["stems"]
                s["_mvsep_dir"] = str(r["mvsep_dir"]) if r.get("mvsep_dir") else None
            except JobError:
                raise
            except (ModelError, MemoryError) as exc:      # ours, on every song: the words are for admins (MACHINERY)
                raise JobError(f"Stem models unavailable, no fault of the songs: {type(exc).__name__}: {exc}") from exc
            except Exception as exc:
                refuse(s, f"its audio could not be processed; the file may be damaged ({type(exc).__name__})")
                continue
            self._stage(job, "stems", progress=(i + 1) / len(todo))
        self._need(ok(), "after stem separation")
        self._stage(job, "stems", state="done", progress=1.0, detail="")

        # ---- analysis
        self._stage(job, "analysis", state="running", progress=0.0)
        recs = {}
        fallbacks: list[dict] = []
        todo = ok()
        for i, s in enumerate(todo):
            cdir = tracks / s["id"]
            if s.get("analysed"):             # a resumed job: this song is finished
                recs[s["id"]] = json.loads((cdir / "analysis.json").read_text())
                continue
            self._stage(job, "analysis", detail=f"song {i + 1} of {len(todo)}: {s['title']}")
            try:
                mdir = s.get("_mvsep_dir")
                rec = self._step(job, "analysis", eng.analyze, source(s), cdir, Path(mdir) if mdir else None, song=s["id"])
                s.pop("_mvsep_dir", None)
            except Exception as exc:          # the type only: job.json outlives the audio
                refuse(s, f"analysis failed ({type(exc).__name__})")
                continue
            self._stage(job, "analysis", progress=(i + 0.5) / len(todo),
                        detail=f"song {i + 1} of {len(todo)}: {s['title']} (sections)")
            rec, st = self._refine_analysis(job, s, source(s), cdir, rec, fallbacks)
            recs[s["id"]] = rec
            occ = (rec.get("chorus") or {}).get("occurrences") or []
            s["bpm"] = round(float(rec.get("grid", {}).get("bpm", 0.0)), 1) or None
            s["choruses"] = len((st or {}).get("choruses") or occ)     # the DJ edit plays structure.json
            s["status"], s["analysed"] = "analysed", True
            if not s["choruses"] and not full:   # Full songs play to their end: no chorus needed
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
                prof = dict(self._step(job, "profile", eng.profile, s["id"], jd / "work", song=s["id"]))
            except Exception as exc:
                refuse(s, f"key/energy profile failed ({type(exc).__name__})")
                continue
            prof["id"], prof["title"] = s["id"], s["title"]   # the display title, not the file's
            s["key"], s["key_name"], s["energy"] = prof.get("camelot"), prof.get("key"), prof.get("energy")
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
            # DJ-edit lengths (DJAI-069): intro + chorus copy + verse 1 .. mix-out chorus
            played = {sid: float(eng.played_minutes(recs[sid], work_dir=tracks / sid)) for sid in ids}
        if minutes:
            est = pricing.estimate_songs(job.get("preset", "dj"), minutes, len(ids), list(played.values()))
            job["estimate_after_analysis"] = est
            if not est["enough"]:
                self._log(job, f"the usable songs cover ≈{est['covered_minutes']:.0f} of {minutes:g} min: "
                               f"upload ≈{est['more']} more songs for the full length")
        planned = plan_set(profiles, played, shape=req.get("shape", "build"), start=start, end=end,
                           minutes=minutes, open_high=bool(req.get("open_high")))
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
                                                  "requested": {"shape": req.get("shape"),
                                                                "open_high": bool(req.get("open_high")),
                                                                "start": start, "end": end,
                                                                "minutes": minutes}})
        self._log(job, "order: " + " → ".join(by_id[s]["title"] for s in order))
        self._stage(job, "planning", state="done", progress=1.0,
                    detail=f"{len(order)} songs, ≈{planned['estimated_minutes']:.0f} min")

        # ---- rendering (drop a song the renderer refuses and try again, at most 3 times)
        self._stage(job, "rendering", state="running", progress=0.02, detail="preparing intros")
        report = None
        for attempt in range(4):
            paths = [source(by_id[sid]) for sid in order]
            try:
                report = self._step(job, "render", eng.render_full_songs if full else eng.render, paths, tracks, out)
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
        self._verify_mix(job, out / "mix.mp3", report.get("duration_s"))
        for sid in order:
            by_id[sid]["status"] = "in_mix"
        prof_by = {p["id"]: p for p in profiles}
        result = build_tracklist(report, order, by_id, prof_by)
        result.update(download_url=f"/api/jobs/{job['id']}/mix.mp3",
                      minutes_requested=minutes, order=order, preset=job.get("preset", "dj"),
                      clean=(job.get("clean") or {}).get("status", "not requested"),
                      shape=req.get("shape"), shape_text=req.get("shape_text"), start=start, end=end,
                      skipped=[{"id": s["id"], "title": s["title"], "reason": s.get("error")}
                               for s in songs if s["status"] in ("refused", "unplaced", "not_used")],
                      master=report.get("master"), analysis_fallbacks=fallbacks)
        # DJAI-064: tell the client about every tempo cut (and any song left out), in words
        result["transitions_summary"] = [
            {"from": t["from"], "to": t["to"], "type": t.get("transition", "blend")}
            for t in report.get("transitions") or []]
        notes = tempo_cut_notes(report, by_id)
        notes += left_out_notes(songs)
        result["transition_notes"] = notes
        if minutes and result["duration_s"] < minutes * 60 * 0.85:
            per = (sum(played[s] for s in order) / len(order)) if order else None
            more = math.ceil((minutes - result["duration_s"] / 60) / per) if per else None
            result["length_note"] = (f"The mix is {result['duration']} long, shorter than the requested "
                                     f"{minutes:g} minutes: every usable song is in it. Upload "
                                     + (f"≈{more} more songs" if more else "more songs") + " for a longer mix.")
            result["note"] = result["length_note"]
        if result.get("transition_notes"):
            result["note"] = " ".join(x for x in [result.get("note")] + result["transition_notes"] if x)
        if (out / "revise_log.json").is_file():          # for the owner; the customer view leaves it out
            rlog = json.loads((out / "revise_log.json").read_text(encoding="utf-8"))
            result["revise"] = {"best_round": rlog.get("best_round"), "scores": [r["score"] for r in rlog["rounds"]]}
        # ---- quality check (the engine's ears), which reads the render's scratch: it goes with the songs
        self._stage(job, "rendering", progress=0.92, detail="checking the mix")
        review = self._check_quality(job, out, tracks)
        with self._lock:
            job["result"] = result
            job["review"] = review
            job["quality"] = quality_summary(review, self.settings)
        self._stage(job, "rendering", state="done", progress=1.0, detail=result["duration"])
        self._log(job, f"mix ready: {result['duration']}, {len(order)} songs")
        self._make_video(job, out, tracks, by_id)

    def _make_video(self, job: dict, out: Path, tracks: Path, by_id: dict) -> None:
        """Off unless asked for, and it never costs the customer the mix: a failure is noted and the mix still goes.
        The words stay in memory; only counts reach the job record, which outlives the audio."""
        video = job.get("lyric_video") or {}
        make = getattr(self.engine, "lyric_video", None)
        if not video.get("requested") or job.get("stop"):
            return
        if not callable(make):
            video["status"] = "failed"
            return
        self._stage(job, "video", state="running", progress=0.0)
        image = video.get("image")
        try:
            report = make(out, tracks, mode=video.get("source") or "reference",
                          image=self.job_dir(job["id"]) / image if image else None,
                          titles={sid: s["title"] for sid, s in by_id.items()},
                          progress=lambda f: self._stage(job, "video", progress=f),
                          should_stop=lambda: bool(job.get("stop")))
        except Exception as exc:          # noqa: BLE001 - the mix is done: this can't be allowed to fail it
            with self._lock:
                video["status"] = "failed"
            self._stage(job, "video", state="failed")
            self._log(job, f"lyric video failed ({type(exc).__name__})")
            event("video_failed", job=job["id"], error=type(exc).__name__)
            return
        with self._lock:
            video["status"] = "ready"
            video["report"] = json_safe(report)
        self._stage(job, "video", state="done", progress=1.0)
        self._log(job, f"lyric video ready: {report.get('words_on_screen')} words on screen")

    def _verify_mix(self, job: dict, mix: Path, duration_s: float | None) -> None:
        """The songs are deleted once this passes, and the mix is then the only copy of the work."""
        unreadable = "Rendering finished without a readable mix."
        if mix.stat().st_size == 0:
            raise JobError(unreadable)
        verify = getattr(self.engine, "verify_mix", None)
        if callable(verify):
            try:
                self._step(job, "verify mix", verify, mix, duration_s)
            except ValueError:
                raise JobError(unreadable) from None

    def _refuse_if_too_slow(self, job: dict, songs: list[dict], falling_back: bool = False) -> None:
        """A job that can't finish before the age limit stops now, not days from now."""
        estimate = getattr(self.engine, "stems_seconds", None)
        audio_s = sum(s["duration_s"] for s in songs if not s.get("stems"))
        need = None if not callable(estimate) else estimate(audio_s, True) if falling_back else estimate(audio_s)
        limit = self.settings.max_job_age_hours * 3600
        if need is not None and need > STEMS_SHARE_OF_AGE * (limit - (self.clock() - job["created_at"])):
            event("job_too_slow", job=job["id"], need_hours=round(need / 3600, 1))
            raise JobError(f"These songs would take about {need / 3600:.0f} hours on this server, and a job may take at "
                           f"most {limit / 3600:.0f}. Nothing is owed for it. Please send fewer or shorter songs.")

    def _need(self, items, when: str) -> None:
        if len(items) < self.settings.min_files:
            raise JobError(f"Fewer than {self.settings.min_files} usable songs {when}; a mix needs at least two.")
