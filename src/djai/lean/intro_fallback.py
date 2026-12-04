"""Intros v2: the guaranteed last tier (DJAI-413, owner: "all songs need to have an intro. thats not optional").

``intro_render.build_song`` used to end with no intro at all when the plan refused (``live_drift``, ``tempo_change``, ``grid``,
``no_groove``), when no loop window qualified (``no_loop_window``), on an error, or when the QA gate failed at every level.
This module is the chain behind it: ``build`` returns an edit for every song that has audible samples, from the best tier
that can build one. QA does not delete audio any more (DJAI-411: the owner listens to everything); a failed check marks the
edit ``ok_with_issues`` and lists the checks. Every tier ends in an audible transition effect (DJAI-408/410).

Tiers, best to worst; each is used only when the one above it cannot build:

1. ``drum_loop``       the normal 8/16-bar drum loop (``intro_render.render_edit``; this module does not touch it).
2. ``rhythm_loop``     the same renderer, the loop window chosen on drums + bass, then on the mix's low band (sub 200 Hz),
                       when the drum stem is too sparse for a window (plan ok, ``no_loop_window`` and the like).
3. ``mix_loop``        4 bars of the full mix from the song's own groove, looped to 8 bars, ``hp_sweep`` + ``suck_back``;
                       needs a steady run of tracker downbeats (the plan may have refused it: live drift, tempo change).
4. ``opening_extend``  no usable grid at all: the song's own first 4 bars (from the first audible sample), looped to 8
                       bars at the tracker's tempo through a low-pass that opens (600 Hz -> 16 kHz), a riser and an
                       HPF sweep, then the song from its beginning. Only a silent file or one shorter than 2 bars of its
                       own tempo cannot get an intro (``silent_file``, ``song_too_short``).

Starting values only ([proposal] unless marked): nothing here is measured on real songs and nothing has been listened to.
The tier used is in the report (``tier``, ``tier_name``, ``tier_reasons``) and in its ``qa`` block.
"""
from __future__ import annotations

import numpy as np
from scipy.signal import butter, sosfilt

from . import intro_fx, intro_loop, intro_pick, intro_qa, intro_render
from .analysis.audit import first_audible_s
from .ears.common import band_sos, to_mono

TIER_NAMES = {1: "drum_loop", 2: "rhythm_loop", 3: "mix_loop", 4: "opening_extend"}
INTRO_BARS = 8                 # [proposal] length of the tier 3 and 4 intros
WINDOW_BARS = 4                # [owner, as the drum loop] the looped window
STEADY_TOL = 0.03              # [proposal] a bar within this share of its run's median bar is steady
RUN_FULL = 9                   # downbeats of a steady run that holds the entry bar plus a window one window later
EXPECT_TOL = 0.15              # [proposal] a run's bar within this share of the plan's bar
RUN_MIN = 5                    # ... or only the window itself, taken from the entry
BASS_MIX = 0.8                 # [proposal] tier 2a: the bass stem added to the drums for the window search and the loop
LOW_BAND_HZ = 200.0            # [proposal] tier 2b: the mix low-passed here replaces the drum stem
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
    mute_start = entry - beat - int(round(intro_loop.MUTE_GUARD_S * rate))
    y, _ = intro_fx.shape_loop(y, rate, entry, beat, mute_start, effects)
    y = intro_loop.apply_mute(y, rate, entry, beat)
    layers = []
    if "riser" in effects:
        layers.append(intro_fx.riser_layer(y, rate, entry, beat, seed))
    if "suck_back" in effects:
        quiet = intro_pick.level_db(vocals[g:g + beat]) < intro_fx.FLOOR_DBFS
        layers.append(intro_fx.suck_back_layer((other if quiet else vocals)[g:g + beat], rate, entry, beat))
    y = intro_fx.post_fx(y, layers, rate, entry)
    plan = {"pickup_s": None, "b_groove_bar": 0}
    audio, _ = intro_render._assemble(y, mix, vocals, rate, entry, g, plan, False)
    peak_limit = max(intro_qa.true_peak(mix[g:], rate), intro_qa.PEAK_CEIL_DBTP)
    tp = intro_qa.true_peak(audio[:entry], rate)
    if tp > peak_limit:
        y = y * np.float32(10 ** ((peak_limit - tp - PEAK_TRIM_MARGIN_DB) / 20))
        audio, _ = intro_render._assemble(y, mix, vocals, rate, entry, g, plan, False)
    edit = intro_qa.Edit(audio, rate, 240.0 / bar_s, intro_render._edit_beats(grid, bg, g_s, entry, period, reps, rate),
                         entry / rate, rl["seams_s"] + [entry / rate], mix[g:], None, [])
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


# ---------------------------------------------------------------------------------------------- tiers 2, 3, 4
def tier2(mix, stems, rate, plan, *, render, family=None, sections=None, seed=0) -> tuple[dict | None, str]:
    """The drum loop's renderer on a rhythm stem built without relying on the drum stem alone: drums + bass, then the mix's
    low band. Returns ``(result, why)``; result is the best ok / ok_with_issues one, None when neither variant could."""
    low = band_sos(rate, None, LOW_BAND_HZ)
    variants = (("drums+bass", stems["drums"] + BASS_MIX * stems["bass"]),
                ("mix_low_band", sosfilt(low, mix.astype(np.float64), axis=0).astype(np.float32)))
    best, why = None, []
    for name, rhythm in variants:
        try:
            r = render(mix, {**stems, "drums": rhythm}, rate, plan, family=family, bass_layer=False, seed=seed,
                       sections=sections, tease="drums", keep_failed=True)
        except Exception as exc:
            why.append(f"{name}: error {type(exc).__name__}: {exc}")
            continue
        if r["status"] == "refused":
            why.append(f"{name}: {r['reason']}")
            continue
        r.update(tier=2, tier_name=TIER_NAMES[2], rhythm_source=name)
        if r["status"] == "ok":
            return r, "; ".join(why)
        if best is None or len(r["qa"].failed) < len(best["qa"].failed):
            best = r
    return best, "; ".join(why)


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
        return None, "song_too_short"
    grid = t_aud + np.arange(int(avail // bar_s) + 1) * bar_s
    effects = ["riser", "hp_sweep"]
    r = _loop_edit(mix, stems, rate, win_start_s=t_aud, n_win_bars=n_bars, period_s=n_bars * bar_s, g_s=t_aud, grid=grid,
                   bg=0, effects=effects, sweep=True, seed=seed, tier=4)
    r["tempo"] = {"bpm": round(bpm, 2), "flag": flag, "source": "tracker" if flag is None else "assumed"}
    return r, ""


# ---------------------------------------------------------------------------------------------- the chain
def build(mix: np.ndarray, stems: dict, rate: int, *, plan: dict | None, downbeats, beats, tier1: str,
          family: str | None = None, sections: dict | None = None, seed: int = 0, render=None) -> dict:
    """The edit for a song the drum loop could not build (``tier1``: why, e.g. ``no_loop_window``, ``live_drift``,
    ``error: ...``). Walks tiers 2, 3 and 4 and returns the first that builds, with ``tier_reasons`` (why each tier above
    it did not). ``status`` is ``ok``, ``ok_with_issues`` (``qa`` lists the failed checks) or ``refused`` (only
    ``silent_file`` / ``song_too_short``: there is nothing to loop)."""
    render = render or intro_render.render_edit
    plan = plan or {}
    reasons = {"tier1": tier1}
    steps = []
    if plan.get("status") == "ok" and "n_bars" in plan:
        steps.append(("tier2", lambda: tier2(mix, stems, rate, plan, render=render, family=family, sections=sections,
                                             seed=seed)))
    steps.append(("tier3", lambda: tier3(mix, stems, rate, plan, downbeats, seed)))
    steps.append(("tier4", lambda: tier4(mix, stems, rate, beats, downbeats, seed)))
    for name, fn in steps:
        try:
            r, why = fn()
        except Exception as exc:                         # a tier that raises hands over to the next
            r, why = None, f"error {type(exc).__name__}: {exc}"
        if r is not None:
            r["tier_reasons"] = {**reasons, **({name: why} if why else {})}
            r["reason"] = None if r["status"] == "ok" else "qa_failed: " + ", ".join(r["qa"].failed)
            return r
        reasons[name] = why
    return {"status": "refused", "reason": reasons.get("tier4", "no_tier"), "tier": None, "tier_reasons": reasons}
