"""Does every bar of a finished one-tempo file stand on what is played? (DJAI-538)

Witnesses, none of them taken from the build's own maps or decisions: the low hits and the high hits of the beat parts,
the notes of the bass and music parts (for bars without drums), and, when given, beats a tracker found on the finished
file. Each attack witness is compared bar by bar with the SAME SONG'S own pattern within the beat, so swing, off-beat
hats or a late snare are not read as a fault; a bar's lag is how far its pattern sits from the song's. The tracker is read
against the grid lines.

A bar is ``off`` when two witnesses that can judge it agree (within ``AGREE_S``) that it sits more than ``OFF_S`` away,
``ok`` when one or more can judge it, one of them or an agreeing pair putting it in place, and no two agree it is off, ``disputed`` when two agree it is off while two others
agree it is not, or when no two agree and all point away (one
witness alone never marks a bar off, and never passes it either), or when the tracker reads it in place while the
patterns put it more than ``FAR_S`` away (a whole bar played off the beat on purpose moves every pattern with it), and ``not judged`` when none can. Limits: 4/4; a whole song shifted by one amount is not seen by
the pattern witnesses (the tracker sees it); a bar whose pattern changes for musical reasons can read as moved to one
witness, which is why one alone never marks a bar off. The thresholds are choices, not fitted numbers.
"""
from __future__ import annotations

import numpy as np
from scipy.signal import butter, sosfiltfilt

from .one_tempo import _fold, attacks

BEATS = 4
OFF_S, AGREE_S = 0.025, 0.020
FAR_S = 0.1                        # further off than a tracker is ever wrong by: a syncopated bar looks like this
LOW_HZ, HIGH_HZ = 180.0, (1200.0, 6000.0)
MIN_ATTACKS = 4
MIN_MATCH, RIVAL = 0.6, 0.92      # a bar's pattern must match the song's this well, and its best place beat the next by this
BINS = 200
EARLY_BEATS = 0.1                  # a first hit may come this early
ENDING_DB = -40.0                  # a bar this far under the song's level at its end is its last ring
DRIFT_BARS, DRIFT_JUDGED = 16, 4     # a drift is read over stretches this long, holding this many judged bars


def _mono(x: np.ndarray) -> np.ndarray:
    return np.asarray(x.mean(axis=1) if x.ndim == 2 else x, np.float32)


def witnesses(parts: dict[str, np.ndarray], rate: int) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    """``{name: (attack times s, strengths)}`` from the beat part (``beat_bass``, else drums) and the pitched parts."""
    beat = _mono(parts["beat_bass"] if "beat_bass" in parts else parts["drums"])
    low = sosfiltfilt(butter(4, LOW_HZ, "low", fs=rate, output="sos"), beat).astype(np.float32)
    high = sosfiltfilt(butter(4, HIGH_HZ, "bandpass", fs=rate, output="sos"), beat).astype(np.float32)
    if "instrumental" in parts and "beat_bass" in parts:
        music = _mono(parts["instrumental"]) - beat
    else:
        music = sum(_mono(parts[n]) for n in ("bass", "other") if n in parts)
    out = {}
    for name, x in (("low", low), ("high", high), ("notes", music)):
        out[name] = attacks(np.stack([x, x], 1), rate)
    return out


def _turned(template: np.ndarray) -> list[np.ndarray]:
    """The song's fold moved round by every number of bins, once for all bars."""
    return [np.roll(template, k) for k in range(BINS)]


def _lag(turned: list[np.ndarray], h: np.ndarray) -> tuple[float, float, float]:
    """``(lag in beats, match 0..1, next best / best)`` of a bar's fold against the song's (``_turned``)."""
    h = h - h.mean()
    h = h / (np.linalg.norm(h) + 1e-12)
    score = np.array([float(np.dot(one, h)) for one in turned])
    best = int(np.argmax(score))
    away = np.abs((np.arange(BINS) - best + BINS // 2) % BINS - BINS // 2) > BINS // 10
    rival = float(score[away].max() / max(score[best], 1e-9))
    return ((best + BINS // 2) % BINS - BINS // 2) / BINS, float(score[best]), rival


def pattern(u: np.ndarray, strengths: np.ndarray) -> np.ndarray | None:
    """The pattern within the beat of these attacks (``u``: places in beats), None where they are too few."""
    if len(u) < 4 * MIN_ATTACKS:
        return None
    template = _fold(u, strengths, BINS)
    template = template - template.mean()
    return template / (np.linalg.norm(template) + 1e-12)


def bar_lags(times: np.ndarray, strengths: np.ndarray, beat0: float, beat: float, bars: int, against: np.ndarray | None = None) -> list[float | None]:
    """Per bar, seconds the bar's pattern sits after the song's own (or ``against``, a ``pattern``); None where it cannot be judged."""
    u = (np.asarray(times) - beat0) / beat
    template = pattern(u, strengths) if against is None else against
    if template is None or not len(u):
        return [None] * bars
    turned = _turned(template)
    loud = 0.2 * float(np.median(strengths))
    out: list[float | None] = []
    for bar in range(bars):
        sel = (u >= BEATS * bar - 0.25) & (u < BEATS * bar + BEATS - 0.25) & (strengths >= loud)
        if sel.sum() < MIN_ATTACKS:
            out.append(None)
            continue
        lag, match, rival = _lag(turned, _fold(u[sel], strengths[sel], BINS))
        out.append(float(lag * beat) if match >= MIN_MATCH and rival <= RIVAL else None)
    return out


def tracked_lags(tracked: np.ndarray, beat0: float, beat: float, bars: int) -> list[float | None]:
    """Per bar, the median distance of a tracker's beats (found on the finished file) from the grid lines."""
    u = (np.asarray(tracked, float) - beat0) / beat
    out: list[float | None] = []
    for bar in range(bars):
        d = u[(u >= BEATS * bar - 0.5) & (u < BEATS * bar + BEATS - 0.5)]
        if len(d) < 3:
            out.append(None)
            continue
        off = (d - np.round(d) + 0.5) % 1.0 - 0.5
        centre = float(np.angle(np.exp(2j * np.pi * off).sum()) / (2 * np.pi))
        out.append(centre * beat if np.abs((off - centre + 0.5) % 1.0 - 0.5).mean() < 0.1 else None)
    return out


def check_bars(parts: dict[str, np.ndarray], rate: int, bpm: float, beat0: float, bars: int,
               tracked: np.ndarray | None = None) -> list[dict]:
    """One entry per bar (bar 1 first): ``{"bar", "state": ok | off | disputed | not judged, "off_ms", "lags_ms"}``."""
    beat = 60.0 / bpm
    lags = {name: bar_lags(t, s, beat0, beat, bars) for name, (t, s) in witnesses(parts, rate).items()}
    if tracked is not None:
        lags["tracker"] = tracked_lags(tracked, beat0, beat, bars)
    found = [{"bar": i + 1, **verdict({n: v[i] for n, v in lags.items() if v[i] is not None})} for i in range(bars)]
    for i in ending(parts, rate, beat0, BEATS * beat, bars):
        found[i] |= {"state": "not judged", "off_ms": 0.0, "ending": True}
    return found


def check_song_apart(mono: np.ndarray, rate: int, bpm: float, beat0: float, bars: int, intro_bars: int, tracked: np.ndarray | None = None,
                     tracked_song: np.ndarray | None = None) -> list[dict]:
    """``check_bars`` of a finished file whose first ``intro_bars`` are a made intro, so that no bar of the song leans on what the intro is made of (29 December 2026: one bar, the
    same sound in two files, read 36 ms off beside one intro and clean beside the other). The song's attacks, its pattern and ``tracked_song`` (a tracker's beats on the song part
    alone, in the file's seconds) are read without the intro; the intro is held against the song's pattern. A song bar that is off by the pattern of the whole song and in
    place by that of its first or its second half is ``disputed``: the song has more than one pattern."""
    beat = 60.0 / bpm
    line = beat0 + intro_bars * BEATS * beat
    at = max(line - EARLY_BEATS * beat, 0.0)
    song = np.array(mono[int(at * rate):], np.float32)
    fade = min(int(0.005 * rate), len(song))
    song[:fade] *= np.linspace(0.0, 1.0, fade, dtype=np.float32)
    count, silent = max(bars - intro_bars, 0), np.zeros_like(song)
    own = {n: (np.asarray(times) + at, s) for n, (times, s) in witnesses({"drums": song, "bass": silent}, rate).items()}
    kept = {n: (t[t >= at + 0.01], s[t >= at + 0.01]) for n, (t, s) in own.items()}                     # the cut itself is no attack
    places = {n: ((t - line) / beat, s) for n, (t, s) in kept.items()}

    def read(attacks_of: dict, first_line: float, n: int, against: dict[str, np.ndarray | None], beats: np.ndarray | None) -> list[dict]:
        lags = {name: bar_lags(t, s, first_line, beat, n, against[name]) if against[name] is not None else [None] * n for name, (t, s) in attacks_of.items()}
        if beats is not None:
            lags["tracker"] = tracked_lags(beats, first_line, beat, n)
        return [verdict({k: v[i] for k, v in lags.items() if v[i] is not None}) for i in range(n)]
    whole = {n: pattern(u, s) for n, (u, s) in places.items()}
    halves = [{n: pattern(u[side(u)], s[side(u)]) for n, (u, s) in places.items()} for side in (lambda u: u < BEATS * count / 2, lambda u: u >= BEATS * count / 2)]
    found = read(kept, line, count, whole, tracked_song)
    for other in (read(kept, line, count, half, tracked_song) for half in halves):
        found = [{**f, "state": "disputed", "off_ms": 0.0} if f["state"] == "off" and o["state"] == "ok" else f for f, o in zip(found, other)]
    for i in ending({"drums": song, "bass": silent, "other": silent}, rate, line - at, BEATS * beat, count):
        found[i] |= {"state": "not judged", "off_ms": 0.0, "ending": True}
    before = np.asarray(mono[:int((line + EARLY_BEATS * beat) * rate)], np.float32)
    intro = read(witnesses({"drums": before, "bass": np.zeros_like(before)}, rate), beat0, min(intro_bars, bars), whole, tracked)
    return [{"bar": i + 1, **f} for i, f in enumerate([*intro, *found])]


def ending(parts: dict[str, np.ndarray], rate: int, beat0: float, bar_s: float, bars: int) -> list[int]:
    """The bars at the very end (counted from 0) holding only a last ring: beats and music ``ENDING_DB`` under the song's
    own level. Nothing is played there to stand on a grid."""
    heard = sum(_mono(parts[n]) for n in (("beat_bass", "instrumental") if "instrumental" in parts else ("drums", "bass", "other"))
                if n in parts)
    usual = float(np.sqrt(np.mean(np.square(heard, dtype=np.float64))))
    out: list[int] = []
    for i in range(bars - 1, -1, -1):
        piece = heard[int((beat0 + i * bar_s) * rate) : int((beat0 + (i + 1) * bar_s) * rate)]
        if len(piece) and np.sqrt(np.mean(np.square(piece, dtype=np.float64))) > usual * 10 ** (ENDING_DB / 20):
            break
        out.append(i)
    return out if usual > 0 else []


def pattern_drift(verdicts: list[dict]) -> float | None:
    """Milliseconds a song's own patterns wander against the grid: per witness the medians of ``DRIFT_BARS`` bars, latest
    less earliest, the worst witness. The tracker is left out. None where fewer than two stretches can be judged."""
    worst = None
    for name in ("low", "high", "notes"):
        lags = [v["lags_ms"].get(name) for v in verdicts]
        stretches = [[x for x in lags[i : i + DRIFT_BARS] if x is not None] for i in range(0, len(lags), DRIFT_BARS)]
        medians = [float(np.median(s)) for s in stretches if len(s) >= DRIFT_JUDGED]
        if len(medians) > 1:
            worst = max(worst or 0.0, max(medians) - min(medians))
    return worst


def verdict(seen: dict[str, float]) -> dict:
    """``{"state", "off_ms", "lags_ms"}`` of one bar from the seconds each witness that can judge it reads."""
    values = list(seen.values())
    pairs = [(a, b) for k, a in enumerate(values) for b in values[k + 1 :]]
    agreed = [(a + b) / 2 for a, b in pairs if abs(a - b) <= AGREE_S]
    bad = [m for m in agreed if abs(m) > OFF_S]
    good = any(abs(m) <= OFF_S for m in agreed)
    denied = "tracker" in seen and abs(seen["tracker"]) <= OFF_S and all(abs(m) > FAR_S for m in bad)
    if not values:
        state = "not judged"
    elif bad and (good or denied):
        state = "disputed"
    elif bad:
        state = "off"
    elif not agreed and min(abs(v) for v in values) > OFF_S:
        state = "disputed"
    else:
        state = "ok"
    return {"state": state, "off_ms": round(1000 * max(bad, key=abs), 1) if state == "off" else 0.0,
            "lags_ms": {n: round(1000 * v, 1) for n, v in seen.items()}}
