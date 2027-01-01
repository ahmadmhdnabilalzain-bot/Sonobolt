"""Where a part of the song sounds inside a finished mix, without splitting the mix (method: the lead's, 1 January 2027).

The part and the mix are drawn alike, in remix time: 36 pitches an octave from 200 Hz up, each frame against its own octave,
so that level, EQ and most of what else plays count little. Every remix bar, with the one after it, is laid over the whole
part, at pitch moves of -3 to 3 semitones, and its best place kept. One such place proves nothing (another song's singer
"matches" most bars); what counts is a STRAIGHT LINE: 4 remix bars or more whose place in the song moves on by one bar a bar,
at one pitch. The lead's seven control runs with another song's singer or instruments gave no bar in a straight line.

A loop of a bar or two never makes such a line. Where the score names the song bars a remix bar was taken from, that one
place can be asked about instead (``want``).

Limits: a repeated chorus has several right places; a short cry under a full drop may be missed; a take stretched to half or
double time is not followed; a heuristic, no probability.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from scipy.fft import irfft, next_fast_len, rfft
from scipy.ndimage import uniform_filter1d
from scipy.signal import resample_poly

RATE, SIZE, HOP = 11025, 2048, 512
PITCHES = 200.0 * 2 ** (np.arange(4 * 36 + 3) / 36)
MOVES = range(-3, 4)                       # semitones
NEED, OFF = 4, 0.15                        # bars in a row; how far each step may be from one bar
QUIET = 35                                 # per cent of the part's frames, the quietest, that are left out
AS_GOOD = 0.97                             # of the best fit: the place a score names counts as matched when it fits this well


@dataclass(frozen=True)
class Run:
    first: int          # remix bar, counted from 0 at the start of the mix
    bars: int
    song: float         # song bar (from 1) at ``first``
    move: int           # semitones the remix stands over the song


def _frames(mono: np.ndarray, rate: int, hop: float) -> tuple[np.ndarray, np.ndarray]:
    """``(pictures, energy)``: one unit-length row a frame, and each frame's energy. ``hop`` may be a fraction of a sample."""
    g = math.gcd(RATE, rate)
    x = resample_poly(np.asarray(mono, np.float32), RATE // g, rate // g)
    starts = np.round(np.arange(int(len(x) / hop) + 1) * hop).astype(int)
    x = np.pad(x, (0, SIZE + int(hop)))
    window = np.hanning(SIZE).astype(np.float32)
    at = PITCHES * SIZE / RATE
    low = at.astype(int)
    part = (at - low).astype(np.float32)
    rows, energy = np.empty((len(starts), len(PITCHES)), np.float32), np.empty(len(starts), np.float32)
    frames = np.lib.stride_tricks.sliding_window_view(x, SIZE)
    for a in range(0, len(starts), 1024):
        cut = frames[starts[a:a + 1024]] * window
        mag = (np.abs(rfft(cut, axis=1, workers=-1)) * (2 / window.sum())).astype(np.float32)
        rows[a:a + 1024] = np.log1p(100 * (mag[:, low] * (1 - part) + mag[:, low + 1] * part))
        energy[a:a + 1024] = (cut ** 2).sum(axis=1)
    rows -= uniform_filter1d(rows, 36, axis=1)
    rows /= np.linalg.norm(rows, axis=1, keepdims=True) + 1e-9
    return rows, energy


class Mix:
    """A finished mix, drawn once, to look for parts of songs in."""

    def __init__(self, mono: np.ndarray, rate: int, bpm: float):
        self.bpm = bpm
        self.per_bar = 240.0 / bpm * RATE / HOP                    # frames of a remix bar
        self.rows, energy = _frames(mono, rate, HOP)
        self.rows[energy < 1e-6] = 0
        self.bars = int(round(len(mono) / rate * bpm / 240.0))

    def places(self, part: np.ndarray, rate: int, song_bpm: float, want: dict[int, tuple[float, int]] | None = None,
               matched: set[int] | None = None) -> list[tuple[float, int] | None]:
        """For each remix bar, the best place ``(song bar from 1, move)`` of the part; None where the mix says nothing.
        ``want``: where a score says a bar comes from, ``{bar: (song bar, move)}``; a bar whose named place fits as well as
        the best is put into ``matched``. Only then does a single bar count: it was asked about one place, not searched for
        among thousands."""
        rows, energy = _frames(part, rate, HOP * self.bpm / song_bpm)          # the part in remix time
        rows[energy <= max(float(np.percentile(energy, QUIET)), 1e-6)] = 0
        width = int(round(2 * self.per_bar))
        size = next_fast_len(len(rows) + width, real=True)
        whole = rfft(rows, size, axis=0, workers=-1)
        def fit(piece: np.ndarray) -> np.ndarray:                    # how well it sits at every move and place of the part
            seen = np.conj(rfft(piece, size, axis=0, workers=-1))
            across = np.stack([(np.roll(seen, -3 * move, axis=1) * whole).sum(axis=1) for move in MOVES])
            return irfft(across, size, axis=1, workers=-1)[:, :len(rows)]

        out: list[tuple[float, int] | None] = []
        for bar in range(self.bars):
            a = int(round(bar * self.per_bar))
            piece = self.rows[a:a + width]
            if not np.any(piece):
                out.append(None)
                continue
            fits = fit(piece)
            best = float(fits.max())
            if best <= 0:
                out.append(None)
                continue
            if want and bar in want and matched is not None:
                song_bar, move = want[bar]
                # where the take ends with this bar (a loop's joint), two bars would run into something else: ask for one
                here = fits if want.get(bar + 1) == (song_bar + 1, move) else fit(self.rows[a:a + int(round(self.per_bar))])
                at = int(round((song_bar - 1) * self.per_bar))
                near = here[move + 3, max(at - 2, 0):at + 3] if -3 <= move <= 3 else here[:0]
                if near.size and float(near.max()) >= AS_GOOD * float(here.max()) > 0:
                    matched.add(bar)
            move, lag = np.unravel_index(int(np.argmax(fits)), fits.shape)
            out.append((1 + lag / self.per_bar, int(move) - 3))
        return out


def straight(places: list) -> list[Run]:
    """The runs of ``NEED`` bars or more whose place moves on by one bar a bar at one pitch."""
    runs, start = [], 0
    for k in range(1, len(places) + 1):
        a, b = places[k - 1], places[k] if k < len(places) else None
        if a is not None and b is not None and a[1] == b[1] and abs(b[0] - a[0] - 1) <= OFF:
            continue
        if k - start >= NEED and places[start] is not None:
            runs.append(Run(start, k - start, places[start][0], places[start][1]))
        start = k
    return runs
