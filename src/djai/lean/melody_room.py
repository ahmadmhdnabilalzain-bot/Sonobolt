"""Room for the outgoing song in an intro (DJAI-505).

A DJ mixes an intro over the end of another song. An intro whose melody holds the middle of the spectrum from hit to
hit leaves nowhere for that song. The owner's reference intros drop well down between their hits there.

Method: in 13 third-octave bands from 250 Hz to 4 kHz, the level between the hits (the 20th percentile over time)
against the whole intro's level. Where a band stands above what nine in ten of the 40 references hold, the melody
layer alone comes down in that band by ``AMOUNT`` of what is over: it is thinned, never removed. ``AMOUNT`` is the
owner's choice by ear between 0.6 and 1 on one song, not a fitted number (DJAI-506).
Drums, bass and every other layer are untouched. The full melody is back by the end of the intro's last bar.

Limits: "room" is read from the spectrum, it is not a probability that a mix works; the references' intros were
measured from their first eight bars at the tempo they are labelled with.
"""

from __future__ import annotations

from dataclasses import replace

import numpy as np
from scipy.signal import resample_poly, stft

from .groove_types import Groove, Song

ANALYSIS_RATE = 22050
BANDS_HZ = tuple(250.0 * 2 ** (i / 3) for i in range(13))
# The 90th percentile of the 40 references, dB under the intro's whole level: a band above it is fuller than they are
ROOM_DB = (-23.4, -27.1, -26.8, -27.8, -30.2, -30.1, -30.5, -32.1, -31.2, -32.3, -35.3, -35.7, -37.4)
MIDDLE_ROOM_DB = -13.4  # ... the same for the 13 bands together: only an intro over this is touched
FLOOR_PERCENTILE = 20.0  # "between the hits"
LEVEL_FROM_HZ = 60.0
MAX_CUT_DB = 9.0  # the most a band may be over and still be followed; times ``AMOUNT`` it is the largest cut, 5.4 dB
AMOUNT = 0.6
STEPS = 8  # each closes most of what is left: a cut also lowers the level the bands are read against
STEP = 0.8
MELODY = "other"


def _spectrum(x: np.ndarray, rate: int) -> tuple[np.ndarray, np.ndarray]:
    mono = resample_poly(np.asarray(x, np.float64).mean(axis=1), ANALYSIS_RATE, rate)
    f, _, z = stft(mono, ANALYSIS_RATE, nperseg=1024, noverlap=768)
    return f, np.abs(z) ** 2


def between_hits(x: np.ndarray, rate: int) -> tuple[float, np.ndarray]:
    """``(middle, bands)``: the level between the hits of 223 Hz to 4.5 kHz and of each band, dB against the whole."""
    f, power = _spectrum(x, rate)
    whole = power[f > LEVEL_FROM_HZ].sum(axis=0).mean() + 1e-20
    edge = 2 ** (1 / 6)

    def floor(low: float, high: float) -> float:
        band = power[(f >= low) & (f < high)].sum(axis=0)
        return float(10 * np.log10(np.percentile(band, FLOOR_PERCENTILE) / whole + 1e-12))

    return floor(BANDS_HZ[0] / edge, BANDS_HZ[-1] * edge), np.array([floor(c / edge, c * edge) for c in BANDS_HZ])


def equalise(x: np.ndarray, rate: int, gains_db: np.ndarray) -> np.ndarray:
    """``x`` through a zero-phase equaliser with ``gains_db`` at ``BANDS_HZ``, flat an octave outside them."""
    pad = rate // 10
    padded = np.pad(np.asarray(x, np.float64), ((pad, pad), (0, 0)))
    f = np.fft.rfftfreq(len(padded), 1 / rate)
    points = np.log2(np.array([BANDS_HZ[0] / 2, *BANDS_HZ, BANDS_HZ[-1] * 2]))
    curve = np.interp(np.log2(np.maximum(f, 1.0)), points, np.array([0.0, *gains_db, 0.0]))
    out = np.fft.irfft(np.fft.rfft(padded, axis=0) * (10 ** (curve / 20))[:, None], len(padded), axis=0)
    return out[pad:-pad]


def make_room(groove: Groove, song: Song, *, amount: float = AMOUNT) -> tuple[Groove, dict]:
    """``groove`` with its melody thinned where it is fuller than the references, and what was done. The same groove
    when it leaves room already or has no melody layer. ``amount`` scales the cuts."""
    rate, bar = song.rate, int(round(song.bar))
    melody = groove.layers.get(MELODY)
    middle, bands = between_hits(groove.audio, rate)
    report = {"middle_db": round(middle, 1), "limit_db": MIDDLE_ROOM_DB, "cuts_db": None}
    if melody is None or middle <= MIDDLE_ROOM_DB or not np.any(melody):
        return groove, report
    cuts = np.zeros(len(BANDS_HZ))
    for _ in range(STEPS):
        thinned = equalise(melody, rate, cuts)
        over = between_hits(groove.audio + (thinned - melody), rate)[1] - np.array(ROOM_DB)
        cuts = np.clip(cuts - STEP * over, -MAX_CUT_DB, 0.0)
    cuts *= amount
    back = np.ones(len(melody))  # 1: thinned; 0: the song's own melody
    n = min(bar, len(back))
    back[-n:] = 0.5 * (1 + np.cos(np.linspace(0.0, np.pi, n)))
    change = ((equalise(melody, rate, cuts) - melody) * back[:, None]).astype(np.float32)
    out = replace(groove, audio=groove.audio + change, layers={**groove.layers, MELODY: melody + change})
    report |= {"cuts_db": {str(int(round(c))): round(float(g), 1) for c, g in zip(BANDS_HZ, cuts)},
               "after_db": round(between_hits(out.audio, rate)[0], 1)}
    out.report = {**groove.report, "melody_room": report}
    return out, report
