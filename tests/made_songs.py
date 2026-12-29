"""Whole made-up songs with a known beat 1, for tests and for trying a build by hand (DJAI-538, 660).

``make(SONGS["w07"])`` gives 56 bars of drums, bass, melody and a voice of plain vowels, as stems whose first sample IS beat 1 of bar 1. ``sway`` pulls the
tempo the way a player might. ``python tests/made_songs.py OUT w07 s05`` writes ``OUT/<name>.wav`` and ``OUT/<name>/<stem>.wav``, the layout ``groove_build`` reads.

What each is good for: ``w07`` a dabke whose low drum also falls half a beat after the 1 (a build of 28 December 2026 came out half a beat off on songs like it);
``s05`` a syncopated low drum over a right grid (the start check called it half a beat off); ``s02`` low hits on the 1 and half a beat later; ``c09`` a plain four on the floor.

Limits: synthetic sounds, one groove throughout, no fills, no real voice. Nothing here says how a check does on a record.
"""
from __future__ import annotations

import sys
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfilt

RATE = 44100
# sixteen steps a bar: k kick, d low hand drum, s clap, t high hand drum, h hat
STYLES = {"dabke": {"d": "x.....x.x.......", "t": "..x.x...x.x.x...", "k": "x...x...x...x...", "h": "..x...x...x...x."},
          "funk": {"k": "x.x.......x..x..", "s": "....x..x.x..x...", "h": "x.x.x.x.x.x.x.x."},
          "hiphop": {"k": "x..x......x.....", "s": "....x.......x...", "h": "x.x.x.x.x.x.x.x."},
          "house": {"k": "x...x...x...x...", "s": "....x.......x...", "h": "..x...x...x...x."}}
SCALES = {"minor": (0, 2, 3, 5, 7, 8, 10), "bayati": (0, 1.5, 3, 5, 7, 8, 10)}
FORM = (("intro", 8, 0), ("verse", 16, 1), ("chorus", 8, 2), ("verse", 8, 1), ("chorus", 8, 2), ("outro", 8, 0))
VOWELS = {"a": (750, 1200, 2600), "i": (300, 2300, 3000), "o": (500, 850, 2500), "e": (480, 1900, 2600)}


@dataclass(frozen=True)
class Made:
    bpm: float
    root: int                      # semitones over A1
    scale: str
    style: str
    sway: float = 0.0              # share the tempo is pulled either way, over 50 seconds


SONGS = {"w07": Made(112, 2, "bayati", "dabke"), "s05": Made(100, 0, "minor", "funk"), "s02": Made(92, 0, "minor", "hiphop"),
         "c09": Made(122, 0, "minor", "house"), "v09": Made(122, 0, "minor", "house", sway=0.044)}


def _band(x: np.ndarray, lo: float, hi: float) -> np.ndarray:
    return sosfilt(butter(2, (lo, hi), "bandpass", fs=RATE, output="sos"), x)


def _hits() -> dict[str, np.ndarray]:
    t = np.arange(int(0.25 * RATE)) / RATE
    noise = np.random.default_rng(1).standard_normal(len(t))
    return {"k": 0.9 * np.sin(2 * np.pi * (50 * t + 2.5 * (1 - np.exp(-t / 0.02)))) * np.exp(-t / 0.09),
            "d": 0.8 * np.sin(2 * np.pi * (72 * t + 1.2 * (1 - np.exp(-t / 0.02)))) * np.exp(-t / 0.12),
            "s": 0.35 * _band(noise, 900, 7000) * np.exp(-t / 0.06) + 0.25 * np.sin(2 * np.pi * 190 * t) * np.exp(-t / 0.05),
            "t": 0.3 * _band(noise, 1500, 9000) * np.exp(-t / 0.025) + 0.2 * np.sin(2 * np.pi * 420 * t) * np.exp(-t / 0.03),
            "h": 0.12 * _band(noise, 7000, 16000) * np.exp(-t / 0.02)}


def _sung(hz: float, seconds: float, vowel: str) -> np.ndarray:
    t = np.arange(int(seconds * RATE)) / RATE
    source = 2 * ((np.cumsum(hz * (1 + 0.008 * np.sin(2 * np.pi * 5.5 * t) * (t > 0.15))) / RATE) % 1) - 1
    y = sum(g * _band(source, 0.88 * q, 1.12 * q) for q, g in zip(VOWELS[vowel], (1, 0.6, 0.3), strict=True))
    return y * np.clip(t / 0.008, 0, 1) * np.clip((seconds - t) / 0.04, 0, 1)


def _lay(track: np.ndarray, at_s: float, sound: np.ndarray) -> None:
    at = int(round(at_s * RATE))
    track[at:at + len(sound)] += sound[:max(0, len(track) - at)]


def make(song: Made) -> dict[str, np.ndarray]:
    """``{"mix", "drums", "bass", "vocals", "other"}``, stereo float32 at 44.1 kHz."""
    beat = 60.0 / song.bpm
    bars = sum(n for _, n, _ in FORM)
    parts = {name: np.zeros(int((bars * 4 * beat + 0.1) * RATE)) for name in ("drums", "bass", "vocals", "other")}
    steps, base, hits = SCALES[song.scale], 55 * 2 ** (song.root / 12), _hits()
    chords = (0, 5, 3, 4) if song.scale == "minor" else (0, 0, 3, 0)

    def note(degree: int) -> float:
        return base * 2 ** ((steps[degree % 7] + 12 * (degree // 7)) / 12)
    first = 0
    for label, count, energy in FORM:
        for k in range(count):
            start = (first + k) * 4 * beat
            for kind, pattern in STYLES[song.style].items():
                for i in np.flatnonzero([c == "x" for c in pattern]):
                    if not (label == "outro" and kind == "s" and k >= 4):
                        _lay(parts["drums"], start + i * beat / 4, hits[kind] * (0.7 if energy else 0.6))
            degree = chords[k // (1 if count < 16 else 2) % 4]
            if energy or label == "outro":
                for i in (0, 7, 10) if song.style == "hiphop" else (0, 4, 6, 8, 12, 14):
                    t = np.arange(int(0.9 * beat / (1 if song.style == "hiphop" else 2) * RATE)) / RATE
                    _lay(parts["bass"], start + i * beat / 4, 0.32 * np.sin(2 * np.pi * note(degree) * t) * np.clip(t / 0.005, 0, 1) * np.clip((t[-1] - t) / 0.02, 0, 1))
            if not (label == "verse" and k % 4 < 2):
                t = np.arange(int(0.45 * beat * RATE)) / RATE
                for q, up in enumerate((0, 2, 4, 2)):
                    _lay(parts["other"], start + q * beat, (0.15 if energy == 2 else 0.1) * np.sign(np.sin(2 * np.pi * note(degree + up + 14) * t))
                         * np.exp(-t / 0.18) * np.clip(t / 0.004, 0, 1))
            if label in ("verse", "chorus") and k % 2 == 0:                     # one line of four notes every two bars, from the 1
                for j, vowel in enumerate("aieo"):
                    _lay(parts["vocals"], start + j * beat, 0.5 * _sung(note((7, 9, 8, 7, 11, 9, 8, 7)[(j + k) % 8] + 7), min(beat * (1.6 if j == 3 else 0.8), 1.6), vowel))
        first += count
    if song.sway:
        t = np.arange(len(parts["drums"])) / RATE
        read = (t + song.sway * 50 / (2 * np.pi) * np.sin(2 * np.pi * t / 50) * np.minimum(1, t / 5)) * RATE
        parts = {name: np.interp(read, np.arange(len(x)), x, right=0) for name, x in parts.items()}
    parts["mix"] = sum(parts.values())
    scale = 0.9 / np.abs(parts["mix"]).max()
    return {name: np.repeat((x * scale).astype(np.float32)[:, None], 2, axis=1) for name, x in parts.items()}


def two_tempos(song: Made, then_bpm: float, bars: int, from_bar: int = 8) -> tuple[dict[str, np.ndarray], dict]:
    """``song`` until bar ``bars``, then the same song from its bar ``from_bar`` at ``then_bpm``; and what the engine reports of such a song."""
    one, two = make(song), make(replace(song, bpm=then_bpm))
    end, start = round(bars * 240 / song.bpm * RATE), round(from_bar * 240 / then_bpm * RATE)
    parts = {k: np.concatenate((one[k][:end], two[k][start:])) for k in one}
    return parts, {"native_bpm": song.bpm, "tempo_after": {"bar": bars + 1, "bpm": then_bpm, "at_s": round(end / RATE, 3)}, "second_part": {"native_bpm": then_bpm}}


def write(name: str, out: Path) -> Path:
    import soundfile as sf
    (out / name).mkdir(parents=True, exist_ok=True)
    for part, x in make(SONGS[name]).items():
        sf.write(out / f"{name}.wav" if part == "mix" else out / name / f"{part}.wav", x, RATE)
    parts = make(SONGS[name])                                        # the two played files a build asks for beside the four parts
    for played, of in (("beat_bass", ("drums", "bass")), ("instrumental", ("drums", "bass", "other"))):
        sf.write(out / name / f"{played}.wav", sum(parts[k] for k in of), RATE)
    return out / f"{name}.wav"


if __name__ == "__main__":
    for wanted in sys.argv[2:] or SONGS:
        write(wanted, Path(sys.argv[1]))
