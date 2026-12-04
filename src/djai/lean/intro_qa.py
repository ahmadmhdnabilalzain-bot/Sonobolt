"""Post-render QA validator for an intro or outro edit (INTROS-V2 plan section 9, DJAI-381).

``validate(edit)`` runs four gate checks (a fifth, ``tease``, when the edit has a melody tease) on a rendered edit and, if asked, writes a diagnostic PNG. A failed gate means
the edit is refused or falls back; it never goes to a human (DJAI-352).

1. ``grid``      attack-refined beats of the first 45 s: beat 1 near the pre-roll, the song entry on a beat, steady intervals;
2. ``splice``    click at every splice against the same beat position one bar earlier;
3. ``loudness``  intro vs the first 16 bars of the body, whole-file true peak and LUFS vs the source;
4. ``mud``       300 Hz-3 kHz over 40-120 Hz against the chorus, and low-end L/R correlation;
5. ``tease``     (PR-3, only with a tease) no energy under 180 Hz, no vocal-stem energy in the tease's source window.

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
FIRST_BEAT_TOL_S = 0.015          # [owner] +-15 ms
ENTRY_TOL_S = 0.005               # [owner +-5 ms; 2 ms refused real audio, where attack detection jitters a few ms (song 05)]
HANDOVER_BANDS = {"sub": (30.0, 100.0), "low": (100.0, 400.0), "mid": (400.0, 4000.0)}
HANDOVER_BARS = 2                 # the song's first bars the bed is compared with (the render trims to the same window)
HANDOVER_DB = 4.0                 # [proposal] per band, the loop bed may be at most this much over the first beats of the song
HANDOVER_LOW_DB = 12.0            # [proposal] ... and at most this much under it (a drums-only bed under a song that brings its bass and voice in is natural)
DROPOUT_S = 0.050                 # analysis window
DROPOUT_SLACK_S = 0.050           # [proposal] a silent run longer than the loop's own longest gap by more than this is a hole ...
DROPOUT_DBFS = -60.0              # ... (silent = a 50 ms window under this level), unless it is the specified last-beat mute or the source has it
ENTRY_OWN_ATTACK_S = 0.060        # the entry beat's own attack counts when it is this close to where the entry should be
KICK_FLOOR_DBFS = -50.0           # [proposal] kick-band (20-150 Hz) RMS of the first 45 s under this: nothing to track, fails closed
MIN_VALID_BEATS = 8               # [proposal] fewer beats with an attack than this: the check cannot judge, it fails closed
SPLICE_HALF_S = 0.005             # +-5 ms around a splice
SPLICE_RATIO_MAX = 1.5            # [owner] 1.5, in the kick-safe form (against one bar earlier)
HF_HZ = 12000.0
HF_MARGIN_DB = 3.0                # [mine]
LUFS_BAND = (-2.5, 0.5)           # [owner] intro minus body
FILE_LUFS_TOL = 1.0               # [plan 7.7] whole file vs source
PEAK_SLACK_DB = 0.1               # whole-file true peak <= source + this
PEAK_CEIL_DBTP = -0.3             # and <= this
BODY_BARS = 16
MUD_MARGIN_DB = 6.0               # [mine] "clearly lower"
MUD_BAND = (300.0, 3000.0)
LOW_BAND = (40.0, 120.0)
LOWEND_HZ = 150.0
LOWEND_CORR_MIN = 0.85            # [owner]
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


@dataclass
class CheckResult:
    id: str
    passed: bool
    measured: dict
    limit: str
    detail: str = ""

    def to_json(self) -> dict:
        return {"id": self.id, "passed": bool(self.passed), "measured": self.measured, "limit": self.limit,
                "detail": self.detail}


@dataclass
class QAReport:
    checks: dict[str, CheckResult]
    png: str | None = None

    @property
    def passed(self) -> bool:
        return all(c.passed for c in self.checks.values())

    @property
    def failed(self) -> list[str]:
        return [k for k, c in self.checks.items() if not c.passed]

    def to_json(self) -> dict:
        return {"passed": self.passed, "failed": self.failed, "png": self.png,
                "checks": {k: c.to_json() for k, c in self.checks.items()}}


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
    return attack.attack_times(head, edit.rate, b, band=KICK_BAND)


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
        return CheckResult("grid", False, m, limit, "cannot judge: too few intro beats with a usable attack, or no "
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
    fails = []
    if abs(first_err) > FIRST_BEAT_TOL_S:
        fails.append(f"beat 1 is {first_err * 1e3:+.1f} ms from the pre-roll")
    if abs(entry_err) > tol:
        fails.append(f"song entry is {entry_err * 1e3:+.1f} ms off the bar grid of the intro")
    if not fit["ok"]:
        fails.append(f"the beats do not fit one grid line ({fit['reason']})")
    return CheckResult("grid", not fails, m, limit, "; ".join(fails))


# --- 2 splice ------------------------------------------------------------------------------

def _max_diff(x: np.ndarray, centre: float, rate: int) -> float:
    i0 = max(1, int(round((centre - SPLICE_HALF_S) * rate)))
    i1 = min(len(x), int(round((centre + SPLICE_HALF_S) * rate)))
    return float(np.max(np.abs(np.diff(x[i0 - 1:i1])))) if i1 - i0 > 1 else 0.0


def _hf_db(hp: np.ndarray, centre: float, rate: int) -> float:
    i0, i1 = max(0, int(round((centre - SPLICE_HALF_S) * rate))), int(round((centre + SPLICE_HALF_S) * rate))
    seg = hp[i0:i1]
    return float(10 * np.log10(np.mean(seg * seg) + _EPS)) if len(seg) else -120.0


def check_splice(edit: Edit) -> CheckResult:
    """Per splice: ``R = max|diff|`` of the +-5 ms window over the same window one bar earlier (the kick-safe form), plus
    the energy above 12 kHz. The owner's raw form (against the mean |diff| of the surrounding 50 ms) is reported."""
    limit = f"R <= {SPLICE_RATIO_MAX:g}; >12 kHz energy <= reference + {HF_MARGIN_DB:g} dB (one bar earlier)"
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
            i = int(round((s - SPLICE_HALF_S - edit.entry_s + edit.source_lead_s) * edit.rate))
            j = i + int(round(2 * SPLICE_HALF_S * edit.rate))
            o0 = int(round((s - SPLICE_HALF_S) * edit.rate))
            if i >= 0 and j <= len(edit.source) and np.sqrt(np.mean((x[o0:o0 + j - i] - _mono(edit.source[i:j])) ** 2)) \
                    <= 1e-3 * (np.sqrt(np.mean(_mono(edit.source[i:j]) ** 2)) + _EPS):
                rows.append({"t_s": round(float(s), 4), "identical_to_source": True})
                continue
        md, md_ref = _max_diff(x, s, edit.rate), _max_diff(x, ref_t, edit.rate)
        ratio = md / max(md_ref, 1e-9)
        hf, hf_ref = _hf_db(hp, s, edit.rate), _hf_db(hp, ref_t, edit.rate)
        i0, i1 = int((s - 0.05) * edit.rate), int((s + 0.05) * edit.rate)
        raw = md / max(float(np.mean(np.abs(np.diff(x[max(i0, 0):i1])))), 1e-9)
        rows.append({"t_s": round(float(s), 4), "ratio": round(ratio, 3), "hf_db_over_ref": round(hf - hf_ref, 2),
                     "raw_owner_ratio": round(raw, 2)})
        if ratio > SPLICE_RATIO_MAX or hf - hf_ref > HF_MARGIN_DB:
            fails.append(f"splice at {s:.3f} s: R={ratio:.2f}, HF {hf - hf_ref:+.1f} dB")
    return CheckResult("splice", not fails, {"splices": rows}, limit, "; ".join(fails))


# --- 3 loudness ------------------------------------------------------------------------------

def true_peak(x: np.ndarray, rate: int) -> float:
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "tp.wav"
        audio_io.save_wav(p, np.asarray(x, np.float32), rate)
        return audio_io.true_peak_dbtp(p)


def check_loudness(edit: Edit) -> CheckResult:
    limit = (f"intro - body in {LUFS_BAND[0]:g}..{LUFS_BAND[1]:+g} LU; true peak <= max(source, {PEAK_CEIL_DBTP:g} dBTP) + {PEAK_SLACK_DB:g} dB; file LUFS within +-{FILE_LUFS_TOL:g} of the source")
    r = edit.rate
    e = int(round(edit.entry_s * r))
    intro, body = edit.audio[:e], edit.audio[e:e + int(BODY_BARS * edit.bar_s * r)]
    li, lb = _lufs(intro, r), _lufs(body, r)
    m: dict = {"intro_lufs": None if li is None else round(li, 2), "body_lufs": None if lb is None else round(lb, 2)}
    if li is None or lb is None:
        return CheckResult("loudness", False, m, limit, "cannot judge: intro or body too short or silent (fails closed)")
    delta = li - lb
    peak = true_peak(edit.audio, r)
    m.update(intro_minus_body_lu=round(delta, 2), true_peak_dbtp=round(peak, 2))
    fails = []
    if not LUFS_BAND[0] <= delta <= LUFS_BAND[1]:
        fails.append(f"intro is {delta:+.1f} LU from the body")
    ceiling = PEAK_CEIL_DBTP
    if edit.source is not None:
        sp, sl, fl = true_peak(edit.source_body, r), _lufs(edit.source_body, r), _lufs(edit.audio, r)
        m.update(source_true_peak_dbtp=round(sp, 2), file_minus_source_lu=None if sl is None or fl is None else
                 round(fl - sl, 2))
        ceiling = max(sp, PEAK_CEIL_DBTP)        # a hot source as supplied (DJAI-389) is not refused for its own master
    if peak > ceiling + PEAK_SLACK_DB:
        fails.append(f"true peak {peak:.2f} dBTP is over max(source, {PEAK_CEIL_DBTP:g}) = {ceiling:.2f} dBTP (+{PEAK_SLACK_DB:g})")
    if edit.source is not None:
        if sl is not None and fl is not None and abs(fl - sl) > FILE_LUFS_TOL:
            fails.append(f"file loudness is {fl - sl:+.1f} LU from the source")
    else:
        m["source"] = "not given: peak and LUFS compared with the ceiling only"
    return CheckResult("loudness", not fails, m, limit, "; ".join(fails))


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
        return CheckResult("mud", False, {}, limit, "cannot judge: intro or chorus too short (fails closed)")

    def r_mud(x):
        return _band_rms_db(x, r, MUD_BAND) - _band_rms_db(x, r, LOW_BAND)
    ri, rc = r_mud(intro), r_mud(chorus)
    sos = butter(4, LOWEND_HZ, btype="low", fs=r, output="sos")
    lo = sosfilt(sos, np.asarray(intro, np.float64), axis=0)
    rho = correlation(lo[:, 0], lo[:, 1])
    m = {"r_mud_intro_db": round(ri, 2), "r_mud_chorus_db": round(rc, 2), "lowend_correlation": round(rho, 3)}
    fails = []
    if ri > rc - MUD_MARGIN_DB:
        fails.append(f"intro R_mud {ri:.1f} dB is not {MUD_MARGIN_DB:g} dB under the chorus {rc:.1f} dB")
    if rho <= LOWEND_CORR_MIN:
        fails.append(f"low-end L/R correlation {rho:.2f}")
    return CheckResult("mud", not fails, m, limit, "; ".join(fails))


# --- 5 diagnostic PNG (not a gate) ---------------------------------------------------------------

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
        fails.append(f"silence of {sum(b - a for a, b in holes) * 1e3:.0f} ms in the intro at {holes[0][0]} s")
    if edit.source is not None:
        n = min(len(edit.audio) - e, len(edit.source_body))
        src_quiet = {round(a, 2) for a, _ in _silent_runs(edit.source_body[:n], r)}
        extra = [a for a, b in _silent_runs(edit.audio[e:e + n], r) if b - a > DROPOUT_SLACK_S and round(a, 2) not in src_quiet]
        if extra:
            fails.append(f"silence in the song part at +{extra[0]:.2f} s that the source does not have")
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
            fails.append(f"{name} is {d:+.1f} dB at the entry")
    return CheckResult("handover", not fails, m, limit, "; ".join(fails))


def validate(edit: Edit, out_dir: str | Path | None = None, stem: str = "edit") -> QAReport:
    """Run the six gates (five when there is no tease: grid, splice, loudness, mud, dropout, handover; the tease check joins); with ``out_dir`` also write the diagnostic PNG. A check that raises is a failed check."""
    checks: dict[str, CheckResult] = {}
    gates = [("grid", check_grid), ("splice", check_splice), ("loudness", check_loudness), ("mud", check_mud),
             ("dropout", check_dropout), ("handover", check_handover)]
    if edit.tease is not None:
        gates.append(("tease", check_tease))
    for name, fn in gates:
        try:
            checks[name] = fn(edit)
        except Exception as exc:     # fail closed: an unmeasurable edit is not shipped
            checks[name] = CheckResult(name, False, {}, "", f"check raised {type(exc).__name__}: {exc}")
    rep = QAReport(checks)
    if out_dir is not None:
        rep.png = diagnostic_png(edit, rep, out_dir, stem)
    return rep
