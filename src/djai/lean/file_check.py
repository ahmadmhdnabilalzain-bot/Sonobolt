"""The gate on a FINISHED file: does it hold one tempo, start on beat 1, and play a clean intro into the song?

It reads the audio alone (array, WAV or MP3): no beat map, stems or plan from the engine, and no neural tracker.
Tempo comes from a comb over an onset envelope. Drift comes from comparing 16-beat windows of that envelope, folded to
one bar, with each other (band by band, the kick band counting double) and fitting one straight line to the result.

Limits: 4/4 only. Timing is judged only where a window repeats like its neighbours; the share judged is reported.
A shift by a whole beat cannot be seen by timing. The switch, gap, click and ending checks are heuristics on level and
waveform: they cannot tell a mistake from a deliberate stop, and passing them is a measurement, not a listening verdict.
Gaps, clicks and the ending are read over the whole file. ``source`` (the untouched song, at the same rate and tempo)
is what tells the song's own breaks, clicks, level step and fade from ours; without it, or where the place cannot be
found in it, a check that needs it says it is not judged (the level step and the ending fail instead).
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from scipy.ndimage import median_filter
from scipy.signal import butter, fftconvolve, lfilter, resample_poly, sosfilt

from . import SAMPLE_RATE, audio_io, loudness, standard_level
from .groove_types import BEATS, Check
from .limiter import true_peak_dbtp

# analysis
ASR = 22050  # analysis rate: the onset bands stop at 9 kHz
HOP = 64  # 2.9 ms envelope step
ENV_WIN = (
    256  # 11.6 ms energy window: one kick cycle is not mistaken for several attacks
)
BANDS = ((30, 150), (150, 2500), (2500, 9000))
BAND_WEIGHT = (2.0, 1.0, 1.0)  # the kick band carries the beat in DJ material
COMPRESS = 0.3  # amplitude power: quiet sections still count, noise does not dominate
BEAT_BINS = 192  # folded resolution per beat (2.4 ms at 128 BPM)
WIN_BEATS, WIN_STEP = 16, 8
BPM_RANGE = (70.0, 180.0)
PAIR_REACH = 12  # windows ahead each window is compared with (bridges a 45 s breakdown)
NEAR_S = 0.048  # a peak this close to "no shift" is preferred when nearly as good as the best one
NEAR_KEEP = 0.75  # "nearly as good"
CORR_MIN = 0.3  # two windows that correlate less than this say nothing about timing
SUPPORT_MIN = 0.6  # summed (correlation - CORR_MIN) a window needs before it is judged

# limits (calibrated on 40 reference edits a working DJ calls good; see the builder's table)
DRIFT_LIMIT_MS = 15.0  # INTROS-V3 acceptance 1
STEP_GAIN = 0.5  # a jump is believed only if it halves what a line alone leaves unexplained
STEP_LIMIT_MS = 20.0  # a jump between the windows before and after one point
BPM_TOL = 0.03  # 60 ms over four minutes at 128 BPM
STRAY_BEATS, STRAY_RUN = 32, 4  # another tempo or meter must hold over this many windows of this many beats
STRAY_LAGS = (2.7, 6.3)  # repeats looked for, in beats: from 48 % faster to 36 % slower, and bars of 3 (or 6)
STRAY_CORR = 0.35  # a repeat weaker than this proves nothing
STRAY_RATIO = 0.6  # the 4- and 8-beat repeats against the best one; 13 synthetic 4/4 patterns stay over 0.95
STRAY_KICK = 0.5  # kick attacks against the file's usual (compressed: 20 dB under): a drumless riff repeats as it likes
JUDGED_MIN = 0.3  # below this share of windows the tempo is "not verified", which fails
BACKBEAT_CLEAR = 0.5  # one side of the beat at most half the other: else the mid band alone does not place the backbeat
START_LIMIT_MS = 20.0  # first sound: beat 1 belongs at 10 ms (INTROS-V3), decoding already removes the MP3 delay
START_BEAT_MS = 60.0  # how near the file's start the folded beat of the first bars must peak (an onset reads late)
START_ONE_SIDE = 0.35  # low hits on and between the beats: the smaller under this share of the larger is not a drum
TOPS_ON, TOPS_BETWEEN = 0.6, 0.4  # hats that count the beats: least hit on a beat, largest between, of the loudest
START_DRUM = 0.5  # low hits weaker than this against the low band's strongest place in the beat say nothing
TRESILLO = (0, 3, 6)  # sixteenths of two beats where a 3-3-2 low drum plays (Khaleeji, dembow, Afrobeats)
TRESILLO_CLEAR = 0.7  # every other sixteenth at most this share of the weakest of the three. A real song's drum (the mid
# band; a busy bass hides it in the low one) reads 0.52 to 0.65; 28 other finished files started half a beat late read over 1
# Where the drums leave beat 1 in doubt (saidi and baladi are one pattern half a beat apart), the bass notes tell: they
# change on beat 1. That change this many times the strongest off-beat one confirms the start. On the 52 songs
# it was set on, 26 are confirmed (one barely, 1.56), and none when started half a beat late (at most 1.27).
BASS_ON_ONE = 1.5
BASS_ONE_BARS = (32, 75)  # fewer bars of file say nothing; no more are read
BACKBEAT_MIN = 0.25  # a clap or snare: how much odd and even beats must differ (mid band) to place it in the beat
SWITCH_LIMIT_MS = 5.0  # INTROS-V3 acceptance 4: the switch lands on a bar line within this
SWITCH_BARS = 4  # bars each side of the switch whose hits are compared
SWITCH_REACH_MS = 40.0  # the largest step looked for; a larger one is the drift, bar and phrase checks' business
SWITCH_CORR = 0.8  # the hits before and after must have this same shape, or they say nothing about the step
FINE_HOP = 22  # 1 ms envelope step for the switch
END_STEP_DB = 1.0  # the intro may end this much louder than the first full bars after the switch
END_STEP_SLACK_DB = 0.3  # measuring room when the song itself makes a larger step
END_BARS = 4  # one phrase each side
TAIL_LIMIT_S = 3.0  # near-silence at the end of the file
FADE_DB = 6.0  # the source's last seconds before its silence must fall this much to count as a fade
FULL_UNDER_DB = 4.0  # INTROS-V3 acceptance 2: the intro is at most this far under the fullest 8 bars of the song
AFTER_RANGE_DB = 3.0  # and within this of the 8 bars after the entry, under or over
FULL_FLOOR_DB = 8.0  # an intro level with the bars it runs into may be this far under the fullest: a soft verse before
# a big chorus (intros 5.9 and 6.2 dB under it were approved by ear)
BASS_RANGE_DB = 3.0  # the band under 120 Hz against the same reference
FULL_SEARCH_BARS = 40  # where the fullest 8 bars are looked for, counted from the entry
AFTER_BARS = 8  # the length of both references
STEADY_LIMIT_DB = 2.0  # bars 1 to 6 against their median
AFTER_BARS = 8  # how much of the song the intro is compared with
GAP_DB = -12.0  # a beat of the intro this far under the usual beat has dropped out
HOLE_DB = -45.0  # 10 ms frames this far under the intro's level are silence
HOLE_MS = 150.0  # longer than the space between two hits of a drum-only intro
DROP_RATIO = 0.3  # a beat whose attacks are this weak beside the same beat of other bars is muted
CLICK_LIMIT = 28.0  # prediction-error spike over its own surroundings
SEAM_RATIO = 1.2  # an edit spot's error spike over the worst ordinary bar line of the song
SEAM_FLOOR = 10.0  # and never under this: among very smooth bar lines a ratio alone means nothing
SOURCE_MATCH = 0.97  # a break counts as the song's own when the audio around it is found in the song this well
SOURCE_SHARE = 0.8  # ... and breaks at least this sharply there
SOURCE_TRIES = 20  # sharpest spikes of the intro looked up before the rest are taken as they come
SONG_TRIES = 60  # places after the switch looked up in the source; with more, the check is not judged
SOURCE_SAME = 0.005  # places in the source that match this close to the best one are all the same music
MAP_FIT = 0.5  # the song from the switch on lies on its source this well, or the build's own map of it is not believed: a beat
# as loud as the song under all of it leaves 0.7, other music next to nothing
SOURCE_LEAD_S = 2.0  # sound before (else after) a gap that is looked for in the source
SEAM_SIBLINGS = 1.3  # and over the usual intro bar line: a sparse intro has naturally sharp lines
SEAM_REACH_S = 0.030  # how far from the computed bar line a splice may sit
SEAM_ORDINARY = (8, 40)  # ordinary bar lines after the switch: fewest needed, most used
START_STEP = 0.25  # a first sample this large against the file's peak is an abrupt start
PHRASE_SONG_BARS = 32  # how much of the song after the switch the intro's chord cycle is compared with
PHRASE_TIE = 0.01  # "no worse": a shift has to beat shift 0 by more than this
PHRASE_FIT = 0.25  # under this at every shift the intro's bass line is not the song's: its place in the cycle is unknown
PHRASE_SPREAD = 0.10  # under this between best and worst shift the harmony says nothing about the bar
CROP_LIMIT = 0.8  # level of the notes cut off at an edit, as cut_note_level measures it
WARNING_ONLY = ("intro_crop",)  # reported, never decides a file
CROP_BAND = (200.0, 2000.0)  # where a sung or played lead note lives
PEAK_LIMIT_DBTP = -1.0  # INTROS-V3 acceptance 3
CHORD_LO_HI = (60.0, 2000.0)  # where bass and chords are read from the full mix
CHORD_MARGIN = 0.06  # chord changes must favour another beat over beat 1 by this share (see check_switch)
STILL_BAR = 0.02  # harmony this alike from bar to bar (one held chord, or drums alone: at most 0.005 on synthetic music)
STILL_BEAT = 0.15  # ... that also changes less than this on every beat of the bar has no chord changes to read
DRUM_LEAN = 0.05  # kick or snare parity needed before an odd-beat shift is believed
MONO_LIMIT_DB = -3.0  # bass level of the mono sum against the stereo channels
MONO_OVER_SOURCE_DB = 0.5  # a song released with a wide bass: the file may measure this much worse than the song


# ---------------------------------------------------------------- tempo and drift


def onset_envelopes(x: np.ndarray) -> np.ndarray:
    """Rising energy per band, ``(bands, steps)``, from mono at ``ASR``."""
    out = []
    for lo, hi in BANDS:
        y = sosfilt(butter(4, [lo, hi], "bandpass", fs=ASR, output="sos"), x)
        c = np.concatenate(([0.0], np.cumsum(y * y)))
        e = np.sqrt(np.maximum(c[ENV_WIN:] - c[:-ENV_WIN], 0.0)[::HOP] / ENV_WIN)
        e = (e / (np.percentile(e, 95) + 1e-6)) ** COMPRESS
        out.append(np.maximum(0.0, np.diff(e, prepend=e[:1])))
    return np.array(out)


def comb_bpm(
    env: np.ndarray, lo: float = BPM_RANGE[0], hi: float = BPM_RANGE[1]
) -> float:
    """The tempo whose beat rate and harmonics carry most of the onset envelope."""
    s = env.sum(axis=0)
    n = 1 << 20
    mag = np.abs(np.fft.rfft(s - s.mean(), n))
    freq = np.fft.rfftfreq(n, HOP / ASR)

    def score(bpm, harmonics):
        return sum(np.interp(bpm / 60.0 * k, freq, mag) * w for k, w in harmonics)

    coarse = np.arange(lo, hi, 0.05)
    best = coarse[np.argmax(score(coarse, ((1, 1.0), (2, 1.0), (4, 1.0), (0.5, 0.3))))]
    fine = np.arange(best - 0.3, best + 0.3, 0.002)
    return float(fine[np.argmax(score(fine, ((1, 1.0), (2, 1.0), (4, 1.0))))])


def beat_folds(env: np.ndarray, bpm: float) -> np.ndarray:
    """The envelope resampled to ``BEAT_BINS`` per beat: ``(bands, beats, BEAT_BINS)``. Beat 0 starts at frame 0."""
    step = 60.0 / bpm * ASR / HOP / BEAT_BINS
    beats = int((env.shape[1] - 1) / (step * BEAT_BINS))
    pos = (
        np.arange(beats * BEAT_BINS) * step - ENV_WIN / 2 / HOP
    )  # an envelope step is dated at its window's middle
    at = np.arange(env.shape[1])
    return np.array([np.interp(pos, at, band) for band in env]).reshape(
        len(env), beats, BEAT_BINS
    )


def window_profiles(folds: np.ndarray) -> np.ndarray:
    """One zero-mean bar profile per 16-beat window: ``(windows, bands, BEATS * BEAT_BINS)``."""
    starts = range(0, folds.shape[1] - WIN_BEATS + 1, WIN_STEP)
    out = np.array(
        [
            folds[:, a : a + WIN_BEATS]
            .reshape(len(folds), -1, BEATS * BEAT_BINS)
            .mean(axis=1)
            for a in starts
        ]
    )
    return (
        out - out.mean(axis=2, keepdims=True)
        if len(out)
        else np.zeros((0, len(BANDS), BEATS * BEAT_BINS))
    )


def pair_lags(
    profiles: np.ndarray, near: int
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """For window pairs: ``(i, j, lag of j against i in bins, correlation)``. Lags stay within half a beat."""
    nb = BEATS * BEAT_BINS
    norm = np.sqrt((profiles**2).sum(axis=2))
    norm = np.maximum(
        norm, np.percentile(norm, 75, axis=0) * 0.15 + 1e-9
    )  # a near-silent band cannot vote
    weight = np.sqrt(np.array(BAND_WEIGHT) / sum(BAND_WEIGHT))
    spec = np.fft.rfft(profiles / norm[:, :, None], axis=2) * weight[None, :, None]
    half = BEAT_BINS // 2
    lags = np.r_[0 : half + 1, nb - half : nb]
    close = np.r_[0 : near + 1, nb - near : nb]
    out = [[], [], [], []]
    for i in range(len(profiles) - 2):  # neighbours share half their beats: skip
        js = np.arange(i + 2, min(len(profiles), i + 2 + PAIR_REACH))
        cc = np.fft.irfft((np.conj(spec[i])[None] * spec[js]).sum(axis=1), nb, axis=1)
        best = lags[np.argmax(cc[:, lags], axis=1)]
        near_best = close[np.argmax(cc[:, close], axis=1)]
        rows = np.arange(len(js))
        q = np.where(cc[rows, near_best] >= NEAR_KEEP * cc[rows, best], near_best, best)
        y0, y1, y2 = cc[rows, (q - 1) % nb], cc[rows, q], cc[rows, (q + 1) % nb]
        curve = y0 - 2 * y1 + y2
        frac = np.where(
            curve < 0, 0.5 * (y0 - y2) / np.where(curve < 0, curve, -1.0), 0.0
        )
        lag = q + np.clip(frac, -0.5, 0.5)
        out[0].extend([i] * len(js))
        out[1].extend(js)
        out[2].extend(np.where(lag > nb / 2, lag - nb, lag))
        out[3].extend(y1)
    return tuple(np.array(v) for v in out)


def solve_offsets(
    n: int, i: np.ndarray, j: np.ndarray, lag: np.ndarray, corr: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """Least-absolute-error offset per window (bins) from the pair lags, and how well each window is supported."""
    keep = corr > CORR_MIN
    i, j, lag, weight = i[keep], j[keep], lag[keep], corr[keep] - CORR_MIN
    offsets, support = np.zeros(n), np.zeros(n)
    if not len(i):
        return offsets, support
    a = np.zeros((len(i), n))
    a[np.arange(len(i)), j] = 1.0
    a[np.arange(len(i)), i] -= 1.0
    w = weight.copy()
    for _ in range(10):
        offsets = np.linalg.solve(
            a.T @ (w[:, None] * a) + np.eye(n) * 1e-6, a.T @ (w * lag)
        )
        err = np.abs(a @ offsets - lag)
        w = weight / np.maximum(err, 1.0)
    agree = weight * (err < 6)
    np.add.at(support, i, agree)
    np.add.at(support, j, agree)
    return offsets, support


def _slope_per_step(i, j, lag, corr) -> float:
    """Weighted median lag per window step between nearby windows: the tempo error left in the fold."""
    use = (corr > CORR_MIN) & (j - i <= 6)
    if not use.any():
        return 0.0
    v, w = lag[use] / (j - i)[use], (corr[use] - CORR_MIN) * (j - i)[use]
    order = np.argsort(v)
    total = np.cumsum(w[order])
    return float(v[order][np.searchsorted(total, total[-1] / 2)])


def _robust_line(t: np.ndarray, y: np.ndarray, w: np.ndarray) -> np.ndarray:
    a = np.c_[np.ones_like(t), t]
    r = w.copy()
    for _ in range(12):
        coef = np.linalg.lstsq(a * np.sqrt(r)[:, None], y * np.sqrt(r), rcond=None)[0]
        r = w / np.maximum(np.abs(y - a @ coef), 3.0)
    return coef


def fit_step(t: np.ndarray, ms: np.ndarray, w: np.ndarray) -> tuple[np.ndarray, float, int]:
    """One line plus one jump: ``(line, milliseconds, index of the first window after it)``. The jump is zero unless
    it explains the windows far better than a line alone. The window at the seam holds both sides and is left out."""
    line = _robust_line(t, ms, w)
    loss = float(np.sum(w * np.abs(ms - line[0] - line[1] * t)))
    best = (loss * STEP_GAIN, line, 0.0, 0)
    for k in range(3, len(ms) - 2):
        a = np.c_[np.ones_like(t), t, np.arange(len(t)) >= k]
        use = w * (np.arange(len(t)) != k - 1)
        r = use.copy()
        for _ in range(10):
            coef = np.linalg.lstsq(a * np.sqrt(r)[:, None], ms * np.sqrt(r), rcond=None)[0]
            r = use / np.maximum(np.abs(ms - a @ coef), 1.0)
        score = float(np.sum(use * np.abs(ms - a @ coef)))
        if score < best[0] and abs(coef[2]) > STEP_LIMIT_MS:
            best = (score, coef[:2], float(coef[2]), k)
    return best[1], best[2], best[3]


def stray_stretch(env: np.ndarray, bpm: float) -> tuple[float, float] | None:
    """``(start in seconds, beats of the ``bpm`` grid after which the music repeats)`` of the first long stretch whose
    beat clearly does not repeat every 4 (or 8) beats of the grid: another tempo, or not 4/4. None when there is none.
    Comparing windows cannot see this: hits of a tempo in a simple ratio to ``bpm`` fall into the same places again.
    A stretch whose beats meet the grid again after 4 or 8 beats (half, double, 3 to 4, 5 to 4) still looks right.
    Set on synthetic patterns only."""
    beat = 60.0 / bpm * ASR / HOP
    size, near = int(STRAY_BEATS * beat), 2
    soft = np.array([np.convolve(band, np.ones(5) / 5, "same") for band in env])  # 15 ms: one attack is one hump
    lo, hi = int(STRAY_LAGS[0] * beat), int(STRAY_LAGS[1] * beat)
    weight = np.array(BAND_WEIGHT)[:, None]
    starts = range(0, soft.shape[1] - size + 1, int(WIN_STEP * beat))
    kick = np.array([np.sort(soft[0, a : a + size])[-STRAY_BEATS:].mean() for a in starts])  # its attacks
    run: list[tuple[int, float]] = []
    for a, drums in zip(starts, kick > STRAY_KICK * np.median(kick) if len(kick) else kick):
        x = soft[:, a : a + size]
        x = x - x.mean(axis=1, keepdims=True)
        x = x / (np.sqrt((x * x).mean(axis=1, keepdims=True)) + 1e-9)
        spec = np.abs(np.fft.rfft(x, 2 * size, axis=1)) ** 2
        corr = np.fft.irfft((spec * weight).sum(axis=0))[: size // 2]
        corr /= corr[0] * (1.0 - np.arange(len(corr)) / size) + 1e-9
        bar = max(corr[int(k * beat) - near : int(k * beat) + near + 2].max() for k in (BEATS, 2 * BEATS))
        lag = lo + int(np.argmax(corr[lo:hi]))
        found = drums and corr[lag] > STRAY_CORR and bar < STRAY_RATIO * corr[lag]
        if not found or (run and abs(lag / run[0][1] - 1.0) > 0.01):
            run = []
        if found:
            run.append((a, float(lag)))
        if len(run) == STRAY_RUN:
            return run[0][0] * HOP / ASR, run[0][1] / beat
    return None


def timing(mono: np.ndarray, bpm: float | None = None) -> dict:
    """Independent tempo and drift of mono audio at ``ASR``. ``bpm`` only narrows the search to within 2 %."""
    env = onset_envelopes(mono)
    b = comb_bpm(env) if bpm is None else comb_bpm(env, bpm * 0.98, bpm * 1.02)

    def lags_at(tempo):
        profiles = window_profiles(beat_folds(env, tempo))
        near = int(NEAR_S * tempo / 60.0 * BEAT_BINS)
        return (
            (len(profiles), *pair_lags(profiles, near)) if len(profiles) >= 4 else None
        )

    def error(found):  # fraction by which the fold tempo is off
        return _slope_per_step(*found[1:]) / (WIN_STEP * BEAT_BINS)

    found = lags_at(round(b))
    if found is not None and abs(error(found)) < 3e-5:
        b = float(round(b))
    else:
        found = lags_at(b)
        if found is None:
            return dict(bpm=b, frac=0.0, t=np.zeros(0), ms=np.zeros(0))
        if 3e-5 < abs(error(found)) < 0.01:
            b *= 1.0 - error(found)
            found = lags_at(b)
    n = found[0]
    offsets, support = solve_offsets(*found)
    ok = support > SUPPORT_MIN
    t = (np.arange(n) * WIN_STEP + WIN_BEATS / 2) * 60.0 / b
    if ok.sum() < 4:
        return dict(bpm=b, frac=float(ok.mean()), t=t[ok], ms=np.zeros(int(ok.sum())))
    beat_ms = 60000.0 / b
    ms = offsets[ok] * beat_ms / BEAT_BINS
    ms = np.unwrap(ms, period=beat_ms)  # whole beats are the same phase
    coef, jump, k = fit_step(t[ok], ms, np.minimum(support[ok], 3.0))
    rest = ms - coef[0] - coef[1] * t[ok] - np.where(np.arange(len(ms)) >= k, jump, 0.0)
    return dict(bpm=b * (1.0 - coef[1] / 1000.0), frac=float(ok.mean()), t=t[ok], ms=rest, jump=jump, step=k,
                stray=stray_stretch(env, b))


def check_tempo(mono: np.ndarray, bpm: float | None) -> tuple[Check, float]:
    """``one_tempo`` and the measured BPM."""
    r = timing(mono, bpm)
    found, t, ms = r["bpm"], r["t"], r["ms"]
    share = f"{100 * r['frac']:.0f} % of the file judged"

    def check(passed, value, limit, why, at=None, judged=True):
        bar = None if at is None else int(at * found / 240.0) + 1
        return Check("one_tempo", passed, value, limit, why, at, bar, judged), found

    if r["frac"] < JUDGED_MIN or len(ms) < 4:
        return check(
            False,
            None,
            DRIFT_LIMIT_MS,
            f"Tempo could not be verified: too little steady beat ({share}).", judged=False,
        )
    smooth = np.array(
        [np.median(ms[max(0, k - 1) : k + 2]) for k in range(len(ms))]
    )  # one odd window is a fill
    worst = int(np.argmax(np.abs(smooth)))
    drift, at = float(smooth[worst]), float(t[worst])
    jump, k = r["jump"], r["step"]
    if jump:
        where = float(t[k])
        return check(
            False,
            abs(jump),
            STEP_LIMIT_MS,
            f"The beat jumps {abs(jump):.0f} ms {'later' if jump > 0 else 'earlier'} around bar "
            f"{int(where * found / 240) + 1} ({_clock(where)}); {share}.",
            where,
        )
    if abs(drift) > DRIFT_LIMIT_MS:
        return check(
            False,
            abs(drift),
            DRIFT_LIMIT_MS,
            f"The beat slips {abs(drift):.0f} ms {'late' if drift > 0 else 'early'} by bar "
            f"{int(at * found / 240) + 1} ({_clock(at)}); {share}.",
            at,
        )
    if r["stray"]:
        where, beats = r["stray"]
        return check(
            False,
            None,
            None,
            f"From about bar {int(where * found / 240) + 1} ({_clock(where)}) the beat repeats every {beats:.1f} beats of "
            f"the {found:.0f} BPM grid, not every 4: another tempo, or not 4/4.",
            where,
        )
    if abs(found - round(found)) > BPM_TOL or (
        bpm is not None and abs(found - bpm) > BPM_TOL
    ):
        want = round(found) if bpm is None else bpm
        return check(
            False,
            abs(found - want),
            BPM_TOL,
            f"The tempo is {found:.3f} BPM, not {want:g}; {share}.",
        )
    return check(
        True,
        abs(drift),
        DRIFT_LIMIT_MS,
        f"One tempo, {round(found)} BPM, never more than {abs(drift):.0f} ms off the grid; {share}.",
        at,
    )


# ---------------------------------------------------------------- the intro and the switch


def _clock(seconds: float) -> str:
    return f"{int(seconds // 60)}:{int(seconds % 60):02d}"


def _db(power) -> np.ndarray:
    return 10.0 * np.log10(np.asarray(power) + 1e-12)


def band_rise(x: np.ndarray, lo: float, hi: float, hop: int = HOP) -> np.ndarray:
    """Rise of the band's level per ``hop``, not compressed: a quiet bass note stays small beside a kick."""
    y = sosfilt(butter(4, [lo, hi], "bandpass", fs=ASR, output="sos"), x)
    c = np.concatenate(([0.0], np.cumsum(y * y)))
    e = np.sqrt(np.maximum(c[ENV_WIN:] - c[:-ENV_WIN], 0.0)[::hop] / ENV_WIN)
    return np.maximum(0.0, np.diff(e, prepend=0.0))


def starts_three_three_two(folds: np.ndarray) -> bool:
    """One band's rises (``beat_folds``: beats x ``BEAT_BINS``) play 3-3-2 over every two beats, counted from the
    start: its hits off the beat belong to the pattern. Started half a beat late the same pattern is on other steps."""
    pairs = len(folds) // 2
    if not pairs:
        return False
    two = np.median(folds[: pairs * 2].reshape(pairs, -1), axis=0)
    step = BEAT_BINS // 4
    steps = np.array([np.roll(two, step // 2 - k * step)[:step].max() for k in range(8)])
    rest = np.delete(steps, TRESILLO).max()
    return bool(steps[list(TRESILLO)].min() > 0 and rest <= TRESILLO_CLEAR * steps[list(TRESILLO)].min())


def bass_on_one(mono: np.ndarray, bpm: float) -> tuple[float, float]:
    """``(for, against)`` the file's start being on a beat, from where the bass notes (50 to 260 Hz) change over whole bars
    of the file: beat 1 over the strongest place between two beats, and that place over the strongest beat. ``(0, 0)`` when
    the file is too short. It places the beat, not the bar: many basses change as much on beat 3."""
    step = 30.0 / bpm * ASR
    count = min(int(len(mono) / step) - 1, BASS_ONE_BARS[1] * 8)
    if count < BASS_ONE_BARS[0] * 8:
        return 0.0, 0.0
    size, nfft = int(2 * step), 16384
    freq = np.fft.rfftfreq(nfft, 1 / ASR)
    band = (freq > 50) & (freq < 260)
    pitch = np.round(12 * np.log2(freq[band] / 440.0)).astype(int) % 12
    notes = np.array([np.bincount(pitch, np.abs(np.fft.rfft(mono[a:a + size] * np.hanning(size), nfft))[band], 12)
                      for a in (np.arange(count) * step).astype(int)])
    notes /= np.linalg.norm(notes, axis=1, keepdims=True) + 1e-9
    change = np.concatenate((np.zeros(2), 1.0 - (notes[2:] * notes[:-2]).sum(axis=1)))
    place = np.array([change[j + 8::8].mean() for j in range(8)])                   # by eighth note, the first bar left out
    on, off = place[::2].max(), place[1::2].max()
    return float(place[0] / max(off, 1e-3)), float(off / max(on, 1e-3))


def tops_count_the_beats(low: np.ndarray, high: np.ndarray) -> bool:
    """The top end (hats) hits on every beat and hardly between, while the low hits between the beats come at every
    other beat only: a syncopated low drum over a counted beat, not a kick half a beat off (that one hits at each).

    ``low``, ``high``: the first beats of the file, ``(beats, BEAT_BINS)``. Measured on 50 songs: true for 3 as they
    are, for none of them moved half a beat. Limit: a file half a beat off whose hats play only between the beats
    and whose kick skips every other beat reads the same."""
    step = BEAT_BINS // 4

    def between_and_on(folds):
        """The hits of the average bar: on its four beats, and half a beat after each."""
        n = len(folds) // 4 * 4
        bar = np.roll(folds[:n].reshape(-1, 4, BEAT_BINS).mean(axis=0).ravel(), step // 4)
        hits = np.array([bar[at:at + step // 2 + 1].max() for at in range(0, len(bar), step)])
        return hits[::4], hits[2::4]

    if len(low) < 4:
        return False
    on, between = between_and_on(high)
    top = max(on.max(), between.max())
    _, late = between_and_on(low)
    pairs = sorted((late[::2].max(), late[1::2].max()))
    return bool(top > 0 and on.min() >= TOPS_ON * top and between.max() <= TOPS_BETWEEN * top
                and pairs[0] <= START_ONE_SIDE * pairs[1])


def check_start(mono: np.ndarray, bpm: float, *, bass: bool = True) -> Check:
    """Sound within ``START_LIMIT_MS`` of the file's start, and beat 1 there rather than half a beat away.

    The beat is placed by the low drum first: the low band's rises of the first 32 beats, folded to one beat, on the
    start and half a beat later. One side clearly stronger (``START_ONE_SIDE``) decides, unless the backbeat (the mid
    hits that differ between odd and even beats: clap, snare) and the mid band as a whole both say the opposite. Low hits on both sides (a kick and an
    off-beat bass) are settled by the backbeat only, and
    not at all when a fill leaves the mid band in doubt (``BACKBEAT_CLEAR``) and the top band says the opposite. Otherwise the check is not judged.
    The bass notes of the whole file (``bass_on_one``) confirm what the drums deny or leave open, or deny it; ``bass=False`` asks the drums alone.
    A drum (low or mid band) that plays 3-3-2 from the start is on it, whatever its hits between the beats (``starts_three_three_two``); so is a
    file whose hats count the beats under a low drum that hits after every other one (``tops_count_the_beats``).

    Limits: set on synthetic patterns. A bass about three times louder than the kick is taken for the kick, and
    without a clap or snare nothing corrects that. A file half a beat off with a clap on the off-beat and nothing
    else cannot be told from a good one."""
    head = mono[: int(8 * 60 / bpm * ASR)]
    loud = np.flatnonzero(
        np.abs(head) > 0.1 * (np.percentile(np.abs(head), 99.5) + 1e-9)
    )
    first = 1000.0 * loud[0] / ASR if len(loud) else 1e9

    def verdict(passed, value, why, judged=True):
        return Check("beat_one", passed, value, START_LIMIT_MS, why, 0.0, 1, judged)

    if first > START_LIMIT_MS:
        return verdict(False, first, f"The file starts with {first:.0f} ms of near silence before beat 1.")
    cut = mono[: int(32 * 60 / bpm * ASR) + ENV_WIN]
    reach = int(START_BEAT_MS / 1000 * bpm / 60 * BEAT_BINS)
    half = BEAT_BINS // 2

    def near(profile, at):
        return float(profile[np.arange(at - reach, at + reach + 1) % BEAT_BINS].max())

    def backbeat(folds):
        """The side of the beat the hits that differ between odd and even beats fall on, and how clearly (0 to 1)."""
        pairs = len(folds) // 2 * 2                                     # medians: no lone sounds
        apart = np.abs(np.median(folds[:pairs:2], axis=0) - np.median(folds[1:pairs:2], axis=0))
        on, off = near(apart, 0), near(apart, half)
        if apart.max() <= BACKBEAT_MIN * folds.mean(axis=0).max() or max(on, off) < apart.max() * 0.999:
            return None, 0.0
        return ("on" if on >= off else "half"), 1.0 - min(on, off) / max(on, off)

    low, mid, high = (beat_folds(band_rise(cut, *band)[None], bpm)[0] for band in BANDS)
    profile = low.mean(axis=0)
    on, off = near(profile, 0), near(profile, half)
    drum = None
    if max(on, off) >= START_DRUM * profile.max() > 0:
        if min(on, off) < START_ONE_SIDE * max(on, off):
            drum = "on" if on > off else "half"
        else:
            drum = "both"
    back, clear = backbeat(mid)
    if back and clear < BACKBEAT_CLEAR:     # a drum fill between the beats is about as loud as the clap
        above, clear = backbeat(high)
        if clear >= BACKBEAT_CLEAR and above != back:
            back = None                     # the top end clearly says the other side: not told, rather than guessed
    mids = mid.mean(axis=0)
    mid_side = "on" if near(mids, 0) > near(mids, half) else "half"
    late = int(np.argmax(profile)) / BEAT_BINS * 60000 / bpm
    good = verdict(True, first, f"Beat 1 is at the start of the file ({first:.0f} ms).")

    backs, denies = (v >= BASS_ON_ONE for v in (bass_on_one(mono, bpm) if bass else (0.0, 0.0)))

    def bad():
        if backs:
            return good
        ms = 30000 / bpm if drum in ("half", "both") or denies else late
        return verdict(False, ms, f"The beat does not fall on the file's start: the drum hits come {ms:.0f} ms into "
                       "each beat.")

    def unknown(why):
        if backs:
            return good
        return verdict(False, None, f"Where beat 1 is cannot be told: {why}.", judged=False)

    if denies:
        return bad()
    if starts_three_three_two(low) or starts_three_three_two(mid) or tops_count_the_beats(low, high):
        return good
    if drum == "on":
        if back == mid_side == "half":
            return unknown("the low drum is on the start but the clap or snare is half a beat off")
        return good
    if drum == "half":
        if back == mid_side == "on":
            return unknown("the clap or snare is on the start but the low drum is half a beat off")
        return bad()
    if drum == "both":
        if back is None:
            return unknown("there are low hits both on the start and half a beat later, and no clap or snare decides")
        return good if back == "on" else bad()
    env = onset_envelopes(cut)
    env[:, 0] += [np.percentile(band, 99) for band in env]      # the file's first attack has nothing before it
    whole = (beat_folds(env, bpm).mean(axis=1) * np.array(BAND_WEIGHT)[:, None]).sum(axis=0)
    if near(whole, 0) < 0.5 * whole.max() and back != "on":
        late = int(np.argmax(whole)) / BEAT_BINS * 60000 / bpm
        return bad()
    return unknown("no low drum hit sits on the start or half a beat later")


def beat_features(mono: np.ndarray, bpm: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Per beat from frame 0: unit chroma ``(beats, 12)``, and the low and high level of the beat's first 120 ms."""
    beat = 60.0 / bpm * ASR
    n, size, head, nfft = int(len(mono) / beat), int(beat), int(0.12 * ASR), 16384
    freq = np.fft.rfftfreq(nfft, 1 / ASR)
    tonal = (freq > CHORD_LO_HI[0]) & (freq < CHORD_LO_HI[1])
    pitch = np.round(12 * np.log2(freq[tonal] / 440.0)).astype(int) % 12
    chroma, low, high = np.zeros((n, 12)), np.zeros(n), np.zeros(n)
    for k in range(n):
        a = int(round(k * beat))
        frame = mono[a:a + size]
        spec = np.abs(np.fft.rfft(frame * np.hanning(len(frame)), nfft))
        chroma[k] = np.bincount(pitch, spec[tonal], 12)
        hit = np.abs(np.fft.rfft(frame[:head], nfft)) ** 2
        low[k] = np.sqrt(hit[(freq > 35) & (freq < 120)].sum())
        high[k] = np.sqrt(hit[freq > 1500].sum())
    return chroma / (np.linalg.norm(chroma, axis=1, keepdims=True) + 1e-9), low, high


def chord_votes(chroma: np.ndarray, start: int = 0) -> np.ndarray:
    """Share of the harmony's change (two beats before against two after) on each beat of the bar, from ``start``."""
    votes = np.zeros(BEATS)
    for k in range(max(2, start), len(chroma) - 2):
        before, after = chroma[k - 2:k].sum(axis=0), chroma[k:k + 2].sum(axis=0)
        votes[k % BEATS] += 1 - before @ after / (np.linalg.norm(before) * np.linalg.norm(after) + 1e-9)
    return votes / (votes.sum() + 1e-9)


def chords_move(chroma: np.ndarray, start: int) -> bool:
    """False when the harmony from beat ``start`` stands still, so ``chord_votes`` would only share out the small colour
    changes the drums make on every bar. A chord loop of one bar moves inside the bar, a longer one between bars."""
    pairs = chroma[start:-1] + chroma[start + 1:]
    pairs = pairs / (np.linalg.norm(pairs, axis=1, keepdims=True) + 1e-9)

    def change(lag):                                               # per beat, how unlike the music ``lag`` beats on
        return 1 - (pairs[:-lag] * pairs[lag:]).sum(axis=1)

    inside = change(2)
    between = max(change(lag).mean() for lag in (BEATS, 2 * BEATS))
    return bool(between > STILL_BAR or max(inside[k::BEATS].mean() for k in range(BEATS)) > STILL_BEAT)


def switch_offset(chroma: np.ndarray, low: np.ndarray, high: np.ndarray, start: int) -> int:
    """Beats after the grid's beat 1 at which the song after ``start`` really counts "1"; 0 when nothing says so.
    Chord changes must clearly favour that beat. For an odd offset the drums must agree: the kick on that beat and
    the third after it, or the snare on the two between. Drums cannot tell an offset of two from none."""
    votes = chord_votes(chroma, start + 2)
    best = int(np.argmax(votes))
    if best == 0 or votes[best] - votes[0] < CHORD_MARGIN:
        return 0
    if best % 2:
        def odd_lean(level):
            v = np.array([level[start:][(np.arange(start, len(level)) % BEATS) == k].mean() for k in range(BEATS)])
            return (v[1] + v[3] - v[0] - v[2]) / (v.sum() + 1e-9)

        if not (odd_lean(low) > DRUM_LEAN or odd_lean(high) < -DRUM_LEAN):
            return 0
    return best


def check_switch(mono: np.ndarray, bpm: float, intro_bars: int) -> Check:
    """The song after the switch counts its bars where the intro does, read from chord changes and drum placement.

    Calibrated on 40 reference intros (margin chosen on the odd numbers): no false alarm on the 40. It is a partial
    net. With the song part moved against the intro it caught 20 of 40 moved by one beat, 12 by two and 14 by three:
    songs whose harmony changes every half bar, or hardly at all, pass unnoticed."""
    chroma, low, high = beat_features(mono, bpm)
    start = intro_bars * BEATS
    at = intro_bars * 240.0 / bpm
    bar = intro_bars + 1
    if len(chroma) < start + 4 * BEATS:
        return Check("switch_on_bar", False, None, 0.0, "The song after the switch is too short to judge its bar lines.",
                     at, bar, judged=False)
    if not chords_move(chroma, start):
        return Check("switch_on_bar", False, None, 0.0, "The harmony after the switch never changes, so its bar lines "
                     "cannot be read from it.", at, bar, judged=False)
    off = switch_offset(chroma, low, high, start)
    if off:
        return Check("switch_on_bar", False, float(off), 0.0,
                     f"The song's chords change on beat {off + 1}, not beat 1, after the switch at bar {bar} "
                     f"({_clock(at)}): the switch is off the bar.", at, bar)
    return Check("switch_on_bar", True, 0.0, 0.0,
                 f"Nothing says the switch at bar {bar} ({_clock(at)}) is off the bar line.", at, bar)


def switch_step(mono: np.ndarray, bpm: float, intro_bars: int) -> tuple[float | None, str]:
    """``(ms, why not)``: how much later the hits come after the switch than before it (minus: earlier), against the grid.

    Per band, the level rises of the ``SWITCH_BARS`` bars before and after are folded to one beat of the grid and laid
    over each other. The low band decides when both sides have the same shape there; otherwise the other bands must
    agree. Limits: steps up to ``SWITCH_REACH_MS`` only; a part whose hits have another shape after the switch (no
    drums, another attack) is not judged; a step that both sides share against the grid is not a step."""
    beat = 60.0 / bpm * ASR
    switch, count = intro_bars * BEATS, SWITCH_BARS * BEATS
    before = min(count, switch)
    after = min(count, int((len(mono) - switch * beat) / beat) - 1)
    if before < BEATS or after < BEATS:
        return None, "too little music on one side of it"
    cut = mono[: int((switch + after + 1) * beat) + ENV_WIN]
    size, reach = int(beat / FINE_HOP), int(SWITCH_REACH_MS / 1000 * ASR / FINE_HOP) + 1
    found = []
    for lo, hi in BANDS:
        rise = band_rise(cut, lo, hi, FINE_HOP)
        steps = np.arange(len(rise))

        def fold(first, number):
            pos = (np.arange(first, first + number)[:, None] * beat - ENV_WIN / 2) / FINE_HOP + np.arange(size)
            v = np.interp(pos - size // 4, steps, rise).mean(axis=0)  # from a quarter beat early: hits stay whole
            return v - v.mean()

        a, b = fold(switch - before, before), fold(switch, after)
        norm = np.sqrt((a @ a) * (b @ b))
        if norm <= 1e-12:
            found.append(None)
            continue
        corr = np.array([np.roll(b, -k) @ a for k in range(-reach, reach + 1)]) / norm
        k = int(np.argmax(corr))
        if corr[k] < SWITCH_CORR or k in (0, 2 * reach):
            found.append(None)
            continue
        y0, y1, y2 = corr[k - 1 : k + 2]
        curve = y0 - 2 * y1 + y2
        frac = 0.5 * (y0 - y2) / curve if curve < 0 else 0.0
        found.append((k - reach + frac) * FINE_HOP / ASR * 1000.0)
    usable = [v for v in found if v is not None]
    if not usable:
        return None, "the hits before and after it do not have the same shape"
    if found[0] is None and max(usable) - min(usable) > SWITCH_LIMIT_MS:
        return None, "without the low drum the other bands disagree"
    return float(found[0] if found[0] is not None else np.median(usable)), ""


def check_switch_timing(mono: np.ndarray, bpm: float, intro_bars: int) -> Check:
    """The hits after the switch sit where the intro's did: no step over ``SWITCH_LIMIT_MS`` (``switch_step``)."""
    at = intro_bars * 240.0 / bpm

    def result(passed, value, why, judged=True):
        return Check("switch_timing", passed, value, SWITCH_LIMIT_MS, why, at, intro_bars + 1, judged)

    step, why = switch_step(mono, bpm, intro_bars)
    if step is None:                              # no shape to compare: are both sides on one grid?
        from . import switch_place                # deferred: it takes its limit from here
        second = switch_place.read(mono, ASR, bpm, intro_bars)
        if second.passed is None:
            return result(False, None, f"The timing at the switch is not judged: {why}; against one grid, {second.why}.", judged=False)
        return result(second.passed, abs(second.value), f"The hits cannot be compared by their shape ({why}); against one grid, {second.why}.")
    late = "late" if step > 0 else "early"
    text = f"After the switch at bar {intro_bars + 1} ({_clock(at)}) the hits come {abs(step):.0f} ms {late}."
    if abs(step) <= SWITCH_LIMIT_MS:
        return result(True, abs(step), f"The hits keep their place over the switch (within {abs(step):.1f} ms).")
    return result(False, abs(step), text)


def half_sample(x: np.ndarray) -> np.ndarray:
    """``x`` moved half a sample later (circular: only the edges of a long piece are touched)."""
    turn = np.exp(-1j * np.pi * np.fft.rfftfreq(len(x)))
    return np.fft.irfft(np.fft.rfft(x) * turn, len(x))


def source_places(source: np.ndarray, seg: np.ndarray) -> list[int]:
    """Where ``seg`` is found in ``source`` at any gain: the starts of every place about as good as the best one
    (``SOURCE_SAME``) and at least ``SOURCE_MATCH``, in order. Empty when it is nowhere. Both were brought down to
    ``ASR`` from places that may lie half a sample apart, so ``seg`` is also tried moved by half a sample."""
    if len(source) < len(seg) or not np.any(seg):
        return []
    power = np.concatenate(([0.0], np.cumsum(source * source)))
    energy = np.maximum(power[len(seg):] - power[:-len(seg)], 1e-9)

    def fits(part):
        return fftconvolve(source, part[::-1], mode="valid") / np.sqrt(energy * float(part @ part))

    fit = fits(seg)
    if float(fit.max()) < 1.0 - SOURCE_SAME:
        fit = max(fit, fits(half_sample(seg)), key=np.max)
    best = float(fit.max())
    if best < SOURCE_MATCH:
        return []
    good = np.flatnonzero(fit >= max(SOURCE_MATCH, best - SOURCE_SAME))
    groups = np.split(good, np.flatnonzero(np.diff(good) > ASR // 10) + 1)
    return [int(g[np.argmax(fit[g])]) for g in groups]


def check_intro_end(mono: np.ndarray, bpm: float, intro_bars: int, source: np.ndarray | None = None) -> Check:
    """The intro does not end louder than the song starts: the median of its last ``END_BARS`` bars against the median
    of the first ``END_BARS`` full bars after the switch (a bar ``-GAP_DB`` under the loudest of the first eight is a
    drop, not a full bar), at most ``END_STEP_DB``. A larger step passes only when ``source`` makes it at the same
    place (mono at ``ASR``). Limits: medians of bar levels, so one breaking-down bar moves neither side."""
    bar = 240.0 / bpm * ASR
    at = intro_bars * 240.0 / bpm

    def result(passed, value, limit, why, judged=True):
        return Check("intro_end", passed, value, limit, why, at, intro_bars + 1, judged)

    def step(y, switch):
        y = sosfilt(butter(2, 30, "highpass", fs=ASR, output="sos"), y)

        def level(k):
            part = y[max(int(switch + k * bar), 0) : max(int(switch + (k + 1) * bar), 0)]
            return float(_db(np.mean(part**2))) if len(part) > 0.9 * bar else None

        end = [v for k in range(-min(END_BARS, intro_bars), 0) if (v := level(k)) is not None]
        start = [v for k in range(8) if (v := level(k)) is not None]
        full = [v for v in start if v >= max(start) + GAP_DB][:END_BARS]
        return float(np.median(end) - np.median(full)) if end and full else None

    switch = intro_bars * bar
    value = step(mono, switch)
    if value is None:
        return result(False, None, END_STEP_DB, "The level into the song is not judged: no full bar after the switch.",
                      judged=False)
    text = f"The intro ends {abs(value):.1f} dB {'over' if value > 0 else 'under'} the first full bars of the song"
    if value <= END_STEP_DB:
        return result(True, value, END_STEP_DB, text + ".")
    if source is None:
        return result(False, value, END_STEP_DB, text + ". No source was given to show the song does the same.")
    places = source_places(source, mono[int(switch) : int(switch + END_BARS * bar)])
    if not places:
        return result(False, value, END_STEP_DB, text + "; the entry was not found in the source, so whether the song "
                      "does the same is not judged.", judged=False)
    own = step(source, places[0])
    limit = max(END_STEP_DB, END_STEP_DB if own is None else own + END_STEP_SLACK_DB)
    said = "has nothing before it" if own is None else f"steps {own:+.1f} dB there"
    return result(value <= limit, value, limit, f"{text}; the song itself {said}.")


def _first_full_db(body: np.ndarray, switch: int, bar: float) -> float | None:
    """The level of the first full bars from frame ``switch``, read as ``check_intro_end`` reads it."""
    parts = (body[int(switch + k * bar):int(switch + (k + 1) * bar)] for k in range(8))
    found = [float(_db(np.mean(p**2))) for p in parts if len(p) > 0.9 * bar]
    full = [v for v in found if v >= max(found) + GAP_DB][:END_BARS] if found else []
    return float(np.median(full)) if full else None


def _rises_itself(mono: np.ndarray, body: np.ndarray, source: np.ndarray, switch: int, bar: float, top: int, size: int) -> tuple[float, int] | None:
    """``(dB, k)`` when the untouched ``source`` too goes from its first full bars after the entry up to its fullest
    ``size`` bars (from bar ``top`` after the entry): the song's own rise, which begins ``k`` bars after the entry."""
    places = source_places(source, mono[switch:int(switch + END_BARS * bar)])   # unfiltered, as the source is
    if not places:
        return None

    def rise(y, at):
        first = _first_full_db(y, at, bar)
        fullest = y[int(at + top * bar):int(at + (top + size) * bar)]
        return None if first is None or len(fullest) < 0.9 * size * bar else (float(_db(np.mean(fullest**2))) - first, first)

    ours = rise(body, switch)
    if ours is None or ours[0] <= 0:
        return None
    theirs_y = sosfilt(butter(2, 30, "highpass", fs=ASR, output="sos"), source)
    same = [v for at in places if (v := rise(theirs_y, at)) is not None and v[0] >= ours[0] - END_STEP_SLACK_DB]
    if not same:                        # a looped opening is found more than once: one place must rise as the file does
        return None
    theirs = same[0]
    for k in range(top + size):
        part = body[int(switch + k * bar):int(switch + (k + 1) * bar)]
        if float(_db(np.mean(part**2))) >= ours[1] + ours[0] / 2:
            return theirs[0], k
    return None


def check_level(mono: np.ndarray, bpm: float, intro_bars: int, source: np.ndarray | None = None) -> list[Check]:
    """Intro level (whole and bass) against the song's fullest 8 bars and the 8 bars after the switch, and steadiness
    of bars 1 to 6. An intro level with the bars it runs into passes (down to ``FULL_FLOOR_DB`` under the fullest part).
    Otherwise, only when the song enters too quietly to match both, the fullest part decides: at most ``FULL_UNDER_DB``
    under it. Over the fullest part by more than ``AFTER_RANGE_DB`` never passes. The bass is compared with the bars it
    runs into; where the verse itself drops the song's bass, an intro at the fullest part's bass is right too.
    A step that is in the untouched ``source`` (mono at ``ASR``) is not ours: an intro too far under the fullest part
    passes when it is within ``FULL_UNDER_DB`` of the first full bars it runs into and the song rises later itself."""
    bar = 240.0 / bpm * ASR
    body = sosfilt(butter(2, 30, "highpass", fs=ASR, output="sos"), mono)
    low = sosfilt(butter(4, 120, "lowpass", fs=ASR, output="sos"), body)
    switch_s = intro_bars * 240.0 / bpm
    last = min(intro_bars + FULL_SEARCH_BARS, int((len(mono) + ASR // 100) / bar))
    if last - intro_bars < 1:
        return [Check("intro_level", False, None, None, "There is no song after the intro to compare with.", judged=False)]

    def bar_powers(y):
        return np.array([np.mean(y[int(k * bar):int((k + 1) * bar)] ** 2) for k in range(intro_bars, last)])

    size = min(AFTER_BARS, last - intro_bars)
    whole, bass = bar_powers(body), bar_powers(low)
    means = np.convolve(whole, np.ones(size) / size, "valid")
    top = int(np.argmax(means))
    end = max(int(bar), int(round((intro_bars - 1) * bar)))       # the last intro bar may break down
    where = f"the fullest {size} bars (from bar {intro_bars + top + 1}, {_clock((intro_bars + top) * 240 / bpm)})"

    def against(y, powers):
        own = float(_db(np.mean(y[:end] ** 2)))
        return own - float(_db(powers[top:top + size].mean())), own - float(_db(powers[:size].mean()))

    def side(diff):
        return f"{abs(diff):.1f} dB {'under' if diff < 0 else 'over'}"

    full, after = against(body, whole)
    quiet_entry = after - full > FULL_UNDER_DB + AFTER_RANGE_DB     # no level can satisfy both rules
    runs_on = abs(after) <= AFTER_RANGE_DB                         # level with what it runs into
    floor = FULL_FLOOR_DB if runs_on else FULL_UNDER_DB
    full_ok = -floor <= full <= AFTER_RANGE_DB                     # over the fullest part is never right
    after_ok = quiet_entry or runs_on
    text = f"The intro is {side(full)} {where} and {side(after)} the {size} bars after the switch."
    if quiet_entry and not runs_on:
        text += " The song enters too quietly to match both, so only the fullest part counts."
    value, limit = ((full, -floor if full < 0 else AFTER_RANGE_DB) if not full_ok or after_ok
                    else (after, float(np.sign(after)) * AFTER_RANGE_DB))
    passed = bool(full_ok and after_ok)
    if not passed and source is not None and value is not None and value < 0:
        switch = int(intro_bars * bar)
        first = _first_full_db(body, switch, bar)
        if first is not None and float(_db(np.mean(body[:end] ** 2))) - first >= -FULL_UNDER_DB:
            own = _rises_itself(mono, body, source, switch, bar, top, size)
            if own is not None:
                passed = True
                text += f" It runs into the bars after the entry at their level; the song itself rises by {own[0]:.0f} dB at bar {intro_bars + own[1] + 1}."
    out = [Check("intro_level", passed, value, limit, text, switch_s, intro_bars + 1)]
    bass_full, bass_after = against(low, bass)
    thin_verse = bass_after - bass_full > BASS_RANGE_DB and abs(bass_after) > BASS_RANGE_DB
    bass_diff, name = ((bass_full, where) if thin_verse or (quiet_entry and not runs_on)
                       else (bass_after, f"the {size} bars after the switch"))
    out.append(Check("intro_bass", bool(abs(bass_diff) <= BASS_RANGE_DB), bass_diff,
                     float(np.sign(bass_diff)) * BASS_RANGE_DB, f"The intro's bass is {side(bass_diff)} {name}.",
                     switch_s, intro_bars + 1))
    count = min(6, max(1, intro_bars - 1))
    levels = _db(
        [np.mean(body[int(k * bar) : int((k + 1) * bar)] ** 2) for k in range(count)]
    )
    dev = levels - np.median(levels)
    k = int(np.argmax(np.abs(dev)))
    out.append(
        Check(
            "intro_steady",
            bool(abs(dev[k]) <= STEADY_LIMIT_DB),
            float(abs(dev[k])),
            STEADY_LIMIT_DB,
            f"Bar {k + 1} ({_clock(k * 240 / bpm)}) is {abs(dev[k]):.1f} dB "
            f"{'under' if dev[k] < 0 else 'over'} the other intro bars.",
            k * 240 / bpm,
            k + 1,
        )
    )
    return out


def check_gaps(mono: np.ndarray, bpm: float, intro_bars: int, source: np.ndarray | None = None) -> Check:
    """No hole and no muted beat in the intro. The last bar may stop. A silence the untouched song (``source``, mono at ``ASR``, at the file's tempo) has at the same place is its own
    rest and no fault: the sound beside it must be found there and the source be as quiet (``_rests_there``). A beat laid under that sound hides it, and the silence then counts as ours."""
    beat = 60.0 / bpm * ASR
    n = (intro_bars - 1) * BEATS
    end = int(round(n * beat))
    x = mono[:end]

    def fail(value, limit, seconds, text):
        k = int(seconds * bpm / 60 + 0.02)
        return Check(
            "intro_gaps",
            False,
            value,
            limit,
            f"{text} at bar {k // BEATS + 1}, beat {k % BEATS + 1} ({_clock(seconds)}).",
            seconds,
            k // BEATS + 1,
        )

    whole = float(_db(np.mean(x**2)))
    frame = ASR // 100
    fine = (
        _db((x[: len(x) // frame * frame].reshape(-1, frame) ** 2).mean(axis=1)) - whole
    )
    begun = np.maximum.accumulate(fine >= HOLE_DB)                 # silence before the first sound is beat_one's
    edges, rests = np.flatnonzero(np.diff(np.r_[False, (fine < HOLE_DB) & begun, False].astype(int))), []
    for first, last in zip(edges[::2], edges[1::2]):
        if (last - first) * 10 < HOLE_MS:
            continue
        if source is None or not _rests_there(mono, source, int(first) * frame, int(last) * frame, whole):
            return fail(float(HOLE_MS), HOLE_MS, first * frame / ASR, "The sound cuts out")
        rests.append(int(first) * frame / ASR)
    env = onset_envelopes(mono[: end + ENV_WIN])
    total = (env * np.array(BAND_WEIGHT)[:, None]).sum(axis=0)
    cuts = [int(round(k * beat / HOP)) for k in range(n + 1)]
    energy = _db(
        [
            np.mean(x[int(round(k * beat)) : int(round((k + 1) * beat))] ** 2)
            for k in range(n)
        ]
    )
    hits = np.array(
        [
            total[max(0, a - 8) : max(1, b - 8)].sum()
            for a, b in zip(cuts[:-1], cuts[1:])
        ]
    )
    for k in range(n):                                             # beside the same beat of the other bars
        under = energy[k] - np.median(energy[k % BEATS::BEATS])
        if under < GAP_DB:
            return fail(float(under), GAP_DB, k * beat / ASR, "A beat drops out")
    for k in range(1, n):  # the file's first beat has no attack to measure
        same = hits[(np.arange(n) % BEATS == k % BEATS) & (np.arange(n) != 0)]
        quieter = energy[k] - np.median(energy[k % BEATS :: BEATS])
        if len(same) > 2 and hits[k] < DROP_RATIO * np.median(same) and quieter < -3.0:
            return fail(
                float(hits[k] / (np.median(same) + 1e-9)),
                DROP_RATIO,
                k * beat / ASR,
                "The drums miss a beat",
            )
    return Check(
        "intro_gaps",
        True,
        None,
        None,
        f"No gap or missed beat in bars 1 to {intro_bars - 1}."
        + (f" The song's own rest at {', '.join(f'bar {int(t * bpm / 240 + 0.02) + 1} ({_clock(t)})' for t in rests[:4])}: the untouched song is as silent there." if rests else ""),
    )


def _as_quiet(mono: np.ndarray, there: np.ndarray, gain: float, a: int, b: int, ref: float) -> bool:
    """Is the source, brought to the file's level, as quiet ``there`` as the file is from ``a`` to ``b``?"""
    level = float(_db(np.mean((gain * there) ** 2)))
    return level <= max(float(_db(np.mean(mono[a:b] ** 2))) + 6.0, ref + HOLE_DB + 10.0)


def _rests_there(mono: np.ndarray, source: np.ndarray, a: int, b: int, ref: float) -> bool:
    """Does the untouched song rest where the file does from ``a`` to ``b``? The sound beside the hole is looked for in the source; a sound that is not found excuses nothing."""
    lead = int(SOURCE_LEAD_S * ASR)
    for near, offset in ((mono[max(a - lead, 0) : a], min(lead, a)), (mono[b : b + lead], -(b - a))):
        if len(near) < ASR // 2 or float(_db(np.mean(near**2))) < ref + HOLE_DB:
            continue
        places = source_places(source, near)
        for at in places:
            there = source[max(at + offset, 0) : max(at + offset + (b - a), 0)]
            if not len(there):
                continue
            under = source[at : at + len(near)]
            gain = float(np.sqrt(np.mean(near**2) / (np.mean(under**2) + 1e-12)))
            if _as_quiet(mono, there, gain, a, b, ref):
                return True
        if places:
            return False
    return False


def songs_gain(mono: np.ndarray, source: np.ndarray, at: tuple[int, int]) -> float | None:
    """The gain at which ``source`` plays in ``mono`` from the frames ``at`` (in each) on, over all of it: a beat laid under
    some bars hardly moves it. None when what plays there is not the source (``MAP_FIT``)."""
    a, b = mono[at[0]:], source[at[1]:]
    size = min(len(a), len(b))
    a, b = a[:size], b[:size]
    power = float(b @ b)
    if size < ASR or power <= 0 or float(a @ b) < MAP_FIT * np.sqrt(power * float(a @ a)):
        return None
    return float(a @ b) / power


def check_song_gaps(mono: np.ndarray, bpm: float, intro_bars: int, source: np.ndarray | None = None,
                    at: tuple[float, float] | None = None) -> Check:
    """No gap of ours from the switch to the last sound (the silent end is ``ending``'s business).

    A gap is ``HOLE_MS`` of silence (``HOLE_DB`` under the file's level); with ``source`` (mono at ``ASR``) also a beat
    ``-GAP_DB`` under the same beat of the four bars each side. It is the song's own when the sound beside it is found
    in the source and the source is as quiet there. Limits: without the source only silence is looked for, and any
    found is "not judged", not a fault; a muted beat that is not silent then passes unseen. A song changed at that
    place (an added beat, another tempo) is not found in the source and counts as ours.

    ``at``: ``(seconds of the file, seconds of the source)`` that play together from the switch on, as the build knows
    them. Then nothing is searched: the source is read at that very place, so a beat laid beside the gap hides nothing, and
    a break elsewhere in the song excuses nothing."""
    frame, beat = ASR // 100, 60.0 / bpm * ASR
    start = intro_bars * BEATS * beat
    ref = float(_db(np.mean(mono**2)))
    fine = _db((mono[: len(mono) // frame * frame].reshape(-1, frame) ** 2).mean(axis=1)) - ref
    sounding = np.flatnonzero(fine >= HOLE_DB)
    end = (int(sounding[-1]) + 1) * frame if len(sounding) else 0

    def result(passed, why, seconds=None, value=None, limit=None, judged=True):
        bar = None if seconds is None else int(seconds * bpm / 240 + 0.02) + 1
        return Check("song_gaps", passed, value, limit, why, seconds, bar, judged)

    if end - start < beat:
        return result(False, "Gaps after the switch are not judged: there is no song there.", judged=False)
    spans = []
    quiet = np.r_[fine < HOLE_DB, False]
    quiet[: int(start // frame)] = False
    quiet[end // frame :] = False
    edges = np.flatnonzero(np.diff(np.r_[False, quiet].astype(int)))
    spans += [(a * frame, b * frame) for a, b in zip(edges[::2], edges[1::2]) if (b - a) * 10 >= HOLE_MS]
    if source is not None:
        n = int((end - start) / beat)
        cuts = (start + np.arange(n + 1) * beat).astype(int)
        energy = _db([np.mean(mono[a:b] ** 2) for a, b in zip(cuts[:-1], cuts[1:])])
        for k in range(n):
            around = energy[k % BEATS : n : BEATS][max(k // BEATS - 4, 0) : k // BEATS + 5]
            if len(around) > 2 and energy[k] - np.median(around) < GAP_DB:
                spans.append((int(cuts[k]), int(cuts[k + 1])))
    merged: list[list[int]] = []
    for a, b in sorted(spans):
        if merged and a <= merged[-1][1] + frame:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    if not merged:
        how = "No gap after the switch" if source is not None else (
            "No silence after the switch (without the source, quieter dropouts are not looked for)")
        return result(True, how + ".")

    def place(a, b):
        return f"{(b - a) / ASR:.2f} s at bar {int(a / ASR * bpm / 240 + 0.02) + 1} ({_clock(a / ASR)})"

    if source is None:
        a, b = merged[0]
        return result(False, f"There is silence for {place(a, b)}. It may be the song's own break: give the source "
                      "song to judge it.", a / ASR, (b - a) / ASR, HOLE_MS / 1000, judged=False)

    known = None if at is None else (int(round(at[0] * ASR)), int(round(at[1] * ASR)))
    played = None if known is None else songs_gain(mono, source, known)

    def as_quiet(there, gain, a, b):
        return _as_quiet(mono, there, gain, a, b, ref)

    def own(a, b):
        if played is not None:
            # every stretch as long as an audible hole, not their mean: a hole of ours beside the song's break is no part of it
            size, last = min(int(HOLE_MS / 1000 * ASR), b - a), len(source) - known[1] + known[0]
            starts = [*range(a, b - size, frame), b - size]
            return b <= last and all(
                as_quiet(source[t - known[0] + known[1] : t - known[0] + known[1] + size], played, t, t + size) for t in starts)
        return _rests_there(mono, source, a, b, ref)

    for a, b in merged[:SONG_TRIES]:
        if not own(a, b):
            return result(False, f"The sound drops out for {place(a, b)}; the source song does not.", a / ASR,
                          (b - a) / ASR, HOLE_MS / 1000)
    if len(merged) > SONG_TRIES:
        return result(False, f"Gaps are only partly judged: {len(merged)} quiet places, more than can be looked up.",
                      judged=False)
    return result(True, f"The {len(merged)} quiet places after the switch are the song's own.")


def check_ending(mono: np.ndarray, source: np.ndarray | None = None) -> Check:
    """No more than ``TAIL_LIMIT_S`` of near-silence (``HOLE_DB`` under the file's level) at the end, unless ``source``
    (mono at ``ASR``) ends as long in silence and fades into it (its last second before the silence is ``FADE_DB``
    under the level 4 to 6 s earlier). Limits: the two endings are compared by their length and the source's fade,
    not sample by sample."""

    def tail(y):
        step = ASR // 10
        level = _db([np.mean(y[max(k - step, 0) : k] ** 2) for k in range(len(y), 0, -step)]) - _db(np.mean(y**2))
        loud = np.flatnonzero(level >= HOLE_DB)
        return (int(loud[0]) if len(loud) else len(level)) * step / ASR

    quiet = tail(mono)
    at = len(mono) / ASR - quiet

    def result(passed, why):
        return Check("ending", passed, quiet, TAIL_LIMIT_S, why, at)

    text = f"The file ends with {quiet:.1f} s of near silence, from {_clock(at)}"
    if quiet <= TAIL_LIMIT_S:
        return result(True, f"The file ends with {quiet:.1f} s of near silence.")
    if source is None:
        return result(False, text + ". No source was given to show the song fades out like that.")
    own = tail(source)
    if own < quiet - 0.5:
        return result(False, f"{text}; the source song has {own:.1f} s.")
    end = len(source) - int(own * ASR)

    def level(a, b):
        part = source[max(end - a * ASR, 0) : max(end - b * ASR, 0)]
        return float(_db(np.mean(part**2))) if len(part) else None

    early, last = level(6, 4), level(1, 0)
    if early is None or last is None or early - last < FADE_DB:
        return result(False, text + "; the source ends as silent, but without a fade.")
    return result(True, text + ", as the source song's own fade does.")


def spike_scores(x: np.ndarray, rate: int) -> np.ndarray:
    """Per sample, the size of the short-term prediction error over its own surroundings. A splice click stands alone."""
    size = 1 << 15
    err = np.zeros_like(x)
    order = 16
    starts = list(range(0, len(x) - size + 1, size))
    if starts and starts[-1] + size < len(x):
        starts.append(len(x) - size)  # the rest of the file: one more block, overlapping the one before
    done = 0
    for a in starts:
        seg = x[a : a + size]
        fresh, done = done - a, a + size  # frames of this block an earlier one has judged
        r = np.array([seg[: size - k] @ seg[k:] for k in range(order + 1)])
        if r[0] < 1e-9:
            continue
        r[0] *= 1.0001
        toeplitz = r[np.abs(np.subtract.outer(np.arange(order), np.arange(order)))]
        coef = np.r_[1.0, -np.linalg.solve(toeplitz, r[1:])]
        err[a + fresh : a + size] = lfilter(
            coef, [1.0], x[max(0, a - order) : a + size]
        )[-size:][fresh:]
    power = np.concatenate(([0.0], np.cumsum(err * err)))

    def around(half):
        lo = np.clip(np.arange(len(x)) - half, 0, len(x))
        hi = np.clip(np.arange(len(x)) + half + 1, 0, len(x))
        return power[hi] - power[lo], hi - lo

    wide, nw = around(rate // 100)  # 10 ms each side
    core, nc = around(rate // 2000)  # minus half a millisecond around the spike itself
    floor = 0.05 * np.sqrt(np.mean(err * err)) + 1e-4
    return np.abs(err) / (
        np.sqrt(np.maximum(wide - core, 0.0) / np.maximum(nw - nc, 1)) + floor
    )


def bar_line_spike(x: np.ndarray, rate: int, frame: int) -> float | None:
    """How sharply the waveform breaks within ``SEAM_REACH_S`` of ``frame``: the largest error of a predictor fitted
    to the 4096 samples each side, over the error around it. ``None`` too near an end of the file."""
    order, reach, side = 32, int(SEAM_REACH_S * rate), 4096
    a = max(0, frame - side)
    seg = x[a:frame + side]
    mid = frame - a
    if mid < reach or len(seg) < mid + reach:
        return None
    fit = seg * np.hanning(len(seg))
    r = np.array([fit[:len(fit) - k] @ fit[k:] for k in range(order + 1)])
    if r[0] < 1e-9:
        return 0.0
    r[1:] *= np.exp(-0.5 * (2 * np.pi * 40.0 * np.arange(1, order + 1) / rate) ** 2)      # keeps sharp tones stable
    toeplitz = r[np.abs(np.subtract.outer(np.arange(order), np.arange(order)))] + np.eye(order) * r[0] * 1e-4
    err = np.abs(lfilter(np.r_[1.0, -np.linalg.solve(toeplitz, r[1:])], [1.0], seg))
    power = np.concatenate(([0.0], np.cumsum(err * err)))

    def around(at, half):
        lo, hi = np.maximum(at - half, 0), np.minimum(at + half + 1, len(err))
        return power[hi] - power[lo], hi - lo

    at = np.arange(mid - reach, mid + reach)
    wide, nw = around(at, rate // 100)
    core, nc = around(at, rate // 2000)
    floor = 0.05 * np.sqrt(np.mean(err * err)) + 1e-4
    return float(np.max(err[at] / (np.sqrt(np.maximum(wide - core, 0.0) / np.maximum(nw - nc, 1)) + floor)))


def _first_loud(x: np.ndarray, rate: int) -> int:
    head = np.abs(x[:rate * 20])
    loud = np.flatnonzero(head > 0.1 * np.percentile(head, 99.5))
    return int(loud[0]) if len(loud) else 0


def seam_spikes(x: np.ndarray, rate: int, bpm: float, intro_bars: int) -> tuple[list, float | None]:
    """``(score, bar)`` at every bar line of the intro and the switch, and the worst score of the song's own bar lines
    (``None`` when there are too few). Lines are counted from the first sound."""
    first = _first_loud(x, rate)
    bar = 240.0 / bpm * rate

    def spike(k):
        return bar_line_spike(x, rate, first + int(round(k * bar)))

    edits = [(v, k) for k in range(1, intro_bars + 1) if (v := spike(k)) is not None]
    fewest, most = SEAM_ORDINARY
    own = [v for k in range(intro_bars + 1, intro_bars + 1 + most) if (v := spike(k)) is not None]
    return edits, max(own) if len(own) >= fewest else None


def songs_own_break(x: np.ndarray, source: np.ndarray, rate: int, frame: int) -> bool:
    """Is the break at ``frame`` of mono ``x`` there in the untouched song too: the 0.1 s around it is found in
    ``source`` (any gain) and breaks at least ``SOURCE_SHARE`` as sharply there."""
    half = int(0.05 * rate)
    seg = x[max(frame - half, 0):frame + half]
    mid = min(frame, half)
    if len(source) < len(seg) or not np.any(seg):
        return False
    dot = fftconvolve(source, seg[::-1], mode="valid")
    power = np.concatenate(([0.0], np.cumsum(source * source)))
    energy = power[len(seg):] - power[:-len(seg)]
    fit = dot / np.sqrt(np.maximum(energy, 1e-9) * float(seg @ seg))
    at = int(np.argmax(fit))
    if fit[at] < SOURCE_MATCH:
        return False

    def sharp(y, k):
        a = max(k - rate, 0)
        return float(spike_scores(y[a:k + rate], rate)[max(k - a - rate // 500, 0):k - a + rate // 500].max())

    return sharp(source, at + mid) >= SOURCE_SHARE * sharp(x, frame)


def check_clicks(x: np.ndarray, rate: int, bpm: float, intro_bars: int, source: np.ndarray | None = None) -> Check:
    """No click in the file. In the intro, two looks: any lone spike from the start to the switch, and, at the places an edit is
    known to happen (file start, each intro bar line, the switch), a break sharper than at any bar line of the song.

    Calibrated on 40 reference intros (thresholds from the odd numbers): 0 of 20 odd and 1 of 20 even are flagged.
    It is a partial net: splices and clicks that hide under a drum hit on the bar line pass. With ``source`` (the
    untouched song at ``rate``) a break the song itself has at that place is not counted.

    After the switch every lone spike over ``CLICK_LIMIT`` is looked up in ``source``. Without it such a spike cannot
    be told from the song's own drums or vinyl, and the check is "not judged". Limits: a splice after the switch that
    makes no lone spike is not seen (the bar-line look is the intro's only)."""
    def fail(value, limit, seconds, what="There is a click"):
        bar = int(seconds * bpm / 240 + 0.02) + 1
        return Check("clicks", False, value, limit, f"{what} at bar {bar} ({seconds:.2f} s).", seconds, bar)

    step = float(np.abs(x[:2]).max() / (np.abs(x).max() + 1e-9))
    if step > START_STEP:
        return fail(step, START_STEP, 0.0, "The file starts abruptly, mid-wave,")
    end = min(len(x), int((intro_bars * 240.0 / bpm + 60.0 / bpm) * rate))
    scores = np.max([spike_scores(x[:end, c].astype(np.float64), rate) for c in range(x.shape[1])], axis=0)
    scores[:rate // 100] = 0.0                                     # the file's own start is judged above
    mid = x.mean(axis=1).astype(np.float64)
    song = None if source is None else (source.mean(axis=1) if source.ndim == 2 else source).astype(np.float64)
    for _ in range(SOURCE_TRIES):
        k = int(np.argmax(scores))
        value = float(scores[k])
        if value <= CLICK_LIMIT:
            break
        if song is None or not songs_own_break(mid, song, rate, k):
            return fail(value, CLICK_LIMIT, k / rate)
        scores[max(k - rate // 100, 0):k + rate // 100] = 0.0
    edits, own = seam_spikes(mid, rate, bpm, intro_bars)
    if own is not None and edits:
        worst, line = max(edits)
        usual = float(np.median([v for v, _ in edits]))
        limit = max(SEAM_FLOOR, SEAM_RATIO * own, SEAM_SIBLINGS * usual)
        first = _first_loud(mid, rate)
        if worst > limit and not (song is not None
                                  and songs_own_break(mid, song, rate, first + int(round(line * 240.0 / bpm * rate)))):
            return fail(worst, limit, line * 240.0 / bpm,
                        "The switch clicks or cuts" if line == intro_bars else "A loop seam clicks or cuts")
    later = song_click(x, mid, song, rate, end)
    if later is None:
        return Check("clicks", True, value, CLICK_LIMIT, "No click in the intro, at the switch or after it.")
    k, spike = later
    if k is None:
        return Check("clicks", False, None, CLICK_LIMIT, "Clicks after the switch are only partly judged: more sharp "
                     "spots than can be looked up in the source.", judged=False)
    if song is None:
        bar = int(k / rate * bpm / 240 + 0.02) + 1
        return Check("clicks", False, spike, CLICK_LIMIT, f"There is a sharp spot at bar {bar} ({k / rate:.2f} s). It "
                     "may be the song's own: give the source song to judge it.", k / rate, bar, judged=False)
    return fail(spike, CLICK_LIMIT, k / rate)


def song_click(x: np.ndarray, mid: np.ndarray, song: np.ndarray | None, rate: int, end: int):
    """``(frame, score)`` of the sharpest lone spike after frame ``end`` that is not the song's own, ``(None, 0)``
    when there are too many to look up, ``None`` when there is none."""
    if end >= len(x) - rate // 100:
        return None
    a = max(min(end - rate // 100, len(x) - (1 << 16)), 0)
    scores = np.max([spike_scores(x[a:, c].astype(np.float64), rate) for c in range(x.shape[1])], axis=0)
    scores[: end - a] = 0.0
    scores[-(rate // 100):] = 0.0
    for _ in range(SONG_TRIES):
        k = int(np.argmax(scores))
        if scores[k] <= CLICK_LIMIT:
            return None
        if song is None or not songs_own_break(mid, song, rate, a + k):
            return a + k, float(scores[k])
        scores[max(k - rate // 100, 0) : k + rate // 100] = 0.0
    return (None, 0.0) if scores.max() > CLICK_LIMIT else None


# ---------------------------------------------------------------- phrase: chords and held notes


def _first_sound(mono: np.ndarray) -> int:
    head = np.abs(mono[:ASR * 20])
    loud = np.flatnonzero(head > 0.1 * np.percentile(head, 99.5))
    return int(loud[0]) if len(loud) else 0


def bar_chroma(mono: np.ndarray, bpm: float, bars: int, first: int | None = None) -> np.ndarray:
    """Pitch classes of the spectral peaks per half bar, counted from ``first`` (else the first sound): ``(bars, 2, 24)``; the first 12
    from 55 to 1200 Hz, the last 12 the bass notes from 35 to 250 Hz."""
    rate, nfft = ASR // 2, 32768
    x = resample_poly(mono, 1, 2)
    top = int(1500 * nfft / rate)
    first, bar = (_first_sound(mono) if first is None else first) // 2, 240.0 / bpm * rate
    bars = min(bars, int((len(x) - first) / bar + 0.02))
    out = np.zeros((max(bars, 0), 2, 24))
    for i in range(len(out)):
        for half in range(2):
            a = first + int((i + half / 2) * bar)
            seg = x[a:a + int(bar / 2)]
            mag = np.abs(np.fft.rfft(seg * np.hanning(len(seg)), nfft))[:top]
            floor = median_filter(mag, 101)
            k = 1 + np.flatnonzero((mag[1:-1] > mag[:-2]) & (mag[1:-1] >= mag[2:]) & (mag[1:-1] > 3 * floor[1:-1]))
            left, peak, right = mag[k - 1], mag[k], mag[k + 1]
            at = (k + 0.5 * (left - right) / (left - 2 * peak + right - 1e-12)) * rate / nfft
            for lo, hi, col in ((55, 1200, 0), (35, 250, 12)):
                use = (at > lo) & (at < hi)
                pitch = np.round(12 * np.log2(at[use] / 440.0)).astype(int) % 12
                out[i, half, col:col + 12] = np.bincount(pitch, np.sqrt(peak[use]), 12)
    return out


def _unit(a: np.ndarray) -> np.ndarray:
    return a / (np.linalg.norm(a, axis=-1, keepdims=True) + 1e-9)


def phrase_scores(chroma: np.ndarray, intro_bars: int) -> np.ndarray:
    """How well the intro's bass line, bar by bar, fits the song after the switch moved by 0, 1, 2 and 3 bars."""
    bass = _unit(chroma[..., 12:])
    centred = _unit(bass - bass.mean(axis=(0, 1), keepdims=True))     # without the notes that sound all the time
    scores = np.zeros(4)
    for view, by_template in ((centred, True), (centred, False), (bass, False)):
        intro, song = view[:intro_bars - 1], view[intro_bars:]        # the last intro bar may be a fill
        for shift in range(4):
            values = []
            for i, own in enumerate(intro):
                same = song[(i + shift) % 4::4]
                if by_template:
                    values.append((own * _unit(same.mean(axis=0))).sum(axis=-1).mean())
                else:
                    values.append(np.median((own[None] * same).sum(axis=-1).mean(axis=-1)))
            scores[shift] += np.mean(values) / 3
    return scores


def check_phrase(mono: np.ndarray, bpm: float, intro_bars: int) -> Check:
    """The intro's chord cycle sits where the song's does: its bar 1 matches the bar the song enters on (DJAI-479).

    Calibrated on 40 reference intros (limits from the odd numbers). Judged: 12 of 20 odd, 13 of 20 even; of those, 0
    odd and 1 even were flagged. With the song moved by one, two or three bars, 72 of the 75 judged files are caught.
    An intro that fits the song badly at every shift (``PHRASE_FIT``) is not judged: "out of step" would be a guess."""
    at = intro_bars * 240.0 / bpm
    bar = intro_bars + 1

    def unjudged(why):
        return Check("intro_phrase", False, None, -PHRASE_TIE, why, at, bar, judged=False)

    chroma = bar_chroma(mono, bpm, intro_bars + PHRASE_SONG_BARS)
    if intro_bars < 4 or len(chroma) < intro_bars + 8:
        return unjudged("Chord phrase not judged: the intro or the song after it is too short.")
    if not chroma[:intro_bars - 1, :, 12:].any():
        return unjudged("Chord phrase not judged: the intro has no bass notes.")
    scores = phrase_scores(chroma, intro_bars)
    if scores.max() - scores.min() < PHRASE_SPREAD:
        return unjudged("Chord phrase not judged: the bass notes fit the song equally well at every bar.")
    if scores.max() < PHRASE_FIT:
        return unjudged("Chord phrase not judged: the intro's bass line follows other chords than the song after it.")
    margin = float(scores[0] - scores[1:].max())
    if margin >= -PHRASE_TIE:
        return Check("intro_phrase", True, margin, -PHRASE_TIE,
                     f"The intro's chords are in step with the song at the switch (bar {bar}, {_clock(at)}).", at, bar)
    best = int(np.argmax(scores))
    return Check("intro_phrase", False, margin, -PHRASE_TIE,
                 f"The intro's bar 1 has the chord of the song's bar {best + 1} after the switch at bar {bar} "
                 f"({_clock(at)}): the chord cycle is {best} bar{'s' if best > 1 else ''} out of step.", at, bar)


def cut_note_level(mono: np.ndarray, frame: int) -> float:
    """Level of the notes held for 0.3 s before ``frame`` that are gone (12 dB down) right after it, against a sixth of
    the lead band's power just before."""
    size, nfft = 2048, 8192
    freq = np.fft.rfftfreq(nfft, 1 / ASR)

    def spectrum(a):
        seg = mono[max(a, 0):max(a, 0) + size]
        return np.abs(np.fft.rfft(seg * np.hanning(len(seg)), nfft))

    before = spectrum(frame - size - ASR // 200)
    earlier = spectrum(frame - size - int(0.3 * ASR))
    after = spectrum(frame + ASR // 100)
    band = (freq > CROP_BAND[0]) & (freq < CROP_BAND[1])
    k = np.flatnonzero(band)
    k = k[(before[k] > before[k - 1]) & (before[k] >= before[k + 1])]
    k = k[before[k] ** 2 > 0.02 * (before[band] ** 2).max()]
    wide = 4
    gone = [i for i in k if earlier[i - wide:i + wide + 1].max() > 0.5 * before[i]
            and after[i - wide:i + wide + 1].max() < before[i] * 10 ** (-12 / 20)]
    return float((before[gone] ** 2).sum() / ((before[band] ** 2).sum() / 6 + 1e-12))


def check_crop(mono: np.ndarray, bpm: float, intro_bars: int) -> Check:
    """A warning, never a failure: a held note cut off at the loop's repeat (bar 5) or at the switch, more than at any
    four-bar phrase line of the song (DJAI-479).

    A warning because it is a partial net. On 40 references 1 was flagged (none of the odd numbers). With a one-second
    tone ending on the line, 6 dB under the music, it saw 29 of 40 at bar 5 and 16 of 40 at the switch; 12 dB under,
    18 and 8."""
    first, bar = _first_sound(mono), 240.0 / bpm * ASR

    def level(line):
        frame = first + int(round(line * bar))
        return cut_note_level(mono, frame) if size < frame < len(mono) - ASR // 4 else None

    size = int(0.4 * ASR)
    edits = [(v, k) for k in sorted({min(4, intro_bars), intro_bars}) if (v := level(k)) is not None]
    own = [v for j in range(1, 11) if (v := level(intro_bars + 4 * j)) is not None]
    if not edits or len(own) < 3:
        return Check("intro_crop", False, None, CROP_LIMIT, "Cut notes not judged: too few phrase lines in the song.",
                     judged=False)
    value, line = max(edits)
    limit = max(CROP_LIMIT, max(own))
    at = line * 240.0 / bpm
    place = "the switch" if line == intro_bars else "the loop's repeat"
    why = (f"Warning: a held note is cut off at {place}, bar {line + 1} ({_clock(at)}). Listen there."
           if value > limit else "No held note is cut off at the loop's repeat or the switch.")
    return Check("intro_crop", True, value, limit, why, at, line + 1)


# ---------------------------------------------------------------- the whole file


def check_peak(x: np.ndarray, rate: int, allowance_db: float) -> Check:
    peak, frame = true_peak_dbtp(x)
    limit = PEAK_LIMIT_DBTP + allowance_db
    at = frame / rate
    return Check(
        "true_peak",
        peak <= limit,
        peak,
        limit,
        f"The loudest peak is {peak:+.1f} dBTP at {_clock(at)}; the ceiling is {limit:+.1f}.",
        at,
    )


def _mono_loss(x: np.ndarray, rate: int) -> tuple[float, float] | None:
    """``(dB, time)``: what the bass under 120 Hz loses in a mono sum in the worst twentieth of the file's two-second
    parts that have bass, and where it loses most. None without bass."""
    low = sosfilt(butter(4, 120, "lowpass", fs=rate, output="sos"), x, axis=0)
    size = rate * 2
    n = max(1, len(low) // size)
    parts = [low[k * size : (k + 1) * size] for k in range(n)]
    stereo = np.array([np.mean(p**2) for p in parts])
    summed = np.array([np.mean(p.mean(axis=1) ** 2) for p in parts])
    loud = stereo > 0.05 * stereo.max() + 1e-12  # parts with no bass say nothing
    if not loud.any():
        return None
    loss = _db(summed[loud]) - _db(stereo[loud])
    k = np.flatnonzero(loud)[int(np.argmin(loss))]
    return float(np.percentile(loss, 5)), float(2 * k)


def check_mono(x: np.ndarray, rate: int, source: np.ndarray | None = None) -> Check:
    """Bass under 120 Hz must survive a mono sum, as on a club system. A release mixed with a wide bass keeps it:
    with a stereo ``source`` (the untouched song) the file only has to lose no more than the song itself does."""
    found = _mono_loss(x, rate)
    if found is None:
        return Check("mono_bass", True, 0.0, MONO_LIMIT_DB, "There is no bass to lose in mono.")
    worst, at = found
    why = f"In mono the bass loses up to {max(0.0, -worst):.1f} dB (worst near {_clock(at)})."
    limit = MONO_LIMIT_DB
    if worst < MONO_LIMIT_DB and source is not None and source.ndim == 2:
        own = _mono_loss(source, rate)
        if own is not None and own[0] < MONO_LIMIT_DB:
            limit = own[0] - MONO_OVER_SOURCE_DB
            why += f" The song's own recording loses {-own[0]:.1f} dB."
    return Check("mono_bass", worst >= limit, worst, limit, why, at)


def check_loudness(x: np.ndarray, rate: int, capped: bool) -> Check:
    """Integrated loudness against the published level (DJAI-496). Advisory: a note, never a refusal. ``capped``: the
    finishing step reported that the limiter's cap keeps this file under the level, so quieter passes."""
    value = loudness._lufs(x, rate)
    target, tol = standard_level.TARGET_LUFS, standard_level.TOLERANCE_LU
    if value is None:
        return Check("loudness", False, None, target, "Not judged: the file has no measurable loudness.",
                     judged=False, advisory=True)
    excused = capped and value < target
    why = f"The file is {value:.1f} LUFS; the published level is {target:.0f} +-{tol:.1f}."
    if excused and target - value > tol:
        why += " It stays quieter because its peaks leave no more room within the limiting allowed."
    return Check("loudness", bool(abs(value - target) <= tol or excused), value, target, why, advisory=True)


def check(
    audio_or_path,
    *,
    bpm: float | None = None,
    intro_bars: int = 8,
    rate: int = SAMPLE_RATE,
    mp3_allowance_db: float = 0.0,
    source: np.ndarray | None = None,
    source_at_s: tuple[float, float] | None = None,
    loudness_capped: bool = False,
    one_tempo_until_s: float | None = None,
) -> list[Check]:
    """Every check on a finished file. ``bpm`` is the tempo the file claims; without it a whole number is expected.
    ``source`` is the untouched song at ``rate``, mono or ``(frames, channels)``, at the file's tempo.
    ``source_at_s``: ``(seconds of the file, seconds of source)`` that play together from the switch on (``Edit.source_at_s``).
    ``loudness_capped``: the file was reported as kept under the published level by the limiter's cap.
    ``one_tempo_until_s``: where the song goes over to a second tempo (``tempo_grid``): the tempo is read up to there."""
    if isinstance(audio_or_path, (str, Path)):
        x = audio_io.load(audio_or_path, rate)
    else:
        x = np.asarray(audio_or_path, dtype=np.float32)
        x = np.repeat(x[:, None], 2, axis=1) if x.ndim == 1 else x
    if len(x) < 2 * rate or not np.any(x):
        return [
            Check(
                "audio",
                False,
                len(x) / rate,
                2.0,
                "The file is empty, silent or shorter than two seconds.", judged=True
            )
        ]
    if not np.isfinite(x).all():                                   # else every number below is nan and says nothing
        at = float(np.argmin(np.isfinite(x).all(axis=1)) / rate)
        return [Check("audio", False, None, None, f"The file is damaged: samples that are not numbers from {_clock(at)}.", at)]
    mid = x.mean(axis=1).astype(np.float64)
    g = np.gcd(ASR, rate)
    mono = resample_poly(mid, ASR // g, rate // g) if rate != ASR else mid
    song = None
    if source is not None:
        song = np.asarray(source, dtype=np.float64)
        song = song.mean(axis=1) if song.ndim == 2 else song
        song = resample_poly(song, ASR // g, rate // g) if rate != ASR else song
    tempo, found = check_tempo(mono if one_tempo_until_s is None else mono[: int(one_tempo_until_s * ASR)], bpm)
    grid = (
        bpm
        if bpm is not None
        else (round(found) if abs(found - round(found)) < 0.2 else found)
    )
    checks = [tempo, check_start(mono, grid), check_switch(mono, grid, intro_bars)]
    checks += check_level(mono, grid, intro_bars, song)
    checks += [check_phrase(mono, grid, intro_bars), check_crop(mono, grid, intro_bars)]
    checks += [
        check_switch_timing(mono, grid, intro_bars),
        check_intro_end(mono, grid, intro_bars, song),
        check_song_gaps(mono, grid, intro_bars, song, source_at_s),
        check_ending(mono, song),
        check_gaps(mono, grid, intro_bars, song),
        check_clicks(x, rate, grid, intro_bars, source),
        check_peak(x, rate, mp3_allowance_db),
        check_mono(x, rate, source),
        check_loudness(x, rate, loudness_capped),
    ]
    return checks


def summary(checks: list[Check]) -> dict:
    """JSON-able verdict. ``passed`` needs every check judged and passed; what could not be judged is listed apart.
    Advisory checks (DJAI-435) are in ``checks`` and, when not met, in ``notes``; they do not decide ``passed``."""
    failed = [c for c in checks if c.judged and not c.passed and not c.advisory]
    unjudged = [c for c in checks if not c.judged and not c.advisory and c.name not in WARNING_ONLY]
    return {"passed": bool(checks) and not failed and not unjudged,
            "failed": [c.name for c in failed],
            "warnings": [c.why for c in checks if c.why.startswith("Warning:")],
            "not_judged": [c.name for c in unjudged],
            "why": [c.why for c in failed + unjudged],
            "notes": [c.why for c in checks if (c.advisory and not (c.judged and c.passed))
                      or (not c.judged and c.name in WARNING_ONLY)],
            "checks": {c.name: {"passed": bool(c.passed), "judged": bool(c.judged),
                                "value": None if c.value is None else round(float(c.value), 3),
                                "limit": None if c.limit is None else float(c.limit),
                                "at_s": None if c.at_s is None else round(float(c.at_s), 3),
                                "bar": c.bar} for c in checks}}
