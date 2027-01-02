"""How far a song's beats wander against its grid, read where the drums cannot be timed (DJAI-538, 662).

``grid_view`` times the drum part, and on soft or irregular drumming no stretch of a song can be read. The other things a
song plays are timed here the same way: claps and percussion (the high band of the beat part), bass notes, other notes
and sung-line starts. Each source is read per stretch of bars, as the place its events keep inside a sixteenth; only how
that place MOVES through the song is meant: every source sits its own constant distance off the grid (a bass speaks late, a
singer phrases freely), so nothing here says where beat lines belong. A stretch with too few events, or events that hold
no one place, is not known, never 0. Which sources may be believed is measured against the drums on songs whose drums
read well (``agreement``).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.signal import butter, sosfiltfilt

from .grid_view import COVER_MIN, STEP_BARS, WIN_BARS
from .one_tempo import attacks

BEATS = 4
DIVIDE = 4                # events are placed inside a sixteenth: places further than an eighth of a beat apart alias
CLAP_HZ = (1200.0, 6000.0)
MIN_EVENTS = 16           # in one stretch
MIN_HELD = 0.45           # mean resultant length of the events' places: below it they hold no one place
NEAR_S = 0.030            # events this near the place enter its median
VOICE_SILENCE_BEATS = 1.5


@dataclass(frozen=True)
class Window:
    bar: int                  # first bar of the stretch, from 1
    late_s: float | None      # where the source's events sit, after the nearest sixteenth; None: not known
    events: int


def _mono(x: np.ndarray) -> np.ndarray:
    return np.asarray(x.mean(axis=1) if x.ndim == 2 else x, np.float32)


def _stereo(x: np.ndarray) -> np.ndarray:
    return np.stack([x, x], 1)


def events(parts: dict[str, np.ndarray], rate: int, beat: float) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    """``{source: (times s, strengths)}`` from the parts that are there."""
    out = {}
    hits = parts.get("beat_bass", parts.get("drums"))
    if hits is not None:
        high = sosfiltfilt(butter(4, CLAP_HZ, "bandpass", fs=rate, output="sos"), _mono(hits)).astype(np.float32)
        out["claps"] = attacks(_stereo(high), rate)
    for source, part in (("bass", "bass"), ("notes", "other")):
        if part in parts:
            out[source] = attacks(_stereo(_mono(parts[part])), rate)
    if "vocals" in parts:
        level = np.abs(sosfiltfilt(butter(2, 20, "low", fs=rate, output="sos"), np.abs(_mono(parts["vocals"]))))
        sung = level > 0.1 * (np.percentile(level, 95) + 1e-9)
        quiet = int(VOICE_SILENCE_BEATS * beat * rate)
        starts = np.flatnonzero(sung[1:] & ~sung[:-1]) + 1
        fresh = np.array([s for s in starts if s > quiet and not sung[s - quiet : s].any()], float)
        out["voice"] = fresh / rate, np.ones(len(fresh))
    return out


def _spans(bars: int) -> list[tuple[int, int]]:
    if bars <= WIN_BARS:
        return [(0, bars)]
    starts = list(range(0, bars - WIN_BARS + 1, STEP_BARS))
    if bars - WIN_BARS - starts[-1] >= STEP_BARS // 2:
        starts.append(bars - WIN_BARS)
    return [(a, a + WIN_BARS) for a in starts]


def windows(times: np.ndarray, strengths: np.ndarray, beat0: float, beat: float, bars: int) -> list[Window]:
    """Per stretch, where the events keep inside a sixteenth (seconds after it)."""
    times, strengths = np.asarray(times, float), np.asarray(strengths, float)
    step = beat / DIVIDE
    bar_s = BEATS * beat
    out = []
    for first, last in _spans(bars):
        sel = (times >= beat0 + first * bar_s - step / 2) & (times < beat0 + last * bar_s - step / 2)
        t, w = times[sel], strengths[sel]
        late = None
        if len(t) >= MIN_EVENTS and w.sum() > 0:
            turn = np.sum(w * np.exp(2j * np.pi * (t - beat0) / step)) / w.sum()
            if abs(turn) >= MIN_HELD:
                centre = float(np.angle(turn)) / (2 * np.pi) * step
                away = (t - beat0 - centre + step / 2) % step - step / 2
                near = np.abs(away) <= NEAR_S
                late = centre + float(np.median(away[near])) if near.any() else centre
        out.append(Window(first + 1, late, int(len(t))))
    return out


def drift_ms(read: list[Window], step_s: float) -> float | None:
    """Largest less smallest place of the stretches, in ms, taken round the sixteenth; None where fewer than
    ``COVER_MIN`` of them are known."""
    known = np.array([w.late_s for w in read if w.late_s is not None], float)
    if len(known) < 2 or len(known) < COVER_MIN * len(read):
        return None
    centre = float(np.angle(np.sum(np.exp(2j * np.pi * known / step_s)))) / (2 * np.pi) * step_s
    around = (known - centre + step_s / 2) % step_s - step_s / 2
    return float(1000 * (around.max() - around.min()))


def read(parts: dict[str, np.ndarray], rate: int, bpm: float, beat0: float, bars: int) -> dict[str, list[Window]]:
    """Every source's stretches against the grid of ``bpm`` whose bar 1 starts at ``beat0`` s."""
    beat = 60.0 / bpm
    return {name: windows(t, s, beat0, beat, bars) for name, (t, s) in events(parts, rate, beat).items()}


def agreement(truth_late_s: dict[int, float], source: list[Window], step_s: float) -> tuple[int, float | None]:
    """How a source follows the drums where both are known: ``(stretches, worst difference ms)`` after taking out the
    constant distance between them. ``truth_late_s``: the drums' offset by first bar."""
    both = np.array([w.late_s - truth_late_s[w.bar] for w in source if w.late_s is not None and w.bar in truth_late_s], float)
    if len(both) < 3:
        return len(both), None
    both = (both + step_s / 2) % step_s - step_s / 2
    centre = float(np.median(both))
    return len(both), float(1000 * np.abs((both - centre + step_s / 2) % step_s - step_s / 2).max())
