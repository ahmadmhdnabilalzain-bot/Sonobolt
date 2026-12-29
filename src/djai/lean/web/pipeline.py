"""One job's pass through the stages: upload -> stems -> analysis -> planning -> rendering.

``JobRun(manager, job).run()`` is what ``JobManager._run`` does. Each stage is a method that reads the
songs' state in ``job["songs"]`` and leaves its result there, so a job resumed after a restart skips what
is already finished (``s["stems"]``, ``s["analysed"]``). The manager owns the job's state and its saves:
a run reports through ``manager._log``, ``_stage`` and ``_step`` and never writes ``job.json`` itself.

A song is *refused* only when its file cannot be decoded, holds no audio, or is over an upload limit the customer
was told before paying (DJAI-658). Anything else that goes wrong with a song makes it play *plainly*
(``s["plain"]``: whole or cut at a phrase, its own opening, a fade where nothing better is known). Both reasons
hold no lyrics or paths (``job.json`` outlives the audio): the type of the exception, or the engine's plain
``ValueError`` verdict.
"""
from __future__ import annotations

import contextlib
import functools
import inspect
import json
import re
from pathlib import Path

from .. import ModelError
from . import pricing, settle, shape
from .planning import VOCAL_CLASH_BOUND_S, MAX_TRACK_S, PLAN_TOL_S, build_tracklist, plan_set, tempo_cut_notes, track_spans, tracks_over_limit
from .quality import review_from_critique, quality_summary
from .util import atomic_write_json, event, link_or_copy
from .views import left_out_notes

STEMS_SHARE_OF_AGE = 0.9        # of the job age limit; the rest is for analysis to delivery. Provisional
DECODE_TOLERANCE, DECODE_SLACK_S = 1.05, 2.0          # decoded length may exceed the probed one by 5% and 2 s
RENDER_ATTEMPTS = 4             # a song the renderer refuses plays plainly on the next try; the last try is all plain
ANALYSIS_REASONS = {            # analysis verdicts about the song itself (fixed texts, no paths or lyrics), said plainly
    "Track too short for chorus search": "too short to find a place to mix out of it",
    "Too few beats for a bar grid": "no steady beat found by the analysis"}
UNREAD = ("The server could not read the songs just now ({}), no fault of theirs. Nothing is owed. "
          "Please try again later.")


def stems_overrun_hours(eng, audio_s: float, budget_s: float) -> float | None:
    """The hours the stems of ``audio_s`` seconds of songs would take on this server when that is more than
    ``STEMS_SHARE_OF_AGE`` of ``budget_s``, else None: it fits, or the engine has no estimate (a GPU: nothing is
    measured there). Used by the order (before payment) and by the job."""
    estimate = getattr(eng, "stems_seconds", None)
    need = estimate(audio_s) if callable(estimate) else None
    return need / 3600 if need is not None and need > STEMS_SHARE_OF_AGE * budget_s else None


def remaining_audio_seconds(job: dict) -> float:
    """Seconds of songs whose stems a queued or running job still has to make: its probed songs without stems, or,
    before it has probed them, the total its order recorded."""
    songs = [s for s in job.get("songs") or [] if s.get("status") != "refused"]
    if songs and all(s.get("duration_s") for s in songs):
        return sum(s["duration_s"] for s in songs if not s.get("stems"))
    return float(((job.get("order") or {}).get("estimate") or {}).get("audio_seconds") or 0)


def backlog_audio_seconds(manager) -> float:
    """The songs waiting for stems ahead of a new order: every queued or running job. Jobs still awaiting payment
    are not counted: they hold no place until their card hold is confirmed, so the sum can be a little low. The
    job's own check (``refuse_if_too_slow``) is the net for that."""
    with manager._lock:
        return sum(remaining_audio_seconds(job) for job in manager._jobs.values()
                   if job.get("status") in ("queued", "running"))


def clean_notes(kinds: list[str | None]) -> list[str]:
    """What a clean version did to the songs, for the customer. The kinds are ``clean_song``'s."""
    places, none = kinds.count("in places without its voice"), kinds.count("without its voice")
    said = []
    if places:
        said.append(f"{places} song(s) play some lines without the singing, because a line holds a word that does not belong in a clean mix or could not be checked.")
    if none:
        said.append(f"{none} song(s) play without their singing, because their words could not be checked.")
    return ["This is a clean version.", *said]


class JobError(Exception):
    """A user-facing failure (message is shown on the page)."""


class JobStopped(BaseException):
    """``job["stop"]`` was set (withdrawn, or too old): leaves the engine's own ``except Exception``."""


class JobRun:
    def __init__(self, manager, job: dict):
        self.mgr, self.job, self.eng = manager, job, manager.engine
        self.settings = manager.settings
        self.jd = manager.job_dir(job["id"])
        self.songs_dir, self.tracks, self.out = self.jd / "songs", self.jd / "work" / "tracks", self.jd / "out"
        self.songs = job["songs"]
        self.req = job["request"]
        self.minutes = job.get("minutes_requested")
        # filled in by the stages, in this order
        self.recs: dict[str, dict] = {}              # analysis record per song
        self.fallbacks: list[dict] = []              # songs that kept their basic analysis
        self.by_id: dict[str, dict] = {}
        self.profiles: list[dict] = []
        self.start = self.end = None                 # the requested first and last song, when usable
        self.played: dict[str, float] = {}           # minutes each song occupies in the mix
        self.order: list[str] = []
        self.fade_all = False                        # the last render try: a plain fade on every join
        self.clean_files = False                     # a clean order nothing else could prove clean: every song from its parts (``clean_song``)

    # ---------------------------------------------------------------- small helpers
    def log(self, msg: str) -> None:
        self.mgr._log(self.job, msg)

    def stage(self, name: str, **kw) -> None:
        self.mgr._stage(self.job, name, **kw)

    def step(self, name: str, fn, *args, song: str | None = None):
        return self.mgr._step(self.job, name, fn, *args, song=song)

    def ok(self) -> list[dict]:
        return [s for s in self.songs if s["status"] != "refused"]

    def source(self, s: dict) -> Path:
        return self.songs_dir / f"{s['id']}{s['ext']}"

    def heard(self, s: dict) -> Path:
        """The file the render plays: the song, or what of it may play in a clean mix."""
        return self.jd / "work" / "clean" / f"{s['id']}.wav" if self.clean_files else self.source(s)

    def job_seconds_left(self, share: float) -> float:
        return share * self.settings.max_job_age_hours * 3600 - (self.mgr.clock() - self.job["created_at"])

    def separate_again(self, s: dict) -> None:
        r = self.step("stems", lambda: self.eng.separate(self.source(s), self.tracks / s["id"], s["duration_s"], log=self.log, progress=lambda f: None), song=s["id"])
        s["stems"] = r["stems"]
        self.step("analysis", self.eng.analyze, self.source(s), self.tracks / s["id"], song=s["id"])        # it notes where the parts lie

    def make_clean(self) -> None:
        """Every song of the mix as it may play in a clean one, for ``settle``. A song that has no parts is separated once more; without them its words cannot be
        proven gone, and it is left out."""
        make = getattr(self.eng, "clean_song", None)
        if not callable(make):
            raise JobError("this engine cannot make a clean version")
        kept = []
        (self.jd / "work" / "clean").mkdir(parents=True, exist_ok=True)
        self.clean_files = True
        for sid in self.order:
            s = self.by_id[sid]
            try:
                if not s.get("stems"):
                    self.separate_again(s)
                s["clean"] = str(self.step("clean version", make, self.source(s), self.tracks / sid, self.heard(s), song=sid))
                self.play_plain(s, "a clean version")        # an edit would be cut from the recording with every word in it
                kept.append(sid)
            except Exception as exc:          # noqa: BLE001 - the type only
                self.refuse(s, f"its words could not be checked or taken out for the clean version ({type(exc).__name__})")
        self.need(kept, "for a clean version")
        self.order, self.fade_all = kept, True

    def refuse(self, s: dict, why: str) -> None:
        s["status"], s["error"] = "refused", why
        self.log(f"skipping “{s['title']}”: {why}")

    def play_plain(self, s: dict, why: str) -> None:
        """The song stays in the mix without a build of its own (DJAI-658)."""
        if not s.get("plain"):
            s["plain"] = why
            self.log(f"“{s['title']}” plays plainly: {why}")

    def need(self, items, when: str) -> None:
        if len(items) < self.settings.min_files:
            raise JobError(f"Fewer than {self.settings.min_files} usable songs {when}; a mix needs at least two.")

    def refuse_if_too_slow(self, songs: list[dict]) -> None:
        """A job that can't finish before the age limit stops now, not days from now. Orders that could not are
        refused before payment (``stems_overrun_hours``, ``routes.orders``), so this is the net for a slower
        server."""
        limit = self.settings.max_job_age_hours * 3600
        audio_s = sum(s["duration_s"] for s in songs if not s.get("stems"))
        hours = stems_overrun_hours(self.eng, audio_s, limit - (self.mgr.clock() - self.job["created_at"]))
        if hours is not None:
            event("job_too_slow", job=self.job["id"], need_hours=round(hours, 1))
            raise JobError(f"These songs would take about {hours:.0f} hours on this server, and a job may take at "
                           f"most {limit / 3600:.0f}. Nothing is owed for it. Please send fewer or shorter songs.")

    # ---------------------------------------------------------------- the run
    def run(self) -> None:
        self.prepare()
        self.check_uploads()
        self.separate_stems()
        self.analyse()
        self.plan()
        report = self.render()
        result = self.describe(report)
        self.check_and_finish(result)

    def prepare(self) -> None:
        for d in (self.songs_dir, self.tracks, self.out):
            d.mkdir(parents=True, exist_ok=True)
        if not self.mgr.disk_ok(songs=len(self.songs), minutes=float(self.job.get("minutes_requested") or 0)):
            raise JobError("The server is short of disk space, so this mix could not be made. Nothing is owed "
                           "for it. Please try again later.")

    # ---------------------------------------------------------------- upload: duration check, the job's working copies
    def check_uploads(self) -> None:
        n = len(self.songs)
        for i, s in enumerate(self.songs):
            upload = self.jd / "uploads" / s["stored"]
            if s["status"] == "refused":      # a resumed job keeps what it found
                continue
            try:
                duration = float(self.step("probe", self.eng.probe, upload, song=s["id"]))
            except ValueError as exc:          # the engine's plain verdict on the file
                self.refuse(s, f"could not read the audio ({exc})")
                continue
            except Exception as exc:          # ours, not the song's: it is not refused for it
                raise JobError(UNREAD.format(type(exc).__name__)) from exc
            decoded = getattr(self.eng, "decoded_seconds", None)
            if callable(decoded):          # a header can under-report: what the decoder really yields is what costs and plays
                try:
                    real = float(self.step("decode", decoded, upload, song=s["id"]))
                except ValueError as exc:
                    self.refuse(s, f"could not decode the audio ({exc})")
                    continue
                except Exception as exc:          # noqa: BLE001 - ours, not the song's
                    raise JobError(UNREAD.format(type(exc).__name__)) from exc
                if real > duration * DECODE_TOLERANCE + DECODE_SLACK_S:   # what plays counts; the price stays capped by the hold
                    event("length_mismatch", job=self.job["id"], song=s["id"], header_s=round(duration), decoded_s=round(real))
                duration = max(duration, real)
            s["duration_s"] = round(duration, 2)
            if duration > self.settings.max_song_minutes * 60:
                self.refuse(s, f"longer than {self.settings.max_song_minutes:g} minutes")
                continue
            if not duration > 0:
                self.refuse(s, "it holds no audio")
                continue
            link_or_copy(upload, self.source(s))
            (self.tracks / s["id"]).mkdir(exist_ok=True)
            self.stage("upload", progress=(i + 1) / n)
        self.need(self.ok(), "after checking the files")
        self.log(f"{len(self.ok())} song(s) ready")
        self.refuse_if_too_slow(self.ok())

    # ---------------------------------------------------------------- stems
    def separate_stems(self) -> None:
        self.stage("stems", state="running", progress=0.0)
        todo = self.ok()
        for i, s in enumerate(todo):
            base = i / len(todo)
            if s.get("stems") or s.get("plain"):     # a resumed job: this song's stems are finished, or failed
                continue
            self.stage("stems", detail=f"song {i + 1} of {len(todo)}: {s['title']}")
            try:
                r = self.step("stems", lambda b=base: self.eng.separate(
                    self.source(s), self.tracks / s["id"], s["duration_s"], log=self.log,
                    progress=lambda f: self.stage("stems", progress=b + f / len(todo))), song=s["id"])
                s["stems"] = r["stems"]
            except JobError:
                raise
            except (ModelError, MemoryError) as exc:      # ours, on every song: the words are for admins (views.MACHINERY)
                if self.settings.settle:                  # parts are needed for intros and loops, not for a mix
                    self.play_plain(s, f"its parts could not be separated ({type(exc).__name__})")
                    continue
                raise JobError(f"Stem models unavailable, no fault of the songs: {type(exc).__name__}: {exc}") from exc
            except Exception as exc:          # noqa: BLE001 - the type only
                self.play_plain(s, f"its parts could not be separated ({type(exc).__name__})")
            self.stage("stems", progress=(i + 1) / len(todo))
        if todo and not any(s.get("stems") for s in todo) and self.settings.settle:
            event("no_song_has_parts", job=self.job["id"])
            self.fade_all = True                             # whole songs, joined by plain fades
        elif todo and not any(s.get("stems") for s in todo):      # not one song: ours, not the songs'
            raise JobError(f"Stem separation failed for every song, no fault of the songs: {todo[0].get('plain')}")
        self.stage("stems", state="done", progress=1.0, detail="")

    # ---------------------------------------------------------------- analysis
    def analyse(self) -> None:
        self.stage("analysis", state="running", progress=0.0)
        todo = self.ok()
        for i, s in enumerate(todo):
            self.analyse_song(i, len(todo), s)
            self.stage("analysis", progress=(i + 1) / len(todo))
        self.stage("analysis", state="done", progress=1.0, detail="")

    def analyse_song(self, i: int, n: int, s: dict) -> None:
        cdir = self.tracks / s["id"]
        if s.get("analysed"):             # a resumed job: this song is finished
            if (cdir / "analysis.json").is_file():
                self.recs[s["id"]] = json.loads((cdir / "analysis.json").read_text())
            return
        s["status"] = "analysed"
        if s.get("plain"):                # no separated parts: the analysis would only try to make them again
            s["analysed"] = True
            return
        self.stage("analysis", detail=f"song {i + 1} of {n}: {s['title']}")
        try:
            rec = self.step("analysis", self.eng.analyze, self.source(s), cdir, song=s["id"])
        except (ModelError, MemoryError) as exc:
            raise JobError(f"Analysis models unavailable, no fault of the songs: {type(exc).__name__}") from exc
        except Exception as exc:          # the type only: job.json outlives the audio
            self.play_plain(s, ANALYSIS_REASONS.get(str(exc)) or f"analysis failed ({type(exc).__name__})")
            s["analysed"] = True
            return
        why = str((rec.get("chorus") or {}).get("reason", ""))       # the engine answers instead of raising
        verdict = next((text for key, text in ANALYSIS_REASONS.items() if why.startswith(key)), None)
        st = None
        if verdict:
            self.play_plain(s, verdict)
        else:
            self.stage("analysis", progress=(i + 0.5) / n, detail=f"song {i + 1} of {n}: {s['title']} (sections)")
            rec, st = self.refine_analysis(s, cdir, rec)
        self.recs[s["id"]] = rec
        occ = (rec.get("chorus") or {}).get("occurrences") or []
        s["bpm"] = round(float((rec.get("grid") or {}).get("bpm", 0.0)), 1) or None
        s["choruses"] = len((st or {}).get("choruses") or occ)     # the DJ edit plays structure.json
        s["analysed"] = True
        if not s["choruses"]:
            self.play_plain(s, "no chorus found")

    def refine_analysis(self, s: dict, cdir: Path, rec: dict) -> tuple[dict, dict | None]:
        """Upgrade + structure of one song -> (record, structure or None). A failure keeps
        what the song had and is noted; only the error type is kept, as an engine message
        could quote lyrics."""
        def attempt(step, *args):
            fn = getattr(self.eng, step, None)
            if not callable(fn):
                return None
            try:
                return self.step(step, fn, *args, song=s["id"])
            except Exception as exc:          # noqa: BLE001 - must not fail the job
                self.fallbacks.append({"id": s["id"], "title": s["title"], "step": step,
                                       "error": type(exc).__name__})
                self.log(f"“{s['title']}”: {step} failed ({type(exc).__name__}); "
                         "using the basic analysis for it")
                return None
        rec = attempt("upgrade", self.source(s), cdir) or rec
        st = attempt("structure", cdir)
        attempt("music", cdir)          # the chooser's hook, chords and key: without them its moves that need them don't play
        return rec, st

    # ---------------------------------------------------------------- planning
    def plan(self) -> None:
        self.stage("planning", state="running", progress=0.0)
        self.by_id = {s["id"]: s for s in self.ok()}
        self.profile_songs()
        self.resolve_requested_ends()
        self.measure_played_minutes()
        self.choose_order()

    def profile_songs(self) -> None:
        """Key and energy, for the order. A song without them is still in the mix (``choose_order``)."""
        for i, s in enumerate(self.ok()):
            if s["id"] not in self.recs:
                continue
            try:
                prof = dict(self.step("profile", self.eng.profile, s["id"], self.jd / "work", song=s["id"]))
            except Exception as exc:          # noqa: BLE001 - the type only
                self.log(f"“{s['title']}”: no key/energy profile ({type(exc).__name__}); not ordered by it")
                continue
            prof["id"], prof["title"] = s["id"], s["title"]   # the display title, not the file's
            s["key"], s["key_name"], s["energy"] = prof.get("camelot"), prof.get("key"), prof.get("energy")
            self.profiles.append(prof)
            self.stage("planning", progress=0.8 * (i + 1) / len(self.by_id))

    def resolve_requested_ends(self) -> None:
        ids = set(self.by_id)
        self.start = self.req.get("start") if self.req.get("start") in ids else None
        self.end = self.req.get("end") if self.req.get("end") in ids else None
        for which, val in (("start", self.req.get("start")), ("end", self.req.get("end"))):
            if val and val not in ids:
                self.log(f"requested {which} song is not usable; ignoring that request")
        if self.start and self.start == self.end:
            self.end = None

    def measure_played_minutes(self) -> None:
        # DJ-edit lengths (DJAI-482): intro + verse 1 .. chorus 2; no song plays over 120 s (DJAI-075)
        for sid, s in self.by_id.items():
            plain_min = min(float(s["duration_s"]), MAX_TRACK_S) / 60.0
            if s.get("plain"):
                self.played[sid] = plain_min
                continue
            try:
                self.played[sid] = float(self.eng.played_minutes(self.recs[sid], work_dir=self.tracks / sid))
            except Exception:          # noqa: BLE001 - an estimate must not cost the song
                self.played[sid] = plain_min
        self.cut_over_limit()
        est = (self.job.get("order") or {}).get("estimate")
        if est:          # for the owner: how the songs' analysed length compares with the estimate the customer was quoted
            self.log(f"the songs play {sum(self.played.values()):.0f} min before overlaps; the order estimated a mix "
                     f"of {est['length']} ({est['low_length']} to {est['high_length']})")

    def cut_over_limit(self) -> None:
        """Every track is heard for at most ``planning.MAX_TRACK_S`` (owner, 3 Dec 2026). The edit keeps the song's order
        and skips no section (DJAI-482), so a song whose edit cannot be made to fit plays plainly, cut at a phrase."""
        span = getattr(self.eng, "edit_span_s", None)
        if not callable(span):
            return
        for sid, song in sorted(self.by_id.items()):
            if song.get("plain"):
                continue
            try:
                s = span(self.recs[sid], work_dir=self.tracks / sid)
            except Exception:          # noqa: BLE001 - a plan that cannot be made is the renderer's to refuse
                continue
            if s is not None and s > MAX_TRACK_S + PLAN_TOL_S:
                self.play_plain(song, "its edit is longer than the 2 minutes every track gets in a mix")
                self.played[sid] = MAX_TRACK_S / 60.0

    def choose_order(self) -> None:
        req, by_id = self.req, self.by_id
        profiled = {p["id"] for p in self.profiles}
        unprofiled = [sid for sid in by_id if sid not in profiled]
        # The set is bound to what was priced and held (``self.minutes``: the estimate shown, held on the card, owner 3 Dec 2026: the customer never pays more than that price, so the planner targets it). The planner counts
        # played minutes before the overlaps (0.90 to 1.19 per mix minute in the renders, 1.13 pooled), so ``hold x
        # PLAYED_PER_MIX`` expects the mix to stay inside the hold and keeps the songs that fit. The worst recorded render
        # would still reach about 1.25 x the hold: that is our GPU cost, never the customer's bill (never above the
        # hold). A ceiling that held every render inside the hold (hold / 1.11 played) drops about 15% of the songs of
        # nearly every order.
        minutes = (self.minutes or self.settings.max_minutes) * pricing.PLAYED_PER_MIX
        planned = {"order": [], "plan": {}, "dropped": [], "estimated_minutes": 0.0}
        if self.profiles:
            planned = plan_set(self.profiles, self.played, shape=req.get("shape", "build"), start=self.start,
                               end=self.end, minutes=max(minutes - sum(self.played[s] for s in unprofiled), 0.01))
        plan = planned["plan"]
        for u in plan.get("unplaced") or []:
            if u["id"] in by_id:
                by_id[u["id"]]["status"] = "unplaced"
                by_id[u["id"]]["error"] = u.get("reason")
        order = list(planned["order"])
        for sid in unprofiled:               # before the requested closer, unless it is the one asked for first or last
            at = 0 if sid == self.start else len(order)
            if sid != self.end and self.end in order:
                at = min(at, order.index(self.end))
            order.insert(at, sid)
        dropped = list(planned["dropped"])
        while len(order) < 2 and dropped:    # a mix needs two, whatever length was asked for
            order.append(dropped.pop(0)["id"])
        for d in dropped:
            by_id[d["id"]]["status"] = "not_used"
            by_id[d["id"]]["error"] = d["reason"]
        self.order = order
        if len(self.order) < 2:
            raise JobError("Fewer than two of these songs can be joined into a mix. "          # DJAI-272: no rule named
                           "Add songs that are closer in tempo.")
        estimated = sum(self.played[s] for s in self.order)
        atomic_write_json(self.out / "set_plan.json", {"order": self.order, "plan": plan,
                                                       "requested": {"shape": req.get("shape"),
                                                                     "start": self.start, "end": self.end,
                                                                     "minutes": self.minutes}})
        self.log("order: " + " → ".join(by_id[s]["title"] for s in self.order))
        self.stage("planning", state="done", progress=1.0, detail=f"{len(self.order)} songs, ≈{estimated:.0f} min")

    # ---------------------------------------------------------------- rendering
    def mark_scope(self):
        """DJAI-301: with ``Settings.watermark`` on, the render marks its master with this job's invoice number. Off: nothing is
        imported or changed. Anything that goes wrong here is logged and the mix is delivered unmarked."""
        if not self.settings.watermark:
            return contextlib.nullcontext()
        try:
            from ..generative import marking      # deferred: numpy and scipy stay out of the web layer's import
            req = marking.request_for(self.settings, (self.job.get("invoice") or {}).get("number"), self.log)
            return marking.active(req)
        except Exception as exc:
            self.log(f"watermark skipped: {type(exc).__name__}")
            return contextlib.nullcontext()

    def render(self) -> dict:
        """Render the set (a song the renderer refuses is dropped and the render tried again); returns the report."""
        self.stage("rendering", state="running", progress=0.02, detail="preparing intros")
        report = None
        for attempt in range(RENDER_ATTEMPTS):
            paths = [self.heard(self.by_id[sid]) for sid in self.order]
            try:
                with self.mark_scope():
                    report = self.step("render", functools.partial(self.eng.render, **self.render_kwargs()),
                                       paths, self.tracks, self.out)
                break
            except ValueError as exc:
                if attempt == RENDER_ATTEMPTS - 1 or self.fade_all:
                    raise JobError(f"Rendering failed: {exc}") from None
                bad = next((sid for sid in self.order if re.match(rf"^\s*{sid}(\.\w+)?\b", str(exc))
                            or f"{sid}→" in str(exc) or f"→{sid}" in str(exc)), None)
                if bad and not self.by_id[bad].get("plain") and attempt < RENDER_ATTEMPTS - 2:
                    self.play_plain(self.by_id[bad], f"the renderer could not play its edit ({type(exc).__name__})")
                else:                      # no one song to blame, or not helped: every song plainly, faded
                    for sid in self.order:
                        self.play_plain(self.by_id[sid], f"the renderer refused the mix ({type(exc).__name__})")
                    self.fade_all = True
        rp = self.out / "mix_report.json"
        if rp.exists():
            report = json.loads(rp.read_text())
        if not (self.out / "mix.mp3").is_file() or report is None:
            raise JobError("Rendering finished without producing mix.mp3")
        self.verify_mix(self.out / "mix.mp3", report.get("duration_s"))
        for sid in self.order:
            self.by_id[sid]["status"] = "in_mix"
        return report

    def render_kwargs(self) -> dict:
        """The customer's clean/explicit choice (``LeanEngine.render(version=...)``; it changes nothing yet: the clean
        edit is built separately) and the songs that play plainly, passed to a renderer that takes them."""
        takes = inspect.signature(self.eng.render).parameters
        kw = {"version": self.job.get("version"),
              "plain": {sid: self.by_id[sid]["plain"] for sid in self.order if self.by_id[sid].get("plain")},
              "fade_all": self.fade_all}
        return {k: v for k, v in kw.items() if k in takes and (k == "version" or v)}

    def verify_mix(self, mix: Path, duration_s: float | None) -> None:
        """The songs are deleted once this passes, and the mix is then the only copy of the work."""
        unreadable = "Rendering finished without a readable mix."
        if mix.stat().st_size == 0:
            raise JobError(unreadable)
        verify = getattr(self.eng, "verify_mix", None)
        if callable(verify):
            try:
                self.step("verify mix", verify, mix, duration_s)
            except ValueError:
                raise JobError(unreadable) from None

    def describe(self, report: dict) -> dict:
        """The job's ``result``: tracklist, what the client is told about tempo cuts, left-out songs and length."""
        job, req, order, minutes = self.job, self.req, self.order, self.minutes
        prof_by = {p["id"]: p for p in self.profiles}
        result = build_tracklist(report, order, self.by_id, prof_by)
        spans = track_spans(result["tracklist"])
        result["track_limit"] = {"max_s": MAX_TRACK_S, "longest_s": max((t["span_s"] for t in spans), default=0.0),
                                 "over": tracks_over_limit(result["tracklist"])}
        clash = [r for r in report.get("vocal_clash") or []]
        result["vocal_clash"] = {"bound_s": VOCAL_CLASH_BOUND_S, "transitions": clash,
                                 "failed": [r for r in clash if float(r.get("after_s") or 0.0) > VOCAL_CLASH_BOUND_S]}
        result["clean_status"] = "from_parts" if self.clean_files else (report.get("clean") or {}).get("status")          # the clean renderer's contract: "ok" or "failed" (analysis/clean_edit.py, PR #372); None when nothing clean was made
        result.update(download_url=f"/api/jobs/{job['id']}/mix.mp3",
                      minutes_requested=minutes, order=order, preset=job.get("preset", "dj"),
                      version=job.get("version"),
                      shape=req.get("shape"), shape_text=req.get("shape_text"), start=self.start, end=self.end,
                      skipped=[{"id": s["id"], "title": s["title"], "reason": s.get("error")}
                               for s in self.songs if s["status"] in ("refused", "unplaced", "not_used")],
                      master=report.get("master"), analysis_fallbacks=self.fallbacks)
        unmeasured = {t.get("name") for t in report.get("tracks") or [] if t.get("no_grid")}
        for row in result["tracklist"]:
            if row["id"] in unmeasured:           # an assumed tempo is not the song's
                row["bpm"] = None
        reasons = {h["song"]: h["reason"] for h in report.get("held_songs") or []}
        reasons.update({s["id"]: s["plain"] for s in self.songs if s.get("plain")})
        result["played_plain"] = [{"id": sid, "title": self.by_id[sid]["title"], "reason": reasons[sid]}
                                  for sid in order if sid in reasons]          # for the owner
        # DJAI-064: tell the client about every tempo cut (and any song left out), in words
        result["transitions_summary"] = [
            {"from": t["from"], "to": t["to"], "type": t.get("transition", "blend")}
            for t in report.get("transitions") or []]
        notes = tempo_cut_notes(report, self.by_id)
        notes += left_out_notes(self.songs)
        if self.clean_files:
            notes += clean_notes([self.by_id[sid].get("clean") for sid in order])
        result["transition_notes"] = notes
        # The Ready page's landscape: the mix's coarse band levels, made once here so no web request decodes audio.
        # A picture only: a mix it cannot be read from still goes out (the page then shows its calm landscape).
        try:
            result["mix_shape"] = shape.compute(self.out / "mix.mp3", result["duration_s"])
        except ValueError:
            result["mix_shape"] = None
        if result.get("transition_notes"):
            result["note"] = " ".join(x for x in [result.get("note")] + result["transition_notes"] if x)
        if (self.out / "revise_log.json").is_file():          # for the owner; the customer view leaves it out
            rlog = json.loads((self.out / "revise_log.json").read_text(encoding="utf-8"))
            result["revise"] = {"best_round": rlog.get("best_round"), "scores": [r["score"] for r in rlog["rounds"]]}
        return result

    # ---------------------------------------------------------------- quality check (the engine's ears)
    def check_and_finish(self, result: dict) -> None:
        """The check reads the render's scratch, which goes with the songs."""
        self.stage("rendering", progress=0.92, detail="checking the mix")
        review = self.judged(result)
        if review["held"] and self.settings.settle:
            ask, spent = settle.dj_door()
            result, review = settle.settle(self, result, review, ask=ask, spent=spent)
        with self.mgr._lock:
            self.job["result"] = result
            self.job["review"] = review
            self.job["quality"] = quality_summary(review, self.settings)
        self.stage("rendering", state="done", progress=1.0, detail=result["duration"])
        self.log(f"mix ready: {result['duration']}, {len(self.order)} songs")

    def judged(self, result: dict) -> dict:
        """The check's review of this render, ``held`` when something stands against sending it."""
        review = self.check_quality()
        over = (result.get("track_limit") or {}).get("over")
        if over:          # the 2-minute rule is the owner's: a mix that breaks it is never sent without a person's look
            review.update(held=True, hold_reason=f"a track plays longer than {MAX_TRACK_S:g} seconds",
                          blocking=int(review.get("blocking") or 0) + len(over))
            self.log(f"{len(over)} track(s) play longer than {MAX_TRACK_S:g} s: holding the mix")
        failed = (result.get("vocal_clash") or {}).get("failed")
        if failed:          # two voices over each other past the bound, after the guard's remedies: never delivered
            review.update(held=True, hold_reason=f"two vocals overlap for more than {VOCAL_CLASH_BOUND_S:g} seconds in a transition",
                          blocking=int(review.get("blocking") or 0) + len(failed))
            self.log(f"{len(failed)} transition(s) keep two vocals over each other: holding the mix")
        if self.job.get("version") == "clean" and result.get("clean_status") not in ("ok", "from_parts"):
            # owner's rule: a clean order is never shipped explicit. Until the clean renderer (PR-9) reports clean status ok,
            # a clean order is held like a failed track and never delivered.
            review.update(held=True, hold_reason="a clean version was ordered and the render is not confirmed clean",
                          blocking=int(review.get("blocking") or 0) + 1)
            self.log("clean version ordered but the render is not confirmed clean: holding the mix")
        return review

    def check_quality(self) -> dict:
        """Run the engine's ears on the render; decide whether the mix is held."""
        now = self.mgr.clock()
        if not self.settings.quality_check:
            return {"status": "skipped", "checked_at": now, "held": False,
                    "reason": "quality check turned off (DJAI_QUALITY_CHECK=0)"}
        fn = getattr(self.eng, "critique", None)
        rep, err = None, None
        if not callable(fn):
            err = "this engine has no critic"
        else:
            try:
                rep = self.step("critic", fn, self.out, [self.tracks])
            except Exception as exc:          # reported, never silent
                err = type(exc).__name__      # the type only: job.json outlives the audio
        if rep is None:
            review = {"status": "error", "checked_at": now, "error": err}
            self.log(f"quality check could not run ({err})")
            hold = self.settings.hold_unchecked
        else:
            review = review_from_critique(rep, now)
            self.log(f"quality check: {review['score']}/10 ({review['verdict']}), "
                     f"{review['findings_total']} note(s)")
            # ENGINE-PLAN: a blocking finding holds the mix whatever the score; the engine renders once, so it is never re-rendered
            bad = review["verdict"] == "reject" or review["blocking"] > 0
            hold = (bad and self.settings.hold_rejected) or (review["status"] == "incomplete" and self.settings.hold_unchecked)
        review["held"] = bool(hold)
        if hold:
            review["hold_reason"] = ("quality check could not run" if rep is None or review["status"] == "incomplete"
                                     else "critic verdict reject" if review["verdict"] == "reject" else "critic blocking finding")
        return review
