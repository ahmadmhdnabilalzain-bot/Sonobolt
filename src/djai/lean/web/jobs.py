"""Background mix jobs for the web app: one worker thread, JSON-persisted state.

Layout under ``DATA_DIR`` (env ``DJAI_DATA``, default ``./djai-data``)::

    cache/<sha256>/            analysis work dir of one recording (shared by all jobs)
        source.<ext>           canonical copy of the upload
        meta.json              duration, first filename
        mvsep/<role>.mp3       provider stems (only when MVSEP was used)
        stems/ beats.json asr*.json analysis*.json profile.json  (engine cache)
        structure.json lyrics_ref.json     (sections; LRCLIB lyrics when found, deleted with the cache)
    jobs/<job id>/
        job.json               persisted state (status, stages, log, result)
        uploads/<safe name>    the client's original files, unchanged
        songs/<NN>.<ext>       symlink -> cache/<sha>/source.<ext>  (filesystem-safe ids)
        work/tracks/<NN>       symlink -> cache/<sha>                (layout setplan expects)
        work/critic/           critic reports (they quote lyrics, so they go with the audio)
        out/                   mix.mp3, mix_report.json, set_plan.json

Song ids are ``01``, ``02``, ... (upload order). ``setplan.song_profile`` only
accepts numeric ids and ``cli.render_songs`` keys work dirs by ``path.stem``, so
numeric stems satisfy both; display titles come from the original filenames.

Stages: upload -> stems -> analysis -> planning -> rendering. Only one job runs
at a time (the engine needs every CPU of a small box); others wait in a queue.

The analysis stage runs the CLI sequence (``cli analyze``, ``upgrade --promote``,
``structure``). When upgrade or structure fails the song keeps what it had (v1 grid,
``djedit.derive_structure``) and ``result["analysis_fallbacks"]`` says so.

DJ mixes use the DJ-edit song format (DJAI-069, ``cli.render_songs(style="djedit")``);
the song count for the requested length uses the DJ-edit lengths
(``cli.played_minutes(style="djedit")``). After rendering, the engine's ears
(``djai.lean.ears.critique``) review the mix: score/verdict/top findings are stored
internally as ``job["review"]`` (never served) and summarised for the client as
``job["quality"]``. A "reject" verdict (or a check that could not run) puts the job
in status ``review`` -- not delivered, invoice not finalized -- until
``JobManager.resolve_review`` approves (-> done) or declines (-> failed, invoice void);
see ``Settings.hold_rejected`` / ``hold_unchecked`` / ``quality_check``.

Orders (DJAI-064, DJAI-067): every job carries ``preset`` ("dj" | "full"), ``clean``
(DJ only, hidden while ``pricing.CLEAN_AVAILABLE`` is False), ``order`` (customer,
rights acceptance, quote, song-count estimate) and an invoice in ``DATA_DIR/invoices/``,
issued with the quote and finalized for the delivered mix length when the job is done. Finished jobs get ``expires_at``;
``retention.py`` deletes their audio after that.
"""
from __future__ import annotations

import argparse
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
LYRIC_CRITICS = ("phrase", "phrase_start")     # their notes quote sung words and lines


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
    # quality gate (ears critic) -- the app runs unattended, so a mix the critic rejects
    # (or that could not be checked) is held for an internal review instead of delivered
    quality_check: bool = field(default_factory=lambda: os.environ.get("DJAI_QUALITY_CHECK", "1") != "0")
    hold_rejected: bool = field(default_factory=lambda: os.environ.get("DJAI_HOLD_REJECTED", "1") != "0")
    hold_unchecked: bool = field(default_factory=lambda: os.environ.get("DJAI_HOLD_UNCHECKED", "1") != "0")
    admin_token: str = field(default_factory=lambda: os.environ.get("DJAI_ADMIN_TOKEN", ""))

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

    def upgrade(self, source: Path, cache_dir: Path) -> dict:
        """``upgrade tracks/NN --promote`` (DJAI-062: tempo curve, voted beat 1): v2 becomes
        the canonical ``analysis.json``, which is returned. Cheap on a cached song."""
        from djai.lean.upgrade import promote_v2, upgrade_analysis
        promote_v2(cache_dir, upgrade_analysis(cache_dir, mix_path=source))
        return json.loads((cache_dir / "analysis.json").read_text())

    def structure(self, cache_dir: Path) -> dict:
        """``structure tracks/NN`` (DJAI-070/077/078: LRCLIB lyrics when found, else ASR
        only); a cached song keeps its record. A record the DJ edit cannot plan (no chorus,
        corrupt file) is removed so that the render uses ``djedit.derive_structure``."""
        from djai.lean import cli, djedit
        from djai.lean.structure import run_track
        path = cache_dir / "structure.json"
        try:
            if not path.exists():
                run_track(cache_dir)
            rec = json.loads((cache_dir / "analysis.json").read_text())
            words = djedit.load_words(cache_dir, rec)
            st = djedit.load_structure(cache_dir, rec, words)
            djedit.plan_edit(st, rec, cli.grid_of(rec), words=words)
        except Exception:
            path.unlink(missing_ok=True)
            raise
        return st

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
        """"DJ mix" preset: every song in the DJ-edit format (DJAI-069, ``style="djedit"``)."""
        from djai.lean import cli
        cli.MVSEP_ROOT = None        # analyses are cached already; build_deck only reads them
        return cli.render_songs(argparse.Namespace(songs=songs, work=work, out=out, overlap=8,
                                                   style="djedit", ceiling=-3.0, mvsep_root=None))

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

    def render_full_songs(self, songs: list[Path], work: Path, out: Path, *,
                          revise: int | None = None) -> dict:
        """"Full songs" preset (``fullsongs``): whole songs, the first from its own start,
        the last to its own end, joined through own (clean) or generated intros/outros,
        with an ending fader ride; ``revise`` self-review rounds (default
        ``DJAI_FULL_REVISE``, 2) through ``revise_loop.revise_render``."""
        from .fullsongs import render_full_songs
        n = int(_env_float("DJAI_FULL_REVISE", 2)) if revise is None else int(revise)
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
    out = []
    for c in report.get("tempo_cuts") or []:
        a = (by_id.get(c["from"]) or {}).get("title", c["from"])
        b = (by_id.get(c["to"]) or {}).get("title", c["to"])
        when = f" at {fmt_time(float(c['cut_s']))}" if c.get("cut_s") is not None else ""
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
    "learned": "the overall sound could be cleaner",
}
QUALITY_METHOD = ("Checked automatically by our listening software; the rating is an estimate, "
                  "not a human listening test.")
TOP_FINDINGS = 5


def park_lyric_text(out: Path, work: Path) -> None:
    """Retention keeps the non-audio files of ``out/`` for good, but critic reports quote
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
    return {"status": "checked", "checked_at": now, "score": rep.get("score"), "verdict": rep.get("verdict"),
            "worst_severity": rep.get("worst_severity"), "counts": rep.get("counts") or {},
            "findings_total": len(fd), "top_findings": [{k: f.get(k) for k in keys} for f in fd[:TOP_FINDINGS]],
            "critic_errors": sorted(k for k in (rep.get("errors") or {}) if not k.endswith("_trace")),
            "elapsed_s": rep.get("elapsed_s"), "report": "work/critic/critique.json"}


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
               "revise": "Our automatic listening check passed this mix and noted a few moments a "
                         "careful listener may hear."}.get(
        verdict, "Our automatic listening check rated this mix below our usual standard.")
    return {"status": "checked", "headline": _rating_label(score), "rating": round(score, 1), "out_of": 10,
            "summary": summary, "notes": notes, "method": QUALITY_METHOD}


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
            out.pop("review", None)                  # internal critic record, never served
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
                try:
                    self._run(job)
                finally:                      # a failed revise round leaves reports too
                    self._park_lyric_text(job)
                if (job.get("review") or {}).get("held"):
                    with self._lock:               # not delivered; the invoice keeps the quote
                        job["status"] = "review"
                        job["review_requested_at"] = self.clock()
                        self._save(job)
                    self._log(job, "held for an internal quality review before delivery")
                else:
                    self._deliver(job)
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

    def _park_lyric_text(self, job: dict) -> None:
        jd = self.job_dir(job["id"])
        try:
            park_lyric_text(jd / "out", jd / "work")
        except Exception as exc:              # noqa: BLE001 - the mix itself is fine
            self._log(job, f"could not move the critic reports ({type(exc).__name__})")

    def _deliver(self, job: dict) -> None:
        self._finalize_invoice(job)          # final before the job reports "done"
        with self._lock:
            job["status"] = "done"
            job["finished_at"] = self.clock()
            job["expires_at"] = job["finished_at"] + self.settings.retention_hours * 3600
            self._save(job)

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
                rep = fn(out, [tracks])
            except Exception as exc:          # reported, never silent
                err = f"{type(exc).__name__}: {str(exc)[:200]}"
        if rep is None:
            review = {"status": "error", "checked_at": now, "error": err}
            self._log(job, f"quality check could not run ({err})")
            hold = self.settings.hold_unchecked
        else:
            review = review_from_critique(rep, now)
            self._log(job, f"quality check: {review['score']}/10 ({review['verdict']}), "
                           f"{review['findings_total']} note(s)")
            hold = review["verdict"] == "reject" and self.settings.hold_rejected
        review["held"] = bool(hold)
        if hold:
            review["hold_reason"] = ("critic verdict reject" if rep is not None
                                     else "quality check could not run")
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
            with self._lock:
                job["status"] = "failed"
                job["error"] = ("We could not make a mix from these songs that meets our quality standard. "
                                "You will not be charged for it.")
                job["finished_at"] = self.clock()
                job["expires_at"] = job["finished_at"] + self.settings.retention_hours * 3600
                job["stages"]["rendering"]["state"] = "failed"
            self._log(job, "quality review: declined, not delivered")
            inv = self.invoices.void(job_id, "the mix did not pass the quality review")
            with self._lock:
                if inv:
                    job["invoice"] = public_summary(inv)
                self._save(job)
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
                return fn(*args)
            except Exception as exc:          # noqa: BLE001 - must not fail the job
                fallbacks.append({"id": s["id"], "title": s["title"], "step": step,
                                  "error": type(exc).__name__})
                self._log(job, f"“{s['title']}”: {step} failed ({type(exc).__name__}); "
                               "using the basic analysis for it")
                return None
        rec = attempt("upgrade", source, cdir) or rec
        return rec, attempt("structure", cdir)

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
        fallbacks: list[dict] = []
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
            self._stage(job, "analysis", progress=(i + 0.5) / len(todo),
                        detail=f"song {i + 1} of {len(todo)}: {s['title']} (sections)")
            rec, st = self._refine_analysis(job, s, cdir / f"source{s['ext']}", cdir, rec, fallbacks)
            recs[s["id"]] = rec
            occ = (rec.get("chorus") or {}).get("occurrences") or []
            s["bpm"] = round(float(rec.get("grid", {}).get("bpm", 0.0)), 1) or None
            s["choruses"] = len((st or {}).get("choruses") or occ)     # the DJ edit plays structure.json
            s["status"] = "analysed"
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
                      shape=req.get("shape"), shape_text=req.get("shape_text"), start=start, end=end,
                      skipped=[{"id": s["id"], "title": s["title"], "reason": s.get("error")}
                               for s in songs if s["status"] in ("refused", "unplaced", "not_used")],
                      master=report.get("master"), analysis_fallbacks=fallbacks)
        # DJAI-064: tell the client about every tempo cut (and any song left out), in words
        result["transitions_summary"] = [
            {"from": t["from"], "to": t["to"], "type": t.get("transition", "blend")}
            for t in report.get("transitions") or []]
        notes = tempo_cut_notes(report, by_id)
        notes += [f"\"{s['title']}\" is not in the mix: {s.get('error') or 'it could not be used'}."
                  for s in songs if s["status"] in ("refused", "unplaced")]
        result["transition_notes"] = notes
        if minutes and result["duration_s"] < minutes * 60 * 0.85:
            per = (sum(played[s] for s in order) / len(order)) if order else None
            more = math.ceil((minutes - result["duration_s"] / 60) / per) if per else None
            result["note"] = (f"The mix is {result['duration']} long, shorter than the requested "
                              f"{minutes:g} minutes: every usable song is in it. Upload "
                              + (f"≈{more} more songs" if more else "more songs") + " for a longer mix.")
        if result.get("transition_notes"):
            result["note"] = " ".join(x for x in [result.get("note")] + result["transition_notes"] if x)
        # ---- quality check (the engine's ears) before the intermediates go
        self._stage(job, "rendering", progress=0.92, detail="checking the mix")
        review = self._check_quality(job, out, tracks)
        if not self.settings.keep_intermediate:
            shutil.rmtree(out / "decks", ignore_errors=True)
            for pat in ("mix.wav", "prepared_*.wav", "vocal_tracks.npy", "deck_envelopes.npz"):
                for f in out.glob(pat):
                    f.unlink(missing_ok=True)
        with self._lock:
            job["result"] = result
            job["review"] = review
            job["quality"] = quality_summary(review, self.settings)
        self._stage(job, "rendering", state="done", progress=1.0, detail=result["duration"])
        self._log(job, f"mix ready: {result['duration']}, {len(order)} songs")

    def _need(self, items, when: str) -> None:
        if len(items) < self.settings.min_files:
            raise JobError(f"Fewer than {self.settings.min_files} usable songs {when}; a mix needs at least two.")
