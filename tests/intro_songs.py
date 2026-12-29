"""Synthetic songs with an intro made of their own loop, for the measures: chords that change each bar, kick, snare on 2
and 4, hats, bass, a voice after the entry. ``TUNING`` songs set the thresholds; ``JUDGING`` songs differ from them in
tempo, key, chords and drums, and are only judged."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

RATE = 44100
MAJOR = ((0, 4, 7), (7, 11, 2), (9, 0, 4), (5, 9, 0))          # I V vi IV, semitones over the key
MINOR = ((0, 3, 7), (8, 0, 3), (3, 7, 10), (10, 2, 5))         # i VI III VII
JAZZY = ((2, 5, 9), (7, 11, 2), (0, 4, 7), (9, 0, 4))          # ii V I vi


@dataclass(frozen=True)
class Style:
    bpm: float
    key: int                    # pitch class of the tonic, 0 = C
    chords: tuple
    kicks: tuple = (0, 1, 2, 3)
    hat: float = 0.06
    seed: int = 1


TUNING = (Style(120, 0, MAJOR), Style(90, 9, MINOR, (0, 2), 0.04, 2), Style(126, 5, JAZZY, (0, 1, 2, 3), 0.1, 3))
JUDGING = (Style(104, 2, MINOR, (0, 1, 2, 3), 0.05, 11), Style(132, 7, MAJOR, (0, 2), 0.08, 12),
           Style(96, 10, JAZZY, (0, 1, 2, 3), 0.03, 13), Style(115, 4, MAJOR, (0, 2, 3), 0.07, 14))


def _tone(freq: float, t: np.ndarray) -> np.ndarray:
    return sum(np.sin(2 * np.pi * freq * n * t) / n ** 2 for n in (1, 2, 3))


def parts(style: Style, bars: int = 24) -> dict:
    """``{"drums", "music", "voice"}``, mono, ``bars`` bars."""
    rng = np.random.default_rng(style.seed)
    beat = int(round(60 * RATE / style.bpm))
    t = np.arange(beat) / RATE
    attack = np.minimum(np.arange(beat) / (0.005 * RATE), 1.0)
    kick = np.sin(2 * np.pi * (50 * t + 2.0 * (1 - np.exp(-t * 40)))) * np.exp(-t * 25) * 0.4 * attack
    snare = rng.standard_normal(beat) * np.exp(-t * 30) * 0.12 * attack
    hat = np.diff(rng.standard_normal(beat // 2 + 1)) * np.exp(-t[:beat // 2] * 60) * style.hat * attack[:beat // 2]
    drums, music, voice = (np.zeros(bars * 4 * beat) for _ in range(3))
    fade = np.minimum(1.0, np.minimum(np.arange(4 * beat), np.arange(4 * beat)[::-1]) / (0.01 * RATE))
    bar_t = np.arange(4 * beat) / RATE
    for b in range(bars):
        chord = style.chords[b % len(style.chords)]
        for k in range(4):
            at = (b * 4 + k) * beat
            if k in style.kicks:
                drums[at:at + beat] += kick
            if k in (1, 3):
                drums[at:at + beat] += snare
            drums[at + beat // 2:at + beat // 2 + len(hat)] += hat
        at = slice(b * 4 * beat, (b + 1) * 4 * beat)
        music[at] += fade * sum(0.035 * _tone(261.63 * 2 ** (((style.key + n) % 12) / 12), bar_t) for n in chord)
        music[at] += fade * 0.08 * np.sin(2 * np.pi * 65.4 * 2 ** (((style.key + chord[0]) % 12) / 12) * bar_t)
        note = 523.25 * 2 ** (((style.key + chord[1]) % 12) / 12)
        voice[at] += fade * 0.08 * np.sin(2 * np.pi * note * bar_t + 3 * np.sin(2 * np.pi * 5 * bar_t))
    return {"drums": drums, "music": music, "voice": voice}


def finished(style: Style, intro_bars: int = 8) -> tuple[np.ndarray, int, int]:
    """``(file, beat0, entry)``: the song's four bars without the voice, twice, then the song."""
    p = parts(style)
    beat = int(round(60 * RATE / style.bpm))
    loop = (p["drums"] + p["music"])[:16 * beat]
    intro = np.tile(loop, intro_bars // 4)
    lead = np.zeros(441)
    audio = np.concatenate([lead, intro, p["drums"] + p["music"] + p["voice"]]).astype(np.float32)
    return audio, len(lead), len(lead) + len(intro)
