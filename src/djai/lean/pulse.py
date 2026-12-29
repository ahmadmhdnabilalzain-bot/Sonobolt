"""The steady pulse of a recording, read from its drum and bass attacks alone (DJAI-538).

A beat tracker can follow something else than what is played, and the build then bends the song onto it. Here the onset
curve of the drums in three bands and of the bass is correlated with itself: a tempo scores by how well the curve repeats
after one, two, four and eight of its beats. The reading is taken over the whole song and over each fifth of it; a song
whose fifths agree has one steady tempo. Half and double time score alike where the pattern does: the score names the
pulse, the choice among them is the caller's.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.signal import butter, find_peaks, sosfiltfilt

from .one_tempo import attacks

FRAME_HZ = 200
BPM_SPAN = (60.0, 180.0)
BPM_STEP = 0.1
REPEATS = ((1, 1.0), (2, 1.0), (4, 2.0), (8, 1.0))          # (beats, weight): a score of 5 is a perfect repeat
BANDS = ((None, 150.0), (150.0, 1200.0), (1200.0, 8000.0))  # Hz, on the drums
PARTS = 5
CLEAR = 0.9                # a pulse scoring less than this is not clear enough to set a tempo
AGREE = 0.01               # fifths this close in tempo are one tempo


@dataclass(frozen=True)
class Pulse:
    bpm: float
    score: float
    parts: tuple[float, ...]          # the tempo of each fifth that could be read
    steady: bool                      # every fifth agrees with the whole (as it is, or halved or doubled)
    others: tuple[tuple[float, float], ...]     # the next candidates, (bpm, score)

    @property
    def clear(self) -> bool:
        return self.steady and self.score >= CLEAR


NAMED_AT_LEAST = 4           # tracked downbeats on grid beats before they may place beat one


def onsets(drums: np.ndarray, rate: int, bass: np.ndarray | None = None) -> np.ndarray:
    """Rise of log energy at ``FRAME_HZ``, summed over the drum bands and the bass."""
    edges = (np.arange(int(len(drums) * FRAME_HZ / rate) + 1) * rate / FRAME_HZ).astype(int)      # no rounded hop
    mono = drums.mean(axis=1) if drums.ndim == 2 else drums
    signals = []
    for low, high in BANDS:
        high = min(high, rate / 2 * 0.95)
        kind, at = ("lowpass", high) if low is None else ("bandpass", (low, high))
        signals.append(sosfiltfilt(butter(4, at, kind, fs=rate, output="sos"), mono))
    if bass is not None:
        signals.append(bass.mean(axis=1) if bass.ndim == 2 else bass)
    total = np.zeros(len(edges) - 1)
    for x in signals:
        energy = np.add.reduceat(np.asarray(x[: edges[-1]], float) ** 2, edges[:-1]) / np.diff(edges)
        level = np.log1p(energy / (energy.mean() + 1e-12))
        total += np.maximum(np.diff(level, prepend=level[:1]), 0.0)
    return total


_SPREAD = np.hanning(9)[1:-1] / np.hanning(9)[1:-1].sum()


def scores(curve: np.ndarray, bpms: np.ndarray) -> np.ndarray:
    """How well ``curve`` repeats at each tempo (0 to 5)."""
    x = np.convolve(curve, _SPREAD, mode="same")        # a hit a frame or two off still counts, and no bias to frames
    x = x - x.mean()
    power = float(x @ x)
    if power <= 0:
        return np.zeros(len(bpms))
    size = 1 << int(np.ceil(np.log2(2 * len(x))))
    auto = np.fft.irfft(np.abs(np.fft.rfft(x, size)) ** 2, size)[: len(x)] / power
    lags = np.arange(len(auto))
    out = np.zeros(len(bpms))
    for beats, weight in REPEATS:
        out += weight * np.interp(beats * 60.0 / bpms * FRAME_HZ, lags, auto, right=0.0)
    return out


def _best(curve: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    bpms = np.arange(BPM_SPAN[0], BPM_SPAN[1] + BPM_STEP / 2, BPM_STEP)
    return bpms, scores(curve, bpms)


def _same(a: float, b: float) -> bool:
    return any(abs(a * f / b - 1.0) <= AGREE for f in (0.5, 1.0, 2.0))


def read(drums: np.ndarray, rate: int, bass: np.ndarray | None = None) -> Pulse:
    curve = onsets(drums, rate, bass)
    bpms, found = _best(curve)
    top = int(np.argmax(found))
    peaks = find_peaks(found, distance=int(2 / BPM_STEP))[0]
    others = sorted(((float(bpms[i]), float(found[i])) for i in peaks if i != top), key=lambda p: -p[1])[:3]
    parts = []
    for piece in np.array_split(curve, PARTS):
        if piece.sum() > 0.2 * curve.sum() / PARTS:
            _, here = _best(piece)
            parts.append(float(bpms[int(np.argmax(here))]))
    bpm = float(bpms[top])
    steady = len(parts) >= PARTS - 1 and all(_same(p, bpm) for p in parts)
    return Pulse(round(bpm, 1), float(found[top]), tuple(round(p, 1) for p in parts), steady, tuple(others))


def score_at(drums: np.ndarray, rate: int, bpm: float, bass: np.ndarray | None = None) -> float:
    """The score of one tempo: near 0 when a finished file does not repeat at its own tempo."""
    return float(scores(onsets(drums, rate, bass), np.array([bpm]))[0])


def kick_drift(drums: np.ndarray, rate: int, bpm: float, beat1_s: float) -> float:
    """Milliseconds between the earliest and the latest place, by 8 bars, of the low hits against the plain grid a DJ
    program lays from the tempo and bar 1. 0 where too little is played to say."""
    mono = drums.mean(axis=1) if drums.ndim == 2 else drums
    low = sosfiltfilt(butter(4, BANDS[0][1], "lowpass", fs=rate, output="sos"), mono).astype(np.float32)
    times, strengths = attacks(np.stack([low, low], 1), rate)
    if not len(times):
        return 0.0
    u = (times[strengths > np.median(strengths)] - beat1_s) * bpm / 60.0
    at = np.round(u)
    on = (np.abs(u - at) < 0.2) & (at >= 0)
    block, late = (at[on] // 32).astype(int), (u - at)[on] * 60000.0 / bpm
    medians = [float(np.median(late[block == b])) for b in np.unique(block) if (block == b).sum() >= 8]
    return max(medians) - min(medians) if len(medians) > 1 else 0.0


def same_tempo(a: float, b: float, within: float = AGREE) -> bool:
    """Whether two tempos count one pulse: equal, double or half. A grid 1 % off is a beat out in under a minute."""
    return any(abs(a * f / b - 1.0) <= within for f in (0.5, 1.0, 2.0))


def grid(drums: np.ndarray, rate: int, bpm: float, bass: np.ndarray | None = None,
         low_hz: float = BANDS[0][1], downbeats_s: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray]:
    """``(beats s, downbeats s)`` of a steady pulse at ``bpm``: the place in the beat where the onsets fall, and as
    beat one the beat of four a tracker's ``downbeats_s`` name (``named_one``), so that both maps of a song start their
    bars on the same played beat; where they name none, the beat holding the most low onsets."""
    curve = onsets(drums, rate, bass)
    at = np.arange(len(curve))
    wide = np.convolve(curve, _SPREAD, mode="same")

    def fit(tempo: float) -> tuple[float, int, float]:
        period = 60.0 / tempo * FRAME_HZ
        held = [float(np.interp(np.arange(p, len(wide), period), at, wide).sum()) for p in range(int(period))]
        return max(held), int(np.argmax(held)), period

    # the reading is to a tenth of a beat a minute: over a whole song that drifts by a beat, so it is made finer here
    _, phase, period = max((fit(t) for t in np.arange(bpm * 0.994, bpm * 1.006, bpm * 0.0001)), key=lambda f: f[0])
    beats = np.arange(phase, len(curve), period) / FRAME_HZ
    mono = drums.mean(axis=1) if drums.ndim == 2 else drums
    low = onsets(sosfiltfilt(butter(4, low_hz, "lowpass", fs=rate, output="sos"), mono), rate)
    held = np.interp(beats * FRAME_HZ, np.arange(len(low)), low)
    first = named_one(beats, downbeats_s)
    if first is None:
        first = max(range(4), key=lambda k: float(held[k::4].sum()))
    return beats, beats[first::4]


def named_one(beats: np.ndarray, downbeats_s: np.ndarray | None) -> int | None:
    """The beat of four of a grid on which most tracked downbeats lie, or None where they do not say: fewer than
    ``NAMED_AT_LEAST`` of them within a quarter beat of a grid beat, or no beat of four holding half of those."""
    downs = np.asarray([] if downbeats_s is None else downbeats_s, float)
    if len(beats) < 2 or not len(downs):
        return None
    period = float(beats[1] - beats[0])
    place = (downs - beats[0]) / period
    at = np.round(place)
    on = at[(np.abs(place - at) < 0.25) & (at >= 0) & (at < len(beats))].astype(int) % 4
    if len(on) < NAMED_AT_LEAST:
        return None
    votes = np.bincount(on, minlength=4)
    return int(votes.argmax()) if 2 * votes.max() > len(on) else None
