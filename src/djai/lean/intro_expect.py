"""The finished intro compared with what it was made from (DJAI-655, 657).

``expected`` is the plan's own audio, taken at build time: the intro's source material as laid out (before the last-bar
treatment, level and limiter), then ``AFTER_BARS`` bars of the song from the entry. ``findings`` aligns the finished file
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
from scipy.signal import butter, fftconvolve, sosfiltfilt, stft

from . import ear_audit
from .groove_types import BEATS

AFTER_BARS = 4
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
# A low rise the source does not explain, a quarter as sharp as a usual hit and 20 ms or more from the source's own,
# is a second or a moved hit.
HIT_SHARE, HIT_APART_S = 0.25, 0.020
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


def _rise(x: np.ndarray, rate: int) -> np.ndarray:
    low = sosfiltfilt(butter(4, 150.0, "lowpass", fs=rate, output="sos"), x)
    loud = np.sqrt(uniform_filter1d(np.square(low, dtype=np.float64), int(0.02 * rate)))
    step = int(0.005 * rate)
    return np.maximum(loud - np.concatenate([loud[:step], loud[:-step]]), 0.0)


def _hits(got: np.ndarray, want: np.ndarray, rate: int, beat: float, beats: int, gains: list[float]) -> list[dict]:
    a, b = _rise(got, rate), _rise(want, rate)
    before, after, slack = int(0.03 * rate), int(0.13 * rate), int(0.01 * rate)
    spans = [(max(0, int(round(k * beat)) - before), int(round(k * beat)) + after) for k in range(beats)]
    usual = np.median([b[lo:hi].max(initial=0.0) * gains[k // BEATS] for k, (lo, hi) in enumerate(spans)])
    found = []
    for k, (lo, hi) in enumerate(spans):
        theirs, ours = b[lo:hi] * gains[k // BEATS], a[lo:hi]
        if len(ours) < after or usual <= 0:
            continue
        over = np.maximum(ours - 1.3 * maximum_filter1d(theirs, 2 * slack + 1), 0.0)
        at = int(over.argmax())
        own = int(theirs.argmax()) if theirs.max() > HIT_SHARE * usual else before
        if over[at] > HIT_SHARE * usual and abs(at - own) >= HIT_APART_S * rate:
            found.append((k, (at - own) * 1000.0 / rate))
    if not found:
        return []
    k, ms = found[0]
    return [{"check": "source_hit", "bar": k // BEATS + 1,
             "what": f"{len(found)} beat(s) carry a low hit {ms:+.0f} ms from the source's own, first at bar "
                     f"{k // BEATS + 1} beat {k % BEATS + 1}"}]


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
    if foreign:
        i, share = foreign[0]
        found.append({"check": "foreign_sound", "bar": i + 1,
                      "what": f"{share:.0%} of bar {i + 1}'s tones are not in the material it was made from "
                              f"({len(foreign)} bar(s))"})
    gains = [g for _, g in read] + [read[-1][1]]
    return found + _hits(got, want, rate, beat, (intro_bars - 1) * BEATS, gains), unexplained


def lost(got: np.ndarray, want: np.ndarray, rate: int, bpm: float, intro_bars: int) -> list[dict]:
    """``intro_quiet``, ``weak_bass`` and ``muffled`` with the source as the reference, at ``ear_audit``'s own limits:
    how much the intro against the song changed from what its material had."""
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
        change = level if band is None else balance(got, band) - balance(want, band)
        if check == "muffled":
            change -= level                                         # the share of top end, not its level
        if change < limit:
            found.append({"check": check, "bar": None,
                          "what": f"the edit lost {-change:.1f} dB of {name} its source had (limit {-limit:.1f})"})
    return found
