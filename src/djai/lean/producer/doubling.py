"""An instrument laid quietly under the song's own recorded tune, on the recording's own strokes (DJAI-683, board row 20).

A score plays it as ``{"under": "melody", "song": [41, 57], "from": 49, "to": 65}`` on a track with a sound: the strokes of
the song's instrumental part between those song bars are read (where each begins, its pitch with its quarter tones, how
strong) and given to the sound at the same places of the bar, so that it moves with a take of the same bars. The renderer
sets the track ``UNDER_DB`` under the take it lies under; the score's ``level`` comes on top.

Never under the singer: a sung line copied onto an instrument was refused by the owner (DJAI-702).

Limits: strokes and pitches are estimates from a separated part. What the separator left of other instruments reads as
strokes too, a chord gives one pitch, and a soft or tied note is missed. Nothing here was judged by ear.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np

UNDER_DB = 7.5                 # under the recording it doubles (the owner's producer asks 6 to 9)
PARTS = ("melody",)
_HOP = 256
_LOW, _HIGH, _FINE = 48, 96, 0.1          # MIDI read, and the step between two candidates


def pitch_of(segment: np.ndarray, rate: int) -> float | None:
    """The pitch (MIDI, with its cents) that has the most in its first six overtones; None for what has none."""
    size = 1 << 16
    if len(segment) < rate // 50:
        return None
    spec = np.abs(np.fft.rfft(segment * np.hanning(len(segment)), size))
    if spec.max() <= 1e-6:
        return None
    midis = np.arange(_LOW, _HIGH + _FINE, _FINE)
    first = 440.0 * 2.0 ** ((midis - 69) / 12) * size / rate
    at = np.arange(len(spec))
    score = sum(np.interp(k * first, at, spec) / k ** 0.5 for k in range(1, 7))
    # a candidate an octave below the right one collects the same overtones as its even ones: ask its odd ones to be there
    odd = sum(np.interp(k * first, at, spec) for k in (1, 3, 5))
    even = sum(np.interp(k * first, at, spec) for k in (2, 4, 6))
    score = score * np.where(odd < 0.15 * even, 0.5, 1.0)
    return float(midis[int(np.argmax(score))])


def strokes(mono: np.ndarray, rate: int) -> list[tuple[float, float, float, float]]:
    """``(start s, length s, MIDI, level dB)`` of every stroke of an instrument's part."""
    import librosa

    mono = np.asarray(mono, np.float32)
    lead = rate // 10                      # a little silence in front, or a stroke on the first sample is not seen as one
    found = librosa.onset.onset_detect(y=np.concatenate([np.zeros(lead, np.float32), mono]), sr=rate, hop_length=_HOP,
                                       units="samples", backtrack=False) - lead
    starts = []
    for s in found:
        near = np.abs(mono[max(s - int(0.04 * rate), 0):max(s + int(0.03 * rate), 0)])
        if len(near) and near.max() > 1e-4:         # where it is first a third of the way up: the stroke itself
            starts.append(max(s - int(0.04 * rate), 0) + int(np.argmax(near > 0.33 * near.max())))
    out = []
    for i, s in enumerate(starts):
        end = starts[i + 1] if i + 1 < len(starts) else len(mono)
        end = min(end, s + 2 * rate)
        if end - s < int(0.04 * rate):
            continue
        heard = mono[s + int(0.01 * rate):min(end, s + int(0.2 * rate))]
        level = float(10 * np.log10(np.mean(np.square(heard, dtype=np.float64)) + 1e-12))
        midi = pitch_of(heard, rate)
        if midi is not None:
            out.append((s / rate, (end - s) / rate, midi, level))
    if not out:
        return out
    loudest = max(x[3] for x in out)
    return [x for x in out if x[3] > loudest - 24.0]


@lru_cache(maxsize=16)
def _read(data: bytes, rate: int) -> list:
    return strokes(np.frombuffer(data, np.float32), rate)


def rows(material, a: float, b: float) -> list[tuple[float, float, float, float, float, float]]:
    """The strokes of the instrumental part in song bars ``a`` to ``b`` as rows of a clip: (bar from 1, step from 1 in
    sixteenths, length in sixteenths, MIDI, velocity, 0)."""
    from .material import STEMS
    from .score import midi as midi_of      # deferred: the score names this module

    song = material.song
    mono = song.read(STEMS["melody"], int(round(song.at(a))), int(round(song.at(b)))).mean(axis=1).astype(np.float32)
    found = _read(mono.tobytes(), song.rate)
    if not found:
        return []
    bar_s = 4 * 60.0 / song.bpm
    strong = float(np.percentile([x[3] for x in found], 90))
    figure = getattr(material, "figure", None)
    agreed = [((n[0] - 1) * 16 + n[1] - 1, midi_of(n[3])) for n in figure["raw"]] if figure else []
    middle = float(np.median([p for _, p in agreed] or [x[2] for x in found]))
    out = []
    for start, length, midi, level in found:
        bar = int(start / bar_s + 1e-9)
        pitch = _agreed(agreed, figure, (a - 1) * 16 + start / bar_s * 16) if agreed else None
        if pitch is None:                   # read here alone: an octave that strays from the tune is folded back to it
            pitch = midi - 12 * np.floor((midi - middle + 6) / 12)
            near = min((p for _, p in agreed), key=lambda p: abs(p - pitch), default=pitch)
            if abs(near - pitch) <= 0.6:    # a note of the figure read a little off: its quarter tone is the agreed one
                pitch = near
        out.append((bar + 1, (start / bar_s - bar) * 16 + 1, length / bar_s * 16, float(pitch),
                    float(np.clip(0.8 + (level - strong) / 30, 0.4, 0.95)), 0.0))
    return out


def _agreed(notes: list, figure: dict, at: float) -> float | None:
    """The pitch the song's figure has here: ``at`` in sixteenths from the song's bar 1. Where the stroke lies in a pass of the
    figure and within a sixteenth of one of its notes, that note, which all the passes agreed on; else None."""
    for first in figure["where"]:
        phase = at - (first - 1) * 16
        if -0.5 <= phase < figure["bars"] * 16 - 0.5:
            step, pitch = min(notes, key=lambda n: abs(n[0] - phase))
            return pitch if abs(step - phase) <= 1.0 else None
    return None
