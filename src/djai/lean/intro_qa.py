"""Post-render QA validator for an intro or outro edit (INTROS-V2 plan section 9, DJAI-381).

``validate(edit)`` runs four gate checks (a fifth, ``tease``, when the edit has a melody tease) on a rendered edit and, if asked, writes a diagnostic PNG. A failed gate means
the edit is refused or falls back; it never goes to a human (DJAI-352).

1. ``grid``      attack-refined beats of the first 45 s: beat 1 near the pre-roll, the song entry on a beat, steady intervals;
2. ``splice``    click at every splice against the same beat position one bar earlier;
3. ``loudness``  intro vs the first 16 bars of the body, whole-file true peak and LUFS vs the source;
4. ``mud``       300 Hz-3 kHz over 40-120 Hz against the chorus, and low-end L/R correlation;
5. ``tease``     (PR-3, only with a tease) no energy under 180 Hz, no vocal-stem energy in the tease's source window.
6. ``transition`` (DJAI-408, when ``Edit.effects`` is set) the intro leaves its steady state at least one bar before the entry;
7. ``fx_audible`` (DJAI-408, when ``Edit.effects`` is set) every effect the pick claims shows its signature in the render.

Every threshold is a **starting value** (``[owner]`` = the owner's number, ``[mine]`` = chosen here, to be measured on
the benchmark and changed only with numbers). A check that cannot judge (too few usable attacks, a body with no audio)
**fails closed**. Reused, not copied: ``analysis.attack.attack_times``, ``analysis.gridaudit.audit`` (``grid_qa``),
``fades.correlation``, ``loudness._lufs``, ``audio_io.true_peak_dbtp`` and the ``analysis.spectrum`` strip (PNG).

Limits: heuristics on one signal, not a listening result. The grid is re-tracked by the caller (the tracker's beats go in
``Edit.beats``); this module only refines them to attacks. The PR #385 mono-fold block is not on main, so the low-end
correlation here is the only stereo check.
"""
from __future__ import annotations

import tempfile
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfilt, sosfiltfilt

from . import audio_io
from .analysis import attack, gridaudit, spectrum
from .fades import correlation
from .intro_anchor import grid_fit_check
from .loudness import _lufs

# --- thresholds: starting values ---------------------------------------------------------
PREROLL_S = 0.010                 # rule 9 pre-roll in front of beat 1
GRID_WINDOW_S = 45.0              # re-track this much of the export
KICK_BAND = (20.0, 150.0)
KICK_TAU_MS = 2.0              # [DJAI-428] the loop placement (intro_loop.ATTACK_TAU_MS) and the review measure attacks with it
FIRST_BEAT_TOL_S = 0.050          # [owner DJAI-445] every timing-alignment tolerance is 50 ms (was 15 ms)
ENTRY_TOL_S = 0.050               # [owner DJAI-445] 50 ms (was 5 ms; 2 ms refused real audio, where attack detection jitters a few ms, song 05)
TIMING_NOTE_S = 0.025             # [owner DJAI-445] a measured timing error above this is reported as an advisory note, never a failure
HANDOVER_BANDS = {"sub": (30.0, 100.0), "low": (100.0, 400.0), "mid": (400.0, 4000.0)}
HANDOVER_BARS = 2                 # the song's first bars the bed is compared with (the render trims to the same window)
HANDOVER_DB = 4.0                 # [proposal] per band, the loop bed may be at most this much over the first beats of the song
HANDOVER_LOW_DB = 12.0            # [proposal] ... and at most this much under it (a drums-only bed under a song that brings its bass and voice in is natural)
DROPOUT_S = 0.050                 # analysis window
DROPOUT_SLACK_S = 0.050           # [proposal] a silent run longer than the loop's own longest gap by more than this is a hole ...
DROPOUT_DBFS = -60.0              # ... (silent = a 50 ms window under this level), unless it is the specified last-beat mute or the source has it
ENTRY_OWN_ATTACK_S = 0.120        # the entry beat's own attack counts when it is this close to where the entry should be (more than twice the 50 ms entry tolerance, DJAI-445: at 60 ms a 55-70 ms error fell back to the fitted line and read as 0; still under half a beat)
KICK_FLOOR_DBFS = -50.0           # [proposal] kick-band (20-150 Hz) RMS of the first 45 s under this: nothing to track, fails closed
MIN_VALID_BEATS = 8               # [proposal] fewer beats with an attack than this: the check cannot judge, it fails closed
SPLICE_HALF_S = 0.050             # [owner DJAI-447] measurement window 50 ms either side of a splice (was +-5 ms); the click check (intro_review.click_count, intro_verdict CLICK_MAX) keeps its own 5 ms zone
SPLICE_RATIO_MAX = 1.5            # [owner] 1.5, in the kick-safe form (against one bar earlier)
HF_HZ = 12000.0
HF_MARGIN_DB = 3.0                # [mine]
LUFS_BAND = (-2.5, 0.5)           # [owner] intro minus body
FILE_LUFS_TOL = 1.0               # [plan 7.7] whole file vs source
PEAK_CEIL_DBTP = -1.0             # [owner DJAI-447] one ceiling, -1 dBTP, for the intro we generate (was -0.3 and source + 0.1); peaks in the untouched song body are a note
BODY_BARS = 16
MUD_MARGIN_DB = 6.0               # [mine] "clearly lower"
MUD_BAND = (300.0, 3000.0)
LOW_BAND = (40.0, 120.0)
LOWEND_HZ = 150.0
LOWEND_CORR_MIN = 0.85            # [owner]
LOW_BAND2 = (20.0, 80.0)          # [mine] sub: where an HPF sweep or a bass drop-out must show; generated layers are high-passed at 120 Hz (R2, 4th order), so only a faint leak reaches here
MID_BAND = (300.0, 4000.0)
HIGH_BAND = (4000.0, 12000.0)
FILL_BAND = (300.0, 12000.0)      # what an effect leaves in the beat where the loop is muted
RAMP_MIN_BARS = 1.0               # [DJAI-408, owner: "sudden switch"] the intro leaves its steady state >= 1 bar before the entry ...
RAMP_DROP_DB = 6.0                # [mine] ... a band is "left" when it is this far under its steady level
STEADY_GAP_BARS = 2.5             # [mine] the steady level is the median over the intro up to this long before the entry
SWEEP_DROP_DB = 8.0               # [proposal, no data; was 12 (a guess): a false 'inaudible' flag drops the effect the owner asked for] HPF sweep: low+sub falls this far by the beat before the mute ...
SWEEP_MID_FRAC = 1 / 3            # ... and a third of that by one bar before the entry (progressive, not a notch)
SWEEP_BACKSLIDE_DB = 3.0          # ... and never climbs back by more than this on the way
SWEEP_RESTORE_DB = 6.0            # the low band is back at the entry by this much over its level just before the mute
WIDTH_BAND = (2000.0, 8000.0)
GAP_DB = -60.0                    # [DJAI-405, DJAI-408] no run of frames under this ...
GAP_MAX_S = 0.05                  # ... this long before the entry (a bare mute is a silent gap)
GAP_FRAME_S = 0.005
GAP_SLACK_S = 0.05                # a loop that is silent between its hits may have a gap up to twice its steady one plus this near the entry
WIDTH_DROP_DB = 4.0               # [proposal, no data; was 6 (a guess)] width collapse: Side/Mid falls this far by the beat before the mute (2 dB by one bar out)
DROPOUT_DROP_DB = 6.0             # [mine] bass drop-out: low+sub in the two drop beats vs the beat before them
SWELL_RISE_DB = 2.0               # [proposal, no data; was 3 (a guess)] suck-back: the swell rises this much across the muted beat ...
SWELL_LOUD_DBFS = -30.0           # ... unless something (a vocal pickup) already fills the beat at this level
FILL_FLOOR_DBFS = -55.0           # [mine] something is heard in the muted beat (riser, roll, swell, scratch, echo)
FX_FRAME_BEATS = 1.0              # band levels are measured on one-beat frames (a kick per frame, so the series is smooth), hop a quarter beat
FILL_FRAME_BEATS = 0.5            # ... except the fill in the muted beat, on half a beat
_EPS = 1e-12


@dataclass
class Edit:
    """A rendered edit and what the validator needs to know about it.

    ``audio`` (frames, 2) at ``rate``; ``beats`` the re-tracked beat times of the export (s); ``entry_s`` where the song
    (bar ``N+1``) starts; ``splices_s`` the seam times; ``source`` the unedited song, for the whole-file comparisons;
    ``chorus_s`` an optional ``(start, end)`` of a chorus in the body; ``skip_s`` spans (pickups, DJ drops) left out of
    the mud ratio."""
    audio: np.ndarray
    rate: int
    bpm: float
    beats: np.ndarray
    entry_s: float
    splices_s: list = field(default_factory=list)
    source: np.ndarray | None = None
    chorus_s: tuple | None = None
    skip_s: list = field(default_factory=list)
    tease: np.ndarray | None = None           # the melody-tease layer on the export's time axis (PR-3), or None
    tease_vocal: np.ndarray | None = None     # the vocal-stem slice under the tease's source window and overhang
    tease_low_exempt: bool = False            # a root-note (bass) tease holds low frequencies by design
    effects: list | None = None               # DJAI-408: the effects that were APPLIED (None = legacy edit, the two gates are skipped)
    source_lead_s: float = 0.0                # seconds of the source before the song's first sample that ``source`` also holds (the entry window needs them)
    bed: np.ndarray | None = None             # the loop bed before the mute and the FX: the handover is judged on it, since the FX change the last bars on purpose
    loop_gap_s: float = 0.15                  # the longest silent run of the loop material itself (render measures it; the default suits hand-made edits)

    @property
    def bar_s(self) -> float:
        return 4 * 60.0 / self.bpm

    @property
    def source_body(self) -> np.ndarray | None:
        """The source from the song's first sample on (``source`` without its lead)."""
        return None if self.source is None else self.source[int(round(self.source_lead_s * self.rate)):]


def where_text(t: float, entry_s: float, bar_s: float) -> str:
    """``12.345 s (bar 5 beat 2)``: the time in the output and its bar.beat (DJAI-437). Bar 1 starts ``round(entry/bar)``
    bars before the switch, so the switch is bar N+1 beat 1 of an N-bar intro; a time before bar 1 reads as bar 0 or less."""
    if not bar_s or bar_s <= 0:
        return f"{t:.3f} s"
    n = int(round(entry_s / bar_s))
    k = (t - (entry_s - n * bar_s)) / bar_s
    bar = int(np.floor(k + 1e-9))
    beat = int(np.floor((k - bar) * 4 + 1e-9)) + 1
    return f"{t:.3f} s (bar {bar + 1} beat {min(beat, 4)})"


@dataclass
class CheckResult:
    id: str
    passed: bool
    measured: dict
    limit: str
    detail: str = ""
    notes: list = field(default_factory=list)      # advisory notes that never fail the check (DJAI-444/445), each with its exact measurement

    def to_json(self) -> dict:
        return {"id": self.id, "passed": bool(self.passed), "measured": self.measured, "limit": self.limit,
                "detail": self.detail, "notes": list(self.notes)}


# DJAI-435 (owner, 5 Dec 2026): mud and loudness are advisory. They are measured and reported (``QAReport.advisory``, the
# report's "advisory" list) but never fail a song, refuse an intro, trigger a fallback tier, or veto a last-bar build or
# effect; the owner's findings are the last bar and the missing effect, never mud or loudness.
ADVISORY = ("mud", "loudness")


@dataclass
class QAReport:
    checks: dict[str, CheckResult]
    png: str | None = None

    @property
    def passed(self) -> bool:
        """Every blocking check passed (``ADVISORY`` checks are measured and reported, never blocking: DJAI-435)."""
        return not self.failed

    @property
    def failed(self) -> list[str]:
        return [k for k, c in self.checks.items() if not c.passed and k not in ADVISORY]

    @property
    def advisory(self) -> list[str]:
        """The advisory checks that did not pass (DJAI-435): reported beside the result, never a failure."""
        return [k for k, c in self.checks.items() if not c.passed and k in ADVISORY]

    @property
    def reasons(self) -> list[dict]:
        """Every failure, advisory miss and note in plain words (DJAI-437): ``{"check", "kind", "text"}`` with kind
        ``failure`` (blocking), ``advisory`` (mud, loudness: DJAI-435) or ``note``. A failure or advisory text carries the
        check name, the measured value, the limit, the time and the bar.beat (from the check's ``detail`` and ``limit``)."""
        out = []
        for k, c in self.checks.items():
            if not c.passed:
                kind = "advisory" if k in ADVISORY else "failure"
                out.append({"check": k, "kind": kind, "text": f"{k} ({kind}): {c.detail or 'did not pass'} [limit: {c.limit}]"})
            out += [{"check": k, "kind": "note", "text": f"{k} (note): {n}"} for n in c.notes]
        return out

    @property
    def reason_text(self) -> str:
        """One line per reason, for the report and the ``reason`` field (never a bare check id)."""
        return "; ".join(r["text"] for r in self.reasons if r["kind"] == "failure")

    def to_json(self) -> dict:
        return {"passed": self.passed, "failed": self.failed, "advisory": self.advisory, "png": self.png,
                "reasons": self.reasons, "checks": {k: c.to_json() for k, c in self.checks.items()}}


def _mono(x: np.ndarray) -> np.ndarray:
    return audio_io.to_mono(x).astype(np.float64)


def _band_rms_db(x: np.ndarray, rate: int, band: tuple[float, float]) -> float:
    sos = butter(4, [band[0], min(band[1], 0.45 * rate)], btype="band", fs=rate, output="sos")
    y = sosfilt(sos, _mono(x))
    return float(10 * np.log10(np.mean(y * y) + _EPS))


# --- 1 grid ------------------------------------------------------------------------------

def refine_beats(edit: Edit) -> np.ndarray:
    """Attack-refined times of the beats inside the first ``GRID_WINDOW_S`` (NaN where there is no usable attack)."""
    b = np.asarray(edit.beats, float)
    b = b[b <= GRID_WINDOW_S]
    head = edit.audio[:int((GRID_WINDOW_S + 0.5) * edit.rate)]
    return attack.attack_times(head, edit.rate, b, band=KICK_BAND, tau_ms=KICK_TAU_MS)


def check_grid(edit: Edit) -> CheckResult:
    limit = (f"beat 1 within {FIRST_BEAT_TOL_S * 1e3:g} ms of the {PREROLL_S * 1e3:g} ms pre-roll; entry a whole number of bars "
             f"({ENTRY_TOL_S * 1e3:g} ms) from beat 1; the attack-placed intro beats fit one grid line "
             f"(`intro_anchor.grid_fit_check`: median/p90 residual, outliers tolerated, at least {MIN_VALID_BEATS} beats with an attack)")
    t = refine_beats(edit)
    beats = np.asarray(edit.beats, float)
    beats = beats[beats <= GRID_WINDOW_S]
    n = len(t)
    usable = t[np.isfinite(t)]
    m: dict = {"n_beats": int(n), "usable_share": round(len(usable) / n if n else 0.0, 3)}
    period = 60.0 / edit.bpm
    # the intro's own beats decide the grid; the song's body after the entry is judged by the plan, so its fit is info only
    is_intro = beats < edit.entry_s - 0.5 * period
    fit = grid_fit_check(t[is_intro], period, min_valid=MIN_VALID_BEATS)
    body = grid_fit_check(t[~is_intro], period, min_valid=MIN_VALID_BEATS)
    keys = ("n_valid", "n_outliers", "median_abs_ms", "p90_ms", "ok", "reason")
    m["grid_fit"] = {k: fit[k] for k in keys}
    m["grid_fit_body_info"] = {k: body[k] for k in keys}
    kick_db = _band_rms_db(edit.audio[:int(GRID_WINDOW_S * edit.rate)], edit.rate, KICK_BAND)
    m["kick_band_dbfs"] = round(kick_db, 1)
    if n < 8 or fit["line"] is None or kick_db < KICK_FLOOR_DBFS:
        return CheckResult("grid", False, m, limit, f"cannot judge: {n} beats, kick-band level {kick_db:.1f} dBFS (floor {KICK_FLOOR_DBFS:g}), "
                                                    f"{fit['n_valid']} intro beats with an attack (need {MIN_VALID_BEATS}): too few usable attacks or no "
                                                    "kick-band energy to place them on (fails closed)")
    first_err = float(usable[0] - PREROLL_S)
    # the entry beat's own attack when it has one within 60 ms of where it should be; otherwise the fitted line of the
    # intro beats, folded to the nearest whole bar. Never a different beat's attack.
    t0, step = fit["line"]
    k = int(np.argmin(np.abs(beats - edit.entry_s)))
    own = t[k] if np.isfinite(t[k]) and abs(t[k] - edit.entry_s) <= ENTRY_OWN_ATTACK_S else None
    if own is not None:
        span = float(own - usable[0])
        tol = ENTRY_TOL_S
        m["entry_from"] = "its own attack"
    else:
        span = float(edit.entry_s - t0)
        tol = ENTRY_TOL_S
        m["entry_from"] = "the intro's fitted line"
    entry_err = span - round(span / edit.bar_s) * edit.bar_s
    m.update(first_beat_error_ms=round(first_err * 1e3, 3), entry_error_ms=round(entry_err * 1e3, 3))
    try:       # grid_qa as a second witness: reported, not a gate
        sm = gridaudit.audit(edit.audio[:int(GRID_WINDOW_S * edit.rate)], edit.rate, usable)["summary"]
        m["grid_qa"] = {"ok_share": sm["ok_share"], "flagged": sm["flagged"]}
    except Exception:    # a witness must never break the gate
        m["grid_qa"] = None
    fails, notes = [], []
    w_first, w_entry = where_text(float(usable[0]), edit.entry_s, edit.bar_s), where_text(edit.entry_s, edit.entry_s, edit.bar_s)
    if abs(first_err) > FIRST_BEAT_TOL_S:
        fails.append(f"beat 1 is {first_err * 1e3:+.1f} ms from the pre-roll (limit {FIRST_BEAT_TOL_S * 1e3:g} ms) at {w_first}")
    elif abs(first_err) > TIMING_NOTE_S:
        notes.append(f"beat 1 is {first_err * 1e3:+.1f} ms from the pre-roll at {w_first}: inside the {FIRST_BEAT_TOL_S * 1e3:g} ms limit, "
                     f"above the {TIMING_NOTE_S * 1e3:g} ms advisory level")
    if abs(entry_err) > tol:
        fails.append(f"song entry is {entry_err * 1e3:+.1f} ms off the bar grid of the intro (limit {tol * 1e3:g} ms) at {w_entry}")
    elif abs(entry_err) > TIMING_NOTE_S:
        notes.append(f"song entry is {entry_err * 1e3:+.1f} ms off the bar grid at {w_entry}: inside the {tol * 1e3:g} ms limit, "
                     f"above the {TIMING_NOTE_S * 1e3:g} ms advisory level")
    if not fit["ok"]:
        fails.append(f"the intro beats do not fit one grid line: {fit['reason']} (median {fit['median_abs_ms']} ms, p90 {fit['p90_ms']} ms, "
                     f"{fit['n_valid']} beats with an attack)")
    return CheckResult("grid", not fails, m, limit, "; ".join(fails), notes)


# --- 2 splice ------------------------------------------------------------------------------

def _max_diff(x: np.ndarray, a: float, b: float, rate: int) -> float:
    """Largest sample-to-sample step of ``x`` between ``a`` and ``b`` seconds."""
    i0, i1 = max(1, int(round(a * rate))), min(len(x), int(round(b * rate)))
    return float(np.max(np.abs(np.diff(x[i0 - 1:i1])))) if i1 - i0 > 1 else 0.0


def _hf_db(hp: np.ndarray, a: float, b: float, rate: int) -> float:
    seg = hp[max(0, int(round(a * rate))):int(round(b * rate))]
    return float(10 * np.log10(np.mean(seg * seg) + _EPS)) if len(seg) else -120.0


IDENTICAL_HALF_S = 0.005           # the "output is the source itself" test around the entry keeps +-5 ms (not a timing tolerance, DJAI-447)
SPLICE_GUARD_S = 0.001             # the build reference window ends this long before the splice: it never contains the join


def _after_half(edit: Edit, x: np.ndarray, s: float) -> float:
    """How far after the splice the window reaches. ``SPLICE_HALF_S`` (50 ms) both sides, except at the hand-over into the song when
    the output from 5 ms after the entry on is the source itself: that is the original's first hit (hotter than the loop's bar before
    it, song 06), not a join we made, so the window stops ``IDENTICAL_HALF_S`` after the entry. The join itself, a click at the entry
    sample, is inside both windows."""
    if edit.source is None or edit.source_lead_s <= 0 or abs(s - edit.entry_s) > 1e-3:
        return SPLICE_HALF_S
    r = edit.rate
    o0, o1 = int(round((s + IDENTICAL_HALF_S) * r)), int(round((s + SPLICE_HALF_S) * r))
    i0 = int(round(edit.source_lead_s * r)) + (o0 - int(round(edit.entry_s * r)))
    n = min(o1 - o0, len(x) - o0, len(edit.source) - i0)
    if n < int(0.005 * r) or i0 < 0:
        return SPLICE_HALF_S
    seg, src = x[o0:o0 + n], _mono(edit.source[i0:i0 + n])
    same = np.sqrt(np.mean((seg - src) ** 2)) <= 1e-3 * (np.sqrt(np.mean(src ** 2)) + _EPS)
    return IDENTICAL_HALF_S if same else SPLICE_HALF_S


def check_splice(edit: Edit) -> CheckResult:
    """Per splice: ``R = max|diff|`` of the +-5 ms window over the same window one bar earlier (the kick-safe form), plus
    the energy above 12 kHz. The owner's raw form (against the mean |diff| of the surrounding 50 ms) is reported."""
    limit = (f"R <= {SPLICE_RATIO_MAX:g}; >12 kHz energy <= reference + {HF_MARGIN_DB:g} dB (one bar earlier and the {2 * SPLICE_HALF_S * 1e3:g} ms "
             f"before the splice), in a +-{SPLICE_HALF_S * 1e3:g} ms window")
    x = _mono(edit.audio)
    hp = sosfiltfilt(butter(4, HF_HZ, btype="high", fs=edit.rate, output="sos"), x) if edit.rate > 2.4 * HF_HZ else \
        np.zeros_like(x)
    rows, fails = [], []
    for s in edit.splices_s:
        ref_t = s - edit.bar_s
        if ref_t - SPLICE_HALF_S < 0:
            rows.append({"t_s": round(float(s), 4), "skipped": "no bar before it"})
            continue
        if edit.source is not None and edit.source_lead_s > 0:
            # where the output in the window is the source itself (the crossfade ended before it) there is no splice to judge
            # (this identity test keeps its own +-5 ms: it asks whether the crossfade ended before the entry, which the caller's source lead
            # of 20 ms can show; it is not a timing tolerance)
            h = IDENTICAL_HALF_S
            i = int(round((s - h - edit.entry_s + edit.source_lead_s) * edit.rate))
            j = i + int(round(2 * h * edit.rate))
            o0 = int(round((s - h) * edit.rate))
            if i >= 0 and j <= len(edit.source) and np.sqrt(np.mean((x[o0:o0 + j - i] - _mono(edit.source[i:j])) ** 2)) \
                    <= 1e-3 * (np.sqrt(np.mean(_mono(edit.source[i:j]) ** 2)) + _EPS):
                rows.append({"t_s": round(float(s), 4), "identical_to_source": True})
                continue
        after = _after_half(edit, x, s)
        win = lambda c: (c - SPLICE_HALF_S, c + after, edit.rate)                    # noqa: E731
        md, md_ref = _max_diff(x, *win(s)), _max_diff(x, *win(ref_t))
        hf, hf_ref = _hf_db(hp, *win(s)), _hf_db(hp, *win(ref_t))
        # a deliberate build (riser, sweep) runs right up to the switch: it is judged against the 50 ms window just before the splice
        # window as well as one bar earlier, and the louder of the two is the reference, so a build is not a click while a jump out
        # of a quiet moment, or a spike over the build itself, still is. The build window is the 100 ms before the join and stops
        # SPLICE_GUARD_S short of it, so it never holds the click it is a reference for.
        if s - 2 * SPLICE_HALF_S >= 0:
            near = (s - 2 * SPLICE_HALF_S, s - SPLICE_GUARD_S, edit.rate)
            md_ref, hf_ref = max(md_ref, _max_diff(x, *near)), max(hf_ref, _hf_db(hp, *near))
        ratio = md / max(md_ref, 1e-9)
        i0, i1 = int((s - 0.05) * edit.rate), int((s + 0.05) * edit.rate)
        raw = md / max(float(np.mean(np.abs(np.diff(x[max(i0, 0):i1])))), 1e-9)
        rows.append({"t_s": round(float(s), 4), "ratio": round(ratio, 3), "hf_db_over_ref": round(hf - hf_ref, 2),
                     "raw_owner_ratio": round(raw, 2)})
        if ratio > SPLICE_RATIO_MAX or hf - hf_ref > HF_MARGIN_DB:
            fails.append(f"splice at {where_text(s, edit.entry_s, edit.bar_s)}: max sample jump is {ratio:.2f}x the reference (limit {SPLICE_RATIO_MAX:g}), "
                         f"energy above {HF_HZ / 1e3:g} kHz is {hf - hf_ref:+.1f} dB over it (limit {HF_MARGIN_DB:g}), in a +-{SPLICE_HALF_S * 1e3:g} ms window")
    return CheckResult("splice", not fails, {"splices": rows}, limit, "; ".join(fails))


# --- 3 loudness ------------------------------------------------------------------------------

def true_peak(x: np.ndarray, rate: int) -> float:
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "tp.wav"
        audio_io.save_wav(p, np.asarray(x, np.float32), rate)
        return audio_io.true_peak_dbtp(p)


def check_loudness(edit: Edit) -> CheckResult:
    """Advisory (DJAI-435). The true-peak ceiling is -1 dBTP, one rule, on the intro we generate (``audio[:entry]``, DJAI-447); a
    peak in the untouched song body is a note with its time and bar.beat (DJAI-444), not a failure."""
    limit = (f"intro - body in {LUFS_BAND[0]:g}..{LUFS_BAND[1]:+g} LU; true peak of the intro <= {PEAK_CEIL_DBTP:g} dBTP "
             f"(the song body's peak is a note); file LUFS within +-{FILE_LUFS_TOL:g} of the source")
    r = edit.rate
    e = int(round(edit.entry_s * r))
    intro, body = edit.audio[:e], edit.audio[e:e + int(BODY_BARS * edit.bar_s * r)]
    li, lb = _lufs(intro, r), _lufs(body, r)
    m: dict = {"intro_lufs": None if li is None else round(li, 2), "body_lufs": None if lb is None else round(lb, 2)}
    if li is None or lb is None:
        return CheckResult("loudness", False, m, limit, f"cannot judge: intro ({len(intro) / r:.2f} s) or body ({len(body) / r:.2f} s) too short or silent "
                                                         "(fails closed)")
    delta = li - lb
    peak = true_peak(edit.audio, r)
    intro_peak = true_peak(intro, r)
    m.update(intro_minus_body_lu=round(delta, 2), true_peak_dbtp=round(peak, 2), intro_true_peak_dbtp=round(intro_peak, 2))
    fails, notes = [], []
    if not LUFS_BAND[0] <= delta <= LUFS_BAND[1]:
        fails.append(f"intro is {delta:+.1f} LU from the body (limit {LUFS_BAND[0]:g}..{LUFS_BAND[1]:+g} LU), measured over the whole intro 0 to "
                     f"{where_text(edit.entry_s, edit.entry_s, edit.bar_s)}")
    if intro_peak > PEAK_CEIL_DBTP:
        fails.append(f"true peak of the intro is {intro_peak:.2f} dBTP (limit {PEAK_CEIL_DBTP:g} dBTP), somewhere in 0 to "
                     f"{where_text(edit.entry_s, edit.entry_s, edit.bar_s)}")
    if len(edit.audio) > e:
        body_peak = true_peak(edit.audio[e:], r)
        m["body_true_peak_dbtp"] = round(body_peak, 2)
        if body_peak > PEAK_CEIL_DBTP:
            notes.append(f"the song body peaks at {body_peak:.2f} dBTP, over {PEAK_CEIL_DBTP:g} dBTP; it is the original recording, not our intro")
    if edit.source is not None:
        sp, sl, fl = true_peak(edit.source_body, r), _lufs(edit.source_body, r), _lufs(edit.audio, r)
        m.update(source_true_peak_dbtp=round(sp, 2), file_minus_source_lu=None if sl is None or fl is None else
                 round(fl - sl, 2))
        if sl is not None and fl is not None and abs(fl - sl) > FILE_LUFS_TOL:
            fails.append(f"file loudness is {fl - sl:+.1f} LU from the source (limit +-{FILE_LUFS_TOL:g} LU), whole file")
    else:
        m["source"] = "not given: the intro peak and LUFS are compared with the ceiling only"
    return CheckResult("loudness", not fails, m, limit, "; ".join(fails), notes)


# --- 5 tease (PR-3) ------------------------------------------------------------------------

def check_tease(edit: Edit) -> CheckResult:
    """The melody tease holds no energy under 180 Hz (<= -30 dB re its total) and the vocal stem is near zero over the
    window it was cut from (``intro_tease.VOCAL_MAX_DB`` over the window plus overhang). A root-note tease is exempt from
    the low-end limit (it is a bass note); it is not exempt from the vocal rule. An empty layer or a missing vocal slice
    fails closed."""
    from .intro_tease import LOW_QA_DB, LOW_QA_HZ, VOCAL_MAX_DB, _ms_db
    limit = (f"energy under {LOW_QA_HZ:g} Hz <= {LOW_QA_DB:g} dB re the tease (melody tease only); vocal stem over the "
             f"source window <= {VOCAL_MAX_DB:g} dBFS")
    layer = edit.tease
    if layer is None or not np.any(layer):
        return CheckResult("tease", False, {}, limit, "no tease layer to judge (fails closed)")
    m: dict = {}
    fails = []
    x = _mono(layer)
    total = float(np.sum(x * x)) + _EPS
    low = float(np.sum(sosfilt(butter(8, LOW_QA_HZ, "low", fs=edit.rate, output="sos"), x) ** 2)) + _EPS
    m["low_db"] = round(10 * np.log10(low / total), 2)
    if edit.tease_low_exempt:
        m["low_end"] = "exempt (root-note bass stab)"
    elif m["low_db"] > LOW_QA_DB:
        fails.append(f"tease holds {m['low_db']:.1f} dB under {LOW_QA_HZ:g} Hz")
    if edit.tease_vocal is None:
        m["vocal_db"] = None
        if edit.tease_low_exempt:                 # a synthesised root note has no source window at all
            m["vocal"] = "n/a (synthesised root note: no source window)"
        else:
            fails.append("source window's vocal slice not given (fails closed)")
    else:
        m["vocal_db"] = round(_ms_db(_mono(edit.tease_vocal)), 2)
        if m["vocal_db"] > VOCAL_MAX_DB:
            fails.append(f"vocal stem {m['vocal_db']:.1f} dBFS in the tease window")
    return CheckResult("tease", not fails, m, limit, "; ".join(fails))


# --- 4 vocal / mud and low end -----------------------------------------------------------------

def _chorus(edit: Edit) -> np.ndarray | None:
    r = edit.rate
    if edit.chorus_s:
        return edit.audio[int(edit.chorus_s[0] * r):int(edit.chorus_s[1] * r)]
    body = edit.audio[int(edit.entry_s * r):]
    n = int(8 * edit.bar_s * r)
    if len(body) < n:
        return body if len(body) > r else None
    hop = int(edit.bar_s * r)
    best = max(range(0, len(body) - n + 1, hop), key=lambda i: float(np.mean(body[i:i + n] ** 2)))
    return body[best:best + n]


def _without(x: np.ndarray, rate: int, t0: float, spans: list) -> np.ndarray:
    keep = np.ones(len(x), bool)
    for a, b in spans:
        keep[max(0, int((a - t0) * rate)):max(0, int((b - t0) * rate))] = False
    return x[keep]


def check_mud(edit: Edit) -> CheckResult:
    limit = (f"R_mud(intro) <= R_mud(chorus) - {MUD_MARGIN_DB:g} dB; low-end (<{LOWEND_HZ:g} Hz) L/R correlation "
             f"> {LOWEND_CORR_MIN:g}")
    r = edit.rate
    intro = _without(edit.audio[:int(edit.entry_s * r)], r, 0.0, edit.skip_s)
    chorus = _chorus(edit)
    if len(intro) < r // 2 or chorus is None:
        return CheckResult("mud", False, {}, limit, f"cannot judge: intro {len(intro) / r:.2f} s or chorus too short (fails closed)")

    def r_mud(x):
        return _band_rms_db(x, r, MUD_BAND) - _band_rms_db(x, r, LOW_BAND)
    ri, rc = r_mud(intro), r_mud(chorus)
    sos = butter(4, LOWEND_HZ, btype="low", fs=r, output="sos")
    lo = sosfilt(sos, np.asarray(intro, np.float64), axis=0)
    rho = correlation(lo[:, 0], lo[:, 1])
    m = {"r_mud_intro_db": round(ri, 2), "r_mud_chorus_db": round(rc, 2), "lowend_correlation": round(rho, 3)}
    fails = []
    if ri > rc - MUD_MARGIN_DB:
        fails.append(f"intro R_mud {ri:.1f} dB is not {MUD_MARGIN_DB:g} dB under the chorus {rc:.1f} dB (limit: at most {rc - MUD_MARGIN_DB:.1f} dB), "
                     f"over the whole intro 0 to {where_text(edit.entry_s, edit.entry_s, edit.bar_s)}")
    if rho <= LOWEND_CORR_MIN:
        fails.append(f"low-end L/R correlation {rho:.2f} (limit above {LOWEND_CORR_MIN:g}), over the whole intro")
    return CheckResult("mud", not fails, m, limit, "; ".join(fails))


# --- 5 diagnostic PNG (not a gate) ---------------------------------------------------------------


# --- 6 transition span and 7 audible effects (DJAI-408) ---------------------------------------------------------
# Owner, songs 03, 04 and 31: "sudden switch and no effect". QA used to pass an intro whose "sweep" was a one-second
# notch beside the mute. These two gates measure the render itself, in numbers, on band-level series over the span before
# the entry; the pure functions (``hp_sweep_signature``, ``ramp_span_bars``) take plain ``(times, dB)`` series so a
# measured series can be tested without audio. Limits: heuristics on band energy, thresholds are starting values with no
# listening data behind them; they cannot say an effect sounds good, only that it is there.

def _interp(t: np.ndarray, db: np.ndarray, at: float) -> float:
    return float(np.interp(at, t, db))


def hp_sweep_signature(t, db, entry_s: float, bar_s: float, beat_s: float) -> dict:
    """HPF sweep: ``db`` is the low+sub level at times ``t`` (s). The level must fall progressively over the last two bars:
    by ``SWEEP_MID_FRAC * SWEEP_DROP_DB`` at one bar before the entry and ``SWEEP_DROP_DB`` at 2.5 beats before it (the
    last beat is the mute and a suck-back swell starts 2 beats out, so it is read before both), never climb back more than ``SWEEP_BACKSLIDE_DB`` on the way, and be back at the entry
    (``SWEEP_RESTORE_DB`` over the level before the mute; only when the series reaches past the entry)."""
    t, db = np.asarray(t, float), np.asarray(db, float)
    p0, pm, pe = entry_s - 2 * bar_s, entry_s - bar_s, entry_s - 2.5 * beat_s
    l0, lm, le = _interp(t, db, p0), _interp(t, db, pm), _interp(t, db, pe)
    path = np.interp(np.linspace(p0, pe, 12), t, db)
    back = float(np.max(path - np.minimum.accumulate(path)))
    out = {"drop_mid_db": round(l0 - lm, 2), "drop_end_db": round(l0 - le, 2), "backslide_db": round(back, 2),
           "restore_db": None}
    if t[-1] >= entry_s + 0.5 * beat_s:
        out["restore_db"] = round(_interp(t, db, entry_s + 0.5 * beat_s) - le, 2)
    out["ok"] = bool(out["drop_end_db"] >= SWEEP_DROP_DB and out["drop_mid_db"] >= SWEEP_MID_FRAC * SWEEP_DROP_DB
                     and back <= SWEEP_BACKSLIDE_DB and (out["restore_db"] is None or out["restore_db"] >= SWEEP_RESTORE_DB))
    return out


def ramp_span_bars(t, bands: dict, entry_s: float, bar_s: float, beat_s: float) -> dict:
    """How long before the entry the intro has been leaving its steady state. ``bands`` maps a name to its dB series at ``t``.
    The steady level of a band is its median over the intro up to ``STEADY_GAP_BARS`` before the entry; scanning back from
    the mute beat on a quarter-beat step, the span is the contiguous run in which at least one band sits ``RAMP_DROP_DB``
    or more under it. None when the intro is too short to hold a steady level of one bar (fail closed)."""
    t = np.asarray(t, float)
    hi = entry_s - STEADY_GAP_BARS * bar_s
    sel = (t >= 0.0) & (t <= hi)
    if hi - max(0.0, float(t[0])) < RAMP_MIN_BARS * bar_s or sel.sum() < 4:
        return {"span_bars": None, "ok": False}
    steady = {k: float(np.median(np.asarray(v, float)[sel])) for k, v in bands.items()}
    step = beat_s / 4
    k, n = 2, 0                       # frames are one beat long and centred: the last one that ends before the entry is 2 steps out
    while entry_s - k * step >= t[0]:
        at = entry_s - k * step
        if max(steady[b] - _interp(t, np.asarray(v, float), at) for b, v in bands.items()) < RAMP_DROP_DB:
            break
        n += 1
        k += 1
    span = (n + 1) * step / bar_s if n else 0.0          # distance from the entry to the centre of the earliest frame in the run
    return {"span_bars": round(span, 2), "ok": bool(span >= RAMP_MIN_BARS)}


def _band_series(x: np.ndarray, rate: int, band: tuple[float, float], t: np.ndarray, win_s: float) -> np.ndarray:
    sos = butter(4, [band[0], min(band[1], 0.45 * rate)], btype="band", fs=rate, output="sos")
    y = sosfilt(sos, x)
    e = np.concatenate([[0.0], np.cumsum(y * y)])
    a = np.clip(((t - win_s / 2) * rate).astype(int), 0, len(y))
    b = np.clip(((t + win_s / 2) * rate).astype(int), 0, len(y))
    return 10 * np.log10((e[b] - e[a]) / np.maximum(b - a, 1) + _EPS)


def _series(edit: Edit) -> tuple[np.ndarray, dict, np.ndarray]:
    """Band levels (dB) on a quarter-beat hop from the start to one beat after the entry, and the Side/Mid ratio (dB)."""
    rate, beat = edit.rate, 60.0 / edit.bpm
    end = int((edit.entry_s + 1.5 * beat) * rate)
    a = np.asarray(edit.audio[:end], np.float64)
    m = a.mean(axis=1) if a.ndim == 2 else a
    t = np.arange(FX_FRAME_BEATS * beat / 2, end / rate - FX_FRAME_BEATS * beat / 2, beat / 4)
    win = FX_FRAME_BEATS * beat
    bands = {"low": _band_series(m, rate, LOW_BAND2, t, win), "mid": _band_series(m, rate, MID_BAND, t, win),
             "high": _band_series(m, rate, HIGH_BAND, t, win),
             "fill": _band_series(m, rate, FILL_BAND, t, FILL_FRAME_BEATS * beat)}
    side = (a[:, 0] - a[:, 1]) / 2 if a.ndim == 2 else np.zeros(len(m))
    bands["_side"] = _band_series(side, rate, WIDTH_BAND, t, win)       # above the sweep's reach: it removes the mono bass and lifts Side/Mid
    bands["_mid"] = _band_series(m, rate, WIDTH_BAND, t, win)
    return t, bands, bands["_side"] - bands["_mid"]


def check_transition(edit: Edit) -> CheckResult:
    """No hard cut (DJAI-408): scanning back from the entry, some band (low+sub, mid, high) must sit 6 dB or more under the
    intro's steady level for a contiguous stretch of at least one bar. The mute beat counts (it is the last beat of it)."""
    t, bands, _ = _series(edit)
    r = ramp_span_bars(t, {k: bands[k] for k in ("low", "mid", "high")}, edit.entry_s, edit.bar_s, 60.0 / edit.bpm)
    w = where_text(edit.entry_s, edit.entry_s, edit.bar_s)
    if r["span_bars"] is None:
        detail = "the intro is too short to hold a steady level: cannot judge"
    elif not r["ok"]:
        detail = (f"the intro leaves its steady state only {r['span_bars']:g} bars before the entry at {w} "
                  f"(limit {RAMP_MIN_BARS:g} bar): a sudden switch")
    else:
        detail = ""
    return CheckResult("transition", r["ok"], {"span_bars": r["span_bars"]},
                       f"a band >= {RAMP_DROP_DB:g} dB under its steady level for >= {RAMP_MIN_BARS:g} bar before the entry", detail)


def _level_at(t, db, at):
    return _interp(t, db, at)


def fx_signature(effect: str, t: np.ndarray, bands: dict, sm_db: np.ndarray, edit: Edit) -> dict:
    """The signature of one effect in the render, measured on the band series. Every entry has ``ok``."""
    beat, bar, e = 60.0 / edit.bpm, edit.bar_s, edit.entry_s
    if effect == "hp_sweep":
        return hp_sweep_signature(t, bands["low"], e, bar, beat)
    if effect == "width_collapse":
        l0, lm, le = (_level_at(t, sm_db, x) for x in (e - 2 * bar, e - bar, e - 2.5 * beat))
        return {"drop_mid_db": round(l0 - lm, 2), "drop_end_db": round(l0 - le, 2),
                "ok": bool(l0 - le >= WIDTH_DROP_DB)}
    if effect == "bass_dropout":
        before, drop = _level_at(t, bands["low"], e - 3.5 * beat), _level_at(t, bands["low"], e - 1.5 * beat)
        return {"drop_db": round(before - drop, 2), "ok": bool(before - drop >= DROPOUT_DROP_DB)}
    fill = _level_at(t, bands["fill"], e - 0.25 * beat)
    if effect == "suck_back":
        rise = fill - _level_at(t, bands["fill"], e - 0.75 * beat)
        return {"rise_db": round(rise, 2), "fill_dbfs": round(fill, 2),
                "ok": bool(fill >= FILL_FLOOR_DBFS and (rise >= SWELL_RISE_DB or fill >= SWELL_LOUD_DBFS))}
    if effect == "vocal_echo":       # a support layer added to the running loop: not separable from it in the mix
        return {"measured": False, "ok": True}
    # riser, snare_roll, scratch: the loop is muted in the last beat, so energy there is the effect
    return {"fill_dbfs": round(fill, 2), "ok": bool(fill >= FILL_FLOOR_DBFS)}


def _fx_numbers(v: dict) -> str:
    return ", ".join(f"{k} {x}" for k, x in v.items() if k != "ok" and x is not None) or "nothing measurable"


def check_fx_audible(edit: Edit) -> CheckResult:
    """Every applied effect shows its signature (DJAI-408). A pass is not possible with an inaudible effect; with no effect
    applied the check passes and the ``transition`` gate carries the load."""
    t, bands, sm = _series(edit)
    sig = {fx: fx_signature(fx, t, bands, sm, edit) for fx in (edit.effects or [])}
    bad = [fx for fx, v in sig.items() if not v["ok"]]
    w = where_text(edit.entry_s, edit.entry_s, edit.bar_s)
    detail = "; ".join(f"{fx} not audible, measured {_fx_numbers(sig[fx])}, before the entry at {w}" for fx in bad)
    return CheckResult("fx_audible", not bad, sig,
                       f"each applied effect shows its signature (sweep {SWEEP_DROP_DB:g} dB, width {WIDTH_DROP_DB:g} dB, swell {SWELL_RISE_DB:g} dB "
                       "[proposal, no listening data]; docs/products/INTROS-V2.md)", detail)



def silent_runs(x: np.ndarray, rate: int, t0: float, t1: float) -> list:
    """Spans (start_s, length_s) inside ``[t0, t1]`` where 5 ms frames of the mono mix sit under ``GAP_DB`` dBFS."""
    n = int(GAP_FRAME_S * rate)
    a = int(t0 * rate)
    seg = _mono(x[a:int(t1 * rate)])
    k = len(seg) // n
    db = 10 * np.log10(np.mean(seg[:k * n].reshape(k, n) ** 2, axis=1) + _EPS)
    runs, i = [], 0
    while i < k:
        if db[i] < GAP_DB:
            j = i
            while j < k and db[j] < GAP_DB:
                j += 1
            runs.append((round(t0 + i * GAP_FRAME_S, 3), round((j - i) * GAP_FRAME_S, 3)))
            i = j
        else:
            i += 1
    return runs


def check_no_gap(edit: Edit) -> CheckResult:
    """No silent gap before the entry (DJAI-405/408): in the last ``STEADY_GAP_BARS`` bars before the entry no run of
    ``GAP_MAX_S`` or more under ``GAP_DB`` dBFS, and none longer than twice the longest silent run of the steady intro plus 50 ms
    (a gated drum stem is silent between hits by itself; the bare mute beat is far longer). A swell or riser that fills the
    muted beat removes the gap."""
    e, bar = edit.entry_s, edit.bar_s
    cut = e - STEADY_GAP_BARS * bar
    base = max([r[1] for r in silent_runs(edit.audio, edit.rate, 2 * PREROLL_S, max(cut, 2 * PREROLL_S))], default=0.0)
    limit = GAP_MAX_S if base < GAP_MAX_S else 2 * base + GAP_SLACK_S   # the sweep deepens the gaps of a gated drum stem
    runs = [r for r in silent_runs(edit.audio, edit.rate, max(cut, 2 * PREROLL_S), e - 0.003) if r[1] >= limit]
    first = runs[0] if runs else None
    detail = "" if not runs else (f"silent run of {max(r[1] for r in runs) * 1e3:.0f} ms under {GAP_DB:g} dBFS (limit {limit * 1e3:.0f} ms), first at "
                                  f"{where_text(first[0], e, bar)}")
    return CheckResult("no_gap", not runs, {"longest_s": max([r[1] for r in runs], default=0.0), "steady_longest_s": base,
                                            "runs": runs[:5]},
                       f"no run >= {GAP_MAX_S * 1000:g} ms (and none over twice the steady intro's own longest + 50 ms) under {GAP_DB:g} "
                       "dBFS in the last 2.5 bars before the entry", detail)


def diagnostic_png(edit: Edit, report: QAReport, out_dir: str | Path, stem: str = "edit") -> str:
    """Top: +-200 ms waveform around the song entry with the downbeat and the splice windows marked; bottom: the
    full-track spectrum strip. Written to ``out_dir`` as ``<stem>_qa.png``; never to Git."""
    import matplotlib                     # deferred: matplotlib is heavy and only the PNG needs it
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    r = edit.rate
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(11, 6), gridspec_kw={"height_ratios": [1, 1]})
    i0, i1 = max(0, int((edit.entry_s - 0.2) * r)), min(len(edit.audio), int((edit.entry_s + 0.2) * r))
    t = np.arange(i0, i1) / r
    a1.plot(t, _mono(edit.audio)[i0:i1], lw=0.6, color="0.2")
    a1.axvline(edit.entry_s, color="tab:red", lw=1, label="song entry")
    for s in edit.splices_s:
        if t[0] <= s <= t[-1]:
            a1.axvspan(s - SPLICE_HALF_S, s + SPLICE_HALF_S, color="tab:orange", alpha=0.3)
    a1.set_title(f"{stem}: junction +-200 ms  |  " + ("PASS" if report.passed else "FAIL " + ", ".join(report.failed)))
    a1.legend(loc="upper right")
    strip = spectrum.build_strip(edit.audio, r)
    if strip.get("status") == "ok":
        a2.imshow(strip["data"].T, origin="lower", aspect="auto", cmap="magma",
                  extent=[0, strip["data"].shape[0] / strip["fps"], 0, strip["data"].shape[1]])
        a2.axvline(edit.entry_s, color="w", lw=0.8)
    a2.set_xlabel("s")
    a2.set_ylabel("band")
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"{stem}_qa.png"
    fig.tight_layout()
    fig.savefig(path, dpi=80)
    plt.close(fig)
    return str(path)


def _silent_runs(x: np.ndarray, rate: int) -> list[tuple[float, float]]:
    """Runs (start s, end s) of 50 ms windows whose RMS is under ``DROPOUT_DBFS``, in whole-window steps."""
    w = int(DROPOUT_S * rate)
    n = len(x) // w
    db = 10 * np.log10(np.mean(_mono(x[:n * w]).reshape(n, w) ** 2, axis=1) + _EPS)
    quiet = np.concatenate(([False], db < DROPOUT_DBFS, [False]))
    edges = np.flatnonzero(np.diff(quiet.astype(int)))
    return [(a * DROPOUT_S, b * DROPOUT_S) for a, b in zip(edges[::2], edges[1::2])]


def check_dropout(edit: Edit) -> CheckResult:
    """No hole in the edit: no silence longer than the loop's own longest gap (+ 50 ms) before the entry, the last beat included
    (the mute is only allowed under a fill that plays in it), and none after the entry that the source does not have."""
    limit = (f"no silence (50 ms windows under {DROPOUT_DBFS:g} dBFS) longer than the loop's own longest gap + {DROPOUT_SLACK_S * 1e3:g} ms, "
             f"anywhere before the entry (a bare muted beat included); none in the song part that the source lacks")
    r = edit.rate
    e = int(round(edit.entry_s * r))
    fails = []
    holes = []
    for a, b in _silent_runs(edit.audio[:e], r):
        if b - a > edit.loop_gap_s + DROPOUT_SLACK_S:                # no exemption: a bare muted beat is a hole (owner, 4 Dec)
            holes.append((round(a, 3), round(b, 3)))
    if holes:
        fails.append(f"silence of {max(b - a for a, b in holes) * 1e3:.0f} ms in the intro, first at {where_text(holes[0][0], edit.entry_s, edit.bar_s)} "
                     f"(limit {(edit.loop_gap_s + DROPOUT_SLACK_S) * 1e3:.0f} ms: the loop's own longest gap {edit.loop_gap_s * 1e3:.0f} ms + {DROPOUT_SLACK_S * 1e3:g} ms)")
    if edit.source is not None:
        n = min(len(edit.audio) - e, len(edit.source_body))
        src_quiet = {round(a, 2) for a, _ in _silent_runs(edit.source_body[:n], r)}
        extra = [a for a, b in _silent_runs(edit.audio[e:e + n], r) if b - a > DROPOUT_SLACK_S and round(a, 2) not in src_quiet]
        if extra:
            fails.append(f"silence in the song part at {where_text(edit.entry_s + extra[0], edit.entry_s, edit.bar_s)} that the source does not have "
                         f"(limit {DROPOUT_SLACK_S * 1e3:g} ms)")
    return CheckResult("dropout", not fails, {"holes": holes}, limit, "; ".join(fails))


def check_handover(edit: Edit) -> CheckResult:
    """The intro hands over at the song's energy per band: sub, low and mid RMS of the loop bed (before the mute and the FX,
    which change the last bars on purpose; the last three audible beats before the entry when no bed is given) against the first
    two bars of the song, each at most 4 dB over and 12 dB under."""
    limit = f"sub/low/mid RMS of the loop bed no more than {HANDOVER_DB:g} dB over, and no more than {HANDOVER_LOW_DB:g} dB under, the first beats of the song"
    r = edit.rate
    e = int(round(edit.entry_s * r))
    beat = int(round(edit.bar_s / 4 * r))
    before = edit.audio[e - 4 * beat:e - beat - int(0.02 * r)] if edit.bed is None else edit.bed[int(0.02 * r):e]
    after = edit.audio[e:e + HANDOVER_BARS * 4 * beat]
    if len(before) < beat or len(after) < beat:
        return CheckResult("handover", False, {}, limit, "cannot judge: too little audio around the entry (fails closed)")
    m, fails = {}, []
    for name, band in HANDOVER_BANDS.items():
        d = _band_rms_db(before, r, band) - _band_rms_db(after, r, band)
        m[f"{name}_db"] = round(d, 2)
        if d > HANDOVER_DB or d < -HANDOVER_LOW_DB:
            fails.append(f"{name} band is {d:+.1f} dB between the loop bed and the song's first {HANDOVER_BARS} bars (limit -{HANDOVER_LOW_DB:g}..+{HANDOVER_DB:g} dB) "
                         f"at the entry {where_text(edit.entry_s, edit.entry_s, edit.bar_s)}")
    return CheckResult("handover", not fails, m, limit, "; ".join(fails))


def validate(edit: Edit, out_dir: str | Path | None = None, stem: str = "edit") -> QAReport:
    """Run the six gates (five when there is no tease: grid, splice, loudness, mud, dropout, handover; the tease check joins); with ``out_dir`` also write the diagnostic PNG. A check that raises is a failed check."""
    checks: dict[str, CheckResult] = {}
    gates = [("grid", check_grid), ("splice", check_splice), ("loudness", check_loudness), ("mud", check_mud),
             ("dropout", check_dropout), ("handover", check_handover)]
    if edit.tease is not None:
        gates.append(("tease", check_tease))
    if edit.effects is not None:
        gates += [("transition", check_transition), ("fx_audible", check_fx_audible), ("no_gap", check_no_gap)]
    for name, fn in gates:
        try:
            checks[name] = fn(edit)
        except Exception as exc:     # fail closed: an unmeasurable edit is not shipped
            checks[name] = CheckResult(name, False, {}, "", f"check raised {type(exc).__name__}: {exc}")
    rep = QAReport(checks)
    if out_dir is not None:
        rep.png = diagnostic_png(edit, rep, out_dir, stem)
    return rep
