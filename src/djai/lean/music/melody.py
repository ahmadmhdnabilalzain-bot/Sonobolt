"""Melody contours on the beat grid: lead vocal (pYIN) and main riff (salience tracking).

Vocal. Method: librosa pYIN on the vocal stem; each step (a 16th note) takes the median pitch of its
voiced frames, in MIDI numbers, NaN when unvoiced. Limits: follows one voice, so doubled or stacked
vocals read as whichever partial wins; separation bleed can read as singing; octave errors happen,
so compare by pitch class. Rap and speech give an unstable contour, not a tune.

Riff. Method: harmonic-summed CQT of the melody stem (MVSEP/Demucs "other", which holds every
pitched instrument but bass and vocals), sustained pitches removed so a moving line beats a pad, then
a Viterbi path favouring small steps. ``find_riff`` then takes the bar-aligned chunk that covers the
most bars by repeating. Limits: it is a guess at the line that stands out, polyphony has no single
truth, and vocal bleed in the stem can win. A loop heard only once or a drone returns no riff, yet all
40 songs of the set returned one, so a riff being present says little: read ``coverage_bars``.

Measured on tiny AAM's held-out songs (instruments, not singing), at the step of each known note: pYIN
on the melody alone was within half a semitone on 83 % of voiced notes; the line tracker over the chord
parts had the pitch class on 55 % (chance 8 %). No melody truth exists for the set's songs.
"""
from __future__ import annotations

import librosa
import numpy as np
from scipy.ndimage import median_filter

STEPS_PER_BEAT = 4
PITCH_SR = 16000
PITCH_HOP = 320
PITCH_FMIN = 65.4       # C2
PITCH_FMAX = 1046.5     # C6
VOICED_MIN_PROB = 0.5
RIFF_FMIN_MIDI = 48     # C3
RIFF_OCTAVES = 4
RIFF_HARMONICS = (1, 2, 3, 4)
RIFF_HARMONIC_DECAY = 0.7
RIFF_SUSTAIN_BEATS = 4  # a pitch held this long counts as a pad, not a line
RIFF_SILENT_DB = -30.0
RIFF_JUMP_COST = 0.02   # salience given up per semitone of melodic jump
RIFF_MIN_VOICED = 0.5   # share of a chunk's steps that must have pitch
RIFF_MIN_PITCH_CLASSES = 3
RIFF_MATCH = 0.7        # share of steps within a semitone for two chunks to be one riff
RIFF_MIN_REPEATS = 2


def step_edges(beats: np.ndarray, end_s: float, steps_per_beat: int = STEPS_PER_BEAT) -> np.ndarray:
    """Step boundary times: each beat cut evenly, ``len(beats) * steps_per_beat + 1`` values."""
    edges = np.append(beats, end_s)
    pts = [np.linspace(a, b, steps_per_beat, endpoint=False) for a, b in zip(edges[:-1], edges[1:])]
    return np.append(np.concatenate(pts), end_s)


def vocal_steps(y: np.ndarray, sr: int, beats: np.ndarray, end_s: float) -> np.ndarray:
    """MIDI pitch per step (NaN = unvoiced) of a monophonic stem."""
    y16 = librosa.resample(y, orig_sr=sr, target_sr=PITCH_SR)
    f0, _, prob = librosa.pyin(y16, fmin=PITCH_FMIN, fmax=PITCH_FMAX, sr=PITCH_SR, frame_length=1024,
                               hop_length=PITCH_HOP, center=True)
    midi = np.where(prob >= VOICED_MIN_PROB, librosa.hz_to_midi(np.nan_to_num(f0, nan=1.0)), np.nan)
    midi[np.isnan(f0)] = np.nan
    times = librosa.frames_to_time(np.arange(len(midi)), sr=PITCH_SR, hop_length=PITCH_HOP)
    edges = np.searchsorted(times, step_edges(beats, end_s))
    out = np.full(len(edges) - 1, np.nan)
    for i, (a, b) in enumerate(zip(edges[:-1], edges[1:])):
        seg = midi[a:max(b, a + 1)]
        if seg.size and np.isfinite(seg).any():
            out[i] = np.nanmedian(seg)
    return out


def riff_steps(y: np.ndarray, sr: int, beats: np.ndarray, end_s: float) -> np.ndarray:
    """MIDI pitch per step (NaN = silent) of the line that stands out in a polyphonic stem."""
    hop = 256
    n_bins = 12 * (RIFF_OCTAVES + 2)
    cqt = np.abs(librosa.cqt(y, sr=sr, hop_length=hop, fmin=librosa.midi_to_hz(RIFF_FMIN_MIDI), n_bins=n_bins,
                             bins_per_octave=12))
    edges = np.minimum(librosa.time_to_frames(step_edges(beats, end_s), sr=sr, hop_length=hop), cqt.shape[1])
    s = np.stack([cqt[:, a:max(b, a + 1)].mean(axis=1) if a < cqt.shape[1] else np.zeros(n_bins)
                  for a, b in zip(edges[:-1], edges[1:])], axis=1)
    level = s.sum(axis=0)
    level_db = 20 * np.log10(level / (np.percentile(level, 95) + 1e-12) + 1e-9)
    n_pitch = 12 * RIFF_OCTAVES
    sal = np.zeros((n_pitch, s.shape[1]))
    for h in RIFF_HARMONICS:
        shift = int(round(12 * np.log2(h)))
        sal += RIFF_HARMONIC_DECAY ** (h - 1) * s[shift:shift + n_pitch]
    sal = np.maximum(sal - median_filter(sal, size=(1, 2 * RIFF_SUSTAIN_BEATS * STEPS_PER_BEAT + 1)), 0.0)
    sal /= sal.max(axis=0, keepdims=True) + 1e-9
    jump = RIFF_JUMP_COST * np.abs(np.arange(n_pitch)[:, None] - np.arange(n_pitch)[None, :])
    delta = sal[:, 0].copy()
    back = np.zeros(sal.shape, dtype=np.int32)
    for t in range(1, sal.shape[1]):
        cand = delta[:, None] - jump
        back[:, t] = cand.argmax(axis=0)
        delta = cand.max(axis=0) + sal[:, t]
    path = np.zeros(sal.shape[1], dtype=np.int32)
    path[-1] = int(delta.argmax())
    for t in range(sal.shape[1] - 1, 0, -1):
        path[t - 1] = back[path[t], t]
    out = RIFF_FMIN_MIDI + path.astype(float)
    out[level_db < RIFF_SILENT_DB] = np.nan
    return out


def bar_step_starts(bars: np.ndarray, beats: np.ndarray) -> np.ndarray:
    """First step index of each bar."""
    return np.searchsorted(beats, bars - 1e-3) * STEPS_PER_BEAT


def pitch_class_match(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Per step: are two contours within a semitone, modulo the octave? NaN pairs give False."""
    d = np.abs(a - b) % 12
    with np.errstate(invalid="ignore"):
        return np.minimum(d, 12 - d) <= 1


def find_riff(steps: np.ndarray, bar_starts: np.ndarray, chunk_bars: tuple[int, ...] = (1, 2, 4)) -> dict | None:
    """Most-repeated bar-aligned contour chunk. ``coverage_bars`` = bars it fills. None if nothing repeats.
    ponytail: tests every chunk against every bar (O(bars^2)); fine for songs, not for long sets."""
    best = None
    n_bars = len(bar_starts) - 1
    for length in chunk_bars:
        for s in range(n_bars - length + 1):
            a = steps[bar_starts[s]:bar_starts[s + length]]
            voiced = np.isfinite(a)
            if not a.size or voiced.mean() < RIFF_MIN_VOICED or len(set(np.round(a[voiced]) % 12)) < RIFF_MIN_PITCH_CLASSES:
                continue
            hits, j = [], 0
            while j <= n_bars - length:
                b = steps[bar_starts[j]:bar_starts[j] + a.size]
                if b.size == a.size and pitch_class_match(a, b)[voiced].mean() >= RIFF_MATCH:
                    hits.append(j)
                    j += length
                else:
                    j += 1
            coverage = len(hits) * length
            if len(hits) >= RIFF_MIN_REPEATS and (best is None or coverage > best["coverage_bars"]):
                first = a[voiced][0]
                best = {"bars": length, "start_bar": s, "occurrences": hits, "coverage_bars": coverage,
                        "contour_semitones": [None if not np.isfinite(x) else round(float(x - first), 1) for x in a]}
    return best
