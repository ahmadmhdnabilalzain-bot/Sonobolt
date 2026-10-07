"""Generate a labelled artificial example; never claim it is a musical benchmark."""
from pathlib import Path

import numpy as np
import soundfile as sf


def make_demo(path: Path) -> Path:
    sr, duration = 44100, 32
    t = np.arange(sr * duration, dtype=np.float64) / sr
    beat_phase = np.mod(t, .5)
    kick = .35 * np.sin(2 * np.pi * (65 * beat_phase - 12 * beat_phase ** 2)) * np.exp(-beat_phase * 35)
    chords = np.zeros_like(t)
    for start, end, pitches in ((2, 16, [261.63, 329.63, 392]), (16, 30, [349.23, 440, 523.25])):
        mask = (t >= start) & (t < end)
        envelope = np.minimum(1, (t[mask] - start) * 4) * np.minimum(1, (end - t[mask]) * 4)
        chords[mask] = .035 * envelope * sum(np.sin(2 * np.pi * hz * t[mask]) for hz in pitches)
    active = (t >= 2) & (t < 30)
    left = (kick + chords) * active
    right = (kick + chords * .85) * active
    path.parent.mkdir(parents=True, exist_ok=True)
    # Even direct calls cannot replace an existing user file.
    with path.open('xb') as destination:
        sf.write(destination, np.column_stack([left, right]), sr, subtype='PCM_16', format='WAV')
    return path
