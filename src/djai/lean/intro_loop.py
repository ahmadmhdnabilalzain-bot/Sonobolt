"""Intros v2, PR-2: the drum loop. Plan: docs/products/INTROS-V2.md rules 7-9, 5.4 (bass layer), 7.1, 7.2, G11, G15.

Pure functions on arrays. ``pick_loop`` scores the 4-bar windows of the drums stem with the owner's Method A, ``render_loop``
copies the winner N/4 times with a splice 5-10 ms before each downbeat transient, ``loop_level_gain`` puts it 1.0 LU
under the song body, ``apply_mute`` silences the last beat. ``intro_render`` puts them together.

Constants carry a source tag: [owner] the owner's recipe (DJAI-371/380), [#311] a policy taken from the archived PR
#311, [mine] a starting value with no data behind it. The five score weights are the owner's starting values and are
**not tuned**: PR-0's real-track table is what measures them (plan rule 7). Heuristic scores are not probabilities.

Reused, not copied (DJAI-368): ``analysis.attack.attack_times``, ``analysis.onset_odf``, ``intro._gap`` and the dead-air
limits, ``fades.splice_at``/``crossfade_gains``, ``ears.common.band``, ``loudness._lufs``, ``stretch.rubberband``,
``mashup.vocal_activity``, ``intro_anchor.grid_window_check``.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.signal import sosfilt

from . import fades, stretch
from .analysis import attack, onset_odf
from .ears.common import band, band_sos, to_mono
from .intro import DONOR_MAX_GAP_DB, DONOR_MIN_WINDOW_DBFS, _gap
from .intro_anchor import DOWNBEAT_SEARCH_MS, grid_fit_check
from .loudness import _lufs
from .mashup import vocal_activity

WEIGHTS = {"low": 0.30, "steady": 0.25, "clean": 0.25, "hats": 0.10, "seam": 0.10}   # [owner] starting values, not tuned
TIE_SHARE = 0.03               # [owner] windows within this share of the best total: the earlier one wins
FIRST_K = 1                    # [owner] windows start 4 bars apart from the anchor; the first 2 bars are excluded
TAIL_EXCLUDE_BARS = 4          # [owner] the last 4 bars of the track are excluded
BARS_PER_WINDOW = 4
WINDOW_MIN_VALID = 3           # [proposal, DJAI-445] of the window's 5 downbeats at least this many carry a drum attack (two missing kicks are fills)
WINDOW_RELAX_VALID = 2         # [proposal] the relaxed second pass takes windows with this many attacks; fewer is a hard `no_attacks`
WINDOW_FIT_TOL_S = 0.050       # [owner DJAI-445] timing tolerance: a downbeat attack within this of the window's grid line is on the grid
RETIME_SPREAD = 0.03           # [mine] a window whose bars differ from its median bar by more than this is retimed bar by bar, not by one ratio
TEMPO_PENALTY_WEIGHT = 0.05    # [proposal] score taken off for tempo distance: weight * (mean |bar / entry bar - 1| / 0.08), 0.08 = the stretch range edge
FADE_DB = 3.0                  # [mine] per-bar drum RMS steps all one way and totals more than this: a fade
LOW_HZ = 120.0                 # S_low band upper edge [owner]
HATS_BAND = (4000.0, 14000.0)  # S_hats band [owner]
CLEAN_WEIGHTS = (1.5, 0.5)     # [owner] vocal and other weights in S_clean
SEAM_TAIL_S = 0.1              # [owner] the 100 ms compared at a seam
SEAM_BANDS = 12                # [mine] log-spaced bands of the seam spectrum
SEAM_DIST_DB = 12.0            # [mine] mean band difference at which S_seam reaches 0
CRASH_RISE_DB = 6.0            # [mine] last 100 ms of the window's 4-14 kHz level over the bar ends before it
ROLL_ONSETS = 6                # [mine] drum onsets in the last 250 ms with shrinking gaps
ROLL_WINDOW_S = 0.25
BASS_FAMILIES = ("house", "techno", "reggaeton")   # [owner] families that get the bass layer by default
BASS_VOCAL_MAX = 0.02          # [mine] "near zero" vocal-active share of the window for the default
BASS_BLEND = 0.4               # [owner 30-50 %, my pick] bass stem under the loop
TIE_SHARE_LIVE = 0.10          # [proposal] live songs: windows within this share of the best total, the one nearest the entry wins
STRETCH_MIN = 0.002            # [mine] tempo difference under this: sample-exact, no stretch
VARISPEED_DRUMS = 0.03         # [proposal] ... and under this when the intro has no melodic layer (about 51 cents on drums)
VARISPEED_BELOW = 0.01         # [proposal] under this tempo difference resample (pitch moves under 17 cents), do not time-stretch
STRETCH_RANGE = (0.92, 1.08)   # [mine] outside it: refused `tempo_far`
RETIME_LEAD_S = 0.015          # [mine] bar bounds of a retimed window sit this long before the downbeat attacks (the join's crossfade ends before the hit)
STRETCH_PAD_S = 0.3            # context either side of a stretched window
LOOP_UNDER_BODY_LU = 1.0       # [mine] loop LUFS = body LUFS - this (middle of the QA band -2.5..+0.5)
BODY_BARS = 16                 # the body is the first 16 bars of the song after the entry (as intro_qa)
MUTE_BEATS = 1                 # [owner / DJAI-380] one beat for every length
MUTE_FADE_S = 0.015            # [mine] fade-out that ends where the mute starts
MUTE_GUARD_S = 0.002           # [mine] the fade ends this long before the muted beat's attack
SNAP_WINDOW_MS = (5.0, 10.0)   # [owner] where a splice may end, before the downbeat attack
ATTACK_BAND = (20.0, 150.0)    # kick band: the QA validator measures attacks in it too
ATTACK_TAU_MS = 2.0            # [DJAI-428] envelope smoothing of every attack time: at 1 ms the 20-150 Hz ripple puts the "attack" up to 25 ms after the real onset (song 38: loop edges 24 ms late)
PREROLL_S = 0.010              # [mine] the file starts this long before the first attack
HANDOVER_BANDS = {"sub": (30.0, 100.0), "low": (100.0, 400.0), "mid": (400.0, 4000.0)}   # as intro_qa.HANDOVER_BANDS
LIMITER_GR_MAX_DB = 2.0        # [proposal] when the peak cap holds the level under the target, a limiter may take at most this much gain reduction
LIMITER_LOOKAHEAD_S = 0.005    # [proposal]
TRIM_MARGIN_DB = 3.0           # [proposal] a band is trimmed to this far over the song's level (the QA allows 4), not all the way down
TRIM_MAX_DB = 15.0             # [proposal] the most a band is lowered to meet the song's level at the entry
TRIM_LUFS_FLOOR_LU = -2.3      # [proposal] ... and the intro stays at least this far over the QA floor (-2.5 LU) under the body
TRIM_STEPS = (1.0, 0.75, 0.5, 0.25, 0.0)
FADE_IN_S = 0.006              # [#311 DJAI-322] fade-in on the first samples; ends before the first transient


# --------------------------------------------------------------------------------------- grid of attack times
def attack_near(x: np.ndarray, rate: int, t: float) -> float | None:
    """Attack time (s) of the drum hit within ``DOWNBEAT_SEARCH_MS`` (60 ms, as the anchor) of ``t`` in the kick band, on a
    local slice (the envelope is otherwise computed over the whole song for every call)."""
    a = max(0.0, t - 0.3)
    seg = x[int(a * rate):int((t + 0.4) * rate)]
    if len(seg) < int(0.1 * rate):
        return None
    v = attack.attack_times(seg, rate, np.array([t - a]), band=ATTACK_BAND, search_ms=DOWNBEAT_SEARCH_MS,
                           tau_ms=ATTACK_TAU_MS)[0]
    return None if np.isnan(v) else float(a + v)


def downbeat_grid(drums: np.ndarray, rate: int, b0: float, bar_s: float, n_bars: int) -> tuple[np.ndarray, np.ndarray]:
    """Attack-placed downbeat times for bars 0..``n_bars`` from the attack-placed ``b0``: each is predicted from the
    one before it (the bar length is re-estimated from the whole run so far) and moved onto the drum attack within
    60 ms. ``(times, hit)``: ``hit`` is False where there was no usable attack and the prediction stands in."""
    x = to_mono(drums)
    t, hit, est = [float(b0)], [True], float(bar_s)
    for k in range(1, n_bars + 1):
        pred = t[-1] + est
        a = attack_near(x, rate, pred)
        t.append(pred if a is None else a)
        hit.append(a is not None)
        if k >= 4:
            est = (t[-1] - t[0]) / k
    return np.array(t), np.array(hit)


def beats_from_downbeats(downbeats: np.ndarray) -> np.ndarray:
    """Four beats per bar, spaced evenly between consecutive downbeats (the last bar's beats are left out)."""
    d = np.asarray(downbeats, float)
    return np.concatenate([d[:-1, None] + (d[1:] - d[:-1])[:, None] * np.arange(4) / 4.0], axis=0).ravel()


# --------------------------------------------------------------------------------------- rule 7: scoring
@dataclass
class Window:
    k: int                          # phrase index counted from the anchor (4 bars each)
    bar: int                        # first bar (counted from B0)
    start_s: float                  # attack time of its first downbeat
    end_s: float                    # attack time of the downbeat that ends it
    raw: dict = field(default_factory=dict)
    scores: dict = field(default_factory=dict)
    total: float | None = None
    rejected: str | None = None
    edges: list | None = None       # per-bar retime: the 7 attack times that bound its 4 bars plus a bar of context each side
    defects: list = field(default_factory=list)   # every filter the window failed: {name, measured, limit, hard, why}
    relaxed_total: float | None = None            # total of a window that failed only soft filters (the relaxed second pass)
    tempo_dist: float | None = None               # mean |bar / entry bar - 1| of its bars
    relaxed: bool = False
    note: str | None = None

    @property
    def period_s(self) -> float:
        return self.end_s - self.start_s

    @property
    def hard(self) -> bool:
        """A real defect (fade, dead air, tempo out of range, fewer than 2 attacks). A window carrying only ``rejected`` (built by
        hand) counts as hard."""
        return any(d["hard"] for d in self.defects) or (self.rejected is not None and not self.defects)

    def to_json(self) -> dict:
        first = next((d for d in self.defects if d["name"] == self.rejected), None)
        out = {"k": self.k, "bar": self.bar, "start_s": round(self.start_s, 4), "end_s": round(self.end_s, 4),
               "scores": {k: round(v, 4) for k, v in self.scores.items()},
               "total": None if self.total is None else round(self.total, 4), "rejected": self.rejected,
               "measured": None if first is None else first["measured"], "limit": None if first is None else first["limit"],
               "why": None if first is None else first["why"],
               "defects": [dict(d) for d in self.defects],
               "tempo_dist": None if self.tempo_dist is None else round(self.tempo_dist, 4)}
        if self.relaxed:
            out.update(relaxed=True, note=self.note)
        return out


def _defect(name: str, measured, limit, why: str, hard: bool) -> dict:
    return {"name": name, "measured": measured, "limit": limit, "why": why, "hard": hard}


def window_fit(edges: np.ndarray, hit: np.ndarray, *, tol_s: float = WINDOW_FIT_TOL_S, min_on_line: int = WINDOW_MIN_VALID) -> dict:
    """Timing scatter of a window's downbeat attacks about their straight line, by ``intro_anchor.grid_fit_check`` with the
    median, 90th-percentile and outlier tolerance all set to ``tol_s`` (50 ms, owner DJAI-445). ``ok``: at least ``min_on_line``
    attacks lie within ``tol_s`` of the line (so the outlier share allowed is whatever leaves that many on it). With fewer
    than 3 attacks a line has no scatter to measure: ``measurable`` False, ``ok`` True (the attack count carries that case).
    ``n_on_line`` and ``max_abs_ms`` (worst of all the attacks about the final line) are for the report."""
    k = np.flatnonzero(np.asarray(hit, bool))
    t = np.asarray(edges, float)[k]
    out = {"n_valid": int(len(k)), "n_on_line": int(len(k)), "measurable": len(k) >= 3, "ok": True, "max_abs_ms": None,
           "limit_on_line": min_on_line, "tol_ms": round(tol_s * 1e3, 1)}
    if len(k) < 3:
        return out
    need = min(min_on_line, len(k))
    bar = float(np.median(np.diff(np.asarray(edges, float)))) if len(edges) > 1 else 1.0
    tol_ms = tol_s * 1e3
    fit = grid_fit_check(t, bar, min_valid=3, median_ms=tol_ms, p90_ms=tol_ms, outlier_ms=tol_ms,
                                      max_outlier_frac=(len(k) - need) / len(k) + 1e-9)
    n_out = fit["n_outliers"]
    out["n_on_line"] = len(k) - (len(k) if n_out is None else n_out)
    if fit["line"] is not None:
        icpt, slope = fit["line"]
        idx = np.round((t - t[0]) / slope)
    else:                                         # the points would not lie on one line: report the scatter about a plain fit
        idx = np.round((t - t[0]) / bar)
        slope, icpt = np.polyfit(idx, t, 1) if len(np.unique(idx)) > 1 else (bar, float(t[0]))
    out["max_abs_ms"] = round(float(np.abs(t - (icpt + slope * idx)).max()) * 1e3, 1)
    out["ok"] = bool(out["n_on_line"] >= need)
    return out


def _ms_db(x: np.ndarray) -> float:
    return float(10 * np.log10(np.mean(np.square(x, dtype=np.float64)) + 1e-12))


def _seg(x: np.ndarray, rate: int, a: float, b: float) -> np.ndarray:
    return x[int(round(a * rate)):int(round(b * rate))]


def _spectrum_db(x: np.ndarray, rate: int) -> np.ndarray:
    """Level (dB) in ``SEAM_BANDS`` log-spaced bands between 60 Hz and 14 kHz."""
    if len(x) < 64:
        return np.full(SEAM_BANDS, -120.0)
    p = np.abs(np.fft.rfft(x * np.hanning(len(x)))) ** 2 / len(x)
    f = np.fft.rfftfreq(len(x), 1 / rate)
    edges = np.geomspace(60.0, 14000.0, SEAM_BANDS + 1)
    return np.array([10 * np.log10(p[(f >= lo) & (f < hi)].sum() + 1e-12) for lo, hi in zip(edges, edges[1:])])


def _similarity(a: np.ndarray, b: np.ndarray, rate: int) -> float:
    """1 = identical spectrum and level, 0 at ``SEAM_DIST_DB`` mean band difference."""
    d = float(np.mean(np.abs(_spectrum_db(a, rate) - _spectrum_db(b, rate))))
    return max(0.0, 1.0 - d / SEAM_DIST_DB)


def _cosine(a: np.ndarray, b: np.ndarray) -> float:
    n = min(len(a), len(b))
    d = float(np.linalg.norm(a[:n]) * np.linalg.norm(b[:n]))
    return 0.0 if d <= 1e-12 else float(np.dot(a[:n], b[:n]) / d)


def _ends_on_crash_or_roll(drums: np.ndarray, rate: int, bar_ends: list[float], fn: np.ndarray, fps: float) -> bool:
    """Crash [mine]: the 4-14 kHz level of the last 100 ms is >= 6 dB over the same span at the ends of the bars
    before it. Roll [mine]: >= 6 drum onsets in the last 250 ms with gaps that do not grow."""
    hf = band(drums, rate, *HATS_BAND)
    tails = [_ms_db(_seg(hf, rate, e - SEAM_TAIL_S, e)) for e in bar_ends]
    crash = tails[-1] - float(np.median(tails[:-1])) >= CRASH_RISE_DB
    idx, _ = onset_odf.peaks(fn, fps)
    t = onset_odf.peak_times(idx, fps)
    last = t[t >= bar_ends[-1] - ROLL_WINDOW_S]
    last = last[last <= bar_ends[-1]]
    gaps = np.diff(last)
    roll = len(last) >= ROLL_ONSETS and bool(np.all(np.diff(gaps) <= 1e-3))
    return bool(crash or roll)


def score_windows(drums: np.ndarray, vocals: np.ndarray, other: np.ndarray, rate: int, grid: np.ndarray,
                  hit: np.ndarray, anchor_bar: int, n_bars: int, target_bar_s: float | None = None,
                  measured: bool = False) -> list[Window]:
    """Score every 4-bar window ``W_k`` from the anchor (k >= 1, ending at least 4 bars before the end of the track).
    ``grid``/``hit``: ``downbeat_grid`` from B0. The five scores each in 0-1 (S_low and S_hats are divided by the loudest
    candidate's value; the others are 0-1 by construction), minus a small tempo-distance penalty.

    The loop is generated, so it is retimed to the entry's bar length (``target_bar_s``, else the window's own median bar)
    and a window's tempo is no reason to refuse it (DJAI-440/443/447). Filters, every one recorded on the window as a
    ``defects`` entry ``{name, measured, limit, why, hard}``; ``rejected`` names the first (hard ones first):
      * hard (a real defect, never relaxed): ``tempo_far`` (a bar needs more than ``STRETCH_RANGE``), ``fade``, ``dead_air``,
        ``no_attacks`` with fewer than ``WINDOW_RELAX_VALID`` (2) of the 5 downbeats carrying a drum attack;
      * soft (only the relaxed second pass of ``pick_loop`` may use the window): ``no_attacks`` with 2 of 5 (limit
        ``WINDOW_MIN_VALID`` = 3) and ``grid_fit``, fewer than 3 attacks within 50 ms of the window's grid line.
    Windows with uneven bars (more than ``RETIME_SPREAD`` from the median) get ``edges`` and are retimed bar by bar; on the
    measured grid (``measured``: the plan carries ``bar_starts_s``) bars always differ and are, so the line fit is skipped there.
    Tempo distance costs ``TEMPO_PENALTY_WEIGHT`` (0.05) at the edge of the stretch range, so a closer window wins ties."""
    dm, vm, om = to_mono(drums), to_mono(vocals), to_mono(other)
    wins: list[Window] = []
    k = FIRST_K
    while anchor_bar + (k + 1) * BARS_PER_WINDOW <= n_bars - TAIL_EXCLUDE_BARS and \
            anchor_bar + (k + 1) * BARS_PER_WINDOW < len(grid):
        b = anchor_bar + k * BARS_PER_WINDOW
        w = Window(k, b, float(grid[b]), float(grid[b + BARS_PER_WINDOW]))
        wins.append(w)
        d = _seg(dm, rate, w.start_s, w.end_s)
        edges = grid[b:b + BARS_PER_WINDOW + 1]
        bars = np.diff(edges)
        med = float(np.median(bars))
        db = [_ms_db(_seg(dm, rate, a, c)) for a, c in zip(edges, edges[1:])]
        steps = np.diff(db)
        gap, floor = _gap(d, rate)
        h = np.asarray(hit[b:b + BARS_PER_WINDOW + 1], bool)
        n_valid = int(h.sum())
        ratio = bars / (target_bar_s if target_bar_s else med)
        w.tempo_dist = float(np.mean(np.abs(ratio - 1.0)))
        uneven = bool(np.any(np.abs(bars / med - 1.0) > RETIME_SPREAD))
        if measured or (uneven and b >= 1 and b + BARS_PER_WINDOW + 1 < len(grid)):
            w.edges = [float(e) for e in grid[max(b - 1, 0):b + BARS_PER_WINDOW + 2]]       # one bar of context each side
        defects: list[dict] = []
        if np.any(ratio < STRETCH_RANGE[0]) or np.any(ratio > STRETCH_RANGE[1]):
            far = float(ratio[np.argmax(np.abs(ratio - 1.0))])
            defects.append(_defect("tempo_far", round(far, 4), list(STRETCH_RANGE),
                                   f"a bar needs a stretch of {far:.3f}x to reach the entry's bar; the limit is "
                                   f"{STRETCH_RANGE[0]}-{STRETCH_RANGE[1]}x", True))
        fading = (np.all(steps > 0) or np.all(steps < 0)) and abs(db[-1] - db[0]) > FADE_DB
        if fading:
            defects.append(_defect("fade", round(abs(db[-1] - db[0]), 2), FADE_DB,
                                   f"the drum level steps one way by {abs(db[-1] - db[0]):.1f} dB over the 4 bars (a fade); "
                                   f"the limit is {FADE_DB} dB", True))
        if gap > DONOR_MAX_GAP_DB or floor < DONOR_MIN_WINDOW_DBFS:
            bad_gap = gap > DONOR_MAX_GAP_DB
            defects.append(_defect("dead_air", round(float(gap if bad_gap else floor), 2),
                                   DONOR_MAX_GAP_DB if bad_gap else DONOR_MIN_WINDOW_DBFS,
                                   (f"a dead stretch of {gap:.1f} dB below the window's level; the limit is {DONOR_MAX_GAP_DB} dB"
                                    if bad_gap else f"the window's floor is {floor:.1f} dBFS; the limit is "
                                                    f"{DONOR_MIN_WINDOW_DBFS} dBFS"), True))
        if n_valid < WINDOW_MIN_VALID:
            hard = n_valid < WINDOW_RELAX_VALID
            defects.append(_defect("no_attacks", n_valid, WINDOW_MIN_VALID,
                                   f"only {n_valid} of the 5 downbeats carry a drum attack; the limit is {WINDOW_MIN_VALID}"
                                   + ("" if hard else " (usable by the relaxed pass)"), hard))
        if not measured and not uneven and n_valid >= 3:
            fit = window_fit(edges, h)
            if not fit["ok"]:
                defects.append(_defect("grid_fit", fit["n_on_line"], fit["limit_on_line"],
                                       f"only {fit['n_on_line']} of {fit['n_valid']} downbeat attacks lie within "
                                       f"{fit['tol_ms']:g} ms of the window's grid line (worst {fit['max_abs_ms']} ms); "
                                       f"the limit is {fit['limit_on_line']}", False))
        w.defects = sorted(defects, key=lambda x: not x["hard"])
        w.rejected = w.defects[0]["name"] if w.defects else None
        fn, fps = onset_odf.odf(d, rate, "flux")
        rel = np.round((edges - edges[0]) * fps).astype(int)
        env = [fn[rel[i]:rel[i + 1]] for i in range(BARS_PER_WINDOW)]
        e_d, e_v, e_o = (float(np.mean(np.square(_seg(x, rate, w.start_s, w.end_s), dtype=np.float64)))
                         for x in (dm, vm, om))
        w.raw = {"low": float(np.sqrt(np.mean(band(d, rate, None, LOW_HZ) ** 2))),
                 "hats": float(np.sqrt(np.mean(band(d, rate, *HATS_BAND) ** 2))),
                 "steady": 0.5 * (_cosine(env[0], env[1]) + _cosine(env[0], env[2])),
                 "clean": e_d / (e_d + CLEAN_WEIGHTS[0] * e_v + CLEAN_WEIGHTS[1] * e_o + 1e-12)}
        ends = [float(e) for e in edges[1:]]
        if _ends_on_crash_or_roll(d, rate, [e - w.start_s for e in ends], fn, fps):
            w.raw["seam"] = 0.0
        else:
            t4, t3 = ends[3], ends[2]
            s_end = _similarity(_seg(dm, rate, t4 - SEAM_TAIL_S, t4), _seg(dm, rate, t3 - SEAM_TAIL_S, t3), rate)
            s_start = _similarity(_seg(dm, rate, w.start_s, w.start_s + SEAM_TAIL_S),
                                  _seg(dm, rate, ends[3], ends[3] + SEAM_TAIL_S), rate)
            w.raw["seam"] = 0.5 * (s_end + s_start)
        k += 1
    top = {m: max((w.raw[m] for w in wins), default=0.0) for m in ("low", "hats")}
    for w in wins:
        if w.raw:
            w.scores = {"low": w.raw["low"] / top["low"] if top["low"] > 0 else 0.0,
                        "hats": w.raw["hats"] / top["hats"] if top["hats"] > 0 else 0.0,
                        "steady": max(0.0, w.raw["steady"]), "clean": w.raw["clean"], "seam": w.raw["seam"]}
            score = sum(WEIGHTS[m] * w.scores[m] for m in WEIGHTS)
            score -= TEMPO_PENALTY_WEIGHT * min(1.0, w.tempo_dist / (1.0 - STRETCH_RANGE[0]))
            if w.rejected is None:
                w.total = score
            elif not w.hard:
                w.relaxed_total = score
    return wins


def _best(ok: list[Window], key, tie_share: float) -> Window:
    best = max(key(w) for w in ok)
    return min((w for w in ok if key(w) >= best * (1.0 - tie_share)), key=lambda w: w.k)


def pick_loop(windows: list[Window], tie_share: float = TIE_SHARE) -> dict:
    """Highest total wins; among windows within ``tie_share`` (3 %) of it the earlier one, i.e. the one nearest the entry
    (rule 7).

    Relaxed second pass: when no window survives, the windows that failed ONLY soft filters (``grid_fit``, 2 of 5 attacks) are
    scored the same way and the best one is returned, status ``ok`` with ``relaxed`` True and a ``note`` naming each relaxed
    filter with its measured value and limit. ``no_loop_window`` only when every window has a hard defect (fade, dead air,
    ``tempo_far``, fewer than 2 attacks) or there is no window. The refusal carries ``counts`` (windows per failed filter, every
    defect counted), ``hard_counts`` (the hard ones) and a plain-words ``message``."""
    ok = [w for w in windows if w.total is not None]
    cands = [w.to_json() for w in windows]
    if ok:
        return {"status": "ok", "reason": None, "window": _best(ok, lambda w: w.total, tie_share), "relaxed": False,
                "note": None, "candidates": cands}
    soft = [w for w in windows if not w.hard and w.relaxed_total is not None]
    if soft:
        win = _best(soft, lambda w: w.relaxed_total, tie_share)
        win.relaxed = True
        win.note = "relaxed " + "; ".join(f"{d['name']}: measured {d['measured']}, limit {d['limit']} ({d['why']})"
                                          for d in win.defects)
        win.total = win.relaxed_total
        return {"status": "ok", "reason": None, "window": win, "relaxed": True, "note": win.note,
                "relaxed_filters": [d["name"] for d in win.defects], "candidates": [w.to_json() for w in windows]}
    counts: dict[str, int] = {}
    hard_counts: dict[str, int] = {}
    for w in windows:
        for d in w.defects or ([{"name": w.rejected, "hard": True}] if w.rejected else []):
            counts[d["name"]] = counts.get(d["name"], 0) + 1
            if d["hard"]:
                hard_counts[d["name"]] = hard_counts.get(d["name"], 0) + 1
    msg = (f"{len(windows)} windows, every one has a real defect: "
           + ", ".join(f"{n} {c}" for n, c in sorted(hard_counts.items(), key=lambda x: -x[1]))) if windows \
        else "no 4-bar window fits between the anchor and the last 4 bars"
    return {"status": "refused", "reason": "no_loop_window", "window": None, "relaxed": False, "note": None,
            "n_windows": len(windows), "counts": counts, "hard_counts": hard_counts, "message": msg, "candidates": cands}


def wants_bass(family: str | None, vocals: np.ndarray, rate: int, win: Window, override: bool | None) -> bool:
    """Bass layer under the loop: the customer's choice, else house/techno/reggaeton when the window's vocal-active
    share is at most 2 % (rule 7, optional bass layer)."""
    if override is not None:
        return override
    if family not in BASS_FAMILIES:
        return False
    va = vocal_activity(to_mono(_seg(np.asarray(vocals), rate, win.start_s, win.end_s)), rate)
    return bool(len(va) and va.mean() <= BASS_VOCAL_MAX)


# --------------------------------------------------------------------------------------- 7.1: elastic stretch
def stretch_window(src: np.ndarray, rate: int, start_s: float, end_s: float, target_bar_s: float, *,
                   varispeed_below: float = VARISPEED_BELOW, part: str | None = None, bass: np.ndarray | None = None) -> dict:
    """One static ratio for the whole window (not keyframes) so its bars match ``target_bar_s``, the bar length of
    the song's first 8 bars. No stretch under 0.2 % difference; under ``varispeed_below`` (1 %; 3 % for a drums-only intro) varispeed (resampling, exact attacks); outside 0.92-1.08 refused ``tempo_far``.
    Returns the material to loop (``src``) with the window's attack ``start_s`` and length ``period_s`` in it."""
    bar = (end_s - start_s) / BARS_PER_WINDOW
    tempo = bar / target_bar_s
    drums, src = src, src if bass is None else src + bass    # by record speed, or not stretched, the two go together
    out = {"status": "ok", "tempo": round(tempo, 5), "stretched": False, "src": src, "start_s": start_s,
           "period_s": end_s - start_s, "engine": None}
    if abs(tempo - 1.0) < STRETCH_MIN:
        return out
    if not STRETCH_RANGE[0] <= tempo <= STRETCH_RANGE[1]:
        return {**out, "status": "refused", "reason": "tempo_far"}
    a, b = max(0.0, start_s - STRETCH_PAD_S), min(len(src) / rate, end_s + STRETCH_PAD_S)
    if abs(tempo - 1.0) < varispeed_below:
        # resampling keeps every attack exactly where the ratio puts it; a time-stretcher smears them at this ratio
        y = stretch.varispeed(_seg(src, rate, a, b), tempo, rate)
        cents = 1200 * np.log2(1.0 / tempo)
        return {**out, "src": y, "start_s": (start_s - a) / tempo, "period_s": (end_s - start_s) / tempo, "stretched": True,
                "engine": f"varispeed (resampling; pitch {cents:+.1f} cents)"}
    finer = stretch.has_finer_engine()
    if part == "bass":
        if not stretch.has_r3_cli():
            return {**out, "status": "refused", "reason": stretch.R3_MISSING}
        y = stretch.rubberband_r3(_seg(src, rate, a, b), tempo, rate)
    elif bass is not None:       # stretched apart, each its own way, and added after: the bass keeps its pitch
        if not stretch.has_r3_cli():
            return {**out, "status": "refused", "reason": stretch.R3_MISSING}
        one = stretch.rubberband(_seg(drums, rate, a, b), tempo, rate, finer=finer)
        two = stretch.rubberband_r3(_seg(bass, rate, a, b), tempo, rate)
        y = one.copy()
        n = min(len(one), len(two))
        y[:n] += two[:n]
    else:
        y = stretch.rubberband(_seg(src, rate, a, b), tempo, rate, finer=finer)
    # the stretched slice is a new signal: find its first and last downbeat attacks again
    s0 = attack_near(to_mono(y), rate, (start_s - a) / tempo)
    s1 = attack_near(to_mono(y), rate, (end_s - a) / tempo)
    if s0 is None or s1 is None:
        return {**out, "status": "refused", "reason": "stretch_lost_attack"}
    return {**out, "src": y, "start_s": s0, "period_s": s1 - s0, "stretched": True,
            "engine": "R3, the bass's own" if part == "bass" else
            "finer (R3)" if finer else "default (this ffmpeg build lists no R3 engine)"}


def grid_from_plan(plan: dict) -> tuple[np.ndarray, np.ndarray]:
    """The downbeat grid of a plan that carries ``bar_starts_s`` (the song's own measured bar starts from the entry):
    ``(times, hit)`` indexed like ``downbeat_grid`` (bar 0 = B0), the bars before the entry filled in at ``bar_s``."""
    bg = int(plan["b_groove_bar"])
    starts = np.asarray(plan["bar_starts_s"], float)
    got = np.asarray(plan.get("bar_starts_hit", np.ones(len(starts), bool)), bool)
    pre = starts[0] - float(plan["bar_s"]) * np.arange(bg, 0, -1)
    return np.concatenate([pre, starts]), np.concatenate([np.zeros(bg, bool), got])


def retime_window(src: np.ndarray, rate: int, edges: list[float], target_bar_s: float, part: str | None = None,
                  bass: np.ndarray | None = None) -> dict:
    """The measured-grid counterpart of ``stretch_window``: ``edges`` are the attack times of the window's 5 downbeats with one
    bar of context on each side (7 edges). ``stretch.warp`` renders every bar to the entry's bar length on its own (Rubber Band
    for every bar, ``keep_pitch``: the bars of one window then have the same attack character; varispeed on some and
    Rubber Band on others made the seam's kick 3x sharper on one side, which the splice QA reads as a click), the bar bounds placed ``RETIME_LEAD_S`` before the attacks so each
    join's crossfade ends before a hit. Returns the material in the shape of ``stretch_window``: attack ``start_s`` of the
    window's first bar and ``period_s`` = 4 bars of the entry's length."""
    e = np.asarray(edges, float)
    ratio = np.diff(e) / target_bar_s
    if np.any(ratio < STRETCH_RANGE[0]) or np.any(ratio > STRETCH_RANGE[1]):
        return {"status": "refused", "reason": "tempo_far", "tempo": round(float(ratio.flat[np.argmax(np.abs(ratio - 1))]), 5)}
    bounds = [int(round((t - RETIME_LEAD_S) * rate)) for t in e]
    if bounds[0] < 0:
        return {"status": "refused", "reason": "no_context", "tempo": 1.0}
    bar = int(round(target_bar_s * rate))
    if (part == "bass" or bass is not None) and not stretch.has_r3_cli():
        return {"status": "refused", "reason": stretch.R3_MISSING, "tempo": 1.0}
    y = stretch.warp(np.asarray(src, np.float32), bounds, [bar] * (len(e) - 1), rate, keep_pitch=True,
                     keylock=stretch.part_lock("bass") if part == "bass" else None)
    if bass is not None:
        y = y + stretch.warp(np.asarray(bass, np.float32), bounds, [bar] * (len(e) - 1), rate, keep_pitch=True,
                             keylock=stretch.part_lock("bass"))
    first = bar / rate + RETIME_LEAD_S / float(ratio[1])             # where the window's first attack should now sit
    found = attack_near(to_mono(y), rate, first)                    # the warped bar is a new signal: find the hit again
    return {"status": "ok", "tempo": 1.0, "stretched": True, "src": y, "start_s": first if found is None else found,
            "period_s": BARS_PER_WINDOW * bar / rate, "engine": "per-bar retime (measured grid)"}


def stretch_any(src: np.ndarray, rate: int, win: Window, target_bar_s: float, *, varispeed_below: float = VARISPEED_BELOW,
                part: str | None = None, bass: np.ndarray | None = None) -> dict:
    """``stretch_window`` for a window on a straight grid, ``retime_window`` for one on the measured grid (which never resamples)."""
    if win.edges is None:
        return stretch_window(src, rate, win.start_s, win.end_s, target_bar_s, varispeed_below=varispeed_below, part=part,
                              bass=bass)
    return retime_window(src, rate, win.edges, target_bar_s, part=part, bass=bass)


# --------------------------------------------------------------------------------------- rule 9: loop and splices
def snap_lead_ms(low: np.ndarray, rate: int, attack_s: float, lead_ms: float) -> float:
    """Where the splice may end for a bass layer (7.2): the positive-going zero crossing of the < 120 Hz signal
    ``low`` nearest to ``lead_ms`` inside 5-10 ms before ``attack_s``; ``lead_ms`` itself when there is none."""
    lo = int(round((attack_s - SNAP_WINDOW_MS[1] * 1e-3) * rate))
    hi = int(round((attack_s - SNAP_WINDOW_MS[0] * 1e-3) * rate))
    seg = low[lo - 1:hi + 1]
    z = np.flatnonzero((seg[:-1] < 0) & (seg[1:] >= 0)) + lo
    if not len(z):
        return lead_ms
    want = attack_s * rate - lead_ms * 1e-3 * rate
    return float((attack_s * rate - z[np.argmin(np.abs(z - want))]) / rate * 1e3)


def place(src: np.ndarray, n: int, shift: int) -> np.ndarray:
    """``src`` on a buffer of ``n`` frames, ``out[i] = src[i + shift]`` where that exists, zeros elsewhere."""
    out = np.zeros((n, 2), np.float32)
    a, b = max(0, -shift), min(n, len(src) - shift)
    if b > a:
        out[a:b] = src[a + shift:b + shift]
    return out


def lowpass(x: np.ndarray, rate: int) -> np.ndarray:
    return sosfilt(band_sos(rate, None, LOW_HZ), to_mono(x).astype(np.float64))


def render_loop(src: np.ndarray, rate: int, start_s: float, period_s: float, reps: int, *,
                snap: bool = False) -> dict:
    """``reps`` copies of the 4-bar window of ``src`` (attack ``start_s``, length ``period_s``): copy ``r`` has its first
    attack at ``PREROLL_S + r * period``. Each seam is ``fades.splice_at``: a crossfade that ends 5-10 ms before the
    downbeat's attack and fades the previous copy into the source just before the window, so the hit is never inside
    the fade. ``snap``: end the crossfade on a positive-going zero crossing of the < 120 Hz signal (bass layer).
    The file starts ``PREROLL_S`` before the first attack with a ``FADE_IN_S`` ramp. Returns the loop (it ends at
    ``entry``, the attack of the song's first downbeat), the seam attack times and the pre-roll."""
    pre = int(round(PREROLL_S * rate))
    p = int(round(period_s * rate))
    a0 = int(round(start_s * rate))
    entry = pre + reps * p
    out = place(src, entry, a0 - pre)
    seams = []
    for r in range(1, reps):
        at = pre + r * p
        nxt = place(src, entry, a0 - at)
        lead = fades.SPLICE_LEAD_MS
        if snap:
            lead = snap_lead_ms(lowpass(nxt, rate), rate, at / rate, lead)
        out = fades.splice_at(out, nxt, rate, at / rate, lead_ms=lead)
        seams.append(at / rate)
    k = int(round(FADE_IN_S * rate))
    out[:k] *= np.linspace(0.0, 1.0, k, endpoint=False, dtype=np.float32)[:, None]
    return {"loop": out, "entry": entry, "seams_s": seams, "period": p, "preroll": pre}


def loop_level_gain(loop: np.ndarray, body: np.ndarray, rate: int, source_peak: float) -> dict:
    """Gain (dB) that puts the loop's integrated LUFS ``LOOP_UNDER_BODY_LU`` under the song body's. The peak cap (the intro never
    exceeds the source sample peak) wins, except that up to ``LIMITER_GR_MAX_DB`` of limiter gain reduction may be spent to
    reach the target: ``limiter`` says the gain is over the cap and ``limit_peak`` must follow; ``limited`` says the target
    was still not reached."""
    li, lb = _lufs(loop, rate), _lufs(body, rate)
    if li is None or lb is None:
        return {"status": "refused", "reason": "level_unmeasurable", "gain_db": None}
    want = lb - LOOP_UNDER_BODY_LU - li
    peak = float(np.abs(loop).max())
    cap = 20 * np.log10(source_peak / peak) if peak > 0 else 0.0
    gain = float(min(want, cap + LIMITER_GR_MAX_DB))
    return {"status": "ok", "reason": None, "gain_db": gain, "wanted_db": float(want), "cap_db": float(cap),
            "limiter": bool(gain > cap), "limited": bool(gain < want), "loop_lufs": li, "body_lufs": lb}


def limit_peak(x: np.ndarray, ceiling: float, rate: int) -> tuple[np.ndarray, float]:
    """A transparent look-ahead limiter: the gain falls ahead of each sample over ``ceiling`` (5 ms look-ahead, smoothed over the
    same span) and returns after it; no sample ends over ``ceiling``. Returns the signal and the largest gain reduction (dB)."""
    n = max(1, int(LIMITER_LOOKAHEAD_S * rate))
    a = np.abs(x).max(axis=1) if x.ndim == 2 else np.abs(x)
    need = np.minimum(1.0, ceiling / np.maximum(a, 1e-12))
    low = np.lib.stride_tricks.sliding_window_view(np.pad(need, (n, n), constant_values=1.0), 2 * n + 1).min(axis=1)
    g = np.convolve(np.pad(low, (n, n), mode="edge"), np.ones(n) / n, "same")[n:n + len(need)]
    g = np.minimum(g, need)                      # the smoothing may not let a peak through
    y = x * g[:, None] if x.ndim == 2 else x * g
    return y.astype(np.float32), float(-20 * np.log10(max(g.min(), 1e-6)))


def apply_mute(loop: np.ndarray, rate: int, entry: int, beat: int, beats: int = MUTE_BEATS) -> np.ndarray:
    """Zero the loop over the last ``beats`` beats before ``entry``; a ``MUTE_FADE_S`` fade-out ends just before the muted
    beat's attack, so the beat that is muted is not heard half."""
    y = np.array(loop, copy=True)
    m = entry - beats * beat - int(round(MUTE_GUARD_S * rate))
    f = int(round(MUTE_FADE_S * rate))
    y[m - f:m] *= np.linspace(1.0, 0.0, f, endpoint=False, dtype=np.float32)[:, None]
    y[m:] = 0.0
    return y


def match_entry_bands(loop: np.ndarray, pre: int, ref: np.ndarray, rate: int, body_lufs: float) -> tuple[np.ndarray, dict]:
    """Lower the loop's sub, low and mid bands to the song's own levels over its first bars (``ref``), so the intro hands over
    at the entry's energy: a gain per band, never above 0 dB (the loop is only trimmed) and at most ``TRIM_MAX_DB``, applied
    through zero-phase band filters. The trim is scaled back in steps until the intro's LUFS is no lower than
    ``TRIM_LUFS_FLOOR_LU`` under the body (the loudness check's floor). Returns the loop and ``{"gains_db", "strength"}``."""
    levels, parts, gains = {}, {}, {}
    for name, (lo, hi) in HANDOVER_BANDS.items():
        x = band(loop[pre:], rate, lo, hi, zero_phase=True)
        r = band(ref, rate, lo, hi, zero_phase=True)
        parts[name] = band(loop, rate, lo, hi, zero_phase=True)
        levels[name] = (_ms_db(to_mono(x)), _ms_db(to_mono(r)))
        gains[name] = float(np.clip(levels[name][1] + TRIM_MARGIN_DB - levels[name][0], -TRIM_MAX_DB, 0.0))
    y = loop
    for s in TRIM_STEPS:
        y = loop + sum((10 ** (s * g / 20) - 1.0) * parts[n] for n, g in gains.items()).astype(np.float32)
        lufs = _lufs(y[pre:], rate)
        if s == 0.0 or (lufs is not None and lufs >= body_lufs + TRIM_LUFS_FLOOR_LU):
            return y.astype(np.float32), {"gains_db": {n: round(s * g, 2) for n, g in gains.items()}, "strength": s}
    return y, {"gains_db": {}, "strength": 0.0}
