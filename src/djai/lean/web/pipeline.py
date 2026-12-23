"""One job's pass through the stages: upload -> stems -> analysis -> planning -> rendering.

``JobRun(manager, job).run()`` is what ``JobManager._run`` does. Each stage is a method that reads the
songs' state in ``job["songs"]`` and leaves its result there, so a job resumed after a restart skips what
is already finished (``s["stems"]``, ``s["analysed"]``). The manager owns the job's state and its saves:
a run reports through ``manager._log``, ``_stage`` and ``_step`` and never writes ``job.json`` itself.

A song the pipeline cannot use is *refused* with a reason that holds no lyrics or paths (``job.json``
outlives the audio): the type of the exception, or the engine's plain ``ValueError`` verdict.
"""
from __future__ import annotations

import contextlib
import functools
import inspect
import json
import re
from pathlib import Path

from .. import ModelError
from . import pricing, shape
from .planning import VOCAL_CLASH_BOUND_S, MAX_TRACK_S, PLAN_TOL_S, build_tracklist, plan_set, tempo_cut_notes, track_spans, tracks_over_limit
from .quality import review_from_critique, quality_summary
from .util import atomic_write_json, event, link_or_copy
from .views import left_out_notes

STEMS_SHARE_OF_AGE = 0.9        # of the job age limit; the rest is for analysis to delivery. Provisional
MIN_SONG_SECONDS = 45
DECODE_TOLERANCE, DECODE_SLACK_S = 1.05, 2.0          # decoded length may exceed the probed one by 5% and 2 s
RENDER_ATTEMPTS = 4             # a song the renderer refuses is dropped and the render tried again, at most 3 times
ANALYSIS_REASONS = {            # analysis verdicts about the song itself (fixed texts, no paths or lyrics), said plainly
    "Track too short for chorus search": "too short to find a place to mix out of it",
    "Too few beats for a bar grid": "no steady beat found, so it cannot be mixed"}


def stems_overrun_hours(eng, audio_s: float, budget_s: float, falling_back: bool = False) -> float | None:
    """The hours the stems of ``audio_s`` seconds of songs would take on this server when that is more than
    ``STEMS_SHARE_OF_AGE`` of ``budget_s``, else None: it fits, or the engine has no estimate (a GPU: nothing is
    measured there). Used by the order (before payment) and by the job."""
    estimate = getattr(eng, "stems_seconds", None)
    need = None if not callable(estimate) else estimate(audio_s, True) if falling_back else estimate(audio_s)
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

    def refuse(self, s: dict, why: str) -> None:
        s["status"], s["error"] = "refused", why
        self.log(f"skipping “{s['title']}”: {why}")

    def need(self, items, when: str) -> None:
        if len(items) < self.settings.min_files:
            raise JobError(f"Fewer than {self.settings.min_files} usable songs {when}; a mix needs at least two.")

    def refuse_if_too_slow(self, songs: list[dict], falling_back: bool = False) -> None:
        """A job that can't finish before the age limit stops now, not days from now. Orders that could not are
        refused before payment (``stems_overrun_hours``, ``routes.orders``), so this is the net for a slower server
        or a fallback."""
        limit = self.settings.max_job_age_hours * 3600
        audio_s = sum(s["duration_s"] for s in songs if not s.get("stems"))
        hours = stems_overrun_hours(self.eng, audio_s, limit - (self.mgr.clock() - self.job["created_at"]), falling_back)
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
            except Exception as exc:          # the type only, unless it is the engine's plain verdict
                self.refuse(s, f"could not read the audio ({exc if isinstance(exc, ValueError) else type(exc).__name__})")
                continue
            decoded = getattr(self.eng, "decoded_seconds", None)
            if callable(decoded):          # a header can under-report: what the decoder really yields is what costs and plays
                try:
                    real = float(self.step("decode", decoded, upload, song=s["id"]))
                except Exception as exc:          # noqa: BLE001 - the type only
                    self.refuse(s, f"could not decode the audio ({type(exc).__name__})")
                    continue
                if real > duration * DECODE_TOLERANCE + DECODE_SLACK_S:
                    event("length_mismatch", job=self.job["id"], song=s["id"], header_s=round(duration), decoded_s=round(real))
                    self.refuse(s, "its audio is longer than its file says, so it cannot be priced or used")
                    continue
                duration = max(duration, real)
            s["duration_s"] = round(duration, 2)
            if duration > self.settings.max_song_minutes * 60:
                self.refuse(s, f"longer than {self.settings.max_song_minutes:g} minutes")
                continue
            if duration < MIN_SONG_SECONDS:
                self.refuse(s, f"shorter than {MIN_SONG_SECONDS} seconds")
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
        self.eng.before_local = lambda: self.refuse_if_too_slow(self.ok(), falling_back=True)
        todo = self.ok()
        for i, s in enumerate(todo):
            base = i / len(todo)
            if s.get("stems"):                # a resumed job: this song's stems are finished
                continue
            self.stage("stems", detail=f"song {i + 1} of {len(todo)}: {s['title']}")
            try:
                r = self.step("stems", lambda b=base: self.eng.separate(
                    self.source(s), self.tracks / s["id"], s["duration_s"], log=self.log,
                    progress=lambda f: self.stage("stems", progress=b + f / len(todo))), song=s["id"])
                s["stems"] = r["stems"]
                s["_mvsep_dir"] = str(r["mvsep_dir"]) if r.get("mvsep_dir") else None
            except JobError:
                raise
            except (ModelError, MemoryError) as exc:      # ours, on every song: the words are for admins (views.MACHINERY)
                raise JobError(f"Stem models unavailable, no fault of the songs: {type(exc).__name__}: {exc}") from exc
            except Exception as exc:
                self.refuse(s, f"its audio could not be processed; the file may be damaged ({type(exc).__name__})")
                continue
            self.stage("stems", progress=(i + 1) / len(todo))
        self.need(self.ok(), "after stem separation")
        self.stage("stems", state="done", progress=1.0, detail="")

    # ---------------------------------------------------------------- analysis
    def analyse(self) -> None:
        self.stage("analysis", state="running", progress=0.0)
        todo = self.ok()
        for i, s in enumerate(todo):
            cdir = self.tracks / s["id"]
            if s.get("analysed"):             # a resumed job: this song is finished
                self.recs[s["id"]] = json.loads((cdir / "analysis.json").read_text())
                continue
            self.stage("analysis", detail=f"song {i + 1} of {len(todo)}: {s['title']}")
            try:
                mdir = s.get("_mvsep_dir")
                rec = self.step("analysis", self.eng.analyze, self.source(s), cdir, Path(mdir) if mdir else None,
                                song=s["id"])
                s.pop("_mvsep_dir", None)
            except Exception as exc:          # the type only: job.json outlives the audio
                self.refuse(s, ANALYSIS_REASONS.get(str(exc)) or f"analysis failed ({type(exc).__name__})")
                continue
            why = str((rec.get("chorus") or {}).get("reason", ""))       # the engine answers instead of raising
            verdict = next((text for key, text in ANALYSIS_REASONS.items() if why.startswith(key)), None)
            if verdict:
                self.refuse(s, verdict)
                continue
            self.stage("analysis", progress=(i + 0.5) / len(todo),
                       detail=f"song {i + 1} of {len(todo)}: {s['title']} (sections)")
            rec, st = self.refine_analysis(s, cdir, rec)
            self.recs[s["id"]] = rec
            occ = (rec.get("chorus") or {}).get("occurrences") or []
            s["bpm"] = round(float(rec.get("grid", {}).get("bpm", 0.0)), 1) or None
            s["choruses"] = len((st or {}).get("choruses") or occ)     # the DJ edit plays structure.json
            s["status"], s["analysed"] = "analysed", True
            if not s["choruses"]:
                self.refuse(s, "no chorus found, so there is no place to mix out of it")
                continue
            self.stage("analysis", progress=(i + 1) / len(todo))
        self.need(self.ok(), "after analysis")
        self.stage("analysis", state="done", progress=1.0, detail="")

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
        self.need(self.profiles, "after profiling")
        self.resolve_requested_ends()
        self.measure_played_minutes()
        self.choose_order()

    def profile_songs(self) -> None:
        for i, s in enumerate(self.ok()):
            try:
                prof = dict(self.step("profile", self.eng.profile, s["id"], self.jd / "work", song=s["id"]))
            except Exception as exc:
                self.refuse(s, f"key/energy profile failed ({type(exc).__name__})")
                continue
            prof["id"], prof["title"] = s["id"], s["title"]   # the display title, not the file's
            s["key"], s["key_name"], s["energy"] = prof.get("camelot"), prof.get("key"), prof.get("energy")
            self.profiles.append(prof)
            self.stage("planning", progress=0.8 * (i + 1) / len(self.by_id))

    def resolve_requested_ends(self) -> None:
        ids = {p["id"] for p in self.profiles}
        self.start = self.req.get("start") if self.req.get("start") in ids else None
        self.end = self.req.get("end") if self.req.get("end") in ids else None
        for which, val in (("start", self.req.get("start")), ("end", self.req.get("end"))):
            if val and val not in ids:
                self.log(f"requested {which} song is not usable; ignoring that request")
        if self.start and self.start == self.end:
            self.end = None

    def measure_played_minutes(self) -> None:
        ids = {p["id"] for p in self.profiles}
        # DJ-edit lengths (DJAI-482): intro + verse 1 .. chorus 2; songs over 120 s are left out below (DJAI-075)
        self.played = {sid: float(self.eng.played_minutes(self.recs[sid], work_dir=self.tracks / sid)) for sid in ids}
        self.drop_over_limit(ids)
        est = (self.job.get("order") or {}).get("estimate")
        if est:          # for the owner: how the songs' analysed length compares with the estimate the customer was quoted
            self.log(f"the songs play {sum(self.played.values()):.0f} min before overlaps; the order estimated a mix "
                     f"of {est['length']} ({est['low_length']} to {est['high_length']})")

    def drop_over_limit(self, ids: set[str]) -> None:
        """Every track is heard for at most ``planning.MAX_TRACK_S`` (owner, 3 Dec 2026). The edit keeps the song's order
        and skips no section (DJAI-482), so a song that is longer than the limit cannot be made to fit and is
        left out here (the render never sees it) rather than played too long."""
        span = getattr(self.eng, "edit_span_s", None)
        if not callable(span):
            return
        for sid in sorted(ids):
            try:
                s = span(self.recs[sid], work_dir=self.tracks / sid)
            except Exception:          # noqa: BLE001 - a plan that cannot be made is the renderer's to refuse
                continue
            if s is not None and s > MAX_TRACK_S + PLAN_TOL_S:
                self.refuse(self.by_id[sid], "it cannot be shortened to the 2 minutes every track gets in a mix")
                self.played.pop(sid, None)
        self.profiles = [p for p in self.profiles if p["id"] in self.played]
        self.need(self.profiles, "after the 2-minute limit")

    def choose_order(self) -> None:
        req, by_id = self.req, self.by_id
        # The set is bound to what was priced and held (``self.minutes``: the estimate shown, held on the card, owner 3 Dec 2026: the customer never pays more than that price, so the planner targets it). The planner counts
        # played minutes before the overlaps (0.90 to 1.19 per mix minute in the renders, 1.13 pooled), so ``hold x
        # PLAYED_PER_MIX`` expects the mix to stay inside the hold and keeps the songs that fit. The worst recorded render
        # would still reach about 1.25 x the hold: that is our GPU cost, never the customer's bill (never above the
        # hold). A ceiling that held every render inside the hold (hold / 1.11 played) drops about 15% of the songs of
        # nearly every order.
        planned = plan_set(self.profiles, self.played, shape=req.get("shape", "build"), start=self.start,
                           end=self.end, minutes=(self.minutes or self.settings.max_minutes) * pricing.PLAYED_PER_MIX)
        plan = planned["plan"]
        for u in plan.get("unplaced") or []:
            if u["id"] in by_id:
                by_id[u["id"]]["status"] = "unplaced"
                by_id[u["id"]]["error"] = u.get("reason")
        for d in planned["dropped"]:
            by_id[d["id"]]["status"] = "not_used"
            by_id[d["id"]]["error"] = d["reason"]
        self.order = planned["order"]
        if len(self.order) < 2:
            raise JobError("Fewer than two of these songs can be joined into a mix. "          # DJAI-272: no rule named
                           "Add songs that are closer in tempo.")
        atomic_write_json(self.out / "set_plan.json", {"order": self.order, "plan": plan,
                                                       "requested": {"shape": req.get("shape"),
                                                                     "start": self.start, "end": self.end,
                                                                     "minutes": self.minutes}})
        self.log("order: " + " → ".join(by_id[s]["title"] for s in self.order))
        self.stage("planning", state="done", progress=1.0,
                   detail=f"{len(self.order)} songs, ≈{planned['estimated_minutes']:.0f} min")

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
            paths = [self.source(self.by_id[sid]) for sid in self.order]
            try:
                with self.mark_scope():
                    report = self.step("render", functools.partial(self.eng.render, **self.render_kwargs()),
                                       paths, self.tracks, self.out)
                break
            except ValueError as exc:
                bad = next((sid for sid in self.order if re.match(rf"^\s*{sid}(\.\w+)?\b", str(exc))
                            or f"{sid}→" in str(exc) or f"→{sid}" in str(exc)), None)
                if bad is None or attempt == RENDER_ATTEMPTS - 1 or len(self.order) <= 2:
                    raise JobError(f"Rendering failed: {exc}") from None
                self.by_id[bad]["status"], self.by_id[bad]["error"] = "refused", f"renderer: {exc}"
                self.order = [s for s in self.order if s != bad]
                self.log(f"renderer refused {self.by_id[bad]['title']} ({exc}); retrying without it")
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
        """The customer's clean/explicit choice, passed to a renderer that takes it (``LeanEngine.render(version=...)``;
        it changes nothing yet: the clean edit is built separately)."""
        takes = "version" in inspect.signature(self.eng.render).parameters
        return {"version": self.job.get("version")} if takes else {}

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
        result["clean_status"] = (report.get("clean") or {}).get("status")          # the clean renderer's contract: "ok" or "failed" (analysis/clean_edit.py, PR #372); None when nothing clean was made
        result.update(download_url=f"/api/jobs/{job['id']}/mix.mp3",
                      minutes_requested=minutes, order=order, preset=job.get("preset", "dj"),
                      version=job.get("version"),
                      shape=req.get("shape"), shape_text=req.get("shape_text"), start=self.start, end=self.end,
                      skipped=[{"id": s["id"], "title": s["title"], "reason": s.get("error")}
                               for s in self.songs if s["status"] in ("refused", "unplaced", "not_used")],
                      master=report.get("master"), analysis_fallbacks=self.fallbacks)
        # DJAI-064: tell the client about every tempo cut (and any song left out), in words
        result["transitions_summary"] = [
            {"from": t["from"], "to": t["to"], "type": t.get("transition", "blend")}
            for t in report.get("transitions") or []]
        notes = tempo_cut_notes(report, self.by_id)
        notes += left_out_notes(self.songs)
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
        if self.job.get("version") == "clean" and result.get("clean_status") != "ok":
            # owner's rule: a clean order is never shipped explicit. Until the clean renderer (PR-9) reports clean status ok,
            # a clean order is held like a failed track and never delivered.
            review.update(held=True, hold_reason="a clean version was ordered and the render is not confirmed clean",
                          blocking=int(review.get("blocking") or 0) + 1)
            self.log("clean version ordered but the render is not confirmed clean: holding the mix")
        with self.mgr._lock:
            self.job["result"] = result
            self.job["review"] = review
            self.job["quality"] = quality_summary(review, self.settings)
        self.stage("rendering", state="done", progress=1.0, detail=result["duration"])
        self.log(f"mix ready: {result['duration']}, {len(self.order)} songs")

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
