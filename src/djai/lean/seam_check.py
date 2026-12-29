"""Is the place where two parts of a song were joined as whole as the song's own bar lines? Measured, for nobody listens to it (DJAI-660).

``read`` looks at one bar line of the joined song (``new_phase``) and at every other bar line of it:

* a break: the sharpest step of the waveform at the line, and how far level and spectrum jump over it. More than all but the ``SHARE`` widest of the song's own lines is a fault;
* a held sound: in voice, bass and melody each, a sound that rings on over the line in the recording, on either side of the join, and is something else after (or before) it: cut;
* the beat: the drum strokes of the two bars before and after, each against its nearest sixteenth. The step between them must stay within ``OFF_S``.

What cannot be read (too few lines or strokes) is named in ``open`` and is not called good. Limits: a sound is told by its spectrum alone, so a held note that comes back at the same
pitch after a skip passes, and a word that is repeated or left out between two sounds is only seen where the voice sounds at the line itself.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np

from .one_tempo import attacks

PIECE_S, GAP_S, STEP_S = 0.06, 0.006, 0.003
SHARE, MIN_LINES = 0.95, 12
FLOOR_DB = -60.0                           # softer is silence
SOUNDS_DB = 20.0                           # under the part's loud level: softer is the separator's spill or an echo
SAME, OTHER = 0.85, 0.6                    # likeness of two spectra: one sound going on, and another sound
OFF_S, MIN_STROKES = 0.025, 3
HELD = {"vocals": 0.06, "bass": 0.15, "other": 0.06}        # seconds of sound compared: a low note needs more to be told from its neighbour
NAMES = {"vocals": "the voice", "bass": "the bass", "other": "the melody"}


@dataclass(frozen=True)
class Seam:
    faults: tuple[str, ...]
    open: tuple[str, ...]
    level_db: float                        # the jump of level over the line
    spectrum: float                        # 0 the same sound on both sides, 1 nothing alike
    step: float                            # the sharpest step at the line against the sound around it
    usual: tuple[float, float, float]      # the widest of the song's own lines, in the same order
    beat_ms: float | None

    def as_dict(self) -> dict:
        return asdict(self)


def _mono(x: np.ndarray) -> np.ndarray:
    return np.asarray(x.mean(axis=1) if x.ndim == 2 else x, np.float64)


def _spectrum(x: np.ndarray) -> np.ndarray:
    return np.sqrt(np.abs(np.fft.rfft(x * np.hanning(len(x)))))


def _alike(a: np.ndarray, b: np.ndarray) -> float:
    x, y = _spectrum(a), _spectrum(b)
    x, y = (np.convolve(v, np.hanning(5), "same") for v in (x, y))
    return float(x @ y / (np.linalg.norm(x) * np.linalg.norm(y) + 1e-12))


def _db(x: np.ndarray) -> float:
    return float(10 * np.log10(np.mean(np.square(x)) + 1e-12))


def _at(x: np.ndarray, line: int, rate: int) -> tuple[float, float, float] | None:
    """Level jump, spectrum jump and sharpest step at one line."""
    size, near = int(PIECE_S * rate), int(STEP_S * rate)
    if line < size + 2 or line + size + 2 > len(x):
        return None
    before, after = x[line - size:line], x[line:line + size]
    if max(_db(before), _db(after)) < FLOOR_DB:
        return None
    bend = np.abs(np.diff(x[line - size:line + size], 2))
    return abs(max(_db(after), FLOOR_DB) - max(_db(before), FLOOR_DB)), 1 - _alike(before, after), float(bend[size - near:size + near].max() / (np.sqrt(np.mean(np.square(x[line - size:line + size]))) + 1e-9))


def _loud(x: np.ndarray, rate: int, size: int) -> float:
    blocks = np.square(x[:len(x) // size * size]).reshape(-1, size).mean(axis=1) if len(x) >= size else np.zeros(1)
    return float(10 * np.log10(np.percentile(blocks, 95) + 1e-12))


def _cut(name: str, ours: np.ndarray, before: tuple[np.ndarray, int], after: tuple[np.ndarray, int], line: int, rate: int) -> str | None:
    """Is a sound of this part cut at ``line`` of ``ours``? ``before`` and ``after``: what each side was taken from, uncut, and where the line lies in it."""
    size, gap = int(HELD[name] * rate), int(GAP_S * rate)
    least = _loud(ours, rate, size) - SOUNDS_DB
    here = (ours[line - gap - size:line - gap], ours[line + gap:line + gap + size])
    for (whole, at), side, what in ((before, 0, "is cut off"), (after, 1, "begins in the middle of a sound")):
        a, b = whole[max(at - gap - size, 0):max(at - gap, 0)], whole[at + gap:at + gap + size]
        if min(len(a), len(b), len(here[0]), len(here[1])) < size or min(_db(a), _db(b)) < least or _alike(a, b) < SAME:
            continue                                                    # nothing rings over the line there
        if _db(here[1 - side]) < least or _alike(here[side], here[1 - side]) < OTHER:
            return f"{NAMES[name]} {what}"
    return None


def _strokes_beside(drums: np.ndarray, rate: int, lines: list[int]) -> float | None:
    """Seconds the strokes between the first and the last line lie from their nearest sixteenth, the middle one."""
    a, b = lines[0], lines[-1]
    pad = int(0.05 * rate)
    if a - pad < 0 or b + pad > len(drums):
        return None
    times, _ = attacks(drums[a - pad:b + pad], rate)
    sixteenth = (b - a) / rate / (16 * (len(lines) - 1))
    x = np.asarray(times, float) - pad / rate
    x = x[(x > -0.03) & (x < (b - a) / rate - 0.03)]
    if len(x) < MIN_STROKES:
        return None
    turn = np.exp(2j * np.pi * x / sixteenth).mean()
    return float(np.angle(turn) / (2 * np.pi) * sixteenth) if abs(turn) > 0.5 else None


def read(mix: np.ndarray, stems: dict[str, np.ndarray], rate: int, lines: list[int], k: int, before: tuple[dict[str, np.ndarray], int], after: tuple[dict[str, np.ndarray], int]) -> Seam:
    """``lines``: the frame of every bar line of the joined song, ``lines[k]`` the join. ``before`` and ``after``: the stems either side was taken from, and the frame of the join in them."""
    x, faults, unread = _mono(mix), [], []
    here = _at(x, lines[k], rate) or (0.0, 0.0, 0.0)
    own = [found for i, line in enumerate(lines) if i != k and (found := _at(x, line, rate)) is not None]
    if len(own) < MIN_LINES:
        usual = (0.0, 0.0, 0.0)
        unread.append(f"only {len(own)} bar lines of the song to compare it with")
    else:
        usual = tuple(float(np.quantile([o[i] for o in own], SHARE)) for i in range(3))
        faults += [f"{what} ({here[i]:.2f}, the song's own bar lines reach {usual[i]:.2f})" for i, what in
                   enumerate(("the level jumps, in dB", "the sound changes more than at a bar line of the song", "the waveform breaks")) if here[i] > usual[i]]
    for name in HELD:
        if name in stems and all(name in side[0] for side in (before, after)):
            told = _cut(name, _mono(stems[name]), (_mono(before[0][name]), before[1]), (_mono(after[0][name]), after[1]), lines[k], rate)
            faults += [told] if told else []
    beat = None
    if "drums" in stems and 2 <= k < len(lines) - 2:
        sides = [_strokes_beside(np.asarray(stems["drums"]), rate, part) for part in (lines[k - 2:k + 1], lines[k:k + 3])]
        beat = None if None in sides else 1000 * (sides[1] - sides[0])
    if beat is None:
        unread.append("too few drum strokes around it to measure the beat across it")
    elif abs(beat) > 1000 * OFF_S:
        faults.append(f"the beat steps by {beat:+.0f} ms across it")
    return Seam(tuple(faults), tuple(unread), round(here[0], 2), round(here[1], 3), round(here[2], 3), tuple(round(u, 3) for u in usual), None if beat is None else round(beat, 1))
