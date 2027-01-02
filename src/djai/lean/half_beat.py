"""Does a steady grid sit on the beats or half way between them? (DJAI-538, 662)

A line's place in the beat is set by the loudest hits, and in patterns with strong strokes between the beats that is the
off-beat. Here each witness says how much of what it hears falls on the grid's beats against the half way places: the low
drum, the high drum, where harmony changes, where bass notes start, where sung lines start, and a tracker's beats. A
witness speaks only when it leans clearly, and the grid is moved only when clearly more witnesses say so.

``by_drums`` is the stricter reading of a count already built, on the bars of a plain groove: a singer or a bass may sit
beside the beat on purpose. Two witnesses decide it, a tracker's beats and the chord changes, and both must say the same.
The kick and snare or clap and the hats are read and told, and decide nothing: on four songs of a known count (69, 123, 124,
103, 2 January 2027) they were right on two each, the other two readings on all four. This rule was chosen after seeing
those four and is not proven by them.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.signal import butter, sosfiltfilt

from .bar_check import HIGH_HZ, LOW_HZ
from .groove_types import BEATS
from .one_tempo import attacks, beat_harmony
from .slips import readers

LEAN = 0.2                 # a witness speaks when one side holds this much more, as a share of both
SPEAKERS = 2               # witnesses needed for a side, and more than twice those for the other
SILENCE_BEATS = 1.5        # a sung line starts after this much silence of the voice
PLAIN_DB = 12.0            # a bar of a plain groove: its drums at most this far under the song's loud bars
HAT_HZ = 7000.0            # the hats and shakers lie above the snare and the clap
HAT_UNDER_DB = 40.0        # a top band whose loud hits are this far under the drums' loud bars holds no hat
NEAR = 0.2                 # beats from a beat, or from the half way place, that still count as on it
HIT_S = 0.04               # the level of a hit is read over this long


@dataclass(frozen=True)
class HalfBeat:
    verdict: str                       # "on", "off" (half a beat beside) or "not known"
    leans: dict[str, float]            # per witness: 1 all on the beats, -1 all half way


def _lean(on: float, off: float) -> float:
    return (on - off) / (on + off) if on + off > 0 else 0.0


def _near(times: np.ndarray, weights: np.ndarray, beat0: float, beat: float) -> float:
    half = ((np.asarray(times, float) - beat0) / beat) % 1.0
    on, off = (half < 0.2) | (half > 0.8), np.abs(half - 0.5) < 0.2
    return _lean(float(np.sum(weights[on])), float(np.sum(weights[off])))


def judge(leans: dict[str, float]) -> str:
    on = sum(v >= LEAN for v in leans.values())
    off = sum(v <= -LEAN for v in leans.values())
    if off >= SPEAKERS and off > 2 * on:
        return "off"
    return "on" if on >= SPEAKERS and on > 2 * off else "not known"


def read(parts: dict[str, np.ndarray], rate: int, beat0: float, beat: float, bars: int,
         tracked: np.ndarray | None = None) -> HalfBeat:
    """``parts``: stereo at ``rate`` (``beat_bass`` or ``drums``, ``bass``, ``other``, ``vocals``); ``beat0`` and ``beat``
    in seconds; ``tracked``: a tracker's beat times."""
    rows = readers(parts, rate, beat0, beat, bars)
    leans = {}
    for name in ("low", "high"):
        leans[name] = _lean(float(rows[name][:, ::2].sum()), float(rows[name][:, 1::2].sum()))
    change = rows["harmony"] - rows["harmony"].min()
    leans["harmony"] = _lean(float(change[:, ::2].sum()), float(change[:, 1::2].sum()))
    if "bass" in parts:
        leans["bass"] = _near(*attacks(parts["bass"], rate), beat0, beat)
    if "vocals" in parts:
        mono = np.abs(sosfiltfilt(butter(2, 20, "low", fs=rate, output="sos"), np.abs(parts["vocals"]).mean(axis=1)))
        sung = mono > 0.1 * (np.percentile(mono, 95) + 1e-9)
        quiet = int(SILENCE_BEATS * beat * rate)
        starts = np.flatnonzero(sung[1:] & ~sung[:-1]) + 1
        fresh = np.array([s for s in starts if s > quiet and not sung[s - quiet : s].any()])
        if len(fresh) >= 4:
            leans["voice"] = _near(fresh / rate, np.ones(len(fresh)), beat0, beat)
    if tracked is not None and len(tracked):
        leans["tracker"] = _near(tracked, np.ones(len(tracked)), beat0, beat)
    leans = {k: round(float(v), 3) for k, v in leans.items()}
    return HalfBeat(judge(leans), leans)


def settle(tracker: str | None, chords: str | None) -> str:
    """"on", "off" or "not known" from what the tracker's beats and the chord changes say ("on", "off" or None)."""
    return tracker if tracker is not None and tracker == chords else "not known"


def _side(lean: float) -> str | None:
    return "on" if lean >= LEAN else "off" if lean <= -LEAN else None


def _beside(at: np.ndarray, place: float) -> np.ndarray:
    """Which of ``at`` (in beats) lie ``place`` of a beat after a beat."""
    return np.abs((at - place + 0.5) % 1.0 - 0.5) < NEAR


def _hits(x: np.ndarray, rate: int, sos, beat0: float, beat: float, plain: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The hits of one band in the plain bars: where each is (beats from beat 1) and its energy."""
    y = sosfiltfilt(sos, x, axis=0).astype(np.float32)
    times, _ = attacks(y, rate)
    at = (times - beat0) / beat
    bar = np.floor((at + NEAR) / BEATS).astype(int)          # a hit a hair before a bar line is that bar's
    inside = (bar >= 0) & (bar < len(plain))
    inside[inside] = plain[bar[inside]]
    starts = np.maximum(((times[inside] - 0.005) * rate).astype(int), 0)
    n = int(HIT_S * rate)
    return at[inside], np.array([float(np.mean(y[a : a + n] ** 2)) for a in starts])


def _on_half(at: np.ndarray, energy: np.ndarray) -> dict:
    """How many hits are on the beats and half way, and the first's level against the second's in dB."""
    on, half = _beside(at, 0.0), _beside(at, 0.5)
    a, b = float(energy[on].sum()), float(energy[half].sum())
    db = None if a + b <= 0 else float(np.clip(10 * np.log10((a + 1e-12) / (b + 1e-12)), -60, 60))
    return {"on": int(on.sum()), "half": int(half.sum()), "db": None if db is None else round(db, 1),
            "lean": round(_lean(a, b), 3)}


def by_drums(parts: dict[str, np.ndarray], rate: int, beat0: float, beat: float, bars: int,
             tracked: np.ndarray | None = None) -> dict:
    """``parts``: stereo ``drums``, ``bass`` and ``other`` at ``rate``; ``beat0`` and ``beat`` in seconds; ``tracked``: a
    tracker's beat times. ``verdict``: "on" (our beats are the beats), "off" (half a beat beside) or "not known";
    ``bars``: the bars of a plain groove that were read; ``readings``: each with what it ``says`` and its numbers."""
    drums = np.asarray(parts["drums"], np.float32)
    mono = drums.mean(axis=1)
    edges = np.clip(np.rint((beat0 + beat * BEATS * np.arange(bars + 1)) * rate).astype(int), 0, len(mono))
    power = np.array([float(np.mean(mono[a:b] ** 2)) if b > a else 0.0 for a, b in zip(edges[:-1], edges[1:])])
    loud = float(np.percentile(power, 90)) if len(power) else 0.0
    plain = power > max(loud * 10 ** (-PLAIN_DB / 10), 1e-10)

    def band(kind: str, hz):
        return _hits(drums, rate, butter(4, hz, kind, fs=rate, output="sos"), beat0, beat, plain)

    kick, (at, energy) = _on_half(*band("low", LOW_HZ)), band("bandpass", HIGH_HZ)
    snare = _on_half(at, energy)
    back = np.floor((at + NEAR) % BEATS).astype(int) % 2 == 1          # beats 2 and 4, and what follows each
    heard = [r["lean"] for r in (kick, snare) if r["db"] is not None]
    readings = {"kick_snare": {"says": _side(float(np.mean(heard))) if heard else None, "kick": kick, "snare": snare,
                               "snare_2_4_db": _on_half(at[back], energy[back])["db"]}}

    at, energy = band("highpass", HAT_HZ)
    hat = _on_half(at, energy)
    there = (len(energy) and float(np.percentile(energy, 95)) > loud * 10 ** (-HAT_UNDER_DB / 10)
             and hat["on"] + hat["half"] >= BEATS * int(plain.sum()))  # steady: every second eighth at the least
    readings["hat"] = {"says": _side(-hat["lean"]) if there else None, **hat}     # louder between the beats: ours

    beats = (np.asarray(tracked if tracked is not None else [], float) - beat0) / beat
    bar = np.floor((beats + NEAR) / BEATS).astype(int)
    inside = (bar >= 0) & (bar < bars)
    inside[inside] = plain[bar[inside]]
    beats = beats[inside]
    on, half = int(_beside(beats, 0.0).sum()), int(_beside(beats, 0.5).sum())
    ms = None if not len(beats) else round(float(np.median((beats + 0.5) % 1.0 - 0.5)) * beat * 1000, 1)
    readings["tracker"] = {"says": _side(_lean(on, half)), "on": on, "half": half, "ms": ms}

    silent = np.zeros_like(drums)
    tonal = {"bass": parts.get("bass", silent), "other": parts.get("other", silent), "drums": silent, "vocals": silent}
    chroma = beat_harmony(tonal, rate, beat0 * rate, beat / 2 * rate)[0][: bars * BEATS * 2]
    unit = chroma / (np.linalg.norm(chroma, axis=1, keepdims=True) + 1e-9)
    change = np.r_[0.0, 1.0 - np.sum(unit[1:] * unit[:-1], axis=1)]
    lines = np.arange(2 * BEATS, len(change) - 1, 2 * BEATS)           # bar lines, in eighths
    change = change - change.min() if len(change) else change
    own = float(change[lines].sum())
    beside = max(float(change[lines + 1].sum()), float(change[lines - 1].sum())) if len(lines) else 0.0
    readings["chords"] = {"says": _side(_lean(own, beside)), "on": round(own, 2), "half": round(beside, 2)}
    return {"verdict": settle(readings["tracker"]["says"], readings["chords"]["says"]), "bars": int(plain.sum()), "readings": readings}
