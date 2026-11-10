"""The scratch judge: one planned scratch transition in, per-rule pass/fail with the measured values out, an overall
PASS / FAIL ("trash") verdict and a 0-10 score. Rules and their sources: ``docs/scratch/RULEBOOK.md`` (rule ids R1..R24).

What it is: a set of computable checks of the owner's rules and of published DJ practice, run on the rendered transition
and on the scratch layer the engine rendered (dry and with its sends), with the context the engine knows (beat grids,
B's first downbeat, vocal activity, where the scratch sound came from). What it is not: an ear. Passing every rule says
the scratch breaks none of the rules written down; it does not say it sounds good (DJAI-236: his ear decides).

The score is a weighted tally of the rules that were checked (blocking rules weigh 3, advisory rules 1), capped at 4 when
any blocking rule fails. It is a heuristic number, NOT a probability of anything, and it has not been fitted to listening.

Modes:
  ``transition``  the normal case: the context names B's first downbeat (``tb``). Every rule applies.
  ``passage``     calibration only: a scratch over a beat with no next song (lesson clips, the prototype's technique clips).
                  The transition rules (placement, golden gap, duration, relation to B, frequency) are "not applicable";
                  the sound rules (level, source, timing, artefacts) run as usual.

A rule is "pass", "fail", "not_checked" (an input it needs is missing, or it cannot be measured yet: never counted as a
pass) or "not_applicable" (passage mode). ``verdict`` is FAIL when any blocking rule fails, or, with ``strict=True``
(what the gate uses), when a blocking rule that needs context was not checked.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

import numpy as np
from scipy.signal import butter, resample_poly, sosfilt

SR = 44100

# ---------------------------------------------------------------- thresholds (RULEBOOK.md says where each comes from)
BAND = (1000.0, 4000.0)            # R10: where a scratch competes with the music, and where hearing is most sensitive
LEVEL_MAX_DB = 0.0                 # R10: scratch band p90 over the music's normal band level (see RULEBOOK R10: SET FROM
#                                    THE OWNER'S VERDICT, the lessons' showcase level is louder than that)
LEVEL_LUFS_MAX = 1.5               # R10b window, provisional until the owner picks from the -4..+4 LU ladder (DJAI-283):
LEVEL_LUFS_MIN = -3.5              # he heard NO scratch in any clip at or under -7 LU (v4 voices -15.6..-23.9, v5 kick drop
#                                    -7..-14.9). The earlier -6.5 LU ceiling came from v1/v2 over synthetic songs, where
#                                    "too loud" was likely harshness and clicks, not level (DJAI-281 history in RULEBOOK).
LEVEL_PREFERRED_LU, LEVEL_PREFERRED_HALF = 0.0, 2.5   # R10c (advisory)
SCRATCH_MAX_S = 3.7                # R36: scratching at most this long before B's 1 ("too long ... annoying", DJAI-287)
# DJAI-294: R10b's window is now the references' scratch-minus-beat range widened (Mr Viktor -3.0 .. +0.6 LU, median -2.2;
# the coordinator's -3..+1), and R36's cap is Blakey's longest clear scratch-in (3.7 s, 6 beats). The reference distances
# below are the references' p10-p90 widened by about 25 % (research/scratching/reference/ANALYSIS, 10 Nov 2026).
REF_CENTROID_HZ = (400.0, 1600.0)  # R37: Mr Viktor's scratch layer 406 / 765 / 1568 (p10 / median / p90)
REF_ROLLOFF10_MIN_HZ = 150.0       # R38: his 10 % rolloff 172 .. 237 Hz: no sub-bass
REF_STROKE_MS = (50.0, 250.0)      # R39: median stroke 95-150 ms
REF_FADER_SHARE = (0.15, 0.60)     # R40: strokes opened or closed by a fader edge, 16-39 %
REF_RANGE_OCT_MIN = 0.5            # R41: p90 pitch range inside a stroke, 0.78-0.9 octave
REF_RISE_MS_MAX = 25.0             # R42: median level rise to -3 dB of a stroke's peak, 15 ms
REF_SWEEPS_PER_BEAT = (1.5, 4.0)   # R43: Mr Viktor 1.6-2.2, Blakey 2.3-3.7
REF_MIX_LU = 2.5                   # R44: mix during the scratch within this of A's 2 bars before (Blakey -2.7 .. +0.9)
A_KEEP_DB, A_LOWS_KEEP_DB = -3.0, -8.0   # R45: A under the scratch: broadband and 30-150 Hz no more down than this
EAR_MIN = 0.15                     # R46: Cnn14 "Scratching" max over the scratch's 1 s windows (references 0.46-0.70; plain
#                                    transitions <= 0.007 except one at 0.30; v4-v7 <= 0.007)
TONE_CENTS = 50.0                  # R35: the scratch kick's fundamental this close to B's tonic or fifth (or bass note)
AUDIBLE_DB = 3.0                   # R32: in each stroke the scratch stands this far over the music in at least one band ...
AUDIBLE_BANDS = (200.0, 8000.0)    # R32: ... of the 1/3-octave bands here (small speakers play little under 150-200 Hz)
STROKE_SWEEP_MIN = 0.5             # R33: each stroke's record speed sweeps by at least this (x nominal) ...
HUMAN_CV = 0.08                    # R34: stroke peak speed and duration vary at least this much (coefficient of variation)
SAME_STROKES_MAX = 0.2             # R34: at most this share of neighbouring strokes identical (within 1 %)
STROKE_PEAK_MIN = 1.3              # R33: ... and peaks at least this fast: a hand stroke, not a sample retriggered at 1x
GRID_OFFSET_MS = 30.0              # R5: common offset of the struck attacks from the grid (feel + detector lag)
GRID_SPREAD_MS = 25.0              # R5: median scatter around it (lesson 12 and Bronxio: 11-23 ms; random placement at
#                                    96 BPM: about 39 ms on the 1/16 grid, about 25 ms when the triplet grid may be picked,
#                                    so R5 is a gross check, not a test of tightness)
SINGLE_GESTURES = ("backspin", "spin_up", "tape_stop")   # one gesture, not a struck pattern: R5 does not apply
FLAM_MS = (12.0, 40.0)             # R6: a scratch attack this far from a music attack is heard as a flam
FLAM_MAX_SHARE = 0.35              # R6 (advisory)
GAP_MIN_MS = 20.0                  # R7: the scratch is silent at least this long before B's beat 1 ...
GAP_MAX_BEATS = 1.0                # R7: ... and not longer than one beat (else a hole before the hand-off)
B_CLEAR_DB = 12.0                  # R7b: B's first 80 ms louder than the scratch layer there by this much
MAX_BARS = 2.0                     # R8: audible scratch at most this many bars of A
WINDOW_BARS = 2.0                  # R1/R2: the scratch lives inside the last two bars before B's beat 1
VOCAL_OVERLAP_S = 0.05             # R3
NOISE_FLATNESS = 0.30              # R12: frames of the scratch flatter than this are noise-like ...
NOISE_SHARE = 0.50                 # R12: ... and most of its loud frames may not be noise-like
BED_DB = -45.0                     # R13: between strokes the scratch layer is this far under its loud frames ...
BED_FLATNESS = 0.25                # R13: ... or what is left there is not noise-like
TRUE_PEAK_MAX = -0.9               # R15: dBTP of the mix (the mix ceiling is -1 dBTP)
STEREO_CORR_MIN = 0.3              # R16 (advisory: the owner refused a mono rule, DJAI-252)
ALLOWED_LICENCES = ("CC0", "public-domain", "owned", "loc-free-reuse")   # loc-free-reuse: the Library of Congress
#                                    Citizen DJ grant, "free to use and reuse ... even for commercial purposes, all without
#                                    asking permission" (Tony Schwartz Collection; not the words "public domain")
ALLOWED_KINDS = ("song_stem", "licensed_recording", "synth_drum")   # synth_drum: a drum hit the engine makes itself, tuned
#                                    to B (the owner's "clean scratch kick", DJAI-287); a synthesized voice stays refused
LOW_BAND = (30.0, 150.0)           # R28: where a kick and A's kick and bass collide
LOW_APART_DB = 6.0                 # R28: the music's lows at least this far under the scratch's ... (choice)
LOW_CLASH_MAX = 0.10               # R28: ... in all but this share of the scratch's sounding frames (choice)
DROP_TOL_MS = 10.0                 # R29: B's first attack within this of B's 1 (asked by the owner's research, DJAI-282)
A_OUT_S, A_OUT_DB = 0.5, 40.0      # R30: A at least 40 dB down from 0.5 s after the drop (a cut, or a brake <= 0.5 s)
PERC_SMOOTH_MS = 10.0              # attacks of a percussive (kick) scratch: power smoothed over 10 ms (see ``attacks``)
DROP_GRID_MS = 15.0                # R31: a struck attack this close to a drop grid position counts as on it (choice)
BUSY_RMS_DB, BUSY_ONSETS = -20.0, 4.5   # R20: the owner's contrast rule (DJAI-254), the prototype's numbers


# ---------------------------------------------------------------- inputs
@dataclass
class Source:
    """Where the scratched sound came from, as the engine declares it (R11 checks the declaration, not the audio)."""
    kind: str = "unknown"            # song_stem | licensed_recording | synthetic | unknown
    label: str = ""
    song: str | None = None          # "A" or "B" when it is a song's own audio
    licence: str | None = None       # for licensed_recording: one of ALLOWED_LICENCES
    synthetic: bool = False          # True when the audio was made in code (also for a "song" that is itself synthetic)


@dataclass
class Context:
    bpm_a: float
    downbeat_a: float = 0.0          # one of A's bar starts in clip seconds (the grid is extended both ways)
    bpm_b: float | None = None
    tb: float | None = None          # B's first downbeat in clip seconds (None in passage mode)
    mode: str = "transition"
    vocal: list[tuple[float, float]] | None = None   # sung intervals of A and B in clip seconds; [] = known instrumental
    source: Source = field(default_factory=Source)
    added_sounds: list[Source] = field(default_factory=list)   # impacts, crashes ... laid with the scratch
    technique: str = ""
    key_b_pitch_classes: list[int] | None = None     # B's scale as pitch classes 0..11 (C=0), if known
    history: list[str] | None = None # techniques of the previous transitions in this mix ("" = no scratch), oldest first
    sends: dict | None = None        # {"reverb": bool, "throw": bool} as rendered
    tempo_ramp: bool = False         # the tempo changes under the scratch
    percussive: bool = False         # the source is a drum hit (B's kick): R28 applies
    drop: bool = False               # a scratch drop (cue drop): R29-R31 apply (B dropped on the 1, A out, drop grid)
    reference_rules: bool = False   # R37-R46: distances to the reference performances (on for v8 and later, DJAI-294)
    drop_bars: int = 2               # the drop's scratch bars (quarters, then eighths in the last bar)
    source_f0_hz: float | None = None  # the scratch source's fundamental (a tuned kick), R35
    tone_targets_pc: list[int] | None = None  # pitch classes it should sit on: B's tonic and fifth, or B's bass note
    stroke_speeds: list[dict] | None = None   # per sounding stroke {t, min, peak} of |record speed| (x nominal), from the
    #                                           renderer's position curve (R33)


@dataclass
class Rule:
    id: str
    title: str
    blocking: bool
    status: str                      # pass | fail | not_checked | not_applicable
    measured: dict = field(default_factory=dict)
    threshold: str = ""
    note: str = ""


# ---------------------------------------------------------------- DSP helpers (deterministic)
def mono(x: np.ndarray) -> np.ndarray:
    x = np.asarray(x, dtype=np.float64)
    return x.mean(axis=1) if x.ndim == 2 else x


def db(x: float | np.ndarray, floor: float = 1e-12):
    return 10 * np.log10(np.maximum(x, floor))


def band_frames_db(x: np.ndarray, lo: float, hi: float, frame_s: float = 0.05, sr: int = SR) -> np.ndarray:
    """Band power in dB per ``frame_s`` frame (4th-order Butterworth band-pass)."""
    y = sosfilt(butter(4, [lo, hi], btype="band", fs=sr, output="sos"), mono(x))
    w = int(frame_s * sr)
    k = len(y) // w
    if k == 0:
        return np.array([-120.0])
    return db(np.mean(y[:k * w].reshape(k, w) ** 2, axis=1))


def frames_db(x: np.ndarray, frame_s: float = 0.005, sr: int = SR) -> np.ndarray:
    """Power (dB) per frame of ``frame_seconds(frame_s)`` (a whole number of samples)."""
    y = mono(x)
    w = max(1, int(round(frame_s * sr)))
    k = len(y) // w
    if k == 0:
        return np.array([-120.0])
    return db(np.mean(y[:k * w].reshape(k, w) ** 2, axis=1))


def frame_seconds(frame_s: float, sr: int = SR) -> float:
    """The real length of a ``frames_db`` frame: ``round(frame_s * sr)`` samples (5 ms at 44.1 kHz is 220 samples, 4.989 ms;
    counting it as 5 ms put times 0.23 % late, 23 ms at 10 s, which broke R7's 20 ms gap on long clips)."""
    return max(1, int(round(frame_s * sr))) / sr


def audible_span(x: np.ndarray, rel_db: float = -40.0, abs_db: float = -70.0, sr: int = SR) -> tuple[float, float] | None:
    """First and last 5 ms frame within ``rel_db`` of the loudest frame (and above ``abs_db`` dBFS)."""
    f = frames_db(x, 0.005, sr)
    on = np.flatnonzero((f >= f.max() + rel_db) & (f >= abs_db))
    if not len(on):
        return None
    d = frame_seconds(0.005, sr)
    return on[0] * d, (on[-1] + 1) * d


def true_peak_db(x: np.ndarray) -> float:
    up = resample_poly(np.asarray(x, dtype=np.float64), 4, 1, axis=0)
    return float(20 * np.log10(max(np.abs(up).max(), 1e-12)))


def k_loudness(x: np.ndarray, sr: int = SR) -> float:
    import pyloudnorm
    x = np.asarray(x, dtype=np.float64)
    if x.ndim == 1:
        x = np.stack([x, x], axis=1)
    if len(x) < int(0.4 * sr) or not np.any(x):
        return -np.inf
    return float(pyloudnorm.Meter(sr, block_size=0.4).integrated_loudness(x))


def attacks(x: np.ndarray, sr: int = SR, rise_db: float = 12.0, rise_ms: float = 15.0, floor_rel_db: float = -30.0,
            min_gap_ms: float = 40.0, smooth_ms: float | None = None) -> list[dict]:
    """Strong attacks of a signal: a 1 ms envelope (dB) that climbs ``rise_db`` within ``rise_ms`` to a level within
    ``floor_rel_db`` of the signal's loudest millisecond. Each attack: its time (where the climb crosses 10 dB under the
    peak it reaches: about 1-3 ms after the start of a 4 ms ramp, measured on test bursts), its 10-90 % rise time in ms and
    its peak level. Direction-change onsets of a scratch rise slowly (Hansen et al. 2011: about twice the attack time of
    fader onsets) and mostly fail ``rise_ms``: by design only the clearly struck sounds are timed against the grid."""
    w = max(1, int(round(0.001 * sr)))
    dt = w / sr
    if smooth_ms:          # power averaged over ``smooth_ms`` first: a low tone's 1 ms power ripples at twice its frequency
        m = mono(x)        # (a 55 Hz kick: 9 ms), which the 1 ms detector takes for new attacks (measured 10 Nov, DJAI-282)
        k = max(1, int(smooth_ms / 1000 * sr))
        p = np.convolve(m ** 2, np.ones(k) / k, mode="full")[:len(m)]
        n_ = len(p) // w
        e = db(p[:n_ * w].reshape(n_, w).mean(axis=1)) if n_ else np.array([-120.0])
    else:
        e = frames_db(x, w / sr, sr)
    sm = np.convolve(e, np.ones(3) / 3, mode="same")
    top = sm.max()
    out, last = [], -1e9
    k = max(2, int(round(rise_ms / 1000 / dt)))
    i = k
    while i < len(sm) - 1:
        lo = sm[i - k:i].min()
        if sm[i] - lo >= rise_db and sm[i] >= top + floor_rel_db and sm[i] >= sm[i + 1]:
            j0 = i - k + int(np.argmin(sm[i - k:i]))
            seg = sm[j0:i + 1]
            cross = j0 + int(np.argmax(seg >= sm[i] - 10.0))
            if (cross - last) * dt * 1000 >= min_gap_ms:
                lin = 10 ** (seg / 20)
                a, b = lin.min(), lin.max()
                t10 = int(np.argmax(lin >= a + 0.1 * (b - a)))
                t90 = int(np.argmax(lin >= a + 0.9 * (b - a)))
                out.append(dict(t=cross * dt, rise_ms=float((t90 - t10) * dt * 1000), peak_db=float(sm[i])))
                last = cross
            i += 5
        else:
            i += 1
    return out


def grid_deviation_ms(times: list[float], bpm: float, downbeat: float, division: int = 4) -> list[float]:
    """Signed distance (ms) of each time to the nearest point of a grid of ``division`` points per beat (4 = 1/16 notes,
    6 = 1/16 triplets; Hansen et al. 2011: fader IOIs peak at 1/32, 1/16 and 1/8 notes; TTM writes triplets too)."""
    beat = 60.0 / bpm
    out = []
    for t in times:
        u = (t - downbeat) / beat * division
        out.append((u - round(u)) / division * beat * 1000.0)
    return out


def timing(times: list[float], bpm: float, downbeat: float) -> dict:
    """Timing of struck attacks against the 1/16 or the 1/16-triplet grid, whichever fits better: the common offset
    (median signed deviation: feel plus the detector's own lag) and the spread around it (median and 80th percentile of
    |deviation - offset|), in ms."""
    best = None
    for div in (4, 6):
        d = np.array(grid_deviation_ms(times, bpm, downbeat, div))
        off = float(np.median(d))
        r = np.abs(d - off)
        cand = dict(grid="1/16" if div == 4 else "1/16 triplet", offset_ms=off, spread_median_ms=float(np.median(r)),
                    spread_p80_ms=float(np.percentile(r, 80)), attacks=len(times))
        if best is None or cand["spread_median_ms"] < best["spread_median_ms"] - 0.5:
            best = cand
    return best


def spectral_flatness_frames(x: np.ndarray, sr: int = SR, n_fft: int = 2048, hop: int = 1024,
                             lo: float = 300.0, hi: float = 8000.0) -> tuple[np.ndarray, np.ndarray]:
    """Per-frame spectral flatness (geometric / arithmetic mean of the power spectrum, ``lo``..``hi`` Hz) and frame level."""
    y = mono(x)
    if len(y) < n_fft:
        return np.zeros(0), np.zeros(0)
    win = np.hanning(n_fft)
    k = 1 + (len(y) - n_fft) // hop
    idx = np.arange(n_fft)[None, :] + hop * np.arange(k)[:, None]
    P = np.abs(np.fft.rfft(y[idx] * win, axis=1)) ** 2
    f = np.fft.rfftfreq(n_fft, 1 / sr)
    sel = (f >= lo) & (f <= hi)
    Ps = P[:, sel] + 1e-20
    flat = np.exp(np.mean(np.log(Ps), axis=1)) / np.mean(Ps, axis=1)
    lev = db(np.mean(P, axis=1))
    return flat, lev


def click_spikes(x: np.ndarray, sr: int = SR, hp_hz: float = 4000.0, side: int = 6, ratio_db: float = 12.0,
                 floor_dbfs: float = -70.0) -> list[float]:
    """The v2 prototype's click detector (scratch_demo.click_spikes, same numbers): high-pass above 4 kHz, second
    difference, energy in 1 ms frames; a click is a frame 12 dB above the median of both its 6 frames before and after,
    louder than the frame energy of a -70 dBFS 6 kHz tone."""
    m = mono(x)
    h = sosfilt(butter(4, hp_hz, btype="high", fs=sr, output="sos"), m)
    d2 = np.diff(h, 2)
    f = int(0.001 * sr)
    k = len(d2) // f
    if k <= 2 * side:
        return []
    e = 10 * np.log10(np.sum(d2[:k * f].reshape(k, f) ** 2, axis=1) + 1e-30)
    w = 2 * np.pi * 6000.0 / sr
    floor = 10 * np.log10(f * 0.5 * ((2 - 2 * np.cos(w)) * 10 ** (floor_dbfs / 20)) ** 2)
    out = []
    from numpy.lib.stride_tricks import sliding_window_view
    win = sliding_window_view(e, side)
    med = np.median(win, axis=1)            # med[j] = median of e[j:j+side]
    for i in range(side, k - side):
        if e[i] > floor and e[i] - max(med[i - side], med[i + 1]) > ratio_db:
            t = (i + 0.5) * f / sr
            if not out or t - out[-1] > 0.003:
                out.append(t)
    return out


def new_clicks(mix: np.ndarray, music: np.ndarray, sr: int = SR, tol: float = 0.003) -> list[float]:
    ref = np.array(click_spikes(music, sr))
    return [t for t in click_spikes(mix, sr) if not ref.size or np.min(np.abs(ref - t)) > tol]


def tail_periodicity(x: np.ndarray, t0: float, t1: float, lags_s: list[float], sr: int = SR,
                     lo_s: float = 0.15, hi_s: float = 1.6) -> dict | None:
    """How strongly the tail between ``t0`` and ``t1`` repeats at the given lags: the 10 ms log-envelope, detrended
    (a straight-line fit removes the decay), autocorrelated; returns the best value at ``lags_s`` (+-2 %) and the best
    value over all lags ``lo_s``..``hi_s`` (both relative to lag 0) and the lag of the latter."""
    y = mono(x)[int(t0 * sr):int(t1 * sr)]
    w = int(0.01 * sr)
    k = len(y) // w
    if k < int(2 * lo_s / 0.01) + 2:
        return None
    env = 10 * np.log10(np.mean(y[:k * w].reshape(k, w) ** 2, axis=1) + 1e-12)
    env = np.maximum(env, env.max() - 60)
    tt = np.arange(k)
    env = env - np.polyval(np.polyfit(tt, env, 1), tt)
    if not np.any(env):
        return None
    ac = np.correlate(env, env, "full")[k - 1:]
    ac = ac / ac[0]
    a, b = int(lo_s / 0.01), min(int(hi_s / 0.01), k - 1)
    if b <= a + 1:
        return None
    j = a + int(np.argmax(ac[a:b]))
    best = -1.0
    for L in lags_s:
        i0, i1 = int(np.floor(L * 0.98 / 0.01)), int(np.ceil(L * 1.02 / 0.01)) + 1
        if i0 < k - 1:
            best = max(best, float(ac[i0:min(i1, k)].max()))
    frac = 0.0
    if 0 < j < len(ac) - 1:                         # parabolic peak refinement: finer than the 10 ms frames
        y0, y1, y2 = ac[j - 1], ac[j], ac[j + 1]
        den = y0 - 2 * y1 + y2
        frac = float(np.clip(0.5 * (y0 - y2) / den, -0.5, 0.5)) if den != 0 else 0.0
    return dict(best_at_lags=best, best_any=float(ac[j]), lag_any_s=(j + frac) * 0.01)


def chroma_profile(x: np.ndarray, sr: int = SR) -> np.ndarray | None:
    import librosa
    y = mono(x).astype(np.float32)
    if len(y) < sr // 4 or not np.any(y):
        return None
    c = librosa.feature.chroma_stft(y=y, sr=sr, n_fft=4096, hop_length=1024)
    p = c.sum(axis=1)
    return p / p.sum() if p.sum() > 0 else None


def stroke_segments(x: np.ndarray, sr: int = SR, rel_db: float = -20.0, gap_ms: float = 20.0,
                    min_ms: float = 15.0) -> list[tuple[float, float]]:
    """The scratch's strokes: runs of 5 ms frames within ``rel_db`` of its loudest frame, split by gaps of at least
    ``gap_ms`` and at least ``min_ms`` long."""
    f = frames_db(x, 0.005, sr)
    on = f >= f.max() + rel_db
    out, start, last = [], None, None
    for i, v in enumerate(on):
        if v:
            if start is None:
                start = i
            elif (i - last) * frame_seconds(0.005, sr) * 1000 >= gap_ms:
                out.append((start, last + 1))
                start = i
            last = i
    if start is not None:
        out.append((start, last + 1))
    d = frame_seconds(0.005, sr)
    return [(a * d, b * d) for a, b in out if (b - a) * d * 1000 >= min_ms]


def third_octave_db(x: np.ndarray, sr: int = SR, lo: float = None, hi: float = None) -> np.ndarray:
    """Power (dB) in the 1/3-octave bands between ``lo`` and ``hi`` (default AUDIBLE_BANDS) of ``x``."""
    lo, hi = lo or AUDIBLE_BANDS[0], hi or AUDIBLE_BANDS[1]
    y = mono(x)
    n = max(len(y), 2048)
    P = np.abs(np.fft.rfft(y * np.hanning(len(y)), n)) ** 2 if len(y) else np.zeros(n // 2 + 1)
    f = np.fft.rfftfreq(n, 1 / sr)
    centres = 1000.0 * 2 ** (np.arange(-15, 14) / 3)
    centres = centres[(centres >= lo) & (centres <= hi)]
    out = []
    for c in centres:
        sel = (f >= c / 2 ** (1 / 6)) & (f < c * 2 ** (1 / 6))
        out.append(db(P[sel].sum() + 1e-20))
    return np.array(out)


# ---------------------------------------------------------------- the judge
def _bar(bpm: float) -> float:
    return 240.0 / bpm


def stroke_profile(dry: np.ndarray, sr: int = SR) -> list[dict]:
    """Per stroke (``stroke_segments``): start, length, level rise to -3 dB of its peak, whether a fader edge (>= 20 dB
    within 5 ms) opens or closes it, and the pitch range inside it (pYIN, octaves; None when unpitched)."""
    import librosa
    f = frames_db(dry, 0.005, sr)
    d = frame_seconds(0.005, sr)
    y22 = librosa.resample(mono(dry).astype(np.float32), orig_sr=sr, target_sr=22050)
    f0, vf, _ = librosa.pyin(y22, fmin=60, fmax=2000, sr=22050, frame_length=1024, hop_length=110)
    tf = np.arange(len(f0)) * 110 / 22050
    out = []
    for a, b in stroke_segments(dry, sr):
        i0, i1 = int(round(a / d)), int(round(b / d))
        seg = f[i0:i1]
        pk = int(np.argmax(seg >= seg.max() - 3.0))
        before = f[i0 - 1] if i0 >= 1 else -120.0
        after = f[i1] if i1 < len(f) else -120.0
        sel = (tf >= a) & (tf < b) & vf & np.isfinite(f0)
        rng = float(np.log2(np.nanmax(f0[sel]) / np.nanmin(f0[sel]))) if sel.sum() >= 3 else None
        out.append(dict(t=a, dur_ms=(b - a) * 1000, rise_ms=pk * d * 1000, fader=bool(seg[0] - before >= 20 or seg[-1] - after >= 20),
                        range_oct=rng))
    return out


def _reference_rules(add, dry, music, mix, span, ctx, a_heard, ear, sr, trans, bar_a):
    import librosa
    i0, i1 = int(span[0] * sr), int(span[1] * sr)
    S = np.abs(librosa.stft(mono(dry[i0:i1]).astype(np.float32), n_fft=2048, hop_length=512)) ** 2
    lev = 10 * np.log10(S.sum(0) + 1e-12)
    loud = lev >= np.percentile(lev, 50) if lev.size else np.zeros(0, bool)
    cen = float(np.median(librosa.feature.spectral_centroid(S=S, sr=sr)[0][loud])) if loud.any() else 0.0
    r10 = float(np.median(librosa.feature.spectral_rolloff(S=S, sr=sr, roll_percent=0.10)[0][loud])) if loud.any() else 0.0
    add("R37", "sounds like scratching: centroid in the references' range", True,
        "pass" if REF_CENTROID_HZ[0] <= cen <= REF_CENTROID_HZ[1] else "fail", dict(centroid_hz=cen),
        f"{REF_CENTROID_HZ[0]:g}-{REF_CENTROID_HZ[1]:g} Hz (Mr Viktor 765 Hz median)")
    add("R38", "no sub-bass scratch (10 % rolloff)", True, "pass" if r10 >= REF_ROLLOFF10_MIN_HZ else "fail",
        dict(rolloff10_hz=r10), f">= {REF_ROLLOFF10_MIN_HZ:g} Hz")
    prof = stroke_profile(dry[:i1 + int(0.05 * sr)], sr)
    prof = [p for p in prof if p["t"] >= span[0] - 0.01]
    if not prof:
        for rid in ("R39", "R40", "R41", "R42", "R43"):
            add(rid, "stroke statistics", True, "fail", note="no stroke found")
    else:
        med_len = float(np.median([p["dur_ms"] for p in prof]))
        add("R39", "stroke length like the references", True,
            "pass" if REF_STROKE_MS[0] <= med_len <= REF_STROKE_MS[1] else "fail",
            dict(median_stroke_ms=med_len, strokes=len(prof)), f"median {REF_STROKE_MS[0]:g}-{REF_STROKE_MS[1]:g} ms")
        share = float(np.mean([p["fader"] for p in prof]))
        add("R40", "fader cuts like the references", True, "pass" if REF_FADER_SHARE[0] <= share <= REF_FADER_SHARE[1] else "fail",
            dict(fader_cut_share=share), f"{REF_FADER_SHARE[0]:.0%}-{REF_FADER_SHARE[1]:.0%} of strokes")
        rngs = [p["range_oct"] for p in prof if p["range_oct"] is not None]
        p90 = float(np.percentile(rngs, 90)) if len(rngs) >= 3 else None
        add("R41", "pitch sweeps inside the strokes like the references", True,
            "not_checked" if p90 is None else ("pass" if p90 >= REF_RANGE_OCT_MIN else "fail"),
            dict(p90_range_oct=p90, pitched_strokes=len(rngs)), f"p90 >= {REF_RANGE_OCT_MIN:g} octave")
        rise = float(np.median([p["rise_ms"] for p in prof]))
        add("R42", "strokes start fast like the references", True, "pass" if rise <= REF_RISE_MS_MAX else "fail",
            dict(median_rise_ms=rise), f"<= {REF_RISE_MS_MAX:g} ms")
        beats = max((span[1] - span[0]) / (bar_a / 4), 1e-9)
        spb = len(prof) / beats
        add("R43", "sweeps per beat like the references", True,
            "pass" if REF_SWEEPS_PER_BEAT[0] <= spb <= REF_SWEEPS_PER_BEAT[1] else "fail", dict(sweeps_per_beat=spb),
            f"{REF_SWEEPS_PER_BEAT[0]:g}-{REF_SWEEPS_PER_BEAT[1]:g}")
    if trans:
        l_during = k_loudness(mix[i0:max(i1, i0 + int(0.45 * sr))], sr)
        l_before = k_loudness(mix[max(0, i0 - int(2 * bar_a * sr)):i0], sr)
        dl = l_during - l_before if np.isfinite(l_during) and np.isfinite(l_before) else None
        add("R44", "the mix keeps its energy under the scratch", True,
            "not_checked" if dl is None else ("pass" if abs(dl) <= REF_MIX_LU else "fail"),
            dict(mix_during_minus_before_lu=dl), f"within +-{REF_MIX_LU:g} LU (Blakey -2.7 .. +0.9)")
        if a_heard is None:
            add("R45", "A keeps playing under the scratch", True, "not_checked", note="A alone not given")
        else:
            ah = np.asarray(a_heard, np.float64)
            j0 = max(0, i0 - int(2 * bar_a * sr))
            bb = float(db(np.mean(mono(ah[i0:i1]) ** 2)) - db(np.mean(mono(ah[j0:i0]) ** 2)))
            lo = band_frames_db(ah[i0:i1], 30.0, 150.0)
            lo0 = band_frames_db(ah[j0:i0], 30.0, 150.0)
            dlo = float(np.median(lo) - np.median(lo0))
            ok = bb >= A_KEEP_DB and dlo >= A_LOWS_KEEP_DB
            add("R45", "A keeps playing under the scratch", True, "pass" if ok else "fail",
                dict(a_broadband_change_db=bb, a_lows_change_db=dlo),
                f"A broadband >= {A_KEEP_DB:g} dB and its lows >= {A_LOWS_KEEP_DB:g} dB against its 2 bars before")
    if ear is None:
        add("R46", "a learned ear hears scratching (Cnn14 'Scratching')", True, "not_checked", note="no ear given")
    else:
        e = ear(mix, sr, span[0], span[1])
        add("R46", "a learned ear hears scratching (Cnn14 'Scratching')", True, "pass" if e["max"] >= EAR_MIN else "fail",
            dict(max=e["max"], median=e["median"], windows=e["n"]),
            f"max over 1 s windows >= {EAR_MIN:g} (references 0.46-0.70)",
            "a classifier trained on AudioSet, not the owner's ear")


def judge(mix: np.ndarray, scratch: np.ndarray, ctx: Context, *, scratch_dry: np.ndarray | None = None,
          music: np.ndarray | None = None, a_heard: np.ndarray | None = None, ear=None, sr: int = SR,
          strict: bool = False) -> dict:
    """Judge one scratch transition. ``mix``: the rendered clip (n, 2); ``scratch``: everything the scratch layer adds
    (dry scratch, its sends, any impact), as rendered into the mix; ``scratch_dry``: the dry scratch alone (optional, for
    the golden gap and the placement); ``music``: the clip without the scratch layer (default ``mix - scratch``);
    ``a_heard``: song A alone as it plays in the clip (R30, a scratch drop's "A is out")."""
    if sr != SR:
        raise ValueError(f"the judge works at {SR} Hz")
    mix = np.asarray(mix, dtype=np.float64)
    scratch = np.asarray(scratch, dtype=np.float64)
    music = mix - scratch if music is None else np.asarray(music, dtype=np.float64)
    dry = scratch if scratch_dry is None else np.asarray(scratch_dry, dtype=np.float64)
    sends_in_layer = scratch_dry is None and bool(ctx.sends) and any(bool(v) for v in ctx.sends.values())
    trans = ctx.mode == "transition"
    if trans and ctx.tb is None:
        raise ValueError("transition mode needs ctx.tb (B's first downbeat)")
    rules: list[Rule] = []
    na = "not_applicable"

    def add(id_, title, blocking, status, measured=None, threshold="", note=""):
        if sends_in_layer and id_ in NEEDS_DRY and status in ("pass", "fail"):
            status, note = "not_checked", ("the scratch layer includes its sends and no dry stem was given, so the dry "
                                           "scratch cannot be told from its tail: give scratch_dry")
        rules.append(Rule(id_, title, blocking, status, {k: _py(v) for k, v in (measured or {}).items()}, threshold, note))

    bar_a = _bar(ctx.bpm_a)
    beat_a = bar_a / 4
    span = audible_span(dry, sr=sr)
    span_layer = audible_span(scratch, sr=sr)
    if span is None:
        add("R0", "there is a scratch", True, "fail", note="the scratch layer is silent")
        return _verdict(rules, strict)

    # ---- R1 purpose / R2 placement: only at a transition, inside the last two bars before B's beat 1
    if trans:
        w0 = ctx.tb - WINDOW_BARS * bar_a - 1.0 / 32 * bar_a
        outside = max(0.0, w0 - span[0]) + max(0.0, span[1] - ctx.tb)
        add("R1", "only at a transition, serving the hand-off to B", True, "pass" if outside <= 0.01 else "fail",
            dict(scratch_start_s=span[0], scratch_end_s=span[1], tb_s=ctx.tb, seconds_outside_window=outside),
            f"dry scratch inside [tb - {WINDOW_BARS:g} bars, tb]")
        u = (ctx.tb - ctx.downbeat_a) / bar_a
        off_ms = abs(u - round(u)) * bar_a * 1000
        st = (span[0] - ctx.downbeat_a) / beat_a
        st_ms = min(abs(st * 4 - round(st * 4)) / 4, abs(st * 6 - round(st * 6)) / 6) * beat_a * 1000
        ok = off_ms <= 10.0
        add("R2", "phrase placement: B's beat 1 lands on A's bar line", True, "pass" if ok else "fail",
            dict(tb_off_a_bar_line_ms=off_ms, scratch_start_off_grid_ms=st_ms), "B's beat 1 within 10 ms of A's bar grid",
            "A's 8/16-bar phrase boundary needs the phrase map; only the bar line is checked here")
    else:
        add("R1", "only at a transition, serving the hand-off to B", True, na, note="passage mode")
        add("R2", "phrase placement: B's beat 1 lands on A's bar line", True, na, note="passage mode")

    # ---- R3 never over a sung vocal
    if ctx.vocal is None:
        add("R3", "never over a sung vocal of either song", True, "not_checked", note="no vocal activity given")
    else:
        f = frames_db(dry, 0.01, sr)
        t = (np.arange(len(f)) + 0.5) * frame_seconds(0.01, sr)
        on = f >= f.max() - 40
        sung = np.zeros(len(f), bool)
        for a, b in ctx.vocal:
            sung |= (t >= a) & (t < b)
        ov = float(np.sum(on & sung) * 0.01)
        add("R3", "never over a sung vocal of either song", True, "pass" if ov <= VOCAL_OVERLAP_S else "fail",
            dict(overlap_s=ov), f"<= {VOCAL_OVERLAP_S} s of audible scratch over vocal")

    # ---- R5 timing on the grid, R6 no flams
    acts = [a for a in attacks(dry, sr, smooth_ms=PERC_SMOOTH_MS if ctx.percussive else None)
            if span[0] - 0.01 <= a["t"] <= span[1]]
    tm = timing([a["t"] for a in acts], ctx.bpm_a, ctx.downbeat_a) if len(acts) >= 3 else None
    title5 = "struck sounds on the grid (no gross timing error)"
    if ctx.technique in SINGLE_GESTURES:
        add("R5", title5, True, na, dict(attacks=len(acts)), note=f"{ctx.technique}: one gesture, not a struck pattern")
    elif tm is not None:
        ok = abs(tm["offset_ms"]) <= GRID_OFFSET_MS and tm["spread_median_ms"] <= GRID_SPREAD_MS
        add("R5", title5, True, "pass" if ok else "fail", tm,
            f"|offset| <= {GRID_OFFSET_MS:g} ms and scatter median <= {GRID_SPREAD_MS:g} ms",
            "tempo ramp under the scratch: timed against A's tempo" if ctx.tempo_ramp else "")
    elif acts:
        d = grid_deviation_ms([a["t"] for a in acts], ctx.bpm_a, ctx.downbeat_a)
        ok = float(np.median(np.abs(d))) <= GRID_OFFSET_MS
        add("R5", title5, True, "pass" if ok else "fail", dict(attacks=len(acts), deviations_ms=d),
            f"median within {GRID_OFFSET_MS:g} ms of the 1/16 grid")
    else:
        add("R5", title5, True, "not_checked", dict(attacks=0),
            note="no clearly struck attack to time (only slow direction changes)")
    m_acts = attacks(music, sr, floor_rel_db=-24.0)
    if acts and m_acts:
        mt = np.array([a["t"] for a in m_acts])
        d = np.array([np.min(np.abs(mt - a["t"])) * 1000 for a in acts])
        share = float(np.mean((d > FLAM_MS[0]) & (d < FLAM_MS[1])))
        add("R6", "no flams against the music's hits", False, "pass" if share <= FLAM_MAX_SHARE else "fail",
            dict(flam_share=share, attacks=len(acts)), f"<= {FLAM_MAX_SHARE:.0%} of attacks {FLAM_MS[0]:g}-{FLAM_MS[1]:g} ms "
            "from a music hit")
    else:
        add("R6", "no flams against the music's hits", False, "not_checked", note="no attacks in the scratch or the music")

    # ---- R7 golden gap, R7b B's beat 1 clear
    if trans:
        gap_ms = (ctx.tb - span[1]) * 1000
        ok = GAP_MIN_MS <= gap_ms <= GAP_MAX_BEATS * beat_a * 1000
        add("R7", "ends a fraction before B's beat 1", True, "pass" if ok else "fail", dict(gap_ms=gap_ms),
            f"{GAP_MIN_MS:g} ms <= gap <= {GAP_MAX_BEATS:g} beat ({GAP_MAX_BEATS * beat_a * 1000:.0f} ms)")
        i0, i1 = int(ctx.tb * sr), int((ctx.tb + 0.08) * sr)
        lb = db(np.mean(mono(music[i0:i1]) ** 2)) if i1 <= len(music) else -120.0
        ls = db(np.mean(mono(scratch[i0:i1]) ** 2)) if i1 <= len(scratch) else -120.0
        add("R7b", "B's beat 1 is not covered", True, "pass" if lb - ls >= B_CLEAR_DB else "fail",
            dict(b_db=lb, scratch_layer_db=ls), f"B's first 80 ms >= {B_CLEAR_DB:g} dB over the scratch layer")
    else:
        add("R7", "ends a fraction before B's beat 1", True, na, note="passage mode")
        add("R7b", "B's beat 1 is not covered", True, na, note="passage mode")

    # ---- R8 short, R9 not every transition / backspin once a mix
    dur_bars = (span[1] - span[0]) / bar_a
    if trans:
        add("R8", "short: at most two bars", True, "pass" if dur_bars <= MAX_BARS + 1 / 16 else "fail",
            dict(bars=dur_bars), f"<= {MAX_BARS:g} bars")
    else:
        add("R8", "short: at most two bars", True, na, dict(bars=dur_bars), note="passage mode")
    if ctx.history is None:
        add("R9", "not every transition; a backspin once a mix", True, "not_checked", note="no mix history given")
    else:
        recent = [h for h in ctx.history[-2:] if h]
        spins = sum(1 for h in ctx.history if "backspin" in h)
        ok = not recent and not ("backspin" in ctx.technique and spins >= 1)
        add("R9", "not every transition; a backspin once a mix", True, "pass" if ok else "fail",
            dict(scratches_in_last_two=len(recent), backspins_before=spins),
            "no scratch in the two previous transitions; at most one backspin per mix")

    # ---- R10 level in the 1-4 kHz band (and R10b broadband, K-weighted)
    s_band = band_frames_db(scratch, *BAND, sr=sr)
    m_band = band_frames_db(music, *BAND, sr=sr)
    n = min(len(s_band), len(m_band))
    s_band, m_band = s_band[:n], m_band[:n]
    act = s_band >= s_band.max() - 30
    ref_t0 = span[0] - 2 * bar_a if trans else 0.0
    ref_t1 = span[0] if trans and span[0] - ref_t0 > bar_a / 2 else len(music) / sr
    r = slice(max(0, int(ref_t0 / 0.05)), max(1, int(ref_t1 / 0.05)))
    mref = m_band[r]
    mref = mref[mref >= mref.max() - 40] if len(mref) else m_band
    ref = float(np.median(mref)) if len(mref) else float(np.median(m_band))
    lvl = float(np.percentile(s_band[act], 90) - ref)
    add("R10", "level: no louder than the music where they compete (1-4 kHz)", False, "pass" if lvl <= LEVEL_MAX_DB else "fail",
        dict(scratch_p90_over_music_db=lvl, music_ref_db=ref), f"<= {LEVEL_MAX_DB:+g} dB",
        "advisory since 10 Nov (DJAI-281): clips held to it sat 19-24 LU under the music and the owner heard no scratch")
    i0, i1 = int(span[0] * sr), int(max(span[1], span[0] + 0.45) * sr)
    l_s = k_loudness(scratch[i0:i1], sr)
    l_m = k_loudness(music[int(max(0, ref_t0) * sr):int(ref_t1 * sr)], sr) if trans else k_loudness(music, sr)
    lk = l_s - l_m if np.isfinite(l_s) and np.isfinite(l_m) else None
    add("R10b", "level: audible but under the music (K-weighted)", True,
        "not_checked" if lk is None else ("pass" if LEVEL_LUFS_MIN <= lk <= LEVEL_LUFS_MAX else "fail"),
        dict(scratch_minus_music_lu=lk), f"{LEVEL_LUFS_MIN:+g} LU <= scratch - music <= {LEVEL_LUFS_MAX:+g} LU")
    add("R10c", "level: in the preferred window around 0 LU", False,
        "not_checked" if lk is None else ("pass" if abs(lk - LEVEL_PREFERRED_LU) <= LEVEL_PREFERRED_HALF else "fail"),
        dict(scratch_minus_music_lu=lk), f"{LEVEL_PREFERRED_LU:+g} +- {LEVEL_PREFERRED_HALF:g} LU",
        "the owner's best so far: v6 pair1 C at 0 LU, \"felt smooth\" (DJAI-287)")

    # ---- R11 sound source: real and licence-clean, never synthetic (the declaration)
    srcs = [ctx.source] + list(ctx.added_sounds)
    bad = [s.label or s.kind for s in srcs if (s.synthetic and s.kind != "synth_drum") or s.kind not in ALLOWED_KINDS or
           (s.kind == "licensed_recording" and s.licence not in ALLOWED_LICENCES)]
    add("R11", "real, licence-clean source; never synthetic", True,
        "not_checked" if ctx.source.kind == "unknown" else ("pass" if not bad else "fail"),
        dict(sources=[s.label or s.kind for s in srcs], rejected=bad),
        f"kind in {ALLOWED_KINDS}, licence in {ALLOWED_LICENCES}, not synthetic",
        "checks what the engine declares; the audio rules below are what can be heard")

    # ---- R12 not noise, R13 no bed between strokes
    i0, i1 = int(span[0] * sr), int(span[1] * sr)
    flat, lev = spectral_flatness_frames(dry[i0:i1], sr)
    if len(flat):
        loud = lev >= lev.max() - 20
        share = float(np.mean(flat[loud] >= NOISE_FLATNESS))
        add("R12", "not hiss or white noise", True, "pass" if share <= NOISE_SHARE else "fail",
            dict(noise_like_share=share, median_flatness=float(np.median(flat[loud]))),
            f"<= {NOISE_SHARE:.0%} of the loud frames with flatness >= {NOISE_FLATNESS:g}")
        quiet = lev <= np.percentile(lev, 20)
        bed_db = float(np.median(lev[quiet]) - np.percentile(lev, 95))
        bed_flat = float(np.median(flat[quiet]))
        ok = bed_db <= BED_DB or bed_flat < BED_FLATNESS
        add("R13", "no noise bed between strokes (crackle, hiss)", True, "pass" if ok else "fail",
            dict(quiet_frames_db_under_loud=bed_db, quiet_frames_flatness=bed_flat),
            f"the quietest 20 % of frames either <= {BED_DB:g} dB under the loud ones or not noise-like "
            f"(flatness < {BED_FLATNESS:g})", "echo and reverb tails are tonal, not a bed")
    else:
        add("R12", "not hiss or white noise", True, "not_checked", note="scratch too short")
        add("R13", "silence between strokes (no crackle or noise bed)", True, "not_checked", note="scratch too short")

    # ---- R14 clicks, R15 clipping, R16 stereo (advisory)
    nc = new_clicks(mix, music, sr)
    add("R14", "no clicks or pops", True, "pass" if not nc else "fail", dict(new_clicks=len(nc), at_s=nc[:8]), "0 new clicks")
    tp = true_peak_db(mix)
    run = _clip_run(mix)
    add("R15", "no clipping", True, "pass" if tp <= TRUE_PEAK_MAX and run < 3 else "fail",
        dict(true_peak_dbtp=tp, longest_clipped_run=run), f"true peak <= {TRUE_PEAK_MAX:g} dBTP, no 3 samples at full scale")
    if scratch.ndim == 2 and scratch.shape[1] == 2:
        seg = scratch[int(span[0] * sr):int(span[1] * sr)]
        hp = sosfilt(butter(2, 300, btype="high", fs=sr, output="sos"), seg, axis=0)
        c = float(np.corrcoef(hp[:, 0], hp[:, 1])[0, 1]) if np.std(hp[:, 0]) > 0 and np.std(hp[:, 1]) > 0 else 1.0
        add("R16", "not phasey (left/right correlation)", False, "pass" if c >= STEREO_CORR_MIN else "fail",
            dict(lr_correlation=c), f">= {STEREO_CORR_MIN:g}", "advisory: the owner refused a mono rule (DJAI-252)")
    else:
        add("R16", "not phasey (left/right correlation)", False, "not_checked", note="mono scratch layer")

    # ---- R17 key, R18 echo tail at B's tempo, R19 source from B, R20 contrast, R21 build, R22 call and response
    if ctx.key_b_pitch_classes is None:
        add("R17", "in B's key, or unpitched enough", True, "not_checked", note="B's key not given")
    else:
        p = chroma_profile(dry[int(span[0] * sr):int(span[1] * sr)], sr)
        if p is None:
            add("R17", "in B's key, or unpitched enough", True, "not_checked", note="scratch too short")
        else:
            tonal = float(p.max() * 12)          # 1 = flat chroma (unpitched), 12 = one pitch class
            inkey = float(p[list(ctx.key_b_pitch_classes)].sum())
            ok = tonal < 2.0 or inkey >= 0.6
            add("R17", "in B's key, or unpitched enough", True, "pass" if ok else "fail",
                dict(tonalness=tonal, in_key_share=inkey), "chroma peak < 2x flat, or >= 60 % of chroma in B's scale")
    tail_end = span_layer[1] if span_layer else span[1]
    if trans and ctx.bpm_b and tail_end - ctx.tb > 60.0 / ctx.bpm_b:
        beat_b = 60.0 / ctx.bpm_b
        notes = (0.25, 0.5, 0.75, 1.0, 1.5, 2.0)
        tp = tail_periodicity(scratch, ctx.tb, tail_end, [beat_b * q for q in notes], sr)
        if tp is None or tp["best_any"] < 0.2:
            add("R18", "an echo into B repeats at B's tempo", True, "not_checked", tp or {},
                note="no clear repeat in the tail after B's beat 1")
        else:
            ok = tp["best_at_lags"] >= 0.85 * tp["best_any"]
            if ok and abs(ctx.bpm_a - ctx.bpm_b) / ctx.bpm_b > 0.005:
                lag = tp["lag_any_s"]
                db_ = min(abs(lag - beat_b * q) / (beat_b * q) for q in notes)
                da_ = min(abs(lag - 60.0 / ctx.bpm_a * q) / (60.0 / ctx.bpm_a * q) for q in notes)
                tp.update(rel_error_b=db_, rel_error_a=da_)
                ok = db_ < da_
            add("R18", "an echo into B repeats at B's tempo", True, "pass" if ok else "fail", tp,
                "the tail's strongest repeat is at a note value of B's beat (+-2 %), and nearer B's than A's when they differ")
    else:
        add("R18", "an echo into B repeats at B's tempo", True, na if not trans else "pass",
            dict(tail_into_b_s=max(0.0, tail_end - (ctx.tb or tail_end))), note="no tail into B" if trans else "passage mode")
    if trans:
        from_b = ctx.source.song == "B" or (ctx.source.song == "A" and ctx.technique in ("backspin", "echo_out"))
        add("R19", "made from the incoming song when it bridges into B", False, "pass" if from_b else "fail",
            dict(source_song=ctx.source.song), "source is B (or A's own audio for a backspin / echo-out)")
    else:
        add("R19", "made from the incoming song when it bridges into B", False, na, note="passage mode")
    if trans:
        a0 = max(0.0, ctx.tb - bar_a)
        seg = music[int(a0 * sr):int(span[0] * sr)] if span[0] - a0 > 0.5 else music[int((ctx.tb - 2 * bar_a) * sr):int(a0 * sr)]
        rms = float(db(np.mean(mono(seg) ** 2))) if len(seg) else -120.0
        dens = len(attacks(seg, sr, rise_db=9.0, floor_rel_db=-30.0)) / max(len(seg) / sr, 1e-9)
        busy = rms >= BUSY_RMS_DB and dens >= BUSY_ONSETS
        s_dens = len(acts) / max(span[1] - span[0], 1e-9)
        sends = ctx.sends or {}
        ok = not busy or (s_dens <= BUSY_ONSETS and not sends.get("reverb") and not sends.get("throw"))
        add("R20", "contrast: a busy A gets a minimal, dry scratch", False, "pass" if ok else "fail",
            dict(a_rms_db=rms, a_onsets_s=dens, a_busy=busy, scratch_attacks_s=s_dens, sends=sends),
            f"A busy (>= {BUSY_RMS_DB:g} dBFS and >= {BUSY_ONSETS:g} hits/s) -> <= {BUSY_ONSETS:g} attacks/s, no sends")
        half = (span[0] + span[1]) / 2
        n1 = sum(1 for a in acts if a["t"] < half)
        n2 = len(acts) - n1
        add("R21", "builds toward B (not thinning out before the hand-off)", False,
            "pass" if n2 >= n1 or len(acts) < 3 else "fail", dict(first_half=n1, second_half=n2), "second half >= first half")
    else:
        add("R20", "contrast: a busy A gets a minimal, dry scratch", False, na, note="passage mode")
        add("R21", "builds toward B (not thinning out before the hand-off)", False, na, note="passage mode")
    if acts and m_acts:
        mt = np.array([a["t"] for a in m_acts if span[0] <= a["t"] <= span[1]])
        on_hits = float(np.mean([np.min(np.abs(mt - a["t"])) <= 0.012 for a in acts])) if len(mt) else 0.0
        add("R22", "call and response: fills the gaps more than it doubles the hits", False,
            "pass" if on_hits <= 0.6 else "fail", dict(share_on_music_hits=on_hits), "<= 60 % of attacks on a music hit")
    else:
        add("R22", "call and response: fills the gaps more than it doubles the hits", False, "not_checked")
    # ---- R28 low ends apart (a kick scratch), R29-R31 the scratch drop (KICK-SCRATCH-DROP.md, DJAI-282)
    if ctx.percussive:
        i0, i1 = int(span[0] * sr), int(span[1] * sr)
        s_lo = band_frames_db(dry[i0:i1], *LOW_BAND, frame_s=0.02, sr=sr)
        m_lo = band_frames_db(music[i0:i1], *LOW_BAND, frame_s=0.02, sr=sr)
        k = min(len(s_lo), len(m_lo))
        s_lo, m_lo = s_lo[:k], m_lo[:k]
        on = s_lo >= s_lo.max() - 20
        clash = float(np.mean(m_lo[on] > s_lo[on] - LOW_APART_DB)) if on.any() else 0.0
        add("R28", "low ends apart: A's lows are down under the kick scratch", True,
            "pass" if clash <= LOW_CLASH_MAX else "fail",
            dict(share_of_scratch_frames_with_music_lows_close=clash,
                 median_music_minus_scratch_lows_db=float(np.median(m_lo[on] - s_lo[on])) if on.any() else None),
            f"<= {LOW_CLASH_MAX:.0%} of the scratch's sounding 20 ms frames with the music's 30-150 Hz within "
            f"{LOW_APART_DB:g} dB of the scratch's", "bass swap: lows from one deck at a time (r/DJs; Digital DJ Tips)")
    else:
        add("R28", "low ends apart: A's lows are down under the kick scratch", True, na, note="not a percussive source")
    if trans and ctx.drop:
        bt = 60.0 / (ctx.bpm_b or ctx.bpm_a)
        j0, j1 = int(max(0.0, ctx.tb - (0.06 if ctx.percussive else 0.03)) * sr), int((ctx.tb + bt) * sr)
        # a kick drop lands in the lows: in a blend B already plays before its 1 (lows cut), so its full-energy downbeat
        # is the first 30-150 Hz attack (DJAI-285); a hard-cut drop has no B before it and the full band is used
        seg_b = music[j0:j1]
        if ctx.percussive:
            seg_b = sosfilt(butter(4, list(LOW_BAND), btype="band", fs=sr, output="sos"), mono(seg_b))
        b_acts = [a["t"] + j0 / sr for a in (attacks(seg_b, sr, rise_db=9.0, rise_ms=25.0, floor_rel_db=-24.0,
                                                     smooth_ms=PERC_SMOOTH_MS) if ctx.percussive
                                             else attacks(seg_b, sr, floor_rel_db=-24.0))]
        if b_acts:
            err = (b_acts[0] - ctx.tb) * 1000
            add("R29", "the drop: B lands on the 1", True, "pass" if abs(err) <= DROP_TOL_MS else "fail",
                dict(first_b_attack_ms_from_tb=err), f"within +-{DROP_TOL_MS:g} ms of B's 1 (the attack detector times "
                "1-3 ms after an onset)")
        else:
            add("R29", "the drop: B lands on the 1", True, "fail", note="no attack in B's first beat")
        if a_heard is None:
            add("R30", "the drop: A is out at B's 1 (cut, or a brake of at most 0.5 s)", True, "not_checked",
                note="A alone was not given")
        else:
            ah = mono(a_heard)
            ref_a = db(np.mean(ah[int(max(0.0, ctx.tb - bar_a) * sr):int(ctx.tb * sr)] ** 2))
            after = db(np.mean(ah[int((ctx.tb + A_OUT_S) * sr):int((ctx.tb + A_OUT_S + 0.5) * sr)] ** 2) + 1e-24)
            add("R30", "the drop: A is out at B's 1 (cut, or a brake of at most 0.5 s)", True,
                "pass" if after - ref_a <= -A_OUT_DB else "fail", dict(a_after_drop_db_under_its_last_bar=after - ref_a),
                f"A {A_OUT_DB:g} dB down from {A_OUT_S:g} s after B's 1")
        beat = 60.0 / ctx.bpm_a
        nb = ctx.drop_bars
        grid = [ctx.tb - nb * 4 * beat + q * beat for q in range((nb - 1) * 4)] + \
               [ctx.tb - 4 * beat + x * beat / 4 for x in range(16)]     # 16ths in the last bar (the climax, DJAI-287)
        # strokes START on the grid; an attack inside a sounding stroke (a baby's audible pull) is part of that stroke:
        # only attacks out of near-silence (the 25 ms before them >= 20 dB under the attack's peak) are timed
        fdb = frames_db(dry, 0.001, sr)

        def from_silence(a):
            i = int(a["t"] / frame_seconds(0.001, sr))
            pre = fdb[max(0, i - 40):max(0, i - 15)]     # the smoothed detector times up to ~10 ms into the attack
            return not len(pre) or float(pre.max()) <= a["peak_db"] - 20.0
        starts = [a["t"] for a in acts if a["t"] < ctx.tb and from_silence(a)]
        if not starts:       # smooth hand strokes (min-jerk, soft fader edges) may have no struck attack at all: then the
            #                  starts of the sounding strokes after at least 60 ms of rest (a baby's pull follows its push)
            segs_ = stroke_segments(dry, sr)
            starts = [a for k, (a, _) in enumerate(segs_) if a < ctx.tb and (k == 0 or a - segs_[k - 1][1] >= 0.06)]
        off = [min(abs(t - g) for g in grid) * 1000 for t in starts]
        bad = [round(o, 1) for o in off if o > DROP_GRID_MS]
        add("R31", "the drop's strokes only on its grid (quarters; 16ths in the last bar)", True,
            "pass" if off and not bad else ("not_checked" if not off else "fail"),
            dict(attacks=len(off), worst_ms=max(off) if off else None, off_grid_ms=bad[:8]),
            f"every stroke start within {DROP_GRID_MS:g} ms of a quarter (a 16th in the last bar)")
    else:
        for rid, title in (("R29", "the drop: B lands on the 1"), ("R30", "the drop: A is out at B's 1"),
                           ("R31", "the drop's strokes only on its grid")):
            add(rid, title, True, na, note="not a scratch drop")
    # ---- R32 audible in every stroke, R33 each stroke is a hand movement (DJAI-283)
    segs = stroke_segments(dry, sr)
    if segs:
        margins = []
        for a, b in segs:
            i0, i1 = int(a * sr), int(b * sr)
            ds, ms_ = third_octave_db(dry[i0:i1], sr), third_octave_db(music[i0:i1], sr)
            margins.append(float(np.max(ds - ms_)))
        worst = float(min(margins))
        add("R32", "audible: every stroke stands out of the music in some band", True,
            "pass" if worst >= AUDIBLE_DB else "fail",
            dict(strokes=len(segs), worst_stroke_margin_db=worst, median_margin_db=float(np.median(margins)),
                 strokes_under=int(sum(m < AUDIBLE_DB for m in margins))),
            f"each stroke >= {AUDIBLE_DB:g} dB over the music in at least one 1/3-octave band "
            f"{AUDIBLE_BANDS[0]:g}-{AUDIBLE_BANDS[1]:g} Hz",
            "a band-wise level comparison, not a masking model (no spreading); bands under 200 Hz are left out")
    else:
        add("R32", "audible: every stroke stands out of the music in some band", True, "fail", note="no stroke found")
    if ctx.stroke_speeds is None:
        add("R33", "each stroke is a hand movement (speed sweeps), not a retriggered sample", True, "not_checked",
            note="no stroke speeds given")
    else:
        bad = [st for st in ctx.stroke_speeds if st["peak"] - st["min"] < STROKE_SWEEP_MIN or st["peak"] < STROKE_PEAK_MIN]
        add("R33", "each stroke is a hand movement (speed sweeps), not a retriggered sample", True,
            "pass" if ctx.stroke_speeds and not bad else "fail",
            dict(strokes=len(ctx.stroke_speeds), flat_strokes=len(bad),
                 peaks=[round(st["peak"], 2) for st in ctx.stroke_speeds][:16]),
            f"every sounding stroke: speed range >= {STROKE_SWEEP_MIN:g}x and peak >= {STROKE_PEAK_MIN:g}x",
            "reads the renderer's record-position curve (declared), like R11; the audio alone cannot give record speed")
    # ---- R34 not robotic (DJAI-286): strokes vary like a hand, and the density builds toward B
    ss = ctx.stroke_speeds
    if ss and len(ss) >= 4 and all("dur" in x for x in ss):
        pk = np.array([x["peak"] for x in ss])
        du = np.array([x["dur"] for x in ss])
        cv_pk, cv_du = float(np.std(pk) / np.mean(pk)), float(np.std(du) / np.mean(du))
        same = float(np.mean([abs(pk[i + 1] - pk[i]) / pk[i] < 0.01 and abs(du[i + 1] - du[i]) / du[i] < 0.01
                              for i in range(len(ss) - 1)]))
        ts = np.array([x["t"] for x in ss])
        mid = (ts.min() + ctx.tb) / 2 if ctx.tb is not None else float(np.median(ts))
        early, late = int(np.sum(ts < mid)), int(np.sum(ts >= mid))
        ok = cv_pk >= HUMAN_CV and cv_du >= HUMAN_CV and same <= SAME_STROKES_MAX and late > early
        add("R34", "not robotic: strokes vary and the density builds toward B", True, "pass" if ok else "fail",
            dict(cv_peak_speed=cv_pk, cv_duration=cv_du, identical_neighbour_share=same, strokes_first_half=early,
                 strokes_second_half=late),
            f"peak-speed and duration CV >= {HUMAN_CV:.0%}, <= {SAME_STROKES_MAX:.0%} identical neighbours, more strokes "
            "in the second half", "from the renderer's stroke list (declared), as R33")
    elif ss is None:
        add("R34", "not robotic: strokes vary and the density builds toward B", True, "not_checked",
            note="no stroke list given")
    else:
        add("R34", "not robotic: strokes vary and the density builds toward B", True, "not_checked",
            note="fewer than 4 strokes, or no durations")
    # ---- R35 tonal fit of a tuned drum source, R36 short (DJAI-287)
    if ctx.source_f0_hz and ctx.tone_targets_pc:
        midi = 69 + 12 * np.log2(ctx.source_f0_hz / 440.0)
        cents = min(abs(((midi - pc) + 6) % 12 - 6) * 100 for pc in ctx.tone_targets_pc)
        add("R35", "tonal fit: the scratch kick on B's tonic or fifth", True, "pass" if cents <= TONE_CENTS else "fail",
            dict(source_f0_hz=ctx.source_f0_hz, cents_from_target=cents, targets_pc=ctx.tone_targets_pc),
            f"within {TONE_CENTS:g} cents", "the source's own fundamental; the strokes move it, as a turntable does")
    elif ctx.percussive and ctx.source.kind == "synth_drum":
        add("R35", "tonal fit: the scratch kick on B's tonic or fifth", True, "not_checked", note="no fundamental given")
    else:
        add("R35", "tonal fit: the scratch kick on B's tonic or fifth", True, na, note="not a tuned drum source")
    if trans:
        lead_s = ctx.tb - span[0]
        add("R36", "short: the scratching lasts at most 2.2 s before B's 1", True,
            "pass" if lead_s <= SCRATCH_MAX_S else "fail", dict(scratch_before_b_s=lead_s), f"<= {SCRATCH_MAX_S:g} s")
    else:
        add("R36", "short: the scratching lasts at most 2.2 s before B's 1", True, na, note="passage mode")
    # ---- R37-R46: distances to the reference performances (DJAI-294)
    if ctx.reference_rules:
        _reference_rules(add, dry, music, mix, span, ctx, a_heard, ear, sr, trans, bar_a)
    add("R23", "no tempo ramp under the scratch", False, "fail" if ctx.tempo_ramp else "pass",
        dict(tempo_ramp=ctx.tempo_ramp), "no lesson rides tempo under a scratch")
    add("R24", "musical sense: it belongs to the beat and adds to the transition", True, "not_checked",
        note="not measurable yet: R1-R10 and R20-R22 are its parts; the whole needs an ear")
    add("R4", "in a gap or a low-density moment of the music", True, "not_checked",
        note="not measurable yet as one check (needs the songs' section maps); R20 and R22 measure parts of it")
    add("R25", "the right sample: sharp attack, short, mid-range voice or hit", False, "not_checked",
        dict(attack_rise_ms_median=float(np.median([a["rise_ms"] for a in acts])) if acts else None),
        note="rise times are reported; no threshold is sourced yet")
    add("R26", "technique matches the energy of B (speed, density)", False, "not_checked",
        note="not measurable from the rendered layer: record speed is not recoverable; the renderer reports it")
    add("R27", "crowd response, originality (3Style / DMC criteria)", False, "not_checked",
        note="not measurable: judged by people")
    return _verdict(rules, strict)


NEEDS_DRY = ("R1", "R3", "R7", "R8", "R21")      # rules measured on the dry scratch
STRICT_CONTEXT = ("R1", "R3", "R7", "R8", "R9", "R10b", "R11", "R17", "R30", "R31", "R33", "R34", "R41", "R44", "R45",
                  "R46")   # R41-R46 only exist when ctx.reference_rules is on   # blocking rules that need only what the engine has


def _verdict(rules: list[Rule], strict: bool) -> dict:
    failed = [r.id for r in rules if r.blocking and r.status == "fail"]
    unchecked = [r.id for r in rules if r.status == "not_checked"]
    missing = [r.id for r in rules if r.blocking and r.status == "not_checked" and r.id in STRICT_CONTEXT]
    verdict = "FAIL" if failed or (strict and missing) else "PASS"
    num = den = 0.0
    for r in rules:
        if r.status in ("pass", "fail"):
            w = 3.0 if r.blocking else 1.0
            den += w
            num += w if r.status == "pass" else 0.0
    score = round(10 * num / den, 1) if den else 0.0
    if failed:
        score = min(score, 4.0)
    reasons = [f"{r.id} {r.title}: {_brief(r)}" for r in rules if r.status == "fail"]
    if strict and missing and not failed:
        reasons.append("strict: required context missing for " + ", ".join(missing))
    return dict(verdict=verdict, trash=verdict == "FAIL", score=score,
                score_note="weighted tally of checked rules (blocking 3, advisory 1), capped at 4 on a blocking failure; "
                           "a heuristic, not a probability",
                failed_blocking=failed, failed_advisory=[r.id for r in rules if not r.blocking and r.status == "fail"],
                not_checked=unchecked, reasons=reasons, rules=[asdict(r) for r in rules])


def _brief(r: Rule) -> str:
    return ", ".join(f"{k}={_fmt(v)}" for k, v in r.measured.items()) + (f" (limit {r.threshold})" if r.threshold else "")


def _fmt(v):
    if isinstance(v, float):
        return f"{v:.3g}"
    return str(v)


def _clip_run(x: np.ndarray) -> int:
    a = np.abs(np.asarray(x)).max(axis=1) if np.ndim(x) == 2 else np.abs(np.asarray(x))
    hot = a >= 0.999
    best = cur = 0
    for h in hot:
        cur = cur + 1 if h else 0
        best = max(best, cur)
    return int(best)


def _py(v):
    if isinstance(v, (np.floating,)):
        return float(v)
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.bool_,)):
        return bool(v)
    if isinstance(v, (list, tuple)):
        return [_py(x) for x in v]
    if isinstance(v, dict):
        return {k: _py(x) for k, x in v.items()}
    if isinstance(v, float) and not np.isfinite(v):
        return None
    return v
