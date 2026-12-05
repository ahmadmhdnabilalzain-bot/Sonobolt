"""Intros v2: the guaranteed last tier (DJAI-413, owner: "all songs need to have an intro. thats not optional").

``intro_render.build_song`` used to end with no intro at all when the plan refused (``live_drift``, ``tempo_change``, ``grid``,
``no_groove``), when no loop window qualified (``no_loop_window``), on an error, or when the QA gate failed at every level.
This module is the chain behind it: ``build`` returns an edit for every song that has audible samples, from the best tier
that can build one. QA does not delete audio any more (DJAI-411: the owner listens to everything); a failed check marks the
edit ``ok_with_issues`` and lists the checks. Every tier ends in an audible transition effect (DJAI-408/410).

Tiers, best to worst; each is used only when the one above it cannot build:

1. ``drum_loop``       the normal 8/16-bar drum loop (``intro_render.render_edit``; this module does not touch it).
(2. was ``rhythm_loop``: removed, DJAI-368; the drum loop's own drums+bass / mix-low-band retry, #458, does that.)
3. ``mix_loop``        4 bars of the full mix from the song's own groove, looped to 8 bars, ``hp_sweep`` + ``suck_back``;
                       needs a steady run of tracker downbeats (the plan may have refused it: live drift, tempo change).
4. ``opening_extend``  no usable grid at all: the song's own first 4 bars (from the first audible sample), looped to 8
                       bars at the tracker's tempo through a low-pass that opens (600 Hz -> 16 kHz), a riser and an
                       HPF sweep, then the song from its beginning; needs 2 bars of audio at the tracker's tempo.
5. ``last_resort``     (owner: "there is no excuse not to generate an intro") whatever audio exists after the first audible
                       sample, up to 2 bars (all of it when shorter), looped 8 times with the same effects. Only audio with no
                       audible sample at all gets no intro (``silent_file``, with the measurement in ``message``).

Starting values only ([proposal] unless marked): nothing here is measured on real songs and nothing has been listened to.
The tier used is in the report (``tier``, ``tier_name``, ``tier_reasons``) and in its ``qa`` block.
"""
from __future__ import annotations

import numpy as np
from scipy.signal import butter, sosfilt

from . import intro_anchor, intro_fx, intro_loop, intro_qa, intro_render
from .analysis.audit import first_audible_s
from .ears.common import to_mono

TIER_NAMES = {1: "drum_loop", 3: "mix_loop", 4: "opening_extend", 5: "last_resort"}   # tier 2 left (DJAI-368): #458 retries drums+bass and the mix low band inside tier 1
INTRO_BARS = 8                 # [proposal] length of the tier 3 and 4 intros
WINDOW_BARS = 4                # [owner, as the drum loop] the looped window
STEADY_TOL = 0.03              # [proposal] a bar within this share of its run's median bar is steady
RUN_FULL = 9                   # downbeats of a steady run that holds the entry bar plus a window one window later
EXPECT_TOL = 0.15              # [proposal] a run's bar within this share of the plan's bar
RUN_MIN = 5                    # ... or only the window itself, taken from the entry
OPEN_LPF_HZ = (600.0, 16000.0)  # [proposal] tier 4: the low-pass opens over the whole intro, exponentially
SWEEP_BLOCK = 2048
BPM_RANGE = (70.0, 180.0)      # [proposal] the tracker's tempo is folded into this range
ASSUMED_BPM = 120.0            # [proposal] when the tracker gave neither beats nor downbeats (flag ``tempo_assumed``)
MIN_OPEN_BARS = 1              # the shortest opening window tier 4 will loop (bars)
PEAK_TRIM_MARGIN_DB = 0.05


# ---------------------------------------------------------------------------------------------- grid helpers
def steady_run(downbeats, *, not_before_s: float = 0.0, need: int = RUN_FULL, tol: float = STEADY_TOL,
               expect_bar_s: float | None = None) -> dict | None:
    """The first run of ``need`` consecutive downbeats (at or after ``not_before_s``) whose bars all lie within ``tol`` of
    the run's median bar: ``{"i", "bar_s", "need"}`` (``i`` indexes ``downbeats``), or None. A tempo change or a drifting
    player breaks a run; a short steady stretch anywhere in the song is enough."""
    db = np.sort(np.asarray(downbeats, float))
    d = np.diff(db)
    for i in range(0, len(d) - (need - 1) + 1):
        if db[i] < not_before_s:
            continue
        seg = d[i:i + need - 1]
        m = float(np.median(seg))
        if m > 0 and np.all(np.abs(seg / m - 1.0) <= tol) and (expect_bar_s is None or abs(m / expect_bar_s - 1.0) <= EXPECT_TOL):
            return {"i": i, "bar_s": m, "need": need}
    return None


def tracker_bpm(beats, downbeats) -> tuple[float, str | None]:
    """The tracker's tempo: the median beat interval of ``beats`` (else a quarter of the median bar of ``downbeats``),
    folded into ``BPM_RANGE``. ``(bpm, flag)``: ``flag`` is ``tempo_assumed`` when there was nothing to read."""
    for x, div in ((beats, 1.0), (downbeats, 4.0)):
        x = None if x is None else np.sort(np.asarray(x, float))
        if x is not None and len(x) >= 3:
            d = np.diff(x)
            d = d[d > 0]
            if len(d):
                bpm = 60.0 / (float(np.median(d)) / div)
                while bpm < BPM_RANGE[0]:
                    bpm *= 2.0
                while bpm > BPM_RANGE[1]:
                    bpm /= 2.0
                return bpm, None
    return ASSUMED_BPM, "tempo_assumed"


def lpf_sweep(y: np.ndarray, rate: int, a: int, b: int, lo_hz: float, hi_hz: float) -> np.ndarray:
    """A 2nd-order low-pass on ``y[a:b]`` whose cutoff opens exponentially from ``lo_hz`` to ``hi_hz`` (block by block, the
    filter state carried over; blocks of ``SWEEP_BLOCK`` frames). The rest of ``y`` is untouched."""
    out = np.array(y, copy=True)
    n = b - a
    if n <= 0:
        return out
    hi = min(hi_hz, 0.45 * rate)
    zi = None
    for s in range(0, n, SWEEP_BLOCK):
        fc = lo_hz * (hi / lo_hz) ** ((s + SWEEP_BLOCK / 2) / n)
        sos = butter(2, min(fc, hi), "low", fs=rate, output="sos")
        if zi is None:
            zi = np.zeros((sos.shape[0], 2, y.shape[1]))
        seg = out[a + s:a + min(n, s + SWEEP_BLOCK)]
        out[a + s:a + s + len(seg)], zi = sosfilt(sos, seg.astype(np.float64), axis=0, zi=zi)
    return out


# ---------------------------------------------------------------------------------------------- the shared renderer
def _loop_edit(mix: np.ndarray, stems: dict, rate: int, *, win_start_s: float, n_win_bars: int, period_s: float,
               g_s: float, grid: np.ndarray, bg: int, effects: list[str], sweep: bool, seed: int, tier: int) -> dict:
    """The tier 3 / 4 renderer: ``n_win_bars`` bars of the full mix (first attack ``win_start_s``, length ``period_s``) looped
    ``INTRO_BARS`` bars long, 1 LU under the song's body, the effects, the last beat muted, then the song from source second
    ``g_s`` on, sample for sample (the splice is ``intro_render._assemble``'s). ``grid``/``bg``: the source downbeats and the
    index of the entry bar, for the beat list the validator checks the grid with."""
    vocals, other = stems["vocals"], stems["other"]
    reps = INTRO_BARS // n_win_bars
    rl = intro_loop.render_loop(mix, rate, win_start_s, period_s, reps)
    entry, period, pre = rl["entry"], rl["period"], rl["preroll"]
    beat = period // (4 * n_win_bars)
    bar_s = period / n_win_bars / rate
    g = int(round(g_s * rate))
    body = mix[g:g + int(round(intro_loop.BODY_BARS * bar_s * rate))]
    lv = intro_loop.loop_level_gain(rl["loop"][pre:], body, rate, float(np.abs(mix).max()))
    gain = np.float32(10 ** (lv["gain_db"] / 20)) if lv["status"] == "ok" else np.float32(1.0)
    y = rl["loop"] * gain
    if sweep:
        y = lpf_sweep(y, rate, pre, entry, *OPEN_LPF_HZ)
    y, tail = intro_fx.last_bar_transition(y, rate, entry, beat, effects, mix=mix, vocals=vocals, other=other, first=g,
                                           seed=seed, peak=float(np.abs(mix).max()))   # DJAI-408/368: the one last-bar path
    plan = {"pickup_s": None, "b_groove_bar": 0}
    bleed = tail["bleed"]                                  # the riser's tail runs over the bar line (DJAI-432)
    audio, _ = intro_render._assemble(y, mix, vocals, rate, entry, g, plan, False, bleed)
    peak_limit = max(intro_qa.true_peak(mix[g:], rate), intro_qa.PEAK_CEIL_DBTP)
    tp = intro_qa.true_peak(audio[:entry], rate)
    if tp > peak_limit:
        trim = np.float32(10 ** ((peak_limit - tp - PEAK_TRIM_MARGIN_DB) / 20))
        y, bleed = y * trim, bleed * trim
        audio, _ = intro_render._assemble(y, mix, vocals, rate, entry, g, plan, False, bleed)
    edit = intro_qa.Edit(audio, rate, 240.0 / bar_s, intro_render._edit_beats(grid, bg, g_s, entry, period, reps, rate),
                         entry / rate, rl["seams_s"] + [entry / rate], mix[g:], None, [],
                         effects=[e for e in effects if not (e == "width_collapse" and "mono_loop" in tail["flags"])])
    try:
        qa = intro_qa.validate(edit)
    except Exception as exc:                              # the gate advises; its own failure never removes the audio
        qa = intro_qa.QAReport({"validate": intro_qa.CheckResult("validate", False, {}, "", f"raised {type(exc).__name__}")})
    return {"status": "ok" if qa.passed else "ok_with_issues", "audio": audio, "edit": edit, "qa": qa,
            "tier": tier, "tier_name": TIER_NAMES[tier], "level_used": TIER_NAMES[tier], "effects": effects,
            "loop_window": {"bar": 0, "total": None, "start_s": win_start_s, "end_s": win_start_s + period_s,
                            "bars": n_win_bars, "source": "full mix"},
            "level": {k: v for k, v in lv.items() if k not in ("status", "reason")}, "layers": {"drums": None}}


def _refine(mix_mono: np.ndarray, rate: int, t: float) -> float:
    a = intro_loop.attack_near(mix_mono, rate, t)
    return t if a is None else a


# ---------------------------------------------------------------------------------------------- tiers 3, 4
def tier3(mix, stems, rate, plan, downbeats, seed) -> tuple[dict | None, str]:
    """4 bars of the full mix from a steady run of tracker downbeats, looped to 8 bars; ``hp_sweep`` + ``suck_back``. The
    run starts at or after the plan's groove when the plan has one; the entry bar is the first of the run and the window is
    the one a window later (the first window when the run is only long enough for that)."""
    db = np.sort(np.asarray(downbeats if downbeats is not None else [], float))
    if len(db) < RUN_MIN:
        return None, "no downbeats"
    t0 = max(float(plan.get("b_groove_s") or 0.0) - 0.5 * float(plan.get("bar_s") or 0.0), 0.0)
    exp = float(plan["bar_s"]) if plan.get("bar_s") else None
    run = None
    for need in (RUN_FULL, RUN_MIN):                     # a full run before a short one; the plan's groove and bar first
        for kw in ({"not_before_s": t0, "expect_bar_s": exp}, {"expect_bar_s": exp}, {"not_before_s": t0}, {}):
            run = run or steady_run(db, need=need, **kw)
    if run is None:
        return None, "no steady run of downbeats"
    i = run["i"]
    j = i + (WINDOW_BARS if run["need"] >= RUN_FULL else 0)
    x = to_mono(mix)
    entry_s = _refine(x, rate, float(db[i]))
    a, b = _refine(x, rate, float(db[j])), _refine(x, rate, float(db[j + WINDOW_BARS]))
    period = b - a
    if abs(period / (WINDOW_BARS * run["bar_s"]) - 1.0) > STEADY_TOL:          # a refinement that moved a seam: use the tracker's
        a, period = float(db[j]), float(db[j + WINDOW_BARS] - db[j])
    r = _loop_edit(mix, stems, rate, win_start_s=a, n_win_bars=WINDOW_BARS, period_s=period, g_s=entry_s,
                   grid=db, bg=i, effects=["hp_sweep", "suck_back"], sweep=False, seed=seed, tier=3)
    r["loop_window"]["total"] = run["need"]
    return r, ""


def tier4(mix, stems, rate, beats, downbeats, seed) -> tuple[dict | None, str]:
    """No grid worth trusting: the song's own opening, from its first audible sample, looped to 8 bars at the tracker's tempo
    through the opening low-pass, with the riser and the HPF sweep; the song then starts from its beginning."""
    t_aud = first_audible_s(mix, rate)
    if t_aud is None:
        return None, "silent_file"
    bpm, flag = tracker_bpm(beats, downbeats)
    bar_s = 240.0 / bpm
    avail = len(mix) / rate - t_aud
    n_bars = WINDOW_BARS
    while n_bars > MIN_OPEN_BARS and (n_bars * bar_s * (1 + INTRO_BARS // n_bars) > avail or INTRO_BARS % n_bars):
        n_bars //= 2
    if n_bars * bar_s * 2 > avail:
        return None, (f"song_too_short: {max(avail, 0.0):.2f} s of audio after the first audible sound at {t_aud:.2f} s; "
                      f"2 bars at {bpm:.1f} BPM need {2 * bar_s:.2f} s (the last-resort tier loops what exists)")
    grid = t_aud + np.arange(int(avail // bar_s) + 1) * bar_s
    effects = ["riser", "hp_sweep"]
    r = _loop_edit(mix, stems, rate, win_start_s=t_aud, n_win_bars=n_bars, period_s=n_bars * bar_s, g_s=t_aud, grid=grid,
                   bg=0, effects=effects, sweep=True, seed=seed, tier=4)
    r["tempo"] = {"bpm": round(bpm, 2), "flag": flag, "source": "tracker" if flag is None else "assumed"}
    return r, ""


def tier5(mix, stems, rate, beats, downbeats, seed) -> tuple[dict | None, str]:
    """The last resort (owner: "there is no excuse not to generate an intro"): whatever audio exists after the first audible
    sample, up to 2 bars at the tracker's tempo (all of it when that is shorter than 2 bars), looped 8 times, the riser and the
    HPF sweep, then the song from its beginning. No grid, groove, window or length condition can stop it. Only audio with no
    audible sample at all returns None, with the measurement in the reason."""
    n = len(mix)
    peak = float(np.abs(mix).max()) if n else 0.0
    t_aud = first_audible_s(mix, rate) if n else None
    if t_aud is None:
        return None, (f"silent_file: no audible sample in {n / rate:.2f} s of audio (peak "
                      f"{20 * np.log10(max(peak, 1e-12)):.1f} dBFS; audible means at or above -50 dBFS over 10 ms)")
    bpm, flag = tracker_bpm(beats, downbeats)
    bar_s = 240.0 / bpm
    avail = n / rate - t_aud
    period = min(2.0 * bar_s, avail)
    grid = t_aud + np.arange(2) * period
    r = _loop_edit(mix, stems, rate, win_start_s=t_aud, n_win_bars=1, period_s=period, g_s=t_aud, grid=grid, bg=0,
                   effects=["riser", "hp_sweep"], sweep=True, seed=seed, tier=5)
    r["tempo"] = {"bpm": round(bpm, 2), "flag": flag, "source": "tracker" if flag is None else "assumed"}
    r["loop_window"]["bars"] = round(period / bar_s, 3)
    return r, ""


def reason_note(tier1: str, plan: dict | None, downbeats) -> str | None:
    """Plain words for why the better tiers did not build: the check, what was measured, the limit (DJAI-437)."""
    plan = plan or {}
    reason = plan.get("reason") or str(tier1).split(":")[0]
    if reason == "grid_after_audio" and plan.get("note"):
        return plan["note"]
    if reason == "no_downbeats":
        n = 0 if downbeats is None else len(downbeats)
        return f"no_downbeats: the tracker found {n} downbeats; at least 4 are needed to read a grid"
    if reason == "no_groove":
        return (f"no_groove: none of the {plan.get('n_bars', 'song')} bars passed the groove rule (drum RMS at least "
                f"{intro_anchor.GROOVE_RATIO} x the median bar's {plan.get('groove_median_rms', 'unmeasured')}, and "
                f"{intro_anchor.GROOVE_MIN_KICKS} kicks or {intro_anchor.GROOVE_MIN_ONSETS} drum onsets, in {intro_anchor.GROOVE_RUN_BARS} bars in a row)")
    if reason == "no_loop_window":
        return ("no_loop_window: every 4-bar window failed a hard filter (fade over "
                f"{intro_loop.FADE_DB} dB, dead air, fewer than {intro_loop.WINDOW_RELAX_VALID} drum attacks, or a bar more than "
                f"{(1 - intro_loop.STRETCH_RANGE[0]) * 100:.0f} % off the entry tempo); see the loop report for each window's measured value")
    return None


# ---------------------------------------------------------------------------------------------- the chain
def build(mix: np.ndarray, stems: dict, rate: int, *, plan: dict | None, downbeats, beats, tier1: str,
          family: str | None = None, sections: dict | None = None, seed: int = 0, render=None) -> dict:
    """The edit for a song the drum loop could not build (``tier1``: why, e.g. ``no_loop_window``, ``live_drift``,
    ``error: ...``). Walks tiers 3 and 4 and returns the first that builds, with ``tier_reasons`` (why each tier above
    it did not). ``status`` is ``ok``, ``ok_with_issues`` (``qa`` lists the failed checks) or ``refused`` (only
    ``silent_file``: no audible sample, with the measurement in ``message``; tier 5 loops whatever audio exists). ``no_groove`` walks tiers 3 and 4 as any plan refusal;
    ``grid_after_audio`` (DJAI-448) goes straight to tier 4 with the plan's note in ``tier_reasons``."""
    render = render or intro_render.render_edit
    plan = plan or {}
    reasons = {"tier1": tier1}
    steps = [("tier3", lambda: tier3(mix, stems, rate, plan, downbeats, seed)),
             ("tier4", lambda: tier4(mix, stems, rate, beats, downbeats, seed))]
    steps.append(("tier5", lambda: tier5(mix, stems, rate, beats, downbeats, seed)))
    note = reason_note(tier1, plan, downbeats)
    if plan.get("reason") == "grid_after_audio":
        # DJAI-448: the grid starts after the music does, so no tracker grid is trusted: straight to the tier that needs none,
        # with the measured offset kept as a note.
        reasons["tier3"] = "skipped: grid_after_audio, the tier needs a trusted grid"
        steps = steps[1:]
    for name, fn in steps:
        try:
            r, why = fn()
        except Exception as exc:                         # a tier that raises hands over to the next
            r, why = None, f"error {type(exc).__name__}: {exc}"
        if r is not None:
            r["tier_reasons"] = {**reasons, **({name: why} if why else {})}
            r["note"] = note
            r["reason"] = None if r["status"] == "ok" else "qa_failed: " + ", ".join(r["qa"].failed)
            return r
        reasons[name] = why
    why = reasons.get("tier5", "no_tier")
    code = why.split(":")[0]
    return {"status": "refused", "reason": code, "message": f"no intro can be built: {why}", "tier": None, "tier_reasons": reasons}
