"""Remake a whole song at ONE exact whole-number tempo (``docs/products/INTROS-V3.md``).

``remake(mix, stems, beats_s, downbeats_s)`` returns a ``Song`` whose beat k sits at ``beat0 + k * 60/bpm`` seconds
from the first beat to the last. Method:

1. Numbering: tracked beats are kept only in runs whose intervals agree with the song's tempo (or form a long, steady
   run at another one); double/half-time jumps and dropouts are bridged by counting whole beats across the gap.
2. Refinement: the drum stem's attacks, folded on one beat, give the song's beat pattern. The lag of each 16-beat
   window against that pattern is the drift there. This moves tempo and keeps feel (swing, late snares): the map only
   changes slowly.
3. A song that is already straight gets ONE resampling ratio for the whole file. A drifting song gets a continuous
   time map: varispeed (soxr oversampling + cubic reading) while the local speed stays within ``VARISPEED_MAX``,
   Rubber Band with a key-frame map above it. There are no chunk joins.
4. What is then still off is read from the drums and taken out: a part that slides or returns from a break at another
   offset is tracked from window to window; slow drift of the 16-bar median (and a constant offset) is removed with a
   very smooth curve, checked again on the rendered audio. Hit-to-hit timing is left as played.
5. 4/4 only. A mid-song shift of the bar line that both the downbeats and the drums show is cut out (or one beat is
   repeated); other shifts are reported and left. Where the downbeats are split, chord changes and section starts
   decide, or the doubt is reported.

Limits: the beat count comes from the tracker (a wrong count across a long beatless passage cannot be seen); drift in
a passage without drums is interpolated, not measured; which beat is "1" is a vote, not a certainty. The self-check in
``report`` measures drum attacks on the output; it is not a listening test.
"""

from __future__ import annotations

from collections.abc import Callable

import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf
import soxr
from scipy import sparse
from scipy.ndimage import gaussian_filter1d, maximum_filter1d, median_filter
from scipy.signal import butter, find_peaks, resample_poly, sosfilt, sosfiltfilt
from scipy.sparse.linalg import spsolve

from . import SAMPLE_RATE, file_check, grid_view
from .grid import comb_fit, dominant_period, phase_segments
from .groove_types import BEATS, STEMS, Song
from .heard_once import heard_once

BPM_RANGE = (
    70,
    180,
)  # outside it the tempo is folded by 2: DJ decks count in this range
ATTACK_WIN, ATTACK_HOP = (
    512,
    44,
)  # 12 ms window, 1 ms hop: finer than the tracker's 20 ms frames
RUN_TOL = 0.06  # an interval this close to a whole number of beats belongs to a steady run
RUN_MIN = 4  # intervals: shorter agreements happen by chance inside a double-time passage
TEMPO_CHANGE_RUN = 16  # intervals: a steady run this long at another tempo is a real change, not a jump
MAP_LAMBDA = 30.0  # second-difference penalty: passes drift over 16+ beats, ignores the bar's feel
LAG_BEATS = 16  # window of the drift measurement
LAG_STEP = 4
LAG_MAX = 0.12  # beats: more than this from the current map is another attack, not drift
PHASE_MAX = 0.15  # beats: the constant tracker offset searched for (10-40 ms in practice)
STRAIGHT_S = 0.010  # a map this close to one line everywhere is one tempo: resample the file once
STEADY_TOL_S = 0.012  # a drum window this close to the line is on it
STEADY_ANCHOR_S = 0.030  # a fitted line farther than this from the map it came from has lost its place in the beat
STEADY_AGREE = 0.93  # this share of the clear windows on one line: one tempo, one resampling ratio
STEADY_BASE = 0.6  # this share: the line is the base of the map, bent only where the drums leave it
STEADY_HEARD = 0.6  # of all windows with drum attacks, this many must show a clear pattern to judge at all
CLEAR = 0.25  # window weight (correlation squared x fill) above which its lag is evidence
RESIDUAL_MIN_DB = -60.0  # mix minus stems below this is rounding: not worth a stretch of its own
NUDGE_SPEED = 0.12     # a nudge asks no beat to run further from its pace than this (``bar_mend.MAX_SPEED_PCT``): more is spread over the beats before
STRUCK_S = 0.030       # a beat with a low or mid attack of the drums this near it carries a hit
STRUCK_SHIFT = 0.025   # of a beat: the most a spread moves such a beat (11.5 ms at 130 BPM, the smallest shift of one beat people notice)
STRUCK_RISE_DB = 6.0   # a 3 ms rise under this is no attack
VARISPEED_MAX = 0.012  # largest local |speed-1| resampled; 1.2 % is 21 cents, above it keep the pitch
OVERSAMPLE = 4  # cubic reading of a 4x signal is below -90 dB error
# where only a place of a song lies over VARISPEED_MAX, only that place is stretched; chosen, not measured:
STRETCH_GAP_BEATS = 4      # two places needing it this near are one piece
STRETCH_CONTEXT_S = 3.0    # sound given to the stretcher on either side of what is used, for it to settle
STRETCH_FADE_S = 0.010     # a stretched piece and the resampled sound are joined over this, in a quiet place
PHASE_SWITCH_COST = 6.0  # downbeats that must disagree before the bar line is allowed to move
MIN_SEGMENT_BEATS = 32  # 8 bars on each side of a bar-line shift, or it is not trusted
REPEAT_BEATS = 16  # window compared for repetition around a bar-line shift
PLACE_BEATS = 8  # window that finds where the shift happens
REPEAT_MIN = 0.5  # likeness that counts as a repeat (heuristic, as tools/qa/bar_proof.py)
DRUM_CONTRAST = 0.1  # kick or snare must differ this much between the beats of a bar before the drums may veto
PLACE_MIN = 0.75  # likeness a window needs to say where the shift is: weaker ones sit in music heard nowhere else
REPEAT_MARGIN = 0.05  # one lag (mod 4) must beat the next by this for a window to say anything (heuristic)
REPEAT_WINDOWS = 4  # windows that must speak
REPEAT_SHARE = 0.75  # and this share of them must name the same lag
SUNG_BELOW_DB = 25.0  # vocals within this of their loud level (95th percentile) are a voice
JOINT_S = 0.15  # each side of a joint looked at for a voice
CUT_FADE_S = 0.012  # crossfade of a beat cut, ending on the beat so the new attack stays whole
CHECK_BARS = 16  # self-check window
CHECK_TOL_MS = 15.0  # acceptance rule 1
CHECK_REACH_S = 0.06  # attacks farther than this from a beat are not that beat
CHECK_MIN_ATTACKS = 12  # a window with fewer beat attacks has no measurable drums
LOST_SHARE = 0.4  # a window with less than this part of the song's usual on-beat attack weight has left the grid
MOVED_GAIN = 0.25  # correlation gained by moving a window's pattern before it counts as moved
PLENTY_ATTACKS = 32  # in 16 bars: enough drums that having few of them on the beat means they left the grid
FAINT = 0.3  # of the song's strong (75th percentile) attack: below it, not counted by the self-check
DRIFT_TRIGGER_S = 0.003  # a 16-bar median this far from the song's centre shows in a DJ program's grid
CENTRE_TOL_S = 0.004  # drums farther than this from the grid lines: the grid is moved onto them
TAKE_BACK_S = 0.0025  # a correction carrying a run of bars' struck hits this much farther from the line is wrong there
TAKE_BACK_HITS = 3  # struck hits a run needs before its own reading counts
CENTRE_REACH_S = 0.08  # how far from a line the song's constant offset is looked for
SLIDE_BEATS = 8  # window that tracks a slide: short enough to see it move
SLIDE_STEP = 0.08  # beats the lag may move between windows 4 beats apart: 2 % of tempo
HALF_TONAL = 0.08  # correlation gained half a beat over, in bass + other, before a passage counts as shifted
HALF_DRUMS = 0.02  # ... and the drums (hats look nearly the same either way) must not say the opposite by more
HALF_WINDOWS = 8  # 16-beat windows in a row, 4 beats apart
JUMP_PART = (0.35, 0.65)  # a jump of this share of a beat is a half-beat one
JUMP_REACH, JUMP_TRIES, JUMPS_MOST = 40, 3, 1  # beats searched each side of it; bar lines tried; jumps repaired
TWO_WIN, TWO_STEP, TWO_LIMIT, TWO_NEED = 32, 16, 0.02, 4  # two_part_edits: window, step, both scores over, in a row
PLACE_GAP = 1.0           # beats: a silence this long near the change holds the cut
PLACE_NEAR = 8            # beats each side of the change point looked at for it (two bars)
JUMP_DOWNS = 4            # tracked downbeats that must agree on each side
SLIDE_MAX = 0.03  # beats of lag taken up per beat at most: a faster change would be heard as a lurch
JUMP_MAX = 0.35  # beats: a sudden offset up to here is followed; nearer half a beat it could be the other hats
JUMP_GAIN = 0.1  # correlation a jump must win by, two windows running
KICK_CLEAR = 0.6  # the low band's own correlation before it has a say in a slide
KICK_NEAR = 0.03  # beats: kicks this close together are one place
KICK_AGREE = 0.45  # share of the kicks at that place before the grid is moved to it
KICK_REACH = 0.17  # beats: farther than this it is as likely a sixteenth pattern as a misplaced grid
DOTTED_REACH = 0.015  # a tracked period is this exact when the drums' repeats are looked for
DOTTED_PATTERN = 0.3  # the drums must repeat this clearly every three tracked beats before they are counted again
DOTTED_OVER = 2.0  # ... and this many times as clearly as every 4, and 1.5 and 0.75 as clearly as 2 and 1
RECOUNT_OFF = 0.2  # beats: a downbeat farther than this from a whole number of beats is not one
SPEED_LOUD_PCT = 4.0  # a local tempo change above this is named: it can be heard
EXACT_MS = 4.5  # drum drift the better of the two readers must be under
EXACT_CEILING_MS = 8.0  # and neither may be above
OWN_WORSE_MS = 0.5  # the second reader may lose this much to a warp proposed by grid_view
PATTERN_REACH_S = 0.030  # pattern reading: the largest lag looked for; more than this is the tracking's business
PATTERN_MATCH = 0.5  # and a span that matches the song's own bar worse than this is not read
PATTERN_BARS = 6  # bars a span needs
QUIET_SHARE = 0.3  # drum attacks per beat under this share of the median: a break
TAIL_WINDOW = 8  # beats
TAIL_TEMPLATE = 0.6  # the drum pattern is learned from this first share of the song
TAIL_GAIN = 0.15  # correlation the off-grid reading must win by, on average, over the whole tail
TAIL_STEP_GAIN = 0.07  # ... a step after a break, when
TAIL_SHARE = 0.85  # this share of its windows gain at all
TAIL_MATCH = 0.75  # and match the pattern at least this well
TAIL_STEP_MIN = 8  # windows a step must hold
TAIL_RAMP_MIN = 5  # windows of an ending at another tempo
TAIL_RAMP_FROM = 0.75  # ... which starts in the last quarter
TAIL_RATE = 0.03  # beats per beat
TAIL_FAST_RATE = 0.07  # a last part at a tempo of its own, up to 7 % off
TAIL_FAST_GAIN = 0.5  # ... which has to explain far more of it than a slow change would
SLIDE_CORR = 0.4  # a window moving under the tracker smears its own pattern, so it correlates less
SLIDE_MIN_BEATS = 0.06  # smaller lags are left to the drift correction
DRIFT_REACH_S = 0.04  # a hit farther than this from its beat is another note, not drift
DRIFT_LAMBDA = 300.0  # second-difference penalty: follows trends over 8 bars and more, never single hits
SPLIT_VOTES = 0.25  # another beat of the bar with this share of the leader's downbeat votes makes beat 1 doubtful
CHORD_MARGIN = 0.04  # share of all chord change: the gap that separates right bar lines (0.30+) from the rest (0.25)
SECTION_PEAKS = 10  # the biggest changes of level or harmony, taken as section starts
PAD_MAX_S = 0.1  # a first downbeat this little before the file gets silence in front


# windows and frames worked on at a time: few enough to stay in the processor's cache; the numbers are the same for any
FLUX_ROWS, READ_FRAMES = 256, 1 << 14


# ------------------------------------------------------------------ attacks
def onset_envelope(x: np.ndarray, rate: int) -> tuple[np.ndarray, np.ndarray]:
    """Log-spectral flux every ~1 ms. Returns (envelope, time of every value in seconds)."""
    mono = x.mean(axis=1) if x.ndim == 2 else x
    mono = np.concatenate((np.zeros(ATTACK_WIN, np.float32), np.asarray(mono, np.float32)))
    n = 1 + (len(mono) - ATTACK_WIN) // ATTACK_HOP
    if n < 2:
        return np.zeros(0), np.zeros(0)
    win = np.hanning(ATTACK_WIN).astype(np.float32)
    flux = np.zeros(n)
    prev = None
    view = np.lib.stride_tricks.sliding_window_view(mono, ATTACK_WIN)[::ATTACK_HOP]
    for a in range(0, n, FLUX_ROWS):
        mag = np.log1p(20 * np.abs(np.fft.rfft(view[a : a + FLUX_ROWS] * win, axis=1)))
        d = np.diff(np.concatenate((mag[:1] if prev is None else prev, mag)), axis=0)
        flux[a : a + len(mag)] = np.maximum(d, 0).sum(axis=1)
        prev = mag[-1:]
    # a window "sees" an attack once it passes the taper's steepest point, a quarter window before its end
    times = (np.arange(n) * ATTACK_HOP + 0.75 * ATTACK_WIN - ATTACK_WIN) / rate
    return flux, times


@heard_once
def attacks(x: np.ndarray, rate: int) -> tuple[np.ndarray, np.ndarray]:
    """(times, strengths) of the attacks in ``x``; times are sub-frame (parabola through the envelope peak)."""
    env, times = onset_envelope(x, rate)
    if len(env) < 3 or env.max() <= 0:
        return np.zeros(0), np.zeros(0)
    step = ATTACK_HOP / rate
    floor = median_filter(env[::10], size=max(3, int(round(1.0 / (10 * step)))), mode="nearest")
    floor = np.repeat(floor, 10)[: len(env)]
    peak = (env >= maximum_filter1d(env, size=int(round(0.06 / step)))) & (env > floor + 0.5 * env.std())
    i = np.nonzero(peak)[0]
    i = i[(i > 0) & (i < len(env) - 1)]
    a, b, c = env[i - 1], env[i], env[i + 1]
    den = a - 2 * b + c
    frac = np.where(den < 0, 0.5 * (a - c) / np.where(den < 0, den, 1), 0.0)
    return times[i] + np.clip(frac, -0.5, 0.5) * step, env[i] - floor[i]


# ------------------------------------------------------------------ numbering
def _steady_runs(beats: np.ndarray, period: float, wanders: bool = False) -> list[tuple[int, int, float]]:
    """(first, last, beat period) of the runs of tracked beats that can be counted. ``wanders``: the song holds no one pulse
    (``pulse.read``), so a steady stretch a few percent off the usual beat is a run of its own too."""
    d = np.diff(beats)
    n = np.round(d / period)
    fits = (n >= 1) & (n <= 2) & (np.abs(d / np.maximum(n, 1) / period - 1) < RUN_TOL)
    runs: list[tuple[int, int, float]] = []
    i = 0
    while i < len(d):
        if not fits[i]:
            i += 1
            continue
        j = i
        while j < len(d) and fits[j]:
            j += 1
        if j - i >= RUN_MIN:
            runs.append((i, j, float(np.median(d[i:j] / n[i:j]))))
        i = j
    used = np.zeros(len(d), bool)
    for a, b, _ in runs:
        used[a:b] = True
    i = 0  # real tempo changes: long steady runs that are no simple multiple
    while i + TEMPO_CHANGE_RUN <= len(d):
        seg = d[i : i + TEMPO_CHANGE_RUN]
        m = float(np.median(seg))
        # near the song's own beat, uneven beats a few percent off it fit neither pass: in a song that wanders that is a run
        simple = min(abs(m / period / r - 1) for r in (0.5, 2 / 3, 0.75, 4 / 3, 1.5, 2.0, *(() if wanders else (1.0,))))
        if (
            used[i : i + TEMPO_CHANGE_RUN].any()
            or np.abs(seg / m - 1).max() > RUN_TOL
            or simple < RUN_TOL
            or not 0.75 < m / period < 1.33
        ):
            i += 1
            continue
        j = i + TEMPO_CHANGE_RUN
        while j < len(d) and not used[j] and abs(d[j] / m - 1) < RUN_TOL:
            j += 1
        runs.append((i, j, m))
        used[i:j] = True
        i = j
    return sorted(runs)


def number_beats(beats: np.ndarray, period: float, strength, wanders: bool = False) -> tuple[np.ndarray, np.ndarray, dict]:
    """Beat number of every trustworthy tracked beat. ``strength(times)`` is the drum attack weight at those times,
    used to tell an off-beat run from a real one. Returns (numbers, times, info)."""
    beats = np.unique(np.asarray(beats, float))
    runs = _steady_runs(beats, period, wanders)
    if wanders and (usual := _steady_runs(beats, period)):
        # a stretch only a wandering song counts fills a gap: counted from one side only, nothing confirms its count
        runs = [r for r in runs if r[1] > usual[0][0] and r[0] < usual[-1][1]]
    info = {"runs": len(runs), "offbeat_runs": 0, "uncounted_gaps": 0}
    if not runs:
        k = np.round((beats - beats[0]) / period).astype(int)
        k, first = np.unique(k, return_index=True)
        return k, beats[first], info
    pieces = []
    for a, b, p in runs:
        t = beats[a : b + 1]
        k = np.concatenate(([0], np.cumsum(np.maximum(1, np.round(np.diff(t) / p))))).astype(int)
        pieces.append([k, t.copy(), p])
    main = max(range(len(pieces)), key=lambda i: len(pieces[i][0]))
    for i in list(range(main + 1, len(pieces))) + list(range(main - 1, -1, -1)):
        k, t, p = pieces[i]
        near = pieces[i - 1] if i > main else pieces[i + 1]
        pl = 0.5 * (p + near[2])
        gap = t[0] - near[1][-1] if i > main else near[1][0] - t[-1]
        n = gap / pl
        if abs(n - round(n)) > 0.3:
            shift = 0.5 * p if strength(t + 0.5 * p).sum() >= strength(t - 0.5 * p).sum() else -0.5 * p
            if len(k) < 64 and strength(t + shift).sum() > 0.6 * strength(t).sum():
                t = pieces[i][1] = t + shift
                gap = t[0] - near[1][-1] if i > main else near[1][0] - t[-1]
                n = gap / pl
                info["offbeat_runs"] += 1
            else:
                info["uncounted_gaps"] += 1
        step = max(1, int(round(n))) if gap > 1e-6 else 0       # two runs that meet on one beat: it is that beat, not the next
        pieces[i][0] = k + (near[0][-1] + step if i > main else near[0][0] - step - k[-1])
    k = np.concatenate([p[0] for p in pieces])
    t = np.concatenate([p[1] for p in pieces])
    k, first = np.unique(k, return_index=True)
    return k, t[first], info


# ------------------------------------------------------------------ map
def whittaker(y: np.ndarray, w: np.ndarray, lam: float, tol: float = 0.015, iters: int = 4) -> np.ndarray:
    """Smoothest curve through ``y`` (weights ``w``, 0 = unknown), outliers down-weighted. Unknown ends extend
    as straight lines."""
    n = len(y)
    d = sparse.diags([1.0, -2.0, 1.0], [0, 1, 2], shape=(n - 2, n))
    pen = lam * (d.T @ d)
    rob = np.ones(n)
    y = np.where(w > 0, y, 0.0)
    for _ in range(iters):
        ww = w * rob + 1e-9
        x = spsolve((sparse.diags(ww) + pen).tocsc(), ww * y)
        r = np.abs(y - x)
        seen = w > 0
        c = max(tol, 4 * float(np.median(r[seen]))) if seen.any() else tol
        rob = np.clip(1 - (r / (2 * c)) ** 2, 0.02, 1.0) ** 2
    return x


def _fold(u: np.ndarray, s: np.ndarray, bins: int = 200) -> np.ndarray:
    """Circular histogram of attack positions within the beat (``u`` in beats), smoothed."""
    h = np.zeros(bins)
    np.add.at(h, np.floor((u % 1.0) * bins).astype(int) % bins, s)
    return gaussian_filter1d(h, 2.0, mode="wrap")


def _peak_shift(score: np.ndarray, lags: np.ndarray) -> float:
    i = int(np.argmax(score))
    if 0 < i < len(score) - 1:
        a, b, c = score[i - 1 : i + 2]
        den = a - 2 * b + c
        if den < 0:
            return float(lags[i] + 0.5 * (a - c) / den * (lags[1] - lags[0]))
    return float(lags[i])


def phase_offset(times: np.ndarray, strength: np.ndarray, beat_t: np.ndarray) -> float:
    """Constant offset (beats) from the mapped beats to the pattern's attack peak."""
    u = np.interp(times, beat_t, np.arange(len(beat_t)))
    h = _fold(u, strength)
    reach = int(PHASE_MAX * len(h))
    lags = np.arange(-reach, reach + 1)
    score = h[lags % len(h)]
    if h.max() <= 0 or score.max() < 0.25 * h.max():
        return 0.0
    return (_peak_shift(score, lags.astype(float)) + 0.5) / len(h)


def window_lags(times: np.ndarray, strength: np.ndarray, beat_t: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Drift (seconds) of the drum pattern at every beat against the whole song's pattern, and its weight."""
    n = len(beat_t)
    inside = (times >= beat_t[0]) & (times <= beat_t[-1])
    u = np.interp(times[inside], beat_t, np.arange(n))
    s = strength[inside]
    template = _fold(u, s)
    bins = len(template)
    reach = int(LAG_MAX * bins)
    lags = np.arange(-reach, reach + 1)
    rolled = np.stack([np.roll(template, int(v)) for v in lags])
    rolled = rolled - rolled.mean(axis=1, keepdims=True)
    rolled /= np.linalg.norm(rolled, axis=1, keepdims=True) + 1e-12
    centres, val, wt = [], [], []
    for a in range(0, n, LAG_STEP):
        lo, hi = a - LAG_BEATS / 2, a + LAG_BEATS / 2
        sel = (u >= lo) & (u < hi)
        if sel.sum() < LAG_BEATS / 2:
            continue
        h = _fold(u[sel], s[sel])
        h = h - h.mean()
        score = rolled @ h / (np.linalg.norm(h) + 1e-12)
        best = float(score.max())
        lag = _peak_shift(score, lags.astype(float)) / bins
        if best < 0.5 or abs(lag) >= LAG_MAX * 0.98:
            continue
        centres.append(a)
        val.append(lag * float(np.median(np.diff(beat_t))))
        wt.append(best**2 * min(1.0, sel.sum() / LAG_BEATS))
    out, w = np.zeros(n), np.zeros(n)
    if centres:
        c = np.asarray(centres)
        out[c], w[c] = val, wt
    return out, w


def beat_map(
    k: np.ndarray,
    t: np.ndarray,
    times: np.ndarray,
    strength: np.ndarray,
    duration: float,
    period: float,
) -> tuple[np.ndarray, np.ndarray, dict]:
    """Source time of every beat over the whole file, from numbered beats and drum attacks.
    Returns (beat numbers, times, info); info["weight"] marks beats backed by drum evidence.
    """
    pad_lo = int(np.ceil(t[0] / period)) + 4
    pad_hi = int(np.ceil((duration - t[-1]) / period)) + 4
    ks = np.arange(k[0] - pad_lo, k[-1] + pad_hi + 1)
    y, w = np.zeros(len(ks)), np.zeros(len(ks))
    y[k - ks[0]], w[k - ks[0]] = t, 1.0
    beat_t = whittaker(y, w, MAP_LAMBDA, tol=0.02)
    drum_w = np.zeros(len(ks))
    offset = 0.0
    if len(times) > 32:
        offset = phase_offset(times, strength, beat_t) * period
        beat_t = beat_t + offset
        for _ in range(2):
            lag, lw = window_lags(times, strength, beat_t)
            if (lw > 0).sum() < 4:
                break
            drift = whittaker(lag, lw, MAP_LAMBDA / 3, tol=0.008)
            beat_t = beat_t + drift
            drum_w = lw
    beat_t = np.maximum.accumulate(beat_t + np.arange(len(beat_t)) * 1e-6)
    return ks, beat_t, {"tracker_offset_ms": round(offset * 1000, 1), "weight": drum_w}


def straight_line(ks: np.ndarray, beat_t: np.ndarray, weight: np.ndarray) -> tuple[float, float, float]:
    """(slope, intercept, worst departure in s) of one line through the drum-backed beats (all, if too few)."""
    use = weight > 0
    if use.sum() < 8:
        use = np.ones(len(ks), bool)
    slope, icpt = np.polyfit(
        ks[use],
        beat_t[use],
        1,
        w=np.sqrt(weight[use]) if (weight > 0).sum() >= 8 else None,
    )
    lo, hi = np.nonzero(use)[0][[0, -1]]
    worst = float(np.abs(beat_t[lo : hi + 1] - (icpt + slope * ks[lo : hi + 1])).max())
    return float(slope), float(icpt), worst


def steady_tempo(
    ks: np.ndarray, beat_t: np.ndarray, weight: np.ndarray, times: np.ndarray, strength: np.ndarray
) -> tuple[float, float, float, np.ndarray] | None:
    """Is the song (mostly) one tempo after all? A map bent by a miscounted breakdown is not drift: the drums then
    still sit on one straight grid. Lines at the map's own tempo and at the nearest whole and half BPM are tried
    against the drum pattern itself. Returns (slope, intercept, share of the clear drum windows on the line, map that
    follows the line except where those windows leave it), or None."""
    use = weight > 0
    if len(times) < 64 or use.sum() < 8:
        return None
    usual = 60.0 / float(np.median(np.diff(beat_t)))
    best = None
    for bpm in {usual, round(usual), round(2 * usual) / 2}:
        slope = 60.0 / bpm
        r = beat_t[use] - slope * ks[use]
        near = np.abs(r[:, None] - r[None, :]) < STEADY_TOL_S  # the offset most of the map agrees on
        icpt = float(np.median(r[near[int(np.argmax(near @ weight[use]))]]))
        for _ in range(3):
            lag, lw = window_lags(times, strength, icpt + slope * ks)
            good = lw > CLEAR
            if good.sum() < 4:
                break
            fix = np.polyfit(ks[good], lag[good], 1, w=lw[good] / (1 + (lag[good] / 0.008) ** 2))
            slope, icpt = slope + fix[0], icpt + fix[1]
        # the lags are read against the line's own pattern, so they cannot say where in the beat the line lies: the
        # map (the tracker's beats) does. Without this a syncopated pattern walked the whole grid off the drums.
        away = (beat_t[use] - slope * ks[use] - icpt + slope / 2) % slope - slope / 2
        if abs(float(np.median(away))) > STEADY_ANCHOR_S:
            icpt += float(np.median(away))
        line = icpt + slope * ks
        lag, lw = window_lags(times, strength, line)
        u = np.interp(times, line, np.arange(len(ks)))
        idx = np.arange(0, len(ks), LAG_STEP)
        heard = np.array([((u >= a - LAG_BEATS / 2) & (u < a + LAG_BEATS / 2)).sum() >= LAG_BEATS / 2 for a in idx])
        idx = idx[heard]
        clear = lw[idx] > CLEAR
        on = clear & (np.abs(lag[idx]) <= STEADY_TOL_S)
        if clear.sum() < 4 or clear.sum() < STEADY_HEARD * len(idx):
            continue
        share = float(on.sum() / clear.sum())
        if best is None or share > best[0]:
            best = (share, float(slope), float(icpt), lag, lw)
    if best is None or best[0] < STEADY_BASE:
        return None
    share, slope, icpt, lag, lw = best
    bent = icpt + slope * ks + whittaker(lag, lw, MAP_LAMBDA / 3, tol=0.008)
    return slope, icpt, share, bent


# ------------------------------------------------------------------ slow drift
def _rises(mono: np.ndarray, rate: int) -> list[np.ndarray]:
    """The 3 ms rise in dB of the low, mid and high band, one value per 44 samples (the first at 1.5 ms)."""
    hop, win = 44, 132
    out = []
    for edges in ((35, 150), (150, 2500), (2500, min(12000, 0.45 * rate))):
        band = sosfiltfilt(butter(2, edges, "bandpass", fs=rate, output="sos"), mono)
        power = np.concatenate(([0.0], np.cumsum(band * band)))
        starts = np.arange(0, len(mono) - win, hop)
        env = np.sqrt(np.maximum(power[starts + win] - power[starts], 0) / win)
        level = 20 * np.log10(env + 10 ** (-45 / 20) * np.percentile(env, 95) + 1e-12)
        rise = np.zeros_like(level)
        rise[3:] = level[3:] - level[:-3]
        out.append(np.clip(rise, 0, 18))
    return out


@heard_once
def drum_hits(drums: np.ndarray, rate: int) -> np.ndarray:
    """Times of the clear drum hits: the 3 ms rise in dB summed over low, mid and high (so one sustained voice
    cannot win), the strongest 2 % of the file. Finer than ``attacks`` for timing single hits."""
    mono = drums.mean(axis=1).astype(np.float64)
    hop, win = 44, 132
    if len(mono) < 10 * win:
        return np.zeros(0)
    total = sum(_rises(mono, rate))
    height = max(float(np.percentile(total, 98)), 1e-6)
    peaks, _ = find_peaks(total, height=height, distance=max(1, int(0.06 * rate / hop)))
    return (peaks * hop + win / 2) / rate - 0.0015


@heard_once
def struck_times(drums: np.ndarray, rate: int) -> np.ndarray:
    """Times of the drums' low and mid attacks (``drum_hits``'s reading without the high band: a hat alone holds no beat)."""
    mono = drums.mean(axis=1).astype(np.float64)
    hop, win = 44, 132
    if len(mono) < 10 * win:
        return np.zeros(0)
    total = np.maximum(*_rises(mono, rate)[:2])
    peaks, _ = find_peaks(total, height=max(float(np.percentile(total, 98)), STRUCK_RISE_DB), distance=max(1, int(0.06 * rate / hop)))
    return (peaks * hop + win / 2) / rate - 0.0015


def pattern_lags(drums: np.ndarray, rate: int, bpm: float, beat0: int, spans: list[tuple[int, int]]) -> list:
    """The third drum reading: how late (ms) the whole drum pattern of each ``(first beat, beats)`` span lies against
    the song's own. One bar of each band's attack curve, averaged over the span, is slid against the same average of
    the whole song, so every hit counts and not only the loudest one near each beat. None where no band matches."""
    mono = drums.mean(axis=1).astype(np.float64)
    bar, hop = BEATS * 60.0 / bpm, 44
    size, reach = int(round(bar / 0.001)), int(PATTERN_REACH_S / 0.001)
    starts = beat0 / rate + bar * np.arange(max(0, int((len(mono) / rate - beat0 / rate) / bar)))
    if not spans or len(starts) < PATTERN_BARS:
        return [None] * len(spans)
    at = starts[:, None] + np.arange(size)[None, :] * (bar / size)
    total, weight = np.zeros(len(spans)), np.zeros(len(spans))
    lags = np.arange(-reach, reach + 1)
    for curve in _rises(mono, rate):
        folded = np.interp(at, (np.arange(len(curve)) * hop + 66) / rate, curve, left=0, right=0)
        level = folded.mean(axis=1)
        if level.max() <= 0:
            continue
        playing = level > 0.3 * np.percentile(level, 75)
        usual = folded[playing].mean(axis=0)
        usual = usual - usual.mean()
        for i, (first, beats) in enumerate(spans):
            use = playing & (np.arange(len(starts)) * BEATS >= first) & (np.arange(len(starts)) * BEATS < first + beats)
            if use.sum() < PATTERN_BARS:
                continue
            here = folded[use].mean(axis=0)
            here = here - here.mean()
            corr = np.fft.irfft(np.fft.rfft(here) * np.conj(np.fft.rfft(usual)), size)[lags % size]
            corr /= np.linalg.norm(here) * np.linalg.norm(usual) + 1e-12
            best = int(np.argmax(corr))
            if corr[best] < PATTERN_MATCH or best in (0, len(lags) - 1):
                continue
            w = use.sum() / 16 * (corr[best] - 0.4) ** 2
            total[i] += w * (lags[best] + _vertex(corr[best - 1 : best + 2]))
            weight[i] += w
    return [float(t / w) if w > 0 else None for t, w in zip(total, weight)]


def _vertex(three: np.ndarray) -> float:
    """Where between its samples a peak lies (-0.5 to 0.5), by the parabola through the three around it."""
    a, b, c = three
    bend = a - 2 * b + c
    return float(0.5 * (a - c) / bend) if bend < 0 else 0.0


def slide(u: np.ndarray, strength: np.ndarray, n_beats: int, kick: tuple | None = None) -> np.ndarray:
    """A tempo change the map did not follow, in beats late per grid beat (``u``: attack positions on the output, in
    beats; ``kick``: the same for the low band alone, which hats cannot make look alike a sixteenth over). The
    pattern's lag is tracked from window to window, each searched only near the one before, so a slow slide is followed
    however far it goes, while a sudden other pattern (a fill, syncopation) is not. Zero unless the lag leaves
    ``SLIDE_MIN_BEATS`` for three windows or more. A lasting jump of less than ``JUMP_MAX`` beats (a part that returns
    late after a break) is taken too; half a beat is ``half_beat_edits``' business."""
    none = np.zeros(n_beats)
    bins = 200
    lags = np.arange(bins)
    centres = np.arange(0, n_beats, LAG_STEP)

    def scored(pos: np.ndarray, weight: np.ndarray) -> np.ndarray:
        template = _fold(pos, weight)
        template = template - template.mean()
        rolled = np.stack([np.roll(template, v) for v in lags])
        rolled /= np.linalg.norm(rolled, axis=1, keepdims=True) + 1e-12
        out = np.zeros((len(centres), bins))
        for i, c in enumerate(centres):
            sel = (pos >= c - SLIDE_BEATS / 2) & (pos < c + SLIDE_BEATS / 2)
            if sel.sum() >= SLIDE_BEATS:
                h = _fold(pos[sel], weight[sel])
                h = h - h.mean()
                out[i] = rolled @ h / (np.linalg.norm(h) + 1e-12)
        return out

    scores = scored(u, strength)
    if kick is not None and len(kick[0]) > 64:
        low = scored(*kick)
        both = low.max(axis=1) >= KICK_CLEAR
        scores[both] = 0.5 * (scores[both] + low[both])
    reach = int(SLIDE_STEP * bins)
    near = np.arange(-reach, reach + 1)
    calm = scores[:, near % bins].max(axis=1)  # where the song is on its grid: the tracking starts there
    if len(centres) < 6 or calm.max() < 0.6:
        return none
    good = calm >= 0.8 * calm.max()
    runs = np.convolve(good.astype(float), np.ones(8), mode="same")
    seed = int(np.argmax(np.where(good, runs + calm, 0)))
    top = np.argmax(scores, axis=1)  # each window's best lag anywhere in the beat
    lag = np.full(len(centres), np.nan)
    for step in (1, -1):
        at, i = 0, seed
        while 0 <= i < len(centres):
            allowed = at + near
            best = int(allowed[np.argmax(scores[i, allowed % bins])])
            here = scores[i, best % bins]
            ahead = i + step
            to = (int(top[i]) + bins // 2) % bins - bins // 2  # the nearest way to say the same lag
            jumped = (
                abs(to) < JUMP_MAX * bins
                and abs(to - at) < JUMP_MAX * bins
                and 0 <= ahead < len(centres)
                and scores[i, top[i]] >= 0.6
                and scores[i, top[i]] - here >= JUMP_GAIN
                and scores[ahead, top[i]] - scores[ahead, at % bins] >= JUMP_GAIN
            )  # clear twice
            if jumped:
                k, old = i - step, at % bins  # it began where the new place first fits better (or in the break)
                while 0 <= k < len(centres) and (not scores[k].any() or scores[k, to % bins] > scores[k, old]):
                    lag[k] = to / bins
                    k -= step
                best, here = to, scores[i, top[i]]
            if here >= SLIDE_CORR:
                at = best
                lag[i] = at / bins
            i += step
    seen = np.isfinite(lag)
    if seen.sum() < 3:
        return none
    lag = median_filter(lag[seen], size=3, mode="nearest")
    clear = scores[seen, np.round(lag * bins).astype(int) % bins] >= 0.6
    off = (np.abs(lag) > SLIDE_MIN_BEATS) & clear
    if len(off) < 3 or not (off[:-2] & off[1:-1] & off[2:]).any():
        return none
    return np.interp(np.arange(n_beats), centres[seen], lag)  # across a break the change is spread over it


def place_jump(parts: tuple, rate: int, start: float, beat: float, near: float, reach: int,
               downs: np.ndarray | None = None) -> float:
    """Where the cut for a half-beat jump found near ``near`` (beat) goes, in beats: the half beat ``[at - 0.5, at]`` is
    what ``apply_edits`` takes out or plays again.

    The change point is where the tracked downbeats stop being whole beats apart, when they show it (two on each side
    agreeing, half a beat between the sides). Else: beat by beat, each part's attacks against its own template of the bars well before (in place
    against half a beat over), and the beat that best splits the two, both parts together. Then the longest silence of
    both parts within ``PLACE_NEAR`` beats of it: if it is at least ``PLACE_GAP`` beats the cut goes in its middle, so
    nothing that sounds is squeezed; else on the bar line at the change point. Limits: a fill that already leans half a
    beat over moves the change point; a silence that is not the break (a stop just before it) would be taken."""
    lo, hi = max(int(near) - reach, 0), int(near) + reach
    value = np.zeros(hi - lo)
    every = []
    for x in parts:
        times, strength = attacks(x, rate)
        u = (times - start) / beat
        if not len(u):
            continue
        every.append(u[strength >= 0.25 * np.median(strength)])
        ref = (u >= near - reach - 64) & (u < near - reach)
        if ref.sum() < 32:
            ref = u < max(near - 16, 32)
        template = _fold(u[ref], strength[ref])
        template = template - template.mean()
        template /= np.linalg.norm(template) + 1e-12
        over = np.roll(template, len(template) // 2) - template  # positive: that phase says half a beat over
        at_phase = over[np.floor((u % 1.0) * len(over)).astype(int) % len(over)]
        for b in range(lo, hi):
            sel = (u >= b - 0.25) & (u < b + 0.75)
            if sel.any():
                value[b - lo] += float((at_phase[sel] * strength[sel]).sum() / strength[sel].sum())
    cum = np.concatenate(([0.0], np.cumsum(value)))
    split = lo + int(np.argmax(cum[-1] - 2 * cum))  # most "in place" before it and "half over" after it
    tracked = _downbeat_break(downs, lo, hi, near)
    if tracked is not None:
        split = tracked
    heard = np.sort(np.concatenate(every)) if every else np.zeros(0)
    heard = heard[(heard >= split - PLACE_NEAR - 4) & (heard <= split + PLACE_NEAR + 4)]
    if len(heard) > 1:
        silences = np.diff(heard)
        mids = (heard[1:] + heard[:-1]) / 2
        silences = np.where(np.abs(mids - split) <= PLACE_NEAR, silences, 0.0)
        i = int(np.argmax(silences))
        if silences[i] >= PLACE_GAP:
            return float(mids[i] + 0.25)
    return float(BEATS * round(split / BEATS)) if tracked is None else float(round(split))


def _downbeat_break(downs: np.ndarray | None, lo: float, hi: float, near: float) -> float | None:
    """The middle of the step, nearest ``near`` inside [lo, hi], where the downbeats before and after lie half a beat
    apart (two on each side, each pair agreeing). None where the tracker shows no such place."""
    if downs is None:
        return None
    d = np.sort(np.asarray(downs, float))

    def apart(a: float, b: float) -> float:  # how far b is from whole beats after a, 0 to 0.5
        return abs((b - a + 0.5) % 1.0 - 0.5)

    found = [
        (d[i] + d[i + 1]) / 2
        for i in range(1, len(d) - 2)
        if apart(d[i], d[i + 1]) > 0.3 and apart(d[i - 1], d[i]) < 0.2 and apart(d[i + 1], d[i + 2]) < 0.2
        and lo <= (d[i] + d[i + 1]) / 2 <= hi
    ]
    return float(min(found, key=lambda c: abs(c - near))) if found else None


def two_part_edits(done: dict[str, np.ndarray], rate: int, start: float, beat: float, downs: np.ndarray) -> list:
    """A second rule beside ``half_beat_edits``, which asks one part to be very sure: here TWO parts must each lean half
    a beat over only a little, but for ``TWO_NEED`` windows in a row. The parts are the beat and bass file and the rest
    of the instrumental where the three-file cuts are there, else the drums and bass + other. Template: the first three
    quarters of the song, so it sees a jump only when most of the song lies before it (on synthetic songs it missed one
    early, and one with 64 beats after it). Its edit is kept only if the file check then hears no jump it did not hear
    before. Limits were set on the owner's 30 songs; no false alarm on 88 open and synthetic songs."""
    if "beat_bass" in done and "instrumental" in done:
        parts = (done["beat_bass"], done["instrumental"] - done["beat_bass"])
    else:
        parts = (done["drums"], done["bass"] + done["other"])
    scores = []
    for x in parts:
        times, strength = attacks(x, rate)
        u = (times - start) / beat
        if len(u) < 64:
            return []
        first = u < 0.75 * u[-1]
        template = _fold(u[first], strength[first])
        template = template - template.mean()
        template /= np.linalg.norm(template) + 1e-12
        lean = []
        for a in range(0, int(u[-1]) - TWO_WIN // 2, TWO_STEP):
            sel = (u >= a) & (u < a + TWO_WIN)
            h = _fold(u[sel], strength[sel])
            h = h - h.mean()
            h /= np.linalg.norm(h) + 1e-12
            gain = float(np.roll(template, len(template) // 2) @ h - template @ h)
            lean.append(gain if sel.sum() >= TWO_WIN // 2 else 0.0)
        scores.append(np.asarray(lean))
    n = min(len(s) for s in scores)
    on = (scores[0][:n] > TWO_LIMIT) & (scores[1][:n] > TWO_LIMIT)
    i = next((i for i in range(n - TWO_NEED + 1) if on[i : i + TWO_NEED].all()), None)
    if i is None:
        return []
    j = i
    while j < n and on[j]:
        j += 1
    at = i * TWO_STEP
    downs = np.asarray(downs, float)
    before, after = downs[downs < at], downs[downs >= at]
    delta = -0.5
    if len(before) and len(after):
        phase = float(np.angle(np.exp(2j * np.pi * before / BEATS).sum()) / (2 * np.pi) * BEATS)
        delta = min((0.5, -0.5), key=lambda d: np.abs((after + d - phase + BEATS / 2) % BEATS - BEATS / 2).mean())
    edits = [(place_jump(parts, rate, start, beat, at + TWO_WIN // 2, TWO_WIN, downs), delta)]
    if j < n - 1:  # the song comes back
        edits.append((place_jump(parts, rate, start, beat, j * TWO_STEP + TWO_WIN // 2, TWO_WIN, downs), -delta))

    def jumps(x: np.ndarray) -> int:
        r = file_check.timing(resample_poly(x.astype(np.float64).mean(axis=1), 1, rate // file_check.ASR), 60 / beat)
        return int(bool(r.get("jump")))

    made = apply_edits(done["mix"], edits, start * rate, beat * rate, rate)
    return edits if jumps(made) <= jumps(done["mix"]) else []


def half_beat_edits(done: dict[str, np.ndarray], rate: int, start: float, beat: float, downs: np.ndarray) -> list:
    """Passages that sit half a beat off the rest of the song (an odd-length break), as beat edits of -0.5 or +0.5.
    Hats alone look the same half a beat over, so bass + other must clearly say so and the drums not object, for
    ``HALF_WINDOWS`` windows in a row. ``start``: time of grid beat 0; ``beat``: seconds; ``downs``: tracked downbeats
    in beats. Returns ``[(beat, delta)]`` for ``apply_edits``: at the drums' return nearest the start of the passage
    (and the opposite where the song comes back)."""
    drums_t, drums_s = attacks(done["drums"], rate)
    tonal_t, tonal_s = attacks(done["bass"] + done["other"], rate)
    if len(drums_t) < 64 or len(tonal_t) < 64:
        return []
    folds = []
    for t, strength in ((drums_t, drums_s), (tonal_t, tonal_s)):
        u = (t - start) / beat
        template = _fold(u, strength)
        template = template - template.mean()
        template /= np.linalg.norm(template) + 1e-12
        folds.append((u, strength, np.stack((template, np.roll(template, len(template) // 2)))))
    n = int(max(folds[0][0][-1], folds[1][0][-1])) + 1
    half, back, lean = [], [], []
    for a in range(0, n, LAG_STEP):
        gain = []
        for u, strength, templates in folds:
            sel = (u >= a) & (u < a + CHECK_BARS)
            h = _fold(u[sel], strength[sel])
            h = h - h.mean()
            score = templates @ h / (np.linalg.norm(h) + 1e-12)
            gain.append(score[1] - score[0] if sel.sum() >= CHECK_BARS else 0.0)
        lean.append(gain[1])
        back.append(gain[1] <= -HALF_TONAL / 2)
        half.append(gain[0] >= -HALF_DRUMS and gain[1] >= HALF_TONAL)
    half = np.asarray(half)
    edits, i = [], 0
    drum_beats = folds[0][0]
    gaps = np.nonzero(np.diff(drum_beats) > 4)[0]
    returns = drum_beats[gaps + 1]  # first hit after a drumless bar or more that the drums really come back with
    returns = np.array([r for r in returns if ((drum_beats >= r) & (drum_beats < r + 4)).sum() >= 4])

    def seam(a: int) -> int:
        near = returns[np.abs(returns - a) <= 2 * CHECK_BARS]
        return int(round(near[np.argmin(np.abs(near - a))])) if len(near) else a + CHECK_BARS // 2

    while i < len(half):
        j = i
        while j < len(half) and half[j] == half[i]:
            j += 1
        if half[i] and j - i >= HALF_WINDOWS:
            first = i
            while first > 0 and lean[first - 1] >= 0:  # it began where the music first leaned that way
                first -= 1
            at = seam(first * LAG_STEP)
            before, after = downs[downs < at], downs[downs >= at]
            delta = -0.5
            if len(before) and len(after):
                phase = np.bincount(np.round(before).astype(int) % BEATS, minlength=BEATS)
                delta = max((-0.5, 0.5), key=lambda d: phase[np.round(after + d).astype(int) % BEATS].sum())
            edits.append((at, delta))
            returns_at = next((k for k in range(j, len(half) - HALF_WINDOWS) if all(back[k : k + HALF_WINDOWS])), None)
            if returns_at is None:
                break  # it stays half a beat over to the end
            edits.append((seam(returns_at * LAG_STEP), -delta))
            j = returns_at
        i = j
    return edits


def jump_edits(mix: np.ndarray, rate: int, target: float, start: float, beat: float, downs: np.ndarray) -> list:
    """A half-beat jump still heard in the finished MIX, as beat edits of -0.5 or +0.5 (the same form as
    ``half_beat_edits``). That function needs the separated drums not to object and the music parts to say so, and
    separators differ in both; this takes nothing from the separated parts: the file check's jump test says there is
    one, and the tracker's downbeats (tracked on the recording) say where it starts and which way to take it out. An
    edit is returned only if the file check finds no jump of any size once it is made. ``start``: time of grid beat 0;
    ``beat``: seconds; ``downs``: tracked downbeats in beats. Limits: jumps of about half a beat only, at most
    ``JUMPS_MOST``; the cut is on a bar line, so the half bar around the real break may sound odd."""

    def heard(x: np.ndarray) -> tuple[float, float] | None:
        r = file_check.timing(resample_poly(x.astype(np.float64).mean(axis=1), 1, rate // file_check.ASR), target)
        if not r.get("jump"):  # none heard, or too little steady beat to judge (a short file)
            return None
        return float(r["t"][r["step"]]), float(r["jump"])

    edits: list[tuple[int, float]] = []
    x, at = mix, np.sort(np.asarray(downs, float))
    found = heard(x) if len(at) >= 2 * JUMP_DOWNS else None
    while found is not None and len(edits) < JUMPS_MOST:
        if not JUMP_PART[0] <= abs(found[1]) / 1000 / beat <= JUMP_PART[1]:
            break
        near = (found[0] - start) / beat
        before = at[at < near - JUMP_REACH]
        if len(before) < JUMP_DOWNS:
            break
        # where the bars lie before the break, as they stand: that part may itself sit half a beat off the grid
        phase = float(np.angle(np.exp(2j * np.pi * before / BEATS).sum()) / (2 * np.pi) * BEATS)

        def on_the_one(d: np.ndarray) -> np.ndarray:
            return np.abs((d - phase + BEATS / 2) % BEATS - BEATS / 2) < 0.25

        fits = []
        for delta in (0.5, -0.5):
            for c in range(int(near) - JUMP_REACH, int(near) + JUMP_REACH + 1):
                if c % BEATS != int(np.floor(phase + 0.25)) % BEATS:
                    continue
                after = at[(at >= c - 0.75) & (at < c + 4 * JUMP_REACH)]
                won = int(on_the_one(after + delta).sum())
                if won >= JUMP_DOWNS and won > 0.5 * len(after):
                    score = int(on_the_one(at[at < c - 0.75]).sum()) + int(on_the_one(at[at >= c - 0.75] + delta).sum())
                    fits.append((-score, c, delta))
        made = None
        best = sorted(fits)[:JUMP_TRIES]
        if best:  # the downbeats give the side and the neighbourhood; the attacks give the place
            placed = place_jump((x,), rate, start, beat, best[0][1], JUMP_REACH, at)
            best = [(0, placed, best[0][2]), *best]
        for _, c, delta in best:
            trial = apply_edits(x, [(c, delta)], start * rate, beat * rate, rate)
            if heard(trial) is None:
                made = (c, delta, trial)
                break
        if made is None:
            break
        edits.append((made[0], made[1]))
        x = made[2]
        at = np.where(at >= made[0] - 0.75, at + made[1], at)
        found = None
    return edits


def limit_slope(x: np.ndarray, step: float) -> np.ndarray:
    """``x`` with no change above ``step`` per element: a jump becomes a ramp centred on it, not a lurch in tempo."""
    ahead, back = x.copy(), x.copy()
    for i in range(1, len(x)):
        ahead[i] = np.clip(x[i], ahead[i - 1] - step, ahead[i - 1] + step)
        back[-1 - i] = np.clip(x[-1 - i], back[-i] - step, back[-i] + step)
    return 0.5 * (ahead + back)


def grid_offset(drums: np.ndarray, rate: int, bpm: float, beat0: int) -> float:
    """Seconds the grid has to move (positive: later) to lie on the drums, by the calibrated reading of the finished
    file's grid (``grid_view``). Zero when it is within ``CENTRE_TOL_S`` or cannot be judged."""
    if len(drums) < 4 * rate:
        return 0.0
    m = grid_view.measure(drums, bpm=bpm, beat1_s=beat0 / rate, rate=rate)
    late = m["median_offset_ms"]
    if late is None:
        return kick_offset(np.array([k["time_s"] for k in m["kicks"]]), bpm, beat0 / rate)
    return 0.0 if abs(late) <= 1000 * CENTRE_TOL_S else late / 1000


def kick_offset(kicks: np.ndarray, bpm: float, beat1_s: float) -> float:
    """Where the kicks sit against beats and off-beats (seconds, positive: late), when most of them agree; else 0."""
    if len(kicks) < 2 * CHECK_MIN_ATTACKS:
        return 0.0
    half = 30.0 / bpm
    off = (kicks - beat1_s + half / 2) % half - half / 2
    near = np.abs((off[:, None] - off[None, :] + half / 2) % half - half / 2) <= KICK_NEAR * 2 * half
    best = int(np.argmax(near.sum(axis=1)))
    if near[best].mean() < KICK_AGREE:
        return 0.0
    at = float(off[best] + np.median((off[near[best]] - off[best] + half / 2) % half - half / 2))
    return at if CENTRE_TOL_S < abs(at) <= KICK_REACH * 2 * half else 0.0


def own_drift(drums: np.ndarray, rate: int, bpm: float, beat0: int) -> float | None:
    """The second drum reading, apart from ``grid_view``: the farthest 16-bar median of the drum hits from the song's
    own centre against the grid, in ms. None with too few hits."""
    beat = 60.0 / bpm
    u = (drum_hits(drums, rate) - beat0 / rate) / beat
    off = (u - np.round(u)) * beat
    on = np.abs(off) < DRIFT_REACH_S
    k, off = np.round(u)[on], off[on]
    if len(off) < 2 * CHECK_MIN_ATTACKS:
        return None
    centre = float(np.median(off))
    size = CHECK_BARS * BEATS
    windows = [off[(k >= a) & (k < a + size)] for a in range(0, int(k.max()) + 1, size)]
    worst = [abs(float(np.median(w)) - centre) for w in windows if len(w) >= CHECK_MIN_ATTACKS]
    return round(1000 * max(worst), 1) if worst else None


def readers_agree(gv_ms: float | None, own_ms: float | None) -> bool:
    """Exact: one reader within ``EXACT_MS`` and neither above ``EXACT_CEILING_MS``. A missing reading does not vote."""
    got = [v for v in (gv_ms, own_ms) if v is not None]
    return bool(got) and min(got) < EXACT_MS and max(got) <= EXACT_CEILING_MS


def drum_readings(drums: np.ndarray, rate: int, bpm: float, beat0: int, windows: list[dict]) -> list[list]:
    """The three drum readings (ms late against the song's own middle, None where unread) on ``grid_view``'s windows:
    its own, the median of the clear drum hits, and the whole pattern (``pattern_lags``)."""
    spans = [((w["bar"] - 1) * BEATS, w["bars"] * BEATS) for w in windows]
    beat = 60.0 / bpm
    u = (drum_hits(drums, rate) - beat0 / rate) / beat
    off = (u - np.round(u)) * beat
    on = np.abs(off) < DRIFT_REACH_S
    k, off = np.round(u)[on], 1000 * off[on]
    hits = [off[(k >= a) & (k < a + n)] for a, n in spans]
    three = [
        [w["offset_ms"] for w in windows],
        [float(np.median(h)) if len(h) >= CHECK_MIN_ATTACKS else None for h in hits],
        pattern_lags(drums, rate, bpm, beat0, spans),
    ]
    for i, got in enumerate(three):
        read = [v for v in got if v is not None]
        middle = float(np.median(read)) if read else 0.0
        three[i] = [None if v is None else v - middle for v in got]
    return three


def _spread(values: list) -> float | None:
    got = [v for v in values if v is not None]
    return round(max(got) - min(got), 1) if len(got) >= 2 else None


def polish(done: dict[str, np.ndarray], rate: int, bpm: float, beat0: int) -> tuple[dict[str, np.ndarray], dict]:
    """Where ``grid_view``'s drum drift is over its limit, warp the audio by the middle one of three drum readings per
    16-bar window (straight lines between window centres): a window moves only as far as two readings say, so the audio
    is never fitted to one checker. Kept only when ``grid_view`` then reads less drift and the other two readings, taken
    together, do not get worse by more than ``OWN_WORSE_MS``."""
    info = {"before_ms": None, "after_ms": None, "own_before_ms": None, "own_after_ms": None, "applied": False}
    if len(done["drums"]) < 4 * rate:
        return done, info
    m = grid_view.measure(done["drums"], bpm=bpm, beat1_s=beat0 / rate, rate=rate)
    own = own_drift(done["drums"], rate, bpm, beat0)
    info.update(before_ms=m["drift_ms"], after_ms=m["drift_ms"], own_before_ms=own, own_after_ms=own)
    if m["drift_ms"] is None or m["drift_ms"] <= grid_view.DRUMS_DRIFT_LIMIT_MS:
        return done, info
    three = drum_readings(done["drums"], rate, bpm, beat0, m["windows"])
    both = [(w, [v for v in got if v is not None]) for w, got in zip(m["windows"], zip(*three))]
    both = [(w, float(np.median(v))) for w, v in both if len(v) >= 2]
    if len(both) < 2:
        return done, info
    bar = BEATS * 60.0 / bpm
    centre = [beat0 / rate + (w["bar"] - 1 + w["bars"] / 2) * bar for w, _ in both]
    late = np.array([v for _, v in both]) / 1000
    now = np.arange(len(done["mix"])) / rate
    pos = (now + np.interp(now, centre, late)) * rate
    pos, info["taken_back_s"] = take_back(pos, done["drums"], rate, beat0 / rate, 60.0 / bpm)
    moved = {n: read_at(x, pos, rate) for n, x in done.items()}
    after = grid_view.measure(moved["drums"], bpm=bpm, beat1_s=beat0 / rate, rate=rate)["drift_ms"]
    own_after = own_drift(moved["drums"], rate, bpm, beat0)
    then = drum_readings(moved["drums"], rate, bpm, beat0, m["windows"])
    was, is_ = ([_spread(r[i]) for i in (1, 2)] for r in (three, then))
    info.update(pattern_before_ms=was[1], pattern_after_ms=is_[1], rejected_ms=after, rejected_own_ms=own_after)
    worse = sum(v or 0.0 for v in is_) > sum(v or 0.0 for v in was) + 2 * OWN_WORSE_MS
    if after is None or after >= m["drift_ms"] or worse:
        info["pattern_after_ms"] = was[1]
        return done, info
    info.pop("rejected_ms"), info.pop("rejected_own_ms")
    info.update(after_ms=after, own_after_ms=own_after, applied=True)
    return moved, info


def tail_change(u: np.ndarray, strength: np.ndarray, n_beats: int) -> tuple[int, np.ndarray, dict] | None:
    """A part that runs to the end of the song off the grid, which the window-to-window tracker cannot take: a step (it
    comes back after a break a fraction of a beat off and stays there) or an ending at another steady tempo. ``u``: drum
    attack positions on the output in beats. Returns
    ``(first beat, beats late per grid beat, info)``."""
    bins = 200
    centres = np.arange(TAIL_WINDOW // 2, n_beats, LAG_STEP)
    template = _fold(u[u < TAIL_TEMPLATE * n_beats], strength[u < TAIL_TEMPLATE * n_beats])
    template = template - template.mean()
    rolled = np.stack([np.roll(template, v) for v in range(bins)])
    rolled /= np.linalg.norm(rolled, axis=1, keepdims=True) + 1e-12

    def score(pos: np.ndarray, weight: np.ndarray, at: np.ndarray) -> np.ndarray:
        """The windows at ``at`` against the pattern at every lag (NaN where there is too little to read)."""
        out = np.full((len(at), bins), np.nan)
        for i, c in enumerate(at):
            sel = (pos >= c - TAIL_WINDOW / 2) & (pos < c + TAIL_WINDOW / 2)
            if sel.sum() >= TAIL_WINDOW:
                h = _fold(pos[sel], weight[sel])
                h = h - h.mean()
                out[i] = rolled @ h / (np.linalg.norm(h) + 1e-12)
        return out

    scores = score(u, strength, centres)
    heard = np.isfinite(scores[:, 0])
    readable = heard & (np.nan_to_num(scores).max(axis=1) >= SLIDE_CORR)  # windows that match at some lag
    density = np.bincount(np.clip(u.astype(int), 0, n_beats - 1), minlength=n_beats)
    best = None

    def consider(c: int, kind: str, v: float, at: np.ndarray, still: np.ndarray) -> None:
        nonlocal best
        read = np.isfinite(at) & np.isfinite(still)
        at, still = at[read], still[read]
        if kind == "step":  # only windows that match the pattern at one of the two places have a say
            matched = np.maximum(at, still) >= SLIDE_CORR
            at, still = at[matched], still[matched]
        gain = at - still
        if len(at) < (TAIL_STEP_MIN if kind == "step" else TAIL_RAMP_MIN):
            return
        # a pattern that nearly repeats a sixteenth over gains little per window: a step must gain nearly everywhere
        if kind == "step" and ((gain > 0).mean() < TAIL_SHARE or np.median(at) < TAIL_MATCH or gain.mean() < TAIL_STEP_GAIN):
            return
        if kind == "ramp" and (np.median(at) < SLIDE_CORR or np.median(gain) <= 0 or gain.mean() < TAIL_GAIN):
            return
        if best is None or gain.sum() >= best[0]:
            best = (float(gain.sum()), c, kind, float(v), float(gain.mean()))

    steps = [v for v in np.linspace(-JUMP_MAX, JUMP_MAX, 29) if abs(v) > 2 * SLIDE_MIN_BEATS]
    rates = [v for v in np.arange(-TAIL_RATE, TAIL_RATE + 1e-9, 0.0015) if abs(v) >= 0.009]
    half = TAIL_WINDOW // 2  # only windows where the drums still play can show another tempo: a silent outro proves nothing
    busy = np.array([density[max(0, x - half) : x + half].mean() >= 2 * QUIET_SHARE * np.median(density) for x in centres])

    def ramps(c: int, start: int, tried: list) -> None:
        rows = np.nonzero(heard & (centres >= c) & busy)[0]
        for v in tried:
            if abs(v) * (n_beats - c) < 2 * SLIDE_MIN_BEATS:
                continue
            straightened = np.where(u >= start, start + (u - start) / (1 + v), u)  # read at the ending's own tempo
            consider(start, "ramp", v, score(straightened, strength, centres[rows])[:, 0], scores[rows, 0])

    for c in range(n_beats // 3, n_beats - TAIL_WINDOW, LAG_STEP):
        if c >= TAIL_WINDOW and density[c - TAIL_WINDOW : c].mean() < QUIET_SHARE * np.median(density):  # after a break
            clear = np.nonzero(readable & (centres >= c))[0]
            for v in steps:
                consider(c, "step", v, scores[clear, int(round(v * bins)) % bins], scores[clear, 0])
        if c >= TAIL_RAMP_FROM * n_beats:
            ramps(c, c, rates)
    lost = heard & busy & (centres >= TAIL_RAMP_FROM * n_beats) & (np.nan_to_num(scores[:, 0]) < SLIDE_CORR)
    if best is None and lost.sum() >= TAIL_RAMP_MIN:  # a last part at a tempo of its own, where nothing smaller fits
        fast = [s * v for v in np.arange(TAIL_RATE + 0.0015, TAIL_FAST_RATE + 1e-9, 0.0015) for s in (-1, 1)]
        for c in range(int(TAIL_RAMP_FROM * n_beats), n_beats - TAIL_WINDOW):
            ramps(c, c, fast)  # beat by beat: what is straightened from the wrong beat lands beside the grid
        if best is not None and best[4] < TAIL_FAST_GAIN:
            best = None
    if best is None:
        return None
    _, c, kind, v, gain = best
    if kind == "step":  # finish the move inside the break, just before the drums are back
        back = np.nonzero(density[c - TAIL_WINDOW :] >= QUIET_SHARE * np.median(density))[0]
        c = c - TAIL_WINDOW + int(back[0]) - LAG_STEP if len(back) else c
    beats = np.arange(n_beats)
    behind = np.where(beats >= c, v if kind == "step" else v * (beats - c), 0.0)
    return c, behind, {"kind": kind, "from_beat": int(c), "value": round(v, 4), "gain": round(gain, 3)}


def bar_ranges(windows: list[dict], bars: int) -> str:
    """The 16-bar windows that are off the grid, as "bars 1-16, 97-128"."""
    bad = [w["bar"] for w in windows if w["lost"] or abs(w["offset_ms"]) > CHECK_TOL_MS]
    spans: list[list[int]] = []
    for a in bad:
        b = min(bars, a + CHECK_BARS - 1)
        if spans and a <= spans[-1][1] + 1:
            spans[-1][1] = b
        else:
            spans.append([a, b])
    return "bars " + ", ".join(f"{a}-{b}" for a, b in spans)


def window_medians(k: np.ndarray, off: np.ndarray, step: int) -> list[float]:
    """Median of ``off`` (hits on beat ``k``) in every 16-bar window that has enough hits, starts ``step`` apart."""
    out = []
    for a in range(0, int(k.max()) + 1 if len(k) else 0, step):
        sel = (k >= a) & (k < a + CHECK_BARS * BEATS)
        if sel.sum() >= CHECK_MIN_ATTACKS:
            out.append(float(np.median(off[sel])))
    return out


def smooth_median(y: np.ndarray, seen: np.ndarray, lam: float, iters: int = 8) -> np.ndarray:
    """Smooth curve through the middle of ``y`` where ``seen``: a penalised least-absolute fit, so a few early or
    late hits (human timing, a flam, noise) do not pull it."""
    n = len(y)
    d = sparse.diags([1.0, -2.0, 1.0], [0, 1, 2], shape=(n - 2, n))
    pen = lam * (d.T @ d)
    w = seen.astype(float)
    y = np.where(seen, y, 0.0)
    x = y
    for _ in range(iters):
        x = spsolve((sparse.diags(w + 1e-9) + pen).tocsc(), w * y)
        w = seen * np.minimum(1.0, 0.002 / np.maximum(np.abs(y - x), 1e-6))
    first, last = np.nonzero(seen)[0][[0, -1]]
    return x[np.clip(np.arange(n), first, last)]  # no extrapolation past the drums


def drift_correction(hits: np.ndarray, out_t: np.ndarray) -> tuple[np.ndarray, dict]:
    """What is left of the drift once the map is applied. ``hits``: drum hit times on the OUTPUT timeline, ``out_t``:
    the grid's beat times there. Returns (seconds late per grid beat against the song's own centre, to be taken out;
    info). Zero when every 16-bar median is already within ``DRIFT_TRIGGER_S`` of that centre. A constant offset is
    not this function's business: the grid is moved for it (``grid_offset``), which costs the audio nothing."""
    corr = np.zeros(len(out_t))
    info = {"applied": False}
    if len(hits) < 2 * CHECK_MIN_ATTACKS:
        return corr, info
    beat = float(out_t[1] - out_t[0])
    j = np.round((hits - out_t[0]) / beat).astype(int)
    off = hits - out_t[0] - j * beat
    wide = np.abs(off) < min(CENTRE_REACH_S, 0.2 * beat)
    if wide.sum() < 2 * CHECK_MIN_ATTACKS:
        return corr, info
    around = float(np.median(off[wide]))
    if abs(around) <= DRIFT_REACH_S / 2:
        around = 0.0  # near enough to the lines: look around them
    on = (np.abs(off - around) < DRIFT_REACH_S) & (j >= 0) & (j < len(out_t))
    if on.sum() < 2 * CHECK_MIN_ATTACKS:
        return corr, info
    j, off = j[on], off[on]
    centre = float(np.median(off))
    dev = off - centre
    info["centre_ms"] = round(1000 * centre, 1)
    half = CHECK_BARS * BEATS // 2

    def worst(values: np.ndarray) -> float:
        middle = np.median(values)
        return max((abs(v - middle) for v in window_medians(j, values, half)), default=0.0)

    before = worst(dev)
    info["worst_window_before_ms"] = info["worst_window_after_ms"] = round(1000 * before, 1)
    if before <= DRIFT_TRIGGER_S:
        return corr, info
    left = dev.copy()
    for _ in range(4):
        y, seen = np.zeros(len(out_t)), np.zeros(len(out_t), bool)
        for beat_no in np.unique(j):
            y[beat_no], seen[beat_no] = np.median(left[j == beat_no]), True
        step = smooth_median(y, seen, DRIFT_LAMBDA)
        step -= np.median(step[j])
        corr += step
        left = left - step[j]
        if worst(left) <= DRIFT_TRIGGER_S:
            break
    info.update(
        applied=True,
        worst_window_after_ms=round(1000 * worst(left), 1),
        largest_move_ms=round(1000 * float(np.abs(corr).max()), 1),
    )
    return np.clip(corr, -DRIFT_REACH_S, DRIFT_REACH_S), info


def take_back(pos: np.ndarray, drums: np.ndarray, rate: int, start_s: float, beat_s: float) -> tuple[np.ndarray, list]:
    """A correction of finished audio, judged where it acts. ``pos``: for each frame of the corrected file, the frame
    of ``drums`` (the file before it) read for it. Each bar (4 beats from ``start_s``) is read on its own struck hits:
    how much farther from the song's line they stand after the correction than before. The correction is left out on
    every run of bars that reads worse, and on every bar it moves with fewer than ``TAKE_BACK_HITS`` struck hits in it
    and the bars beside it: a pass with no witness may not move a bar by more than the noise. Returns ``pos`` so
    corrected, eased in and out over a bar, and the bars left out as spans in seconds of the corrected file."""
    hits = struck_times(drums, rate)
    off = (hits - start_s + beat_s / 2) % beat_s - beat_s / 2
    wide = np.abs(off) < min(CENTRE_REACH_S, 0.2 * beat_s)
    centre = 0.0
    if wide.any():
        on = np.abs(off - np.median(off[wide])) < DRIFT_REACH_S
        centre, hits = float(np.median(off[on])), hits[on]
    else:
        hits = hits[:0]
    frames = np.arange(len(pos), dtype=float)
    line = start_s + centre + np.round((hits - start_s - centre) / beat_s) * beat_s
    worse = np.abs(np.interp(hits * rate, pos, frames) / rate - line) - np.abs(hits - line)
    bar = np.round((line - start_s - centre) / beat_s).astype(int) // BEATS
    long = BEATS * beat_s
    left_out: set[int] = set()
    run: list[int] = []
    for b in [*np.unique(bar).tolist(), None]:  # the runs of bars that read worse
        bad = b is not None and np.median(worse[bar == b]) > TAKE_BACK_S
        if run and not (bad and b == run[-1] + 1):
            if np.isin(bar, run).sum() >= TAKE_BACK_HITS:
                left_out.update(run)
            run = []
        if bad:
            run.append(b)
    shift = np.abs(pos - frames) / rate
    for b in range(max(0, int((len(pos) / rate - start_s) // long))):  # the bars moved with nothing to judge them
        seg = shift[max(0, int((start_s + b * long) * rate)) : int((start_s + (b + 1) * long) * rate)]
        moved = float(np.median(seg)) if len(seg) else 0.0
        # (a move beyond CENTRE_REACH_S is no correction: past the map's ends one frame is held)
        if TAKE_BACK_S < moved <= CENTRE_REACH_S and (np.abs(bar - b) <= 1).sum() < TAKE_BACK_HITS:
            left_out.add(b)
    spans: list[list[float]] = []
    for b in sorted(left_out):
        if spans and b == spans[-1][1] + 1:
            spans[-1][1] = b
        else:
            spans.append([b, b])
    spans = [[start_s + a * long, start_s + (b + 1) * long] for a, b in spans]
    keep = np.ones(len(pos))
    for a, b in spans:
        keep = np.minimum(keep, np.clip(np.maximum(a - frames / rate, frames / rate - b) / long, 0.0, 1.0))
    out = np.where(keep < 1, frames + keep * (pos - frames), pos)
    return out, [[round(a, 2), round(b, 2)] for a, b in spans]


# ------------------------------------------------------------------ rendering
def read_at(x: np.ndarray, pos: np.ndarray, rate: int) -> np.ndarray:
    """``x`` read at the (fractional, increasing) frame positions ``pos``: 4x oversampling, then 4-point cubic."""
    up = soxr.resample(np.ascontiguousarray(x, np.float32), rate, rate * OVERSAMPLE, quality="VHQ")
    up = np.concatenate(
        (
            np.zeros((2, up.shape[1]), np.float32),
            up,
            np.zeros((4, up.shape[1]), np.float32),
        )
    )
    out = np.zeros((len(pos), x.shape[1]), np.float32)
    for a in range(0, len(pos), READ_FRAMES):
        p = pos[a : a + READ_FRAMES] * OVERSAMPLE + 2
        i = np.clip(np.floor(p).astype(np.int64), 1, len(up) - 3)
        f = (p - i).astype(np.float32)[:, None]
        inside = ((p >= 2) & (p < len(up) - 4))[:, None]
        y0, y1, y2, y3 = up[i - 1], up[i], up[i + 1], up[i + 2]
        c1 = 0.5 * (y2 - y0)
        c2 = y0 - 2.5 * y1 + 2 * y2 - 0.5 * y3
        c3 = 0.5 * (y3 - y0) + 1.5 * (y1 - y2)
        out[a : a + len(p)] = (((c3 * f + c2) * f + c1) * f + y1) * inside
    return out


def one_ratio(x: np.ndarray, speed: float, rate: int, n_out: int) -> np.ndarray:
    """The whole array played ``speed`` times faster by one resampling."""
    y = x if abs(speed - 1) < 2e-6 else soxr.resample(np.ascontiguousarray(x, np.float32), rate * speed, rate, quality="VHQ")
    out = np.zeros((n_out, x.shape[1]), np.float32)
    out[: min(n_out, len(y))] = y[:n_out]
    return out


def keyframe_stretch(x: np.ndarray, frames: list[tuple[int, int]], rate: int, n_out: int) -> np.ndarray:
    """Pitch-preserving time map by the Rubber Band command line (``(source, target)`` frames)."""
    with tempfile.TemporaryDirectory() as tmp:
        src, dst, keys = Path(tmp, "in.wav"), Path(tmp, "out.wav"), Path(tmp, "map.txt")
        sf.write(src, x, rate, subtype="FLOAT")
        keys.write_text("".join(f"{a} {b}\n" for a, b in frames))
        subprocess.run(
            [
                "rubberband",
                "-q",
                "-3",
                "--ignore-clipping",
                "-M",
                str(keys),
                "-D",
                f"{n_out / rate:.6f}",
                str(src),
                str(dst),
            ],
            check=True,
            capture_output=True,
        )
        y = sf.read(dst, dtype="float32", always_2d=True)[0]
    out = np.zeros((n_out, x.shape[1]), np.float32)
    out[: min(n_out, len(y))] = y[:n_out]
    return out


def stretch_each(cuts: dict[str, np.ndarray], frames: list[tuple[int, int]], rate: int, n_out: int) -> dict[str, np.ndarray]:
    """Every cut through one ``keyframe_stretch``, as channels of one file, so that all get the same timing decisions. In runs of their own they did not:
    a kick that the separator had split between two cuts came out in two places, doubled or thinned where they were added up again."""
    if not cuts:
        return {}
    made = keyframe_stretch(np.concatenate(list(cuts.values()), axis=1), frames, rate, n_out)
    ends = np.cumsum([x.shape[1] for x in cuts.values()])
    return {name: made[:, end - x.shape[1] : end].copy() for (name, x), end in zip(cuts.items(), ends)}


def spread_steps(beat_t: np.ndarray, before: np.ndarray, out_beat: float, limit: float, bar_phase: int | None, hits: np.ndarray = ()) -> np.ndarray:
    """``beat_t`` (the map after its nudges) with every beat that a nudge made run over ``limit`` fast or slow handed back to the beats before it, as
    many as it takes; the map after that beat stays where it was. ``before``: the map without the nudges: a beat already over the limit there is the
    recording's own and stays. A step is left as it is where it would move a bar line (every fourth beat from ``bar_phase``; None: any beat) more than
    a quarter of a beat, or where the song begins before it is used up. It is left, too, where it would move a beat that carries one of ``hits``
    (seconds of the recording) by more than ``STRUCK_SHIFT`` of a beat: what is struck there lay right."""
    t = beat_t.copy()
    struck = np.zeros(len(beat_t), bool)
    if len(hits):
        hits = np.sort(np.asarray(hits, float))
        i = np.clip(np.searchsorted(hits, beat_t), 1, max(len(hits) - 1, 1))
        struck = np.minimum(np.abs(beat_t - hits[i - 1]), np.abs(beat_t - hits[np.minimum(i, len(hits) - 1)])) <= STRUCK_S
    low, high = out_beat * (1 - limit), out_beat * (1 + limit)
    for i in range(len(t) - 1):
        now, was = t[i + 1] - t[i], before[i + 1] - before[i]
        if low - 1e-9 <= now <= high + 1e-9 or not low - 1e-9 <= was <= high + 1e-9:
            continue
        new, k = t.copy(), i
        new[i] = t[i + 1] - np.clip(now, low, high)
        while k > 0 and not low - 1e-9 <= new[k] - new[k - 1] <= high + 1e-9:
            new[k - 1] = new[k] - np.clip(new[k] - new[k - 1], low, high)
            k -= 1
        lines = slice(None) if bar_phase is None else slice(bar_phase % 4, None, 4)
        moved = np.abs(new - beat_t)[struck & (np.abs(new - t) > 1e-9)].max(initial=0.0)
        if k > 0 and moved <= STRUCK_SHIFT * out_beat + 1e-9 and np.abs(new - t)[lines].max(initial=0.0) <= 0.25 * out_beat + 1e-9:
            t = new
    return t


def stretched_spans(out_t: np.ndarray, src_t: np.ndarray, n_src: int, rate: int, mix: np.ndarray) -> list[tuple[float, float]]:
    """``(from, to)`` in output seconds of every piece that has to keep its pitch: where the map is over ``VARISPEED_MAX``, with a beat on either
    side, each end moved within its beat to where the song is quietest, so that the join lies beside no hit."""
    speed = np.diff(src_t) / np.diff(out_t)
    inside = (src_t[1:] > 0) & (src_t[:-1] < n_src / rate)
    need = np.flatnonzero(inside & (np.abs(speed - 1) > VARISPEED_MAX))
    if not len(need):
        return []
    runs = [[int(need[0]), int(need[0])]]
    for i in need[1:]:
        if i - runs[-1][1] - 1 <= STRETCH_GAP_BEATS:
            runs[-1][1] = int(i)
        else:
            runs.append([int(i), int(i)])
    first, last = np.flatnonzero(inside)[[0, -1]]
    size = int(0.02 * rate)
    power = np.concatenate(([0.0], np.cumsum(np.square(mix, dtype=np.float64).sum(axis=1))))

    def quietest(k: int) -> float:                              # within the beat from out_t[k] to out_t[k + 1]
        ends = np.linspace(out_t[k], out_t[k + 1], 40)
        at = (np.interp(ends, out_t, src_t) * rate).astype(np.int64)
        lo, hi = np.clip(at - size // 2, 0, len(mix)), np.clip(at + size // 2, 0, len(mix))
        return float(ends[int(np.argmin(power[hi] - power[lo]))])

    end = float(np.interp(n_src / rate, src_t, out_t))
    return [(0.0 if a <= first + 1 else quietest(a - 1), end if b >= last - 1 else quietest(b + 1)) for a, b in runs]


def render(
    arrays: dict[str, np.ndarray],
    out_t: np.ndarray,
    src_t: np.ndarray,
    rate: int,
    straight: bool,
    apart: tuple[str, ...] = (),
) -> tuple[dict[str, np.ndarray], dict]:
    """Every array through the same map: source time ``src_t`` plays at output time ``out_t`` (both from 0 s). ``apart``:
    other cuts of the same song, each inside the one before it and all inside the mix (instrumental, beat and bass: DJAI-626).
    Where the map is over ``VARISPEED_MAX`` the pitch is kept, there only; all else of the song is resampled."""
    n_src = len(next(iter(arrays.values())))
    n_out = int(round(float(np.interp(n_src / rate, src_t, out_t)) * rate))
    speed = np.diff(src_t) / np.diff(out_t)
    inner = speed[(src_t[1:] > 0) & (src_t[:-1] < n_src / rate)]
    peak = float(np.abs(inner - 1).max()) if len(inner) else 0.0
    info = {"max_speed_change_pct": round(100 * peak, 3)}
    if straight:
        ratio = float(np.median(speed))
        info.update(method="one_ratio", ratio=round(ratio, 6))
        return {name: one_ratio(x, ratio, rate, n_out) for name, x in arrays.items()}, info

    def resampled() -> dict[str, np.ndarray]:
        pos = np.interp(np.arange(n_out) / rate, out_t, src_t) * rate
        return {name: read_at(x, pos, rate) for name, x in arrays.items()}

    if peak <= VARISPEED_MAX or not shutil.which("rubberband"):
        info["method"] = "varispeed" if peak <= VARISPEED_MAX else "varispeed_no_rubberband"
        return resampled(), info
    info["method"] = "rubberband_timemap"
    # the mix is rebuilt from the stretched cuts, so both agree; one run for all of them, so that they do not drift apart (``stretch_each``)
    parts = {name: x for name, x in arrays.items() if name != "mix" and name not in apart}
    cuts = {name: x for name, x in parts.items() if np.any(x)}
    if apart:
        cuts |= {f"layer of {name}": arrays[name] if inside is None else arrays[name] - arrays[inside]
                 for name, inside in zip(("mix", *apart), (*apart, None))}
    elif stem_residual_db(arrays["mix"], parts) > RESIDUAL_MIN_DB:
        cuts["left"] = arrays["mix"] - sum(parts.values())

    def stretched(a: float, b: float) -> tuple[int, dict[str, np.ndarray]]:
        """Every array from output second ``a`` to ``b`` with its pitch kept, and the output frame its sound starts at."""
        i0 = max(int((np.interp(a, out_t, src_t) - STRETCH_CONTEXT_S) * rate), 0) if a > 0 else 0
        i1 = min(int((np.interp(b, out_t, src_t) + STRETCH_CONTEXT_S) * rate), n_src)
        o0 = int(round(float(np.interp(i0 / rate, src_t, out_t)) * rate)) if i0 else 0
        # a grid that begins before the recording does (a slow run-in, unwrapped): the sound starts where the map puts source second 0
        lead = int(round(float(np.interp(0.0, src_t, out_t)) * rate)) if not i0 and src_t[0] < 0 else 0
        o0 = lead if lead > PAD_MAX_S * rate else o0
        length = n_out - o0 if i1 == n_src else int(round(float(np.interp(i1 / rate, src_t, out_t)) * rate)) - o0
        # never a pin on the first sample, of either side: Rubber Band then moves the whole piece (22 ms on a real drum stem)
        keys = [
            (k, m)
            for k, m in ((int(round(s * rate)) - i0, int(round(o * rate)) - o0) for o, s in zip(out_t, src_t))
            if 0 < k < i1 - i0 - 1 and 0 < m < length - 1
        ]
        made = stretch_each({name: x[i0:i1] for name, x in cuts.items()}, keys, rate, length)
        done = {name: made[name] if name in made else np.zeros((length, 2), np.float32) for name in parts}
        if apart:
            # what each cut holds more than the one inside it (voice, music, beat) is stretched once and the cuts are built
            # up again from that: subtracting one from another still gives the voice or the music alone
            built = None
            for name in reversed(("mix", *apart)):
                layer = made[f"layer of {name}"]
                done[name] = built = layer if built is None else built + layer
        else:
            done["mix"] = sum(done.values())
            if "left" in made:
                done["mix"] = done["mix"] + made["left"]
        if lead and o0 == lead:      # silence up to the recording's start: what is asked for lies on the song's own frames again
            return 0, {name: np.concatenate((np.zeros((o0, x.shape[1]), np.float32), x)) for name, x in done.items()}
        return o0, done

    end = n_out / rate
    spans = stretched_spans(out_t, src_t, n_src, rate, arrays["mix"])
    info["stretched_s"] = [[round(a, 2), round(b, 2)] for a, b in spans]
    if len(spans) == 1 and spans[0][0] <= 0 and spans[0][1] >= end - 1.0:       # the whole song needs it
        return stretched(0.0, end)[1], info
    done = resampled()
    half = int(round(STRETCH_FADE_S * rate / 2))
    for a, b in spans:
        o0, made = stretched(a, b)
        first, last = int(round(a * rate)), min(int(round(b * rate)), n_out)
        lo, hi = max(first - half, 0), min(last + half, n_out)
        weight = np.ones(hi - lo, np.float32)
        if first > 0:
            weight[: 2 * half] = np.linspace(0.0, 1.0, min(2 * half, hi - lo), dtype=np.float32)
        if last < n_out:
            weight[-2 * half :] = np.linspace(1.0, 0.0, min(2 * half, hi - lo), dtype=np.float32)
        for name, x in done.items():
            piece = made[name][lo - o0 : hi - o0]
            x[lo : lo + len(piece)] += weight[: len(piece), None] * (piece - x[lo : lo + len(piece)])
    return done, info


SPLICE_FADE_S = 0.005


def spliced(arrays: dict[str, np.ndarray], splices: list[tuple[float, float]], rate: int) -> dict[str, np.ndarray]:
    """Every array cut and joined: from ``(at s, later s)`` of each splice on, it plays what lay ``later`` seconds after
    (negative: before), the two joined over ``SPLICE_FADE_S``. Nothing else of the sound is touched."""
    n = len(next(iter(arrays.values())))
    offsets = np.concatenate([[0], np.cumsum([int(round(later * rate)) for _, later in splices])]).astype(np.int64)
    # where each join lies in the new file: the middle of the two places that hold the moment
    joins = [int(round(at * rate - (offsets[i] + offsets[i + 1]) / 2)) for i, (at, _) in enumerate(splices)]
    length = n - int(offsets[-1])
    half = int(round(SPLICE_FADE_S * rate / 2))
    out = {}
    for name, x in arrays.items():
        def read(shift: int, a: int, b: int, x=x) -> np.ndarray:
            part = np.zeros((b - a, x.shape[1]), np.float32)
            lo, hi = max(a + shift, 0), min(b + shift, n)
            if hi > lo:
                part[lo - a - shift:hi - a - shift] = x[lo:hi]
            return part

        y = np.zeros((length, x.shape[1]), np.float32)
        edges = [0, *joins, length]
        for i, shift in enumerate(offsets):
            a, b = max(edges[i], 0), min(edges[i + 1], length)
            if b > a:
                y[a:b] = read(int(shift), a, b)
        for i, join in enumerate(joins):
            a, b = max(join - half, 0), min(join + half, length)
            if b > a:
                w = np.linspace(0.0, 1.0, b - a, dtype=np.float32)[:, None]
                y[a:b] = (1 - w) * read(int(offsets[i]), a, b) + w * read(int(offsets[i + 1]), a, b)
        out[name] = y
    return out


# ------------------------------------------------------------------ bars
def kick_weight(drums: np.ndarray, rate: int, times: np.ndarray) -> np.ndarray:
    """Low-band (< 150 Hz) energy just after each time: what tells the two halves of a bar apart."""
    low = sosfilt(butter(4, 150, "low", fs=rate, output="sos"), drums.mean(axis=1))
    out = np.zeros(len(times))
    for i, t in enumerate(times):
        a = max(0, int((t - 0.02) * rate))
        seg = low[a : a + int(0.12 * rate)]
        out[i] = float(np.sqrt(np.mean(seg**2))) if len(seg) else 0.0
    return out


def beat_features(drums: np.ndarray, rate: int, times: np.ndarray) -> np.ndarray:
    """Per beat: (kick energy, mid-band energy, i.e. the snare or clap)."""
    mid = sosfilt(butter(2, (400, 5000), "bandpass", fs=rate, output="sos"), drums, axis=0)
    snare = np.array(
        [
            (
                np.sqrt(np.mean(mid[max(0, int((t - 0.02) * rate)) : max(1, int((t + 0.1) * rate))] ** 2) + 0.0)
                if int((t - 0.02) * rate) < len(mid)
                else 0.0
            )
            for t in times
        ]
    )
    return np.stack((kick_weight(drums, rate, times), snare), axis=1)


def drum_scores(feat: np.ndarray, at: int, reach: int = MIN_SEGMENT_BEATS) -> list[float] | None:
    """How well the drum pattern after beat ``at`` matches the pattern before it rotated by 0 to 3 beats; None when
    either side is shorter than ``reach``."""

    def profile(a: int, b: int) -> np.ndarray:
        seg, pos = feat[a:b], np.arange(a, b) % BEATS
        p = np.stack([seg[pos == i].mean(axis=0) if (pos == i).any() else seg.mean(axis=0) for i in range(BEATS)])
        p = p - p.mean(axis=0)
        return p / (np.linalg.norm(p, axis=0) + 1e-12)

    if at - reach < 0 or at + reach > len(feat):
        return None
    before, after = profile(at - reach, at), profile(at, at + reach)
    return [float((np.roll(before, r, axis=0) * after).sum()) for r in range(BEATS)]


def drum_shift(feat: np.ndarray, at: int, shift: int, reach: int = MIN_SEGMENT_BEATS) -> bool:
    """True when the drum pattern after beat ``at`` matches the pattern before it rotated by ``shift`` beats
    better than by any other rotation."""
    score = drum_scores(feat, at, reach)
    if score is None:
        return False
    return score[shift % BEATS] > max(s for r, s in enumerate(score) if r != shift % BEATS) + 0.1


def _drum_winner(feat: np.ndarray, before_to: int, after_from: int, shift: int) -> int | None:
    """The rotation other than ``shift`` that the drums put clearly (0.1) above ``shift``, or None. Read on the last
    32 beats with drums before beat ``before_to`` and the first 32 from ``after_from``: a break has no pattern, only
    noise. Drums that hit all four beats alike name nothing either."""
    strong = np.percentile(feat, 75, axis=0) + 1e-12
    drummed = np.nonzero((feat / strong).max(axis=1) >= FAINT)[0]
    profiles = []
    for beats in (drummed[drummed < before_to][-MIN_SEGMENT_BEATS:], drummed[drummed >= after_from][:MIN_SEGMENT_BEATS]):
        if len(beats) < MIN_SEGMENT_BEATS or len(set(beats % BEATS)) < BEATS:
            return None
        by_beat = np.stack([feat[beats[beats % BEATS == i]].mean(axis=0) for i in range(BEATS)])
        if (by_beat.std(axis=0) / (by_beat.mean(axis=0) + 1e-12)).max() < DRUM_CONTRAST:
            return None
        p = by_beat - by_beat.mean(axis=0)
        profiles.append(p / (np.linalg.norm(p, axis=0) + 1e-12))
    score = [float((np.roll(profiles[0], r, axis=0) * profiles[1]).sum()) for r in range(BEATS)]
    best = int(np.argmax(score))
    return best if best != shift % BEATS and score[best] > score[shift % BEATS] + 0.1 else None


def _likeness(chroma: np.ndarray, feat: np.ndarray, width: int) -> np.ndarray:
    """``out[i, j]``: how alike the ``width`` beats from ``i`` and from ``j`` are, in harmony and drums half each.
    A part that is the same on every beat says nothing and is left out."""
    n = min(len(chroma), len(feat))
    drums = feat[:n] / (feat[:n].std(axis=0) + 1e-9)  # kick and snare weigh alike
    parts = []
    for raw, x in ((chroma[:n], chroma[:n]), (feat[:n], drums)):
        if raw.std(axis=0).max(initial=0.0) > 1e-6:
            x = x - x.mean(axis=0)
            x = x / (np.linalg.norm(x, axis=1, keepdims=True) + 1e-9)
            parts.append(x @ x.T)
    total = sum(parts) / len(parts) if parts else np.zeros((n, n))
    size = max(n - width + 1, 0)
    out = np.zeros((size, size))
    for k in range(width):
        out += total[k : k + size, k : k + size]
    return out / width


def _by_lag(like: np.ndarray, i: int, lo: int, end: int, width: int) -> list[float]:
    """Best likeness of the window at ``i`` with a window inside [``lo``, ``end``), per lag ``(i - j) % 4``."""
    best = [-1.0] * BEATS
    for j in range(lo, end - width + 1):
        r = (i - j) % BEATS
        best[r] = max(best[r], float(like[i, j]))
    return best


def repeat_shift(chroma: np.ndarray, feat: np.ndarray, lo: int, at: int, hi: int, shift: int) -> dict:
    """What repetition says about ``shift`` extra beats at beat ``at``: every window of [``at``, ``hi``) looks for its
    likeness in [``lo``, ``at``) at lags of 4n, 4n+1, 4n+2 and 4n+3 beats. ``confirms`` when the lags name ``shift``,
    ``contradicts`` when they clearly name another one (0: nothing was inserted)."""
    like = _likeness(chroma, feat, REPEAT_BEATS)
    named = [0] * BEATS
    for i in range(at, min(hi - REPEAT_BEATS + 1, len(like)), BEATS):
        best = _by_lag(like, i, lo, at, REPEAT_BEATS)
        first, second = sorted(best)[::-1][:2]
        if first >= REPEAT_MIN and first - second >= REPEAT_MARGIN:
            named[int(np.argmax(best))] += 1
    total = sum(named)
    top = int(np.argmax(named))
    clear = total >= REPEAT_WINDOWS and named[top] >= REPEAT_SHARE * total
    return {
        "windows_by_lag": named,
        "confirms": bool(clear and top == shift % BEATS),
        "contradicts": bool(clear and top != shift % BEATS),
    }


def shift_span(chroma: np.ndarray, feat: np.ndarray, lo: int, at: int, hi: int, shift: int) -> tuple[int, int]:
    """The beats between which the shift happens: from the end of the last short window clearly still in phase with
    what came before to the end of the first one clearly ``shift`` beats out."""
    width = PLACE_BEATS
    like = _likeness(chroma, feat, width)
    end = max(lo + 2 * width, at - MIN_SEGMENT_BEATS)
    state = {}
    for i in range(end, min(hi - width + 1, len(like))):
        best = _by_lag(like, i, lo, end, width)
        kept, moved = best[0], best[shift % BEATS]
        if max(best) >= PLACE_MIN and abs(kept - moved) >= REPEAT_MARGIN:
            state[i] = moved > kept
    out = [i for i, m in state.items() if m]
    first = next((i for i in out if sum(state.get(k, False) for k in range(i, i + width)) >= width // 2), None)
    last = max((i for i, m in state.items() if not m and (first is None or i < first)), default=None)
    if first is None or last is None:
        return max(at - width, lo), min(at + width, hi)
    return min(last + width, first), min(first + width, hi)


def quiet_joint(
    mix: np.ndarray, vocals: np.ndarray, rate: int, first: float, beat: float, span: tuple[int, int], change: int, phase: int
) -> int | None:
    """The beat of ``span`` where cutting ``-change`` beats before it (or repeating one, ``change`` 1) is heard least:
    never inside a word of the vocal stem, then the smallest level step and voice, then the start of a bar. None when
    every joint would fall inside a word."""
    reach = int(JOINT_S * rate)

    def db(x: np.ndarray, a: int, b: int) -> float:
        seg = x[max(a, 0) : max(b, 0)]
        return float(10 * np.log10(np.mean(seg**2) + 1e-9)) if len(seg) else -90.0

    hop = max(1, int(0.05 * rate))
    loud = [db(vocals, a, a + hop) for a in range(0, len(vocals) - hop, hop)]
    sung = max(float(np.percentile(loud, 95)) - SUNG_BELOW_DB, -55.0) if loud else -55.0
    best = None
    for c in range(span[0], span[1] + 1):
        stop = int(round(first + (c + min(change, 0)) * beat))  # the two places apply_edits joins
        resume = int(round(first + (c - max(change, 0)) * beat))
        if stop - reach < 0 or resume - reach < 0 or max(stop, resume) + reach > len(mix):
            continue
        if any(min(db(vocals, f - reach, f), db(vocals, f, f + reach)) > sung for f in (stop, resume)):
            continue
        step = abs(db(mix, stop - int(beat), stop) - db(mix, resume, resume + int(beat)))
        voice = max(0.0, max(db(vocals, stop - reach, stop), db(vocals, resume, resume + reach)) - sung)
        place = (c + min(change, 0) - phase) % BEATS
        cost = step + 0.2 * voice + (0.0 if place == 0 else 1.0 if place == 2 else 2.0)
        if best is None or cost < best[0]:
            best = (cost, c)
    return None if best is None else best[1]


def bar_edits(
    downs: np.ndarray, feat: np.ndarray, chroma: np.ndarray | None = None, joint=None
) -> tuple[list[tuple[int, int]], list[dict], int, list[int]]:
    """From the downbeats' beat numbers, the drums' per-beat features and the per-beat harmony: edits ``(beat, delta)``
    (delta < 0: cut the ``-delta`` beats before ``beat``; +1: repeat the beat before it), the shifts found, the first
    segment's phase and the phase votes. A shift is applied when the drums or repetition confirm it and the other does
    not contradict it. ``joint(span, change, phase)`` places a cut only repetition confirms (see ``quiet_joint``)."""
    n = len(feat)
    votes = np.bincount(downs % BEATS, minlength=BEATS) if len(downs) else np.zeros(BEATS, int)
    segs = phase_segments(downs, n, BEATS, PHASE_SWITCH_COST)
    solid = [s for s in segs if s["end_beat"] - s["start_beat"] >= MIN_SEGMENT_BEATS and s["votes"] >= 0.7 * s["downbeats"]]
    phase = solid[0]["phase"] if solid else int(votes.argmax())
    edits, shifts, cur, lo = [], [], phase, 0
    for number, s in enumerate(solid[1:], 1):
        delta = (s["phase"] - cur) % BEATS
        if not delta:
            continue
        inside = downs[(downs >= s["start_beat"]) & (downs % BEATS == s["phase"])]
        at = int(inside[0]) if len(inside) else int(s["start_beat"])
        change = 1 if delta == 3 else -delta
        score = drum_scores(feat, at)
        drums_yes = drum_shift(feat, at, delta)
        later = [t["start_beat"] for t in solid[number + 1 :] if t["phase"] != s["phase"]]
        hi = int(later[0]) if later else n
        heard = None if chroma is None else repeat_shift(chroma, feat, lo, at, hi, delta)
        repeats_yes = bool(heard and heard["confirms"])
        repeats_no = bool(heard and heard["contradicts"])
        cut, note, span = None, "drums do not confirm the shift: left as played", None
        if repeats_yes and not drums_yes:
            span = shift_span(chroma, feat, lo, at, hi, delta)
        # One reading of 32 beats at one place is not stable enough to overrule repetition: the drums contradict it
        # only when they name the same other lag at the tracker's beat and where the repeats put the shift.
        other = None if span is None else _drum_winner(feat, at, at, delta)
        drums_no = other is not None and other == _drum_winner(feat, span[0], span[1], delta)
        if drums_yes and not repeats_no:
            cut, note = at, "bar line regularised"
        elif drums_yes:
            note = "drums confirm the shift but repetition contradicts it: left as played"
        elif repeats_yes and not drums_no:
            cut = at if joint is None else joint(span, change, cur)
            note = (
                f"bar line regularised: repetition confirms it, cut placed between beats {span[0]} and {span[1]}"
                if cut is not None
                else "repetition confirms the shift but every joint falls inside a word: left as played"
            )
        elif repeats_yes:
            note = "repetition confirms the shift but the drums contradict it: left as played"
        shifts.append(
            {
                "beat": at,
                "extra_beats": int(delta),
                "applied": cut is not None,
                "cut_beat": None if cut is None else int(cut),
                "drum_scores": None if score is None else [round(v, 3) for v in score],
                "repetition": heard,
                "note": note,
            }
        )
        cur = s["phase"]
        if cut is not None:
            edits.append((int(cut), change))
            lo = int(cut)
    return edits, shifts, int(phase), [int(v) for v in votes]


def apply_edits(x: np.ndarray, edits: list[tuple[int, int]], first: float, beat: float, rate: int) -> np.ndarray:
    """Cut or repeat whole beats (``first`` = frame of beat 0, ``beat`` = frames per beat), crossfading into the
    beat the audio resumes on."""
    fade = int(CUT_FADE_S * rate)
    ramp = np.sin(0.5 * np.pi * np.linspace(0, 1, fade, dtype=np.float32))[:, None] ** 2
    moved = 0
    for at, delta in edits:
        a = int(round(first + (at + moved) * beat))
        if delta < 0:  # play up to the cut point, then jump to beat ``at``
            stop = int(round(first + (at + moved + delta) * beat))
            resume = a
        else:  # play up to beat ``at``, then the beat before it once more
            stop = a
            resume = int(round(first + (at + moved - delta) * beat))
        if stop - fade < 0 or resume - fade < 0 or resume >= len(x):
            continue
        joint = x[stop - fade : stop] * (1 - ramp) + x[resume - fade : resume] * ramp
        x = np.concatenate((x[: stop - fade], joint, x[resume:]))
        moved += delta
    return x


def beat_harmony(parts: dict[str, np.ndarray], rate: int, first: float, beat: float) -> tuple[np.ndarray, np.ndarray]:
    """Per grid beat: the chroma of bass + other (60 Hz to 2 kHz), and the level of each stem in dB."""
    low_rate = rate // 4
    mono = {n: soxr.resample(parts[n].mean(axis=1), rate, low_rate) for n in STEMS}
    tonal = mono["bass"] + mono["other"]
    step, start = beat / 4, first / 4
    n = max(0, int((len(tonal) - start) // step))
    size = 1 << int(np.ceil(np.log2(step + 1)))
    freq = np.fft.rfftfreq(size, 1 / low_rate)
    band = (freq > 60) & (freq < 2000)
    pitch = np.round(12 * np.log2(np.maximum(freq, 1) / 440)).astype(int) % 12
    chroma, level = np.zeros((n, 12)), np.zeros((n, len(STEMS)))
    for k in range(n):
        a, b = int(start + k * step), int(start + (k + 1) * step)
        seg = tonal[a:b]
        chroma[k] = np.bincount(pitch[band], np.abs(np.fft.rfft(seg * np.hanning(len(seg)), size))[band], 12)
        level[k] = [10 * np.log10(np.mean(mono[name][a:b] ** 2) + 1e-6) for name in STEMS]
    return chroma / (np.linalg.norm(chroma, axis=1, keepdims=True) + 1e-9), level


def break_tie(parts: dict[str, np.ndarray], rate: int, first: float, beat: float, candidates: list[int]) -> dict:
    """Which of the ``candidates`` (beat positions in the bar) is beat 1, from where chords change and where sections
    start. ``phase`` is None when neither settles it."""
    chroma, level = beat_harmony(parts, rate, first, beat)
    n = len(chroma)
    change = np.zeros(BEATS)
    for k in range(4, n - 4):
        x, y = chroma[k - 2 : k].sum(axis=0), chroma[k : k + 2].sum(axis=0)
        change[k % BEATS] += 1 - x @ y / (np.linalg.norm(x) * np.linalg.norm(y) + 1e-9)
    change /= change.sum() + 1e-12
    feat = np.concatenate((chroma * 10, level / 3), axis=1)  # a chord or a 3 dB step weigh about alike
    jump = np.zeros(n)
    for k in range(8, n - 8):
        jump[k] = np.linalg.norm(feat[k : k + 8].mean(axis=0) - feat[k - 8 : k].mean(axis=0))
    peaks = np.nonzero((jump > 0) & (jump >= maximum_filter1d(jump, size=17)))[0] if n > 16 else np.zeros(0, int)
    peaks = peaks[np.argsort(jump[peaks])[::-1][:SECTION_PEAKS]]
    starts = np.bincount(peaks % BEATS, minlength=BEATS)
    by_chord = max(candidates, key=lambda p: change[p])
    margin = change[by_chord] - max(change[p] for p in candidates if p != by_chord)
    by_start = max(candidates, key=lambda p: starts[p])
    lead = starts[by_start] - max(starts[p] for p in candidates if p != by_start)
    clear_start = starts[by_start] >= 0.5 * max(1, len(peaks)) and lead >= 2
    phase = None
    if margin >= CHORD_MARGIN and not (clear_start and by_start != by_chord):
        phase = int(by_chord)
    elif clear_start and margin < CHORD_MARGIN:
        phase = int(by_start)
    return {
        "phase": phase,
        "candidates": [int(p) for p in candidates],
        "chord_share": [round(float(v), 3) for v in change],
        "section_starts": [int(v) for v in starts],
    }


# ------------------------------------------------------------------ self-check
def _moves(u: np.ndarray, strength: np.ndarray, beat: float):
    """A test over ``u`` (attack positions in beats): for the beats [lo, hi), the lag in seconds at which that stretch
    matches the whole song's beat pattern clearly better than where it is, or None."""
    template = _fold(u, strength)
    template = template - template.mean()
    bins = len(template)
    lags = np.arange(-bins // 2, bins // 2)
    rolled = np.stack([np.roll(template, int(v)) for v in lags])
    rolled /= np.linalg.norm(rolled, axis=1, keepdims=True) + 1e-12
    still = np.abs(lags) * beat / bins <= CHECK_TOL_MS / 1000

    def test(lo: float, hi: float) -> float | None:
        sel = (u >= lo) & (u < hi)
        if sel.sum() < CHECK_MIN_ATTACKS:
            return None
        h = _fold(u[sel], strength[sel])
        score = rolled @ (h - h.mean()) / (np.linalg.norm(h - h.mean()) + 1e-12)
        best = int(np.argmax(score))
        if still[best] or score[best] < 0.6 or score[best] - score[still].max() < MOVED_GAIN:
            return None
        return float(lags[best]) * beat / bins

    return test


def measure_grid(drums: np.ndarray, rate: int, bpm: float, beat0: int, bars: int) -> dict:
    """Drum attacks of the FINISHED audio against its exact grid, per ``CHECK_BARS`` bars: ``offset_ms`` is the
    median signed distance of the beat attacks (the window's phase error), ``spread_ms`` their median distance from
    that. A window is ``lost`` when it has drums but they are not where the grid is: few of its attacks are near a
    beat (compared with the rest of the song), or its whole pattern matches the song's better when moved.
    Only windows with hardly any attacks at all are not measured."""
    t, strength = attacks(drums, rate)
    if len(strength):  # separation residue in a drumless passage is not a drum hit
        keep = strength >= FAINT * np.percentile(strength, 75)
        t, strength = t[keep], strength[keep]
    beat = 60.0 / bpm
    u = (t - beat0 / rate) / beat
    k = np.floor(u + 0.5)
    r = (u - k) * beat
    near = np.abs(r) <= CHECK_REACH_S
    low = sosfilt(butter(4, 150, "low", fs=rate, output="sos"), drums, axis=0).astype(np.float32)
    low_t, low_strength = attacks(low, rate)
    low_u = (low_t - beat0 / rate) / beat
    full_moves = _moves(u, strength, beat)
    kick_moves = _moves(low_u, low_strength, beat)  # hats cannot hide a kick pattern that slid half a beat
    spans = []
    for a in range(0, max(1, bars), CHECK_BARS):
        inside = (u >= a * BEATS - 0.5) & (u < min(bars, a + CHECK_BARS) * BEATS - 0.5)
        if inside.sum() >= CHECK_MIN_ATTACKS:
            spans.append((a, inside, float(strength[inside & near].sum() / (strength[inside].sum() + 1e-12))))
    usual = float(np.median([share for _, _, share in spans])) if spans else 0.0
    windows = []
    for a, inside, share in spans:
        sel = inside & near
        window = (a * BEATS - 0.5, min(bars, a + CHECK_BARS) * BEATS - 0.5)
        lag = full_moves(*window)
        if lag is None:
            lag = kick_moves(*window)
        moved = lag is not None
        plenty = inside.sum() >= PLENTY_ATTACKS
        lost = moved or bool(plenty and (sel.sum() < CHECK_MIN_ATTACKS or share < LOST_SHARE * usual))
        if not moved and not plenty and sel.sum() < CHECK_MIN_ATTACKS:
            continue
        if moved or sel.sum() < CHECK_MIN_ATTACKS:
            offset, spread = (lag if moved else CHECK_REACH_S), None
        else:
            offset = float(np.median(r[sel]))
            spread = round(1000 * float(np.median(np.abs(r[sel] - offset))), 1)
        windows.append(
            {
                "bar": a + 1,
                "offset_ms": round(1000 * offset, 1),
                "spread_ms": spread,
                "attacks": int(sel.sum()),
                "lost": lost,
            }
        )
    off = [abs(w["offset_ms"]) for w in windows]
    good = [not w["lost"] and abs(w["offset_ms"]) <= CHECK_TOL_MS for w in windows]
    return {
        "windows": windows,
        "measured": len(windows),
        "lost": sum(w["lost"] for w in windows),
        "worst_ms": max(off) if off else None,
        "share_within_15ms": round(float(np.mean(good)), 3) if good else None,
    }


def stem_residual_db(mix: np.ndarray, stems: dict[str, np.ndarray]) -> float:
    """Level of (mix - sum of stems) under the mix."""
    left = mix - sum(stems.values())
    return round(float(10 * np.log10((np.mean(left**2) + 1e-20) / (np.mean(mix**2) + 1e-20))), 1)


# ------------------------------------------------------------------ remake
def _guess_beats(mix: np.ndarray, rate: int) -> np.ndarray:
    """Beats from the mix alone when the tracker gave too few: autocorrelation tempo, pattern phase."""
    env, times = onset_envelope(mix, rate)
    duration = len(mix) / rate
    period = 0.5
    if len(env) > 4000 and env.std() > 0:
        step = ATTACK_HOP / rate
        e = env - env.mean()
        ac = np.fft.irfft(np.abs(np.fft.rfft(e, 2 * len(e))) ** 2)[: len(e)]
        lags = np.arange(int(60 / BPM_RANGE[1] / step), int(60 / BPM_RANGE[0] / step))
        lags = lags[lags < len(ac)]
        if len(lags):
            period = float(lags[np.argmax(ac[lags])] * step)
    phase = float(np.angle(np.sum(env * np.exp(2j * np.pi * times / period))) / (2 * np.pi) % 1.0) if len(env) else 0.0
    return np.arange(phase * period, duration, period)


def _tempo_period(beats: np.ndarray) -> float:
    """Beat period of the tracked beats, folded into ``BPM_RANGE``."""
    period = dominant_period(beats)
    if len(beats) >= 16:
        period, _ = comb_fit(beats, period)
    while 60 / period > BPM_RANGE[1] + 0.5:
        period *= 2
    while 60 / period < BPM_RANGE[0] - 0.5:
        period /= 2
    return period


def _fold_tracked(beats: np.ndarray, period: float) -> np.ndarray:
    """Bring a tracker that counts at half or double the folded tempo onto it."""
    usual = dominant_period(beats)
    if usual > 1.5 * period:  # counted in half time: add the middles
        d = np.diff(beats)
        mids = (beats[:-1] + d / 2)[np.abs(d - 2 * period) < 0.15 * period]
        return np.sort(np.concatenate((beats, mids)))
    if usual < 0.75 * period:  # double time: every other beat, the parity with more of them
        _, t0 = comb_fit(beats, period) if len(beats) >= 16 else (period, beats[0])
        return beats[np.abs((beats - t0 + period / 2) % period - period / 2) < 0.2 * period]
    return beats


def dotted_count(drums: np.ndarray, rate: int, period: float) -> dict | None:
    """Facts when the tracker counted beats of one and a third (93 BPM for a 124 BPM song): the drums repeat every
    three tracked beats and not every four, and their pulse is three quarters of the tracked beat. A song in three
    beats to the bar pulses on the tracked beat itself and is left as it is. None: count as tracked."""
    env, times = onset_envelope(drums, rate)
    if 60 / (0.75 * period) > BPM_RANGE[1] + 0.5 or len(env) < 2 or times[-1] < 16 * period:
        return None
    x = env - env.mean()
    power = float(x @ x)
    if power <= 0:
        return None
    step = ATTACK_HOP / rate
    at = {}
    for beats in (0.75, 1.0, 1.5, 2.0, 3.0, 4.0):
        lag = beats * period / step
        lags = range(max(int(lag * (1 - DOTTED_REACH)), 1), min(int(np.ceil(lag * (1 + DOTTED_REACH))), len(x) - 1) + 1)
        at[beats] = max((float(x[:-k] @ x[k:]) for k in lags), default=0.0) / power
    if at[3.0] < DOTTED_PATTERN or any(at[short] < DOTTED_OVER * at[long] for short, long in
                                       ((3.0, 4.0), (1.5, 2.0), (0.75, 1.0))):
        return None
    return {"tracked_bpm": round(60 / period, 2), "bpm": round(80 / period, 2),
            "repeats": {f"{k:g}": round(v, 2) for k, v in at.items()}}


def recount_dotted(downbeats: np.ndarray, beat: float) -> tuple[np.ndarray, np.ndarray]:
    """``(beats, downbeats)`` counted again at ``beat`` s, from the tracked downbeats. A tracker that counts one and a
    third beats still hears the bar (three of its beats), and its beats in between come and go between the two counts.
    Only downbeats one bar apart are trusted. From the longest run of them outwards, one is kept when it lies a whole
    number of beats from the one kept before it, or belongs to a run of a whole phrase (the drums may come back from a
    break off the old count); the beats divide each stretch between two kept ones evenly."""
    down = np.unique(np.asarray(downbeats, float))
    bar = np.abs(np.diff(down) / (BEATS * beat) - 1) < RUN_TOL
    if not bar.any():
        return np.zeros(0), down[:0]
    edges = np.flatnonzero(np.diff(np.concatenate(([0], bar.astype(int), [0]))))
    starts, ends = edges[::2], edges[1::2]                        # runs of bars: downbeats ``a`` to ``b``
    first = starts[int(np.argmax(ends - starts))]
    phrase = {down[i] for a, b in zip(starts, ends) if b - a >= BEATS for i in range(a, b + 1)}
    trusted = down[np.append(bar, False) | np.insert(bar, 0, False)]
    kept = [down[first]]
    for side in (trusted[trusted > down[first]], trusted[trusted < down[first]][::-1]):
        at = down[first]
        for d in side:
            n = abs(d - at) / beat
            if n >= 0.5 * BEATS and (abs(n - round(n)) <= RECOUNT_OFF or d in phrase):
                kept.append(d)
                at = d
    kept = np.sort(kept)
    beats = [np.linspace(a, b, int(round((b - a) / beat)), endpoint=False) for a, b in zip(kept[:-1], kept[1:])]
    return np.concatenate([*beats, kept[-1:]]), kept


def remake(
    mix: np.ndarray,
    stems: dict[str, np.ndarray],
    beats_s,
    downbeats_s,
    rate: int = SAMPLE_RATE,
    *,
    bpm: float | None = None,
    extra: dict[str, np.ndarray] | None = None,
    nudges: tuple[tuple[np.ndarray, np.ndarray], ...] = (),
    clock: bool = False,
    spread: bool = True,
    guard: Callable | None = None,
    one_line: bool = False,
    wanders: bool = False,
    splice: bool = False,
) -> Song:
    """``extra``: more cuts of the same song (instrumental, beat and bass), moved in time exactly as it is and returned in
    ``stems`` too; nothing is measured on them. ``nudges``: ``(source times s, beats late)`` corrections of the time
    map, applied in turn (``bar_mend``). ``guard``: ``map_guard.keep_where_played``, which keeps the followed map where
    a later step would lay bars beside what is played. ``one_line``: ``beats_s`` is a steady grid (``pulse``): the map is
    the straight line through it and no step bends it. ``clock``: report ``source_s``, the source time of every beat of every bar. ``spread``: a nudge asking for more than ``NUDGE_SPEED`` is
    taken over the beats before it (``report["spread"]`` where that changed the map); off, its step stays in one beat.
    ``wanders``: the song holds no one pulse (``number_beats``). ``splice``: the ``nudges`` are the recording's own splices (steps, ``line_fit``): a
    straight map is played as one resampling and cut again at each, so nothing is stretched for them.

    The whole song at one exact tempo (``bpm`` forces it; else the nearest whole number to the song's own).
    Never raises for musical reasons: a doubtful result has ``report["confidence"] == "low"`` and a reason.
    """
    reasons: list[str] = []
    duration = len(mix) / rate
    beats = np.unique(np.asarray(beats_s, float))
    beats = beats[(beats >= 0) & (beats <= duration)]
    downbeats = np.asarray(downbeats_s, float)
    if len(beats) < 16 or not np.any(np.diff(beats) < 1.2):
        beats, downbeats = _guess_beats(mix, rate), np.zeros(0)
        reasons.append("the beat tracker found too few beats; tempo is a guess from the mix")
    if len(beats) < 4:
        beats = np.arange(0.0, max(duration, 8.0), 0.5)
    period = _tempo_period(beats)
    folded = _fold_tracked(beats, period)
    if len(folded) >= 8:
        beats = folded
    times, strength = attacks(stems["drums"], rate)
    drum_level = float(np.sqrt(np.mean(stems["drums"] ** 2)) / (np.sqrt(np.mean(mix**2)) + 1e-12))
    if drum_level < 0.05 or len(times) < 32:
        times, strength = attacks(mix, rate)
        reasons.append("hardly any drums: the grid was measured on the whole mix")

    def weight_at(ts: np.ndarray) -> np.ndarray:
        if not len(times):
            return np.zeros(len(ts))
        i = np.clip(np.searchsorted(times, ts), 1, len(times) - 1)
        j = np.where(np.abs(times[i - 1] - ts) < np.abs(times[i] - ts), i - 1, i)
        return np.where(np.abs(times[j] - ts) < 0.05, strength[j], 0.0)

    k, t, numbering = number_beats(beats, period, weight_at, wanders)
    dotted = dotted_count(stems["drums"], rate, period)
    counted, downs_again = recount_dotted(downbeats, 0.75 * period) if dotted else (np.zeros(0), downbeats)
    dotted = dotted if len(counted) >= 16 else None
    if dotted:
        beats, downbeats, period = counted, downs_again, 0.75 * period
        k, t, numbering = number_beats(beats, period, weight_at, wanders)
        reasons.append(f"the tracker counted {dotted['tracked_bpm']:g} BPM; the drums repeat every three of those beats "
                       f"and pulse at {dotted['bpm']:g} BPM, so the song was counted there")
    ks, beat_t, map_info = beat_map(k, t, times, strength, duration, period)
    weight = map_info.pop("weight")
    followed = beat_t.copy()
    inside = (beat_t >= 0) & (beat_t <= duration)
    if (weight[inside] > 0).mean() < 0.3 / LAG_STEP:
        reasons.append("the drum pattern could be followed in less than a third of the song")

    slope, icpt, departure = straight_line(ks, beat_t, weight)
    if one_line:
        (slope, icpt), departure = np.polyfit(k, t, 1), 0.0
    straight = departure <= STRAIGHT_S
    steady = None if straight else steady_tempo(ks, beat_t, weight, times, strength)
    if steady:
        slope, icpt = steady[0], steady[1]
        straight = steady[2] >= STEADY_AGREE
        beat_t = steady[3]
    if straight:
        beat_t = icpt + slope * ks
        native = 60.0 / slope
    else:
        local = np.diff(beat_t)[inside[1:] & inside[:-1]]
        native = 60.0 / float(np.median(local))
    target = float(bpm) if bpm else float(np.clip(round(native), *BPM_RANGE))
    out_beat = 60.0 / target

    u0 = float(np.interp(0.0, beat_t, np.arange(len(ks))))  # the source's first frame stays at 0
    out_t = (np.arange(len(ks)) - u0) * out_beat
    u = (np.interp(times, beat_t, out_t) - out_t[0]) / out_beat
    low = sosfilt(butter(4, 150, "low", fs=rate, output="sos"), stems["drums"], axis=0).astype(np.float32)
    low_t, low_strength = attacks(low, rate)
    low_u = (np.interp(low_t, beat_t, out_t) - out_t[0]) / out_beat
    behind = slide(u, strength, len(out_t), (low_u, low_strength)) * out_beat
    drum_t, drum_strength = attacks(stems["drums"], rate)
    tail = tail_change((np.interp(drum_t, beat_t, out_t) - out_t[0]) / out_beat, drum_strength, len(out_t))
    tail_info = None
    if tail is not None:
        first_beat, late_tail, found = tail
        already = behind[first_beat:] / out_beat
        # only where the tracker saw nothing there, or the same step later on
        if np.abs(already).max() < SLIDE_MIN_BEATS or (found["kind"] == "step" and abs(already[-1] - found["value"]) < 0.05):
            behind[first_beat:] = late_tail[first_beat:] * out_beat
            tail_info = found
    # a last part at its own tempo is a tempo, not a lurch: it may be taken up as fast as it runs
    ramp = abs(tail_info["value"]) if tail_info and tail_info["kind"] == "ramp" else 0.0
    step = max(SLIDE_MAX, ramp) * out_beat
    if one_line:
        behind, tail_info = np.zeros_like(behind), None
    jumps = np.nonzero(np.abs(np.diff(behind)) > step)[0]
    jump_at = float(out_t[jumps[0]]) if len(jumps) else None
    behind = limit_slope(behind, step)
    if np.any(behind):
        beat_t = np.maximum.accumulate(np.interp(out_t + behind, out_t, beat_t) + np.arange(len(out_t)) * 1e-9)
        straight = False
    hits = np.interp(drum_hits(stems["drums"], rate), beat_t, out_t)
    late, drift_info = drift_correction(hits, out_t)
    if one_line:
        drift_info = {**drift_info, "applied": False}
    if drift_info["applied"]:  # beat j plays what was heard ``late`` seconds after it
        beat_t = np.maximum.accumulate(np.interp(out_t + late, out_t, beat_t) + np.arange(len(out_t)) * 1e-9)
    kept: list[int] = []
    if guard:
        tracked = np.asarray(beats, float)
        beat_t, kept = guard({**stems, **(extra or {})}, rate, tracked, followed, beat_t, out_beat)
        straight = straight and not kept
    base_t = beat_t.copy() if splice and nudges and straight and not drift_info["applied"] else None
    unbent = beat_t.copy()
    for at_s, beats_late in nudges:  # beat j plays what the file before played ``beats_late`` beats after it
        j = np.arange(len(out_t))
        moved_j = j + np.interp(beat_t, at_s, beats_late, left=0.0, right=0.0)
        first, last = beat_t[1] - beat_t[0], beat_t[-1] - beat_t[-2]     # past either end the map runs on, not flat
        wide_j = np.concatenate([[j[0] - 8], j, [j[-1] + 8]])
        wide_t = np.concatenate([[beat_t[0] - 8 * first], beat_t, [beat_t[-1] + 8 * last]])
        beat_t = np.maximum.accumulate(np.interp(moved_j, wide_j, wide_t) + j * 1e-9)
        straight = False
    spread_out = False
    if spread and nudges and base_t is None:      # (a splice of the recording is cut, not stretched: nothing runs fast for it)
        ones = np.round(np.interp(downbeats, unbent, np.arange(len(unbent)))).astype(int) % 4
        stepped = beat_t
        beat_t = spread_steps(beat_t, unbent, out_beat, NUDGE_SPEED, int(np.bincount(ones, minlength=4).argmax()) if len(ones) else None,
                              struck_times(stems["drums"], rate))
        spread_out = not np.array_equal(beat_t, stepped)
    arrays = {"mix": mix, **{name: stems[name] for name in STEMS}, **(extra or {})}
    before = stem_residual_db(mix, {n: stems[n] for n in STEMS})
    if base_t is None:
        done, render_info = render(arrays, out_t, beat_t, rate, straight and not drift_info["applied"], tuple(extra or ()))
    else:      # the straight map as one resampling, cut where the recording was joined
        done, render_info = render(arrays, out_t, base_t, rate, True, tuple(extra or ()))
        joins = sorted((float(np.interp((at_s[i] + at_s[i + 1]) / 2, base_t, out_t)), float((late[i + 1] - late[i]) * out_beat))
                       for at_s, late in nudges for i in range(len(at_s) - 1) if abs(late[i + 1] - late[i]) > 1e-9)
        done = spliced(done, joins, rate)
        render_info = {**render_info, "method": "one_ratio_spliced", "splices": [[round(at, 2), round(1000 * later, 1)] for at, later in joins]}
    if clock:  # the source time of every sample: the edits and moves below carry it with the audio
        heard = np.interp(np.arange(len(done["mix"])) / rate, out_t, beat_t).astype(np.float32)
        done["clock"] = np.column_stack((heard, heard))
    src_down = np.interp(downbeats, beat_t, out_t) if len(downbeats) else np.zeros(0)
    halves = half_beat_edits(done, rate, float(out_t[0]), out_beat, (src_down - out_t[0]) / out_beat)
    if not halves:
        halves = two_part_edits(done, rate, float(out_t[0]), out_beat, (src_down - out_t[0]) / out_beat)
    if halves:
        done = {n: apply_edits(x, halves, out_t[0] * rate, out_beat * rate, rate) for n, x in done.items()}
    # second evidence, from the mix alone: what the separated parts did not show must not stay in the file
    seen_downs = (src_down - out_t[0]) / out_beat
    for at, delta in halves:  # the tracked downbeats as they lie after the edits already made
        seen_downs = np.where(seen_downs >= at, seen_downs + delta, seen_downs)
    later = jump_edits(done["mix"], rate, target, float(out_t[0]), out_beat, seen_downs)
    for edit in later:  # each was found on the file with the ones before it made: applied one at a time
        done = {n: apply_edits(x, [edit], out_t[0] * rate, out_beat * rate, rate) for n, x in done.items()}
    halves = halves + later
    for at, delta in later:  # the downbeats as they lie after every edit: the bar count below is read from them
        seen_downs = np.where(seen_downs >= at, seen_downs + delta, seen_downs)
    # closed loop: what is still off in the audio itself (Rubber Band places key frames only roughly) is read out of it
    late, again = drift_correction(drum_hits(done["drums"], rate), out_t)
    if again["applied"] and not one_line:
        now = np.arange(len(done["mix"])) / rate
        pos = np.interp(now, out_t, out_t + late) * rate
        pos, again["taken_back_s"] = take_back(pos, done["drums"], rate, float(out_t[0]), out_beat)
        done = {n: read_at(x, pos, rate) for n, x in done.items()}
    drift_info["second_pass"] = again

    # bars, on the exact grid: beat j of the grid sits at out_t[j]
    j0 = int(np.ceil((-PAD_MAX_S - out_t[0]) / out_beat))
    grid_t = out_t[j0:]
    grid_t = grid_t[grid_t < len(done["mix"]) / rate - 0.05]
    pad = max(0, int(np.ceil(-grid_t[0] * rate)))
    if pad:
        done = {n: np.concatenate((np.zeros((pad, 2), np.float32), x)) for n, x in done.items()}
        grid_t = grid_t + pad / rate
    first = float(grid_t[0] * rate)
    src_down = out_t[0] + seen_downs * out_beat + pad / rate if len(downbeats) else np.zeros(0)
    downs = np.round((src_down - grid_t[0]) / out_beat).astype(int)
    downs = np.unique(downs[(downs >= 0) & (downs < len(grid_t))])
    feat = beat_features(done["drums"], rate, grid_t)
    chroma = beat_harmony(done, rate, first, out_beat * rate)[0]

    def joint(span: tuple[int, int], change: int, at_phase: int) -> int | None:
        return quiet_joint(done["mix"], done["vocals"], rate, first, out_beat * rate, span, change, at_phase)

    edits, shifts, phase, votes = bar_edits(downs, feat, chroma, joint)
    moved = 0
    for shift in (s for s in shifts if s["applied"]):
        change = 1 if shift["extra_beats"] == 3 else -shift["extra_beats"]
        at_s = (first + (shift["cut_beat"] + moved + min(change, 0)) * out_beat * rate) / rate
        shift["cut_s"] = round(float(at_s), 2)  # in the song returned, before any silence put in front of it
        moved += change
    if edits:
        done = {n: apply_edits(x, edits, first, out_beat * rate, rate) for n, x in done.items()}
    half = (phase + 2) % BEATS
    split = [p for p in range(BEATS) if p != phase and votes[p] >= SPLIT_VOTES * max(votes)] if sum(votes) else []
    tie = None
    if split and not edits:
        tie = break_tie(done, rate, first, out_beat * rate, [phase, *split])
    if tie and tie["phase"] is not None:
        phase = tie["phase"]
    elif sum(votes) and votes[half] >= 0.5 * max(votes[phase], 1):  # the tracker toggles between 1 and 3
        pos = np.arange(len(grid_t)) % BEATS
        if feat[pos == half, 0].mean() > 1.1 * feat[pos == phase, 0].mean():
            phase = half
    if not sum(votes):
        phase = int(np.argmax([feat[i::BEATS, 0].mean() for i in range(BEATS)]))
        reasons.append("no downbeats were tracked: beat 1 is where the kick is strongest")
    elif (tie and tie["phase"] is None) or (tie is None and max(votes) < 0.5 * sum(votes)):
        reasons.append("the downbeat votes are split: beat 1 may be on another beat")
    beat0 = int(round(first + phase * out_beat * rate))
    while beat0 - BEATS * out_beat * rate >= -1:
        beat0 -= int(round(BEATS * out_beat * rate))
    beat0 = max(0, beat0)
    offset = grid_offset(done["drums"], rate, target, beat0)
    beat0 += int(round(offset * rate))
    if beat0 < 0:  # the first downbeat lies before the file: silence in front keeps the grid where the drums are
        done = {n: np.concatenate((np.zeros((-beat0, 2), np.float32), x)) for n, x in done.items()}
        beat0 = 0
    if one_line:      # nothing may bend a steady grid: the drum readings are reported, not followed
        polish_info = polish(done, rate, target, beat0)[1] | {"applied": False}
    else:
        done, polish_info = polish(done, rate, target, beat0)
    bars = max(0, int((len(done["mix"]) - beat0 + 0.05 * rate) // (BEATS * out_beat * rate)))
    check = measure_grid(done["drums"], rate, target, beat0, bars)
    if check["measured"] == 0:
        reasons.append("no 16-bar window has enough drum attacks to check the grid")
    elif check["lost"] or check["worst_ms"] > CHECK_TOL_MS:
        reasons.append(f"the drums are off the grid in {bar_ranges(check['windows'], bars)} (worst {check['worst_ms']} ms)")
    if jump_at is not None and not (tail_info and tail_info["kind"] == "step"):
        bar_no = int(max(0.0, jump_at - beat0 / rate) / (BEATS * out_beat)) + 1
        reasons.append(f"the drums jump off their grid around bar {bar_no}; the tempo eases over to them there")
    readings = (polish_info["after_ms"], polish_info["own_after_ms"])
    exact = readers_agree(*readings)
    if not exact and any(v is not None for v in readings):
        shown = " and ".join("-" if v is None else f"{v:.1f}" for v in readings)
        reasons.append(f"the drums drift against the grid ({shown} ms by two readings)")
    if tail_info:
        bar_no = int(max(0.0, out_t[tail_info["from_beat"]] - beat0 / rate) / (BEATS * out_beat)) + 1
        what = "the drums go off their grid" if tail_info["kind"] == "step" else "the ending runs at another tempo"
        reasons.append(f"{what} from bar {bar_no}; the music was moved back onto the grid from there")
    if len(done["mix"]) > 30 * rate:
        mono = resample_poly(done["mix"].astype(np.float64).mean(axis=1), 1, rate // 22050)
        timed = file_check.check_tempo(mono, target)[0]
        if not timed.passed:
            reasons.append(f"file check: {timed.why}")
    peak_pct = render_info.get("max_speed_change_pct", 0.0)
    if peak_pct > SPEED_LOUD_PCT:
        reasons.append(f"the tempo had to change by {peak_pct:.1f} % in places")
    if numbering["uncounted_gaps"] and not (straight or steady):
        reasons.append("a passage could not be counted in whole beats")
    report = {
        "dotted_count": dotted,
        "native_bpm": round(native, 3),
        "bpm": target,
        "tempo_change_pct": round(100 * (target / native - 1), 3),
        "straight": bool(straight),
        "line_departure_ms": round(1000 * departure, 1),
        "steady_share": round(steady[2], 3) if steady else None,
        "local_bpm_range": [
            round(float(v), 2) for v in np.percentile(60.0 / np.diff(beat_t)[inside[1:] & inside[:-1]], [2, 98])
        ],
        **render_info,
        **numbering,
        **map_info,
        "downbeat_votes": votes,
        "beat1_tie_break": tie,
        "drift_correction": drift_info,
        "grid_view_pass": polish_info,
        "exact": exact,
        "tail_change": tail_info,
        "map_kept_from_beat": kept,
        "grid_moved_ms": round(1000 * offset, 1),
        "slide_followed_ms": round(1000 * float(np.abs(behind).max()), 1),
        "half_beat_edits": [{"at_s": round(float(out_t[0] + at * out_beat), 1), "beats": d} for at, d in halves],
        "bar_shifts": shifts,
        "stem_residual_db_before": before,
        "stem_residual_db_after": stem_residual_db(done["mix"], {n: done[n] for n in STEMS}),
        "check": check,
        "confidence": "low" if reasons else "ok",
        "reasons": reasons,
    }
    if spread_out:      # there is a second map, the step in one beat: ``bar_mend`` offers it where the file reads off
        report["spread"] = True
    if clock:
        at = beat0 + np.arange(BEATS * bars) * (out_beat * rate)
        report["source_s"] = done["clock"][np.clip(at.astype(int), 0, len(done["clock"]) - 1), 0].astype(float).tolist()
    return Song(
        mix=done["mix"],
        stems={n: done[n] for n in (*STEMS, *(extra or ()))},
        bpm=target,
        beat0=beat0,
        bars=bars,
        rate=rate,
        report=report,
    )
