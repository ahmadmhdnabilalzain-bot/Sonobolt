"""Made-up songs in known modes, to set and check the limits of ``djai.lean.booth.mode``.

A song is a sung part (vibrato, scoops, a singer who is some cents out), a tune on an instrument with chords, and a bass, each a
sum of sines, with echo, a little noise on the beat and a little of the other part, as separated stems have. ``hard`` songs sing
wider, bend notes; half of the quarter-tone ones have a keyboard that leaves the quarter tones out, half stand in a semitone scale
for a stretch. Made to be measured, not to be listened to.

    python -m tools.analysis.mode_songs [first seed] [seeds]      # the table of docs/analysis/measurements/mode.md
    python -m tools.analysis.mode_songs --files FILE ...          # recordings: one line each
"""
from __future__ import annotations

import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from djai.lean.booth import mode

RATE = 22050
MODES = {"major": (0, 200, 400, 500, 700, 900, 1100), "minor": (0, 200, 300, 500, 700, 800, 1000),
         "harmonic minor": (0, 200, 300, 500, 700, 800, 1100), "dorian": (0, 200, 300, 500, 700, 900, 1000),
         "mixolydian": (0, 200, 400, 500, 700, 900, 1000), "blues": (0, 200, 400, 500, 700, 900, 1000),
         "kurd": (0, 100, 300, 500, 700, 800, 1000), "hijaz": (0, 100, 400, 500, 700, 800, 1000),
         "rast": (0, 200, 350, 500, 700, 900, 1050), "bayati": (0, 150, 300, 500, 700, 800, 1000),
         "saba": (0, 150, 300, 400, 700, 800, 1000), "sikah": (0, 150, 350, 550, 700, 850, 1050),
         "huzam": (0, 150, 350, 450, 750, 850, 1050)}
QUARTER = ("rast", "bayati", "saba", "sikah", "huzam")
ON_HALF = ("sikah", "huzam")                    # their tonic is itself the half-way note
CHORDS = {"major": (0, 4, 5, 3), "mixolydian": (0, 6, 3, 0), "blues": (0, 3, 0, 4), "minor": (0, 3, 6, 0), "dorian": (0, 3, 6, 0),
          "kurd": (0, 3, 6, 0), "harmonic minor": (0, 3, 4, 0), "sikah": (0, 0, 0, 0), "huzam": (0, 0, 0, 0)}
MIDDLE_C = 130.81 * 2


def _tone(hz: np.ndarray, partials: np.ndarray, rng: np.random.Generator, decay: float | None = None) -> np.ndarray:
    turn, y, t = 2 * np.pi * np.cumsum(hz) / RATE, np.zeros(len(hz)), np.arange(len(hz)) / RATE
    for k, a in enumerate(partials, 1):
        if k * hz.max() < RATE / 2.2:
            y += a * np.sin(k * turn + rng.uniform(0, 2 * np.pi))
    y *= np.clip(t / 0.01, 0, 1) * np.clip((len(y) / RATE - t) / 0.03, 0, 1)
    return y * np.exp(-t / decay) if decay else y


def make(name: str, seed: int, seconds: float = 75.0, *, voice: bool = True, hard: bool = False,
         tuning: float | None = None) -> tuple[dict[str, np.ndarray], float]:
    """``({vocals, other, bass}, tonic in cents above C at A = 440 Hz)``."""
    rng, scale = np.random.default_rng(seed), np.array(MODES[name], float)
    scale[scale % 100 > 0] += rng.normal(0, 10)                    # every player has his own quarter tone
    root = float(rng.integers(0, 12)) * 100 + (50 if name in ON_HALF else 0)
    tuning = float(rng.uniform(-40, 40)) if tuning is None else tuning
    base = MIDDLE_C / 2 * 2 ** ((root + tuning) / 1200)
    beat, n = 60 / rng.uniform(70, 130), int(seconds * RATE)
    parts = {k: np.zeros(n) for k in ("vocals", "other", "bass")}
    keyboard = hard and name in QUARTER and rng.random() < 0.5     # it has no quarter tones and leaves those notes out
    away = (seconds * rng.uniform(0.3, 0.6), seconds * rng.uniform(0.65, 0.9)) if hard and rng.random() < 0.5 else None
    bends, slack = rng.random() < 0.5, rng.uniform(8, 30 if hard else 22)
    vibrato, formants = rng.uniform(15, 80 if hard else 55), np.exp(rng.normal(0, 0.5, 12))
    slope, decay, unison = rng.uniform(0.8, 1.8), rng.choice([None, 0.3, 0.8]), rng.choice([0, 0, 9])

    def cents_of(degree: int) -> float:
        return scale[degree % 7] + 1200 * (degree // 7)

    def sung(cents: np.ndarray, degree: int, t: np.ndarray) -> np.ndarray:
        if name == "blues" and degree % 7 == 2 and rng.random() < 0.6:
            cents = cents - rng.uniform(30, 70)                    # the blue third, sung between the two
        scoop = rng.uniform(0, 150) * np.exp(-t / 0.04) * (rng.random() < 0.5)
        cents = cents + rng.normal(0, slack) - scoop + vibrato * np.sin(2 * np.pi * 5.6 * t) * np.clip((t - 0.15) / 0.1, 0, 1)
        return _tone(base * 2 ** (cents / 1200), formants / np.arange(1, 13) ** 1.1, rng)

    def played(cents: np.ndarray, t: np.ndarray) -> np.ndarray:
        if bends and hard and rng.random() < 0.25:
            cents = cents + rng.choice([-100, 100]) * np.clip(1 - t / rng.uniform(0.1, 0.4), 0, 1)
        cents, partials = cents + rng.normal(0, 4), 1 / np.arange(1, 9) ** slope
        y = _tone(base * 2 ** (cents / 1200), partials, rng, decay)
        return 0.6 * y + 0.4 * _tone(base * 2 ** ((cents + unison) / 1200), partials, rng, decay) if unison else y

    def line(part: str, octave: int, gain: float, rests: float) -> None:
        now, degree, left = 0.0, 0, 0
        while now < seconds - 3:
            if left == 0:
                left = int(rng.integers(6, 14))
                now += beat * rng.choice([1, 2, 4]) if rng.random() < rests else 0
            left -= 1
            degree = int(np.clip(degree + rng.choice([-2, -1, 0, 1, 2], p=[0.1, 0.35, 0.1, 0.35, 0.1]), -2, 8))
            held = beat * rng.choice([0.25, 0.5, 1.0, 1.5], p=[0.1, 0.45, 0.35, 0.1])
            if left == 0:                                          # a phrase ends on a long note, half the time the tonic
                degree, held = int(rng.choice([0, 0, 0, 7, 4, 2])), beat * rng.choice([1.5, 2, 3])
            a, m, start, now = int(now * RATE), int(held * RATE * 0.95), now, now + held
            if a + m >= n:
                break
            place = cents_of(degree)
            if away and away[0] < start < away[1] and place % 100:
                place = 100 * np.round(place / 100 - (0 if name in ON_HALF else 0.25))
            if keyboard and part == "other" and 25 < place % 100 < 75:
                continue
            cents, t = np.full(m, place + 1200 * octave), np.arange(m) / RATE
            parts[part][a:a + m] += gain * (sung(cents, degree, t) if part == "vocals" else played(cents, t))

    if voice:
        line("vocals", 1, 0.25, 0.6)
    line("other", int(rng.integers(1, 3)), 0.2, 0.35)
    pads = rng.random() < (0.4 if name in QUARTER or name == "hijaz" else 0.9)
    for bar in range(int((seconds - 3) / beat / 4)):
        first, start = CHORDS.get(name, (0, 0, 3, 0))[bar // 2 % 4], bar * 4 * beat
        for degree in (first, first + 2, first + 4) if pads else ():
            if name in QUARTER and 25 < cents_of(degree) % 100 < 75:
                continue                                           # chords leave the quarter tone out
            a, m = int(start * RATE), int(4 * beat * RATE * 0.98)
            parts["other"][a:a + m] += 0.05 * _tone(np.full(m, base * 2 ** (cents_of(degree) / 1200)), 1 / np.arange(1, 6) ** 1.4, rng)
        for k in np.flatnonzero(rng.random(4) < 0.8):
            place, a, m = cents_of(first) + (700 if k == 2 and rng.random() < 0.5 else 0), int((start + k * beat) * RATE), int(beat * RATE * 0.8)
            parts["bass"][a:a + m] += 0.25 * _tone(np.full(m, base / 2 * 2 ** (place / 1200)), 1 / np.arange(1, 6) ** 1.3, rng, 0.4)
    echo, half_beat = int(0.11 * RATE), int(beat / 2 * RATE)
    for part in ("vocals", "other"):
        dry = parts[part].copy()
        for k in range(1, 5):
            parts[part][k * echo:] += 0.35 ** k * dry[:-k * echo]
    tick = rng.standard_normal(n) * np.exp(-(np.arange(n) % half_beat) / RATE / 0.03)
    parts["other"] += 0.02 * tick + 0.05 * parts["vocals"]
    parts["vocals"] += 0.01 * tick + 0.05 * parts["other"]
    return parts, root + tuning


def _one(job: tuple[str, int]) -> tuple[str, bool, float, dict]:
    name, seed = job
    parts, tonic = make(name, seed, hard=seed % 2 == 0)
    return name, seed % 2 == 0, tonic, mode.of(parts, RATE)


def _table(first: int, seeds: int) -> None:
    with ProcessPoolExecutor() as pool:
        rows = list(pool.map(_one, [(name, s) for name in MODES for s in range(first, first + seeds)], chunksize=4))
    for hard in (False, True):
        print("hard songs" if hard else "plain songs")
        for name in MODES:
            mine = [(t, m) for n, h, t, m in rows if n == name and h == hard]
            with_tonic = [abs((m["tonic"] - t + 600) % 1200 - 600) < 40 for t, m in mine if "tonic" in m]
            print(f"  {name:15}", ", ".join(f"{k} {v}" for k, v in Counter(m["kind"] for _, m in mine).most_common()),
                  f"| tonic right {sum(with_tonic)} of {len(with_tonic)}" if with_tonic else "")


def _files(paths: list[str]) -> None:
    import librosa      # deferred: slow to import

    for path in paths:
        x, _ = librosa.load(path, sr=RATE, mono=True, duration=420)
        m = mode.of({"mix": x}, RATE)
        print(Path(path).stem, "|", mode.MAJOR_MINOR if mode.on_wheel(m) else mode.named(m), "|",
              " ".join(f"{k} {m[k]}" for k in ("clear", "share", "stands", "pitches") if k in m))


if __name__ == "__main__":
    if sys.argv[1:2] == ["--files"]:
        _files(sys.argv[2:])
    else:
        _table(*(int(v) for v in (sys.argv[1:] + ["1000", "40"][len(sys.argv) - 1:])))
