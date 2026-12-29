"""Made-up songs for the drill. Every part of every song sits at its own pitches, so a measurement can say which part of
which song sounds where. Nothing here says how anything sounds to a listener.

Each bar: a kick on every beat, a tick ("snare") on beats 2 and 4, a held bass, a held chord, and one "word" (a buzzy
tone, 0.6 s) on beat 1. Song 05 has its word on every beat instead, so that a voice can be followed beat by beat."""
from __future__ import annotations

import numpy as np

from djai.lean.booth.song import DeckSong

RATE = 44100
# song: (bpm, kick Hz, tick Hz, bass Hz, chord Hz, voice Hz)
PITCH = {      # "05" sounds at the pitches of "01"
    "01": (120.0, 50.0, 3200.0, 82.0, (440.0, 554.0, 659.0), 1000.0),
    "02": (120.0, 63.0, 4200.0, 98.0, (523.0, 622.0, 784.0), 1400.0),
    "03": (100.0, 57.0, 5200.0, 110.0, (494.0, 587.0, 740.0), 1150.0),
    "04": (120.0, 45.0, 6000.0, 73.0, (415.0, 494.0, 622.0), 1250.0),
}
BARS = 32


def _kit(no: str, cents: float = 0.0, words_per_bar: int = 1, name: str | None = None) -> DeckSong:
    bpm, kick_hz, tick_hz, bass_hz, chord_hz, voice_hz = PITCH[no]
    up = 2 ** (cents / 1200)
    beat = int(round(RATE * 60 / bpm))
    bar = 4 * beat
    n = BARS * bar + RATE
    t = np.arange(n) / RATE
    hit = np.arange(int(0.12 * RATE)) / RATE
    drums = np.zeros(n)
    for k in range(BARS * 4):
        a = k * beat
        drums[a:a + len(hit)] += 0.45 * np.sin(2 * np.pi * kick_hz * hit) * np.exp(-hit / 0.05)
        if k % 2:
            drums[a:a + len(hit)] += 0.12 * np.sin(2 * np.pi * tick_hz * hit) * np.exp(-hit / 0.03)
    u = np.arange(int((0.6 if words_per_bar == 1 else 0.3) * RATE)) / RATE
    ramp = np.clip(u / 0.003, 0, 1) * np.clip(u[::-1] / 0.02, 0, 1)
    word = sum(0.15 / h * np.sin(2 * np.pi * voice_hz * up * h * u) for h in (1, 2, 3)) * ramp
    voice = np.zeros(n)
    for k in range(BARS * words_per_bar):
        a = k * bar // words_per_bar
        voice[a:a + len(word)] += word
    parts = {"drums": drums, "bass": 0.12 * np.sin(2 * np.pi * bass_hz * up * t), "vocals": voice,
             "other": 0.05 * sum(np.sin(2 * np.pi * hz * up * t) for hz in chord_hz)}
    parts = {k: np.repeat(v[:, None], 2, 1).astype(np.float32) for k, v in parts.items()}
    low = parts["drums"] + parts["bass"]
    files = {"mix": sum(parts.values()), "instrumental": low + parts["other"], "beat_bass": low}
    song = DeckSong(name or no, bpm, 0, BARS, {**parts, **files}, fixed_trim=0.0)
    notes = [int(round(1200 * np.log2(hz / 440.0))) % 1200 for hz in chord_hz]
    song.__dict__["mode"] = {"kind": "major or minor", "tuning_cents": cents, "stands": 1.0, "notes": notes}
    return song


def songs() -> dict:
    """01 and 02 at 120 BPM, 03 at 100 BPM, 04 at 120 BPM and 35 cents sharp, 05 a copy of 01 with a word on every beat."""
    out = {no: _kit(no) for no in ("01", "02", "03")}
    out["04"] = _kit("04", cents=35.0)
    out["05"] = _kit("01", words_per_bar=4, name="05")
    return out
