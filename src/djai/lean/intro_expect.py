"""The finished intro compared with what it was made from (DJAI-655, 657).

``expected`` is the plan's own audio, taken at build time (``Edit.plan``): the intro as finishing laid it, with the bars it
turned, the holes it filled and the last bar it put in, before level, shelf and limiter; then the song from the entry. ``findings`` aligns the finished file
with it, fits the gain, and names what the edit changed: a beat missing or added, a level other than the planned one,
tones the source does not have, a low hit the source does not have or has elsewhere. ``lost`` judges level, bass and top
end against the source instead of against the fuller song.

Thresholds are reasoned (beside each) and tried on synthetic songs only, passed through the publishing limiter and MP3.

Limits: a fault the plan itself holds (a bad bar, a voice the separator left in the loop, a seam in the loop) is in
``expected`` too and cannot be seen here. The last bar is finished on purpose (lead-in, riser, fill), so only the beat
count and the level are read there.
"""
from __future__ import annotations

import numpy as np
from scipy.ndimage import maximum_filter, maximum_filter1d, median_filter, uniform_filter1d
from scipy.signal import butter, fftconvolve, find_peaks, sosfiltfilt, stft

from . import ear_audit, file_check
from .groove_types import BEATS

# A removed or added beat moves the song by a whole beat; half a beat separates that from a few ms of decoder offset,
# and the shifted fit must be clearly better, not another turn of a repeating bar that fits as well.
SHIFT_BEATS, SHIFT_BETTER = 0.5, 0.1
# The plan says how much louder or softer than the song the intro is made. 2 dB from that is past what the limiter
# moves a typical beat by (the median over all beats is taken).
STEP_DB = 2.0
SHELF_CLEAR_HZ = 300.0      # the level is read above this: a build may shelve the intro's bass (under 160 Hz) by 3 dB
# Tones over 1.5 times (3.5 dB) the fitted source in their place are not the source's: the limiter and the codec move a
# spectral peak by less. A line 12 dB under the music is 6 % of a bar's tonal energy; a clean file leaves under 2 %.
SLACK, FOREIGN_SHARE = 1.5, 0.05
# ... and a line goes on for bars, which no limiter or codec does: this many bars in a row over what a clean file may leave
# are one too, though each is short of ``FOREIGN_SHARE`` (a deep tune has little of itself between 130 and 2000 Hz).
# Fifteen untouched real files leave 0.0 % in every bar.
CLEAN_SHARE, LINE_BARS = 0.02, 3
# A low rise the source does not explain, a quarter as sharp as a usual hit and 20 ms or more from the source's own,
# is a second or a moved hit.
HIT_SHARE, HIT_APART_S = 0.25, 0.020
LOW_OVER = 10 ** (6.0 / 20)     # finishing's widest low shelf (``groove_finish.SHELF_RANGE_DB``)
# A build's plan lies in its own file bar for bar, at its place: on one real song measured bar by bar the fit was
# 0.999 at 0 ms, and four more pass this; the first one's plan from another build of it stayed under 0.61, up to 88 ms away.
SAME_FIT = 0.9
MISMATCH = 0.25             # over this much tonal energy unexplained in the usual bar: not the file's own plan


def expected(intro: np.ndarray, song_after: np.ndarray) -> np.ndarray:
    """Mono: ``intro`` as planned, then the song from the entry."""
    return np.concatenate([x.mean(axis=1) if x.ndim == 2 else x for x in (intro, song_after)]).astype(np.float32)


def _db(power) -> float:
    return float(10 * np.log10(np.mean(np.square(power, dtype=np.float64)) + 1e-12)) if len(power) else -120.0


def _shift(got: np.ndarray, want: np.ndarray, start: int, reach: int) -> tuple[int, float, float]:
    """``(lag, fit at it, fit unshifted)``: where ``want`` (which belongs at ``start``) is found in ``got``."""
    lo = max(0, start - reach)
    piece = got[lo:start + reach + len(want)].astype(np.float64)
    if len(piece) < len(want):
        return 0, 0.0, 0.0
    match = fftconvolve(piece, want[::-1].astype(np.float64), "valid")
    energy = np.concatenate([[0.0], np.cumsum(piece ** 2)])
    size = np.sqrt(np.maximum(energy[len(want):] - energy[:-len(want)], 0) * np.sum(want.astype(np.float64) ** 2))
    fits = match / (size + 1e-9)
    best = int(fits.argmax())
    still = min(max(start - lo, 0), len(fits) - 1)
    return lo + best - start, float(fits[best]), float(fits[max(still - 40, 0):still + 40].max())


def same_file(got: np.ndarray, want: np.ndarray, rate: int, bpm: float, intro_bars: int) -> bool:
    """Is ``want`` the plan of this untouched file: most of its bars, and the song after them, lie in ``got`` at their place.
    Most, not all: a limiter may bend one loud bar."""
    bar = BEATS * 60.0 * rate / bpm
    fits = []
    for k in range(intro_bars + 1):
        a, b = int(round(k * bar)), min(int(round((k + 1) * bar)), len(want))
        if b - a < bar / 2:
            return False
        fits.append(_shift(got, want[a:b], a, 50)[2] >= SAME_FIT)       # at its own place: a held tone fits anywhere
    return sum(fits) >= 0.75 * len(fits) and fits[-1]


def _foreign(got: np.ndarray, want: np.ndarray, rate: int) -> tuple[float, float]:
    """``(share, gain)``: the part of ``got``'s tonal energy (130 to 2000 Hz) that the fitted ``want`` does not explain."""
    size = 8192
    freq, _, a = stft(got, rate, nperseg=size, noverlap=size * 3 // 4)
    _, _, b = stft(want, rate, nperseg=size, noverlap=size * 3 // 4)
    band = (freq >= 130) & (freq <= 2000)
    a, b = np.abs(a[band]), np.abs(b[band])
    strong = b > 0.02 * (b.max() + 1e-12)
    gain = float(np.median(a[strong] / b[strong])) if strong.any() else 1.0
    allow = SLACK * gain * maximum_filter(b, size=(3, 3))
    tonal = maximum_filter1d((a > 6 * median_filter(a, size=(41, 1))).astype(np.uint8), 3, axis=0) > 0
    over = np.where(tonal, np.maximum(a - allow, 0.0), 0.0)
    return float(np.sum(over ** 2) / (np.sum(a ** 2) + 1e-12)), gain


def _low(x: np.ndarray, rate: int) -> np.ndarray:
    return sosfiltfilt(butter(4, 150.0, "lowpass", fs=rate, output="sos"), x)


def _rise(x: np.ndarray, rate: int) -> np.ndarray:
    loud = np.sqrt(np.maximum(uniform_filter1d(np.square(_low(x, rate), dtype=np.float64), int(0.02 * rate)), 0.0))
    step = int(0.005 * rate)
    return np.maximum(loud - np.concatenate([loud[:step], loud[:-step]]), 0.0)


def _hits(got: np.ndarray, want: np.ndarray, rate: int, beat: float, beats: int, gains: list[float]) -> list[dict]:
    """Low hits the plan does not have, one finding for each place beside the plan's strongest hit (``ms``).

    The low band has its own gain in each bar (a shelf turns it apart from the tones), fitted on the waveform, which a hit
    laid over it hardly moves. Where the plan has a weaker hit of its own (a bass note right behind the kick), that one may
    stand out more than it did: by as much as a shelf or a limiter can favour it (``LOW_OVER``), not by more. Limit: a
    late hit that falls right on such a note is one louder hit, and is not told from it."""
    a, b = _rise(got, rate), _rise(want, rate)
    low_a, low_b = _low(got, rate), _low(want, rate)
    before, after, slack = int(0.03 * rate), int(0.13 * rate), int(0.01 * rate)
    apart = int(HIT_APART_S * rate)
    spans = [(max(0, int(round(k * beat)) - before), int(round(k * beat)) + after) for k in range(beats)]
    low = []
    for bar in range(0, beats, BEATS):
        x, y = (z[int(round(bar * beat)):int(round((bar + BEATS) * beat))] for z in (low_a, low_b))
        size, tones = min(len(x), len(y)), gains[bar // BEATS]
        fit = float(x[:size] @ y[:size]) / (float(y[:size] @ y[:size]) + 1e-12)
        low.append(float(np.clip(fit, tones, tones * LOW_OVER)))
    usual = float(np.median([b[lo:hi].max(initial=0.0) * low[k // BEATS] for k, (lo, hi) in enumerate(spans)]))
    found = []
    for k, (lo, hi) in enumerate(spans):
        ours = a[lo:hi]
        if len(ours) < after or usual <= 0:
            continue
        wide = max(lo - apart, 0)
        theirs = b[wide:hi + apart] * low[k // BEATS]
        there = maximum_filter1d(theirs, 2 * slack + 1)[lo - wide:lo - wide + len(ours)]
        peaks = find_peaks(theirs, height=HIT_SHARE * usual)[0] + wide - lo
        room = np.full(len(ours), 1.3)
        for at in peaks:                                        # around a hit of the plan's own
            room[max(at - apart, 0):max(at + apart, 0)] = LOW_OVER
        over = np.maximum(ours - room * there, 0.0)
        at = int(over.argmax())
        if over[at] <= HIT_SHARE * usual:
            continue
        strongest = theirs[lo - wide:lo - wide + len(ours)]
        # a place counted from the beat where the plan has no hit
        own = int(strongest.argmax()) if strongest.max(initial=0.0) > HIT_SHARE * usual else before
        if abs(at - own) >= apart:
            found.append((k, (at - own) * 1000.0 / rate))
    out, left = [], found
    while left:
        ms = float(np.median([m for _, m in left]))
        near = [f for f in left if abs(f[1] - ms) < 1000 * HIT_APART_S] or left[:1]
        left = [f for f in left if f not in near]
        k = near[0][0]
        out.append({"check": "source_hit", "bar": k // BEATS + 1, "ms": round(near[0][1] if len(near) == 1 else ms, 1),
                    "at_s": k * beat / rate,
                    "what": f"{len(near)} beat(s) carry a low hit {ms:+.0f} ms from the source's own, first at bar "
                            f"{k // BEATS + 1} beat {k % BEATS + 1}"})
    return out


def findings(got: np.ndarray, want: np.ndarray, rate: int, bpm: float, intro_bars: int,
             gain_db: float) -> tuple[list[dict], float]:
    """``(findings, unexplained)``. ``got``: the finished file from its beat 1, mono; ``want``: ``expected``;
    ``gain_db``: the intro's planned level against the song. ``unexplained``: the usual intro bar's share of tones the
    source does not explain; over ``MISMATCH`` the expectation is not this file's and nothing is claimed."""
    beat = 60.0 * rate / bpm
    bar = BEATS * beat
    entry = int(round(intro_bars * bar))
    after = want[entry:]
    lag, fit, still = _shift(got, after, entry, int(2 * beat))
    moved = abs(lag) >= SHIFT_BEATS * beat and fit > still + SHIFT_BETTER
    start = entry + (lag if moved or abs(lag) < 0.1 * beat else 0)
    bars = [(int(round(i * bar)), int(round((i + 1) * bar))) for i in range(intro_bars)]
    read = [_foreign(got[a:b], want[a:b], rate) for a, b in bars[:-1] if b <= len(got)]
    if not read:
        return [], 1.0
    unexplained = float(np.median([share for share, _ in read]))
    if unexplained > MISMATCH and not any(share <= MISMATCH for share, _ in read):
        return [], unexplained
    found = []
    if moved:
        found.append({"check": "beat_count", "bar": intro_bars,
                      "what": f"the song comes in {abs(lag) / beat:.1f} beat(s) {'early' if lag < 0 else 'late'}: "
                              f"{'a beat is missing' if lag < 0 else 'a beat too many'} before the entry"})

    above = butter(4, SHELF_CLEAR_HZ, "highpass", fs=rate, output="sos")
    high_got, high_want = sosfiltfilt(above, got), sosfiltfilt(above, want)

    def ratios(at: int, first: int, beats: int) -> list[float]:
        out = []
        for k in range(beats):
            a, b = int(round(first + k * beat)), int(round(first + (k + 1) * beat))
            mine, theirs = high_got[at + int(round(k * beat)):at + int(round((k + 1) * beat))], high_want[a:b]
            if len(mine) and len(theirs) and _db(theirs) > -60:
                out.append(_db(mine) - _db(theirs))
        return out

    ours, song = ratios(0, 0, (intro_bars - 1) * BEATS), ratios(start, entry, int(len(after) // beat))
    if ours and song:
        step = float(np.median(song) - np.median(ours)) + gain_db
        if abs(step) >= STEP_DB:
            found.append({"check": "source_level", "bar": intro_bars + 1,
                          "what": f"the intro is {abs(step):.1f} dB {'softer' if step > 0 else 'louder'} against the song "
                                  "than it was made to be"})
    foreign = [(i, share) for i, (share, _) in enumerate(read) if share > FOREIGN_SHARE]
    if not foreign:
        for i in range(len(read) - LINE_BARS + 1):
            if min(share for share, _ in read[i:i + LINE_BARS]) > CLEAN_SHARE:
                foreign = [(k, read[k][0]) for k in range(i, i + LINE_BARS)]
                break
    if foreign:
        i, share = foreign[0]
        found.append({"check": "foreign_sound", "bar": i + 1,
                      "what": f"{share:.0%} of bar {i + 1}'s tones are not in the material it was made from "
                              f"({len(foreign)} bar(s))"})
    gains = [g for _, g in read] + [read[-1][1]]
    return found + _hits(got, want, rate, beat, (intro_bars - 1) * BEATS, gains), unexplained


def lost(got: np.ndarray, want: np.ndarray, rate: int, bpm: float, intro_bars: int) -> list[dict]:
    """``intro_quiet``, ``weak_bass`` and ``muffled`` with the source as the reference, at ``ear_audit``'s own limits:
    how much the intro against the song changed from what its material had. Bass is counted from what the intro may have:
    its material's, but no more than the ``file_check.BASS_RANGE_DB`` over the song that ``intro_bass`` allows, as what
    is over that has to go."""
    entry = int(round(intro_bars * BEATS * 60.0 * rate / bpm))
    end = min(len(got), len(want))
    if end - entry < rate:
        return []
    bands = {"intro_quiet": (None, ear_audit.QUIET_DB, "level"), "weak_bass": (("lowpass", ear_audit.BASS_HZ),
             ear_audit.BASS_DB, "bass"), "muffled": (("highpass", ear_audit.AIR_HZ), ear_audit.MUFFLED_DB, "top end")}

    def balance(x: np.ndarray, band) -> float:
        y = x[:end] if band is None else sosfiltfilt(butter(4, band[1], band[0], fs=rate, output="sos"), x[:end])
        return _db(y[:entry]) - _db(y[entry:])

    found, level = [], balance(got, None) - balance(want, None)
    for check, (band, limit, name) in bands.items():
        had = 0.0 if band is None else balance(want, band)
        if check == "weak_bass":
            had = min(had, file_check.BASS_RANGE_DB)
        change = level if band is None else balance(got, band) - had
        if check == "muffled":
            change -= level                                         # the share of top end, not its level
        if change < limit:
            found.append({"check": check, "bar": None,
                          "what": f"the edit lost {-change:.1f} dB of {name} its source had (limit {-limit:.1f})"})
    return found
