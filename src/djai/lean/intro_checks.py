"""Measures of a finished intro against its own song (DJAI-655, 657): for faults the other checks did not name.

Each compares the intro with the song after the entry, and where it can with the same loop's other turn, so a song's own
character is no fault. ``findings`` returns what fires as ``[{"check", "bar", "what"}]``, bars from 1.

- ``bar_phase``: the song's chords change on another beat than the grid's bar line: a beat is missing or doubled before
  the entry.
- ``foreign_tones``: pitches in an intro bar that neither the song after the entry nor the loop's other turn holds.
- ``level_step``: the same hits are quieter than in the song in the low band, the high band and the whole.
- ``second_hit``: the intro's beats carry a second low attack that the song's beats do not.

Thresholds are reasoned (beside each), tried on synthetic songs only. Limits: ``bar_phase`` says nothing where the
harmony does not change on one clear beat; ``foreign_tones`` nothing where the song uses every pitch; an intro turned
down on purpose reads as a ``level_step``; none is listening-accepted or measured on real songs.
"""
from __future__ import annotations

import numpy as np
from scipy.ndimage import median_filter, uniform_filter1d
from scipy.signal import butter, sosfiltfilt

from .groove_types import BEATS

MIN_SONG_BARS = 8           # less song after the entry than one phrase compares nothing
SONG_BARS_USED = 16         # two phrases: enough to take a median from, short enough to stay near the entry
# bar_phase: with changes at random places all four beats of the bar get the same share, so the winner must stand well
# clear of the next, and there must be change at all (1 - cosine of two beats' pitch content).
PHASE_CLEAR, PHASE_LEAST = 2.0, 0.05
# foreign_tones: a second line 12 dB under the music is 6 % of a bar's tonal energy; under that it is hardly a melody.
# A pitch is absent from a passage when it holds under 2 % of it (window leakage and vibrato stay below that).
FOREIGN_SHARE, ABSENT = 0.06, 0.02
# level_step: 3 dB is half the power and plainly heard; the loop's hits are the song's own hits, so 2 dB of room is
# for the limiter and a layer on top.
STEP_DB = 2.0
# second_hit: two attacks 20 ms apart or more are heard as two. A second rise a fifth as sharp as the beat's own is
# still a flam, and twice what the same music varies by from passage to passage (about a tenth).
HIT_APART_MS, HIT_EXCESS = 20, 0.18


def _beat(bpm: float, rate: int) -> float:
    return 60.0 * rate / bpm


def _slot(mono: np.ndarray, beat0: int, beat: float, k: int, beats: int = 1) -> np.ndarray:
    return mono[beat0 + int(round(k * beat)):beat0 + int(round((k + beats) * beat))]


def pitches(x: np.ndarray, rate: int) -> np.ndarray:
    """Energy of the spectral peaks between 130 and 2000 Hz in each of the 12 pitch classes (C first)."""
    size = 16384
    x = np.pad(x, (0, max(0, size - len(x))))
    window = np.hanning(size)
    power = np.mean([np.abs(np.fft.rfft(x[a:a + size] * window)) ** 2
                     for a in range(0, len(x) - size + 1, size // 4)], axis=0)
    freq = np.fft.rfftfreq(size, 1 / rate)
    peak = (power >= median_filter(power, 5)) & (power > 8 * median_filter(power, 101) + 1e-9)
    peak = np.convolve(peak, np.ones(5), "same") > 0                  # the peak's own width
    use = peak & (freq >= 130) & (freq <= 2000)
    found = np.zeros(12)
    np.add.at(found, np.mod(np.round(12 * np.log2(freq[use] / 440.0)).astype(int) + 9, 12), power[use])
    return found


def _bar_phase(mono, rate, beat, beat0, intro_bars, last_beat) -> list[dict]:
    first = intro_bars * BEATS + 1
    last = min(last_beat, intro_bars * BEATS + 2 * SONG_BARS_USED * BEATS)
    if last - first < MIN_SONG_BARS * BEATS:
        return []
    chroma = [pitches(_slot(mono, beat0, beat, k), rate) for k in range(first - 1, last)]
    norm = [c / (np.linalg.norm(c) + 1e-12) for c in chroma]
    changed = np.array([1.0 - float(a @ b) for a, b in zip(norm, norm[1:])])
    places = np.arange(first, last) % BEATS
    share = np.array([changed[places == p].mean() for p in range(BEATS)])
    best = int(share.argmax())
    rest = np.delete(share, best).max()
    if best == 0 or share[best] < PHASE_LEAST or share[best] < PHASE_CLEAR * rest:
        return []
    return [{"check": "bar_phase", "bar": intro_bars,
             "what": f"after the entry the chords change on beat {best + 1} of the grid's bar, not on beat 1: "
                     f"{BEATS - best} beat(s) are missing before the entry, or {best} too many"}]


def _foreign_tones(mono, rate, beat, beat0, intro_bars, last_beat) -> list[dict]:
    bars_after = min((last_beat - intro_bars * BEATS) // BEATS, SONG_BARS_USED)
    if bars_after < MIN_SONG_BARS:
        return []
    song = pitches(_slot(mono, beat0, beat, intro_bars * BEATS, bars_after * BEATS), rate)
    absent = song < ABSENT * song.sum()
    bars = [pitches(_slot(mono, beat0, beat, b * BEATS, BEATS), rate) for b in range(intro_bars)]
    turn = BEATS if intro_bars >= 8 else 2
    for b, own in enumerate(bars):
        total = own.sum()
        if total <= 0:
            continue
        other = bars[b - turn] if b >= turn else bars[b + turn] if b + turn < intro_bars else None
        foreign = own[absent].sum() / total
        new = foreign if other is None else own[other < ABSENT * max(other.sum(), 1e-12)].sum() / total
        if foreign > FOREIGN_SHARE and new > FOREIGN_SHARE:
            return [{"check": "foreign_tones", "bar": b + 1,
                     "what": f"{foreign:.0%} of bar {b + 1}'s tones are pitches the song after the entry does not have"}]
    return []


def _level_step(mono, rate, beat, beat0, intro_bars, last_beat) -> list[dict]:
    mine = range((intro_bars - 1) * BEATS)                  # the last bar is finished on purpose
    song = range(intro_bars * BEATS, min(last_beat, (intro_bars + SONG_BARS_USED) * BEATS))
    if len(song) < MIN_SONG_BARS * BEATS or not mine:
        return []
    drops = []
    for kind, edge in (("lowpass", 150.0), ("highpass", 4000.0), (None, None)):
        x = mono if kind is None else sosfiltfilt(butter(4, edge, kind, fs=rate, output="sos"), mono)
        power = uniform_filter1d(np.square(x, dtype=np.float64), int(0.02 * rate))

        def hit(k: int) -> float:
            return float(power[beat0 + int(round(k * beat)):beat0 + int(round(k * beat + 0.12 * rate))].max(initial=0.0))

        theirs = np.median([hit(k) for k in song])
        if theirs < 1e-6:                                   # -60 dB: the song has nothing in this band
            continue
        drops.append(10 * np.log10(theirs / (np.median([hit(k) for k in mine]) + 1e-12)))
    if len(drops) < 2 or min(drops) < STEP_DB:
        return []
    return [{"check": "level_step", "bar": intro_bars + 1,
             "what": f"the intro's hits are {min(drops):.1f} dB or more under the same hits of the song, in every band"}]


def _second_hit(mono, rate, beat, beat0, intro_bars, last_beat) -> list[dict]:
    mine = range((intro_bars - 1) * BEATS)
    song = range(intro_bars * BEATS, min(last_beat, (intro_bars + SONG_BARS_USED) * BEATS))
    if len(song) < MIN_SONG_BARS * BEATS or not mine:
        return []
    low = sosfiltfilt(butter(4, 150.0, "lowpass", fs=rate, output="sos"), mono)
    loud = np.sqrt(np.maximum(uniform_filter1d(np.square(low, dtype=np.float64), int(0.02 * rate)), 0.0))
    ms = rate / 1000.0
    lags = np.arange(-40, 141)

    def shape(beats) -> np.ndarray:
        rows = []
        for k in beats:
            at = np.clip((beat0 + k * beat + lags * ms).astype(int), int(5 * ms), len(loud) - 1)
            rows.append(np.maximum(loud[at] - loud[at - int(5 * ms)], 0.0))
        found = np.mean(rows, axis=0)
        return found / (found.max() + 1e-12)

    ours, theirs = shape(mine), shape(song)
    apart = np.abs(lags - lags[theirs.argmax()]) >= HIT_APART_MS
    near = np.max([np.roll(theirs, s) for s in range(-8, 9)], axis=0)        # the song's own attacks, a little slack
    excess = np.where(apart, ours - near, 0.0)
    if excess.max() < HIT_EXCESS:
        return []
    return [{"check": "second_hit", "bar": 1,
             "what": f"the intro's beats carry a second low hit {lags[excess.argmax()] - lags[theirs.argmax()]:+d} ms "
                     "from the beat, which the song's beats do not"}]


def findings(mono: np.ndarray, rate: int, bpm: float, intro_bars: int, beat0: int) -> list[dict]:
    beat = _beat(bpm, rate)
    last_beat = int((len(mono) - beat0) // beat)
    return [f for check in (_bar_phase, _foreign_tones, _level_step, _second_hit)
            for f in check(mono, rate, beat, beat0, intro_bars, last_beat)]
