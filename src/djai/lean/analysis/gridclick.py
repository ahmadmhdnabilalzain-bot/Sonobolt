"""Click-track render of an analysed grid (BUILD-LIST item 6; sources 356 F6, 361 18).

A way to *hear* whether the grid is on the beat: a short click at every beat, a louder and higher one on bar 1.
This module renders the WAV (and mixes it over audio); the site's WebAudio scheduling of the same clicks is out of
scope here.

Click placement is exact: the first sample of a click for beat time ``t`` is sample ``round(t * rate)``, so a test
(or a listener's tool) can read the grid back from the render. Clicks are a cosine burst with a fast exponential
decay (the first sample is the peak), 1 kHz on beats and 1.5 kHz on bar 1, 25 ms long.

Limits: a click shows the grid, not whether the grid is right; judging that is ``gridaudit`` (automated) or a
listener. Beats past the end of the render are dropped; a click that would run past the end is truncated.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

BEAT_HZ, BAR_HZ = 1000.0, 1500.0
BEAT_GAIN, BAR_GAIN = 0.35, 0.9
CLICK_MS = 25.0
DECAY_MS = 5.0


def _click(freq: float, rate: int, gain: float) -> np.ndarray:
    n = max(2, int(round(CLICK_MS * 1e-3 * rate)))
    t = np.arange(n) / rate
    return (gain * np.cos(2 * np.pi * freq * t) * np.exp(-t / (DECAY_MS * 1e-3))).astype(np.float32)


def render(beats, rate: int, duration_s: float | None = None, *, downbeat_beat_index=None,
           beats_per_bar: int = 4, lead_ms: float = 0.0) -> np.ndarray:
    """Mono float32 click track. ``downbeat_beat_index`` = indices into ``beats`` of the bar-1 beats (default:
    every ``beats_per_bar``-th beat from 0). ``lead_ms`` shifts every click later by that much (the
    ``timeline.playback_lead_ms`` of a decoder that does not trim); 0 = the analysis timeline."""
    beats = np.asarray(beats, float)
    end = beats[-1] + 0.1 if duration_s is None and len(beats) else (duration_s or 0.0)
    n = int(round(end * rate))
    out = np.zeros(n, np.float32)
    bar_set = set(int(i) for i in (downbeat_beat_index if downbeat_beat_index is not None
                                   else range(0, len(beats), beats_per_bar)))
    beat_c, bar_c = _click(BEAT_HZ, rate, BEAT_GAIN), _click(BAR_HZ, rate, BAR_GAIN)
    for i, t in enumerate(beats):
        s = int(round((t + lead_ms / 1000.0) * rate))
        if s < 0 or s >= n:
            continue
        c = bar_c if i in bar_set else beat_c
        m = min(len(c), n - s)
        out[s:s + m] += c[:m]
    return out


def click_positions(beats, rate: int, lead_ms: float = 0.0) -> np.ndarray:
    """The sample index of the first sample of each beat's click: ``round((t + lead) * rate)``."""
    return np.round((np.asarray(beats, float) + lead_ms / 1000.0) * rate).astype(np.int64)


def mix_over(audio: np.ndarray, rate: int, beats, *, downbeat_beat_index=None, beats_per_bar: int = 4,
             lead_ms: float = 0.0, click_gain: float = 1.0, audio_gain: float = 0.7) -> np.ndarray:
    """``audio`` (mono or (frames, channels)) at ``audio_gain`` with the click track on top, same shape, float32,
    clipped to [-1, 1]."""
    a = np.asarray(audio, np.float32)
    ck = render(beats, rate, len(a) / rate, downbeat_beat_index=downbeat_beat_index,
                beats_per_bar=beats_per_bar, lead_ms=lead_ms)
    ck = ck[:len(a)] if len(ck) >= len(a) else np.pad(ck, (0, len(a) - len(ck)))
    mix = audio_gain * a + click_gain * (ck[:, None] if a.ndim == 2 else ck)
    return np.clip(mix, -1.0, 1.0).astype(np.float32)


def write_wav(path: str | Path, beats, rate: int, duration_s: float | None = None, **kwargs) -> Path:
    """Render and write a 16-bit PCM WAV; returns the path. Output only, never over an input file."""
    import soundfile as sf
    path = Path(path)
    sf.write(str(path), render(beats, rate, duration_s, **kwargs), rate, subtype="PCM_16")
    return path
