"""A finished file the way a DJ sees it: three-band waveform, beat grid with beat 1 marked, hits against the lines.

It reads audio only (the finished MP3; a drums stem cut to the file is optional and replaces it for timing). The grid is
arithmetic: beat 1 at ``beat1_s``, then one beat every ``60 / bpm`` seconds, 4 beats to the bar.

Method. In each of the three waveform bands an attack curve (rise in dB over 3 ms, 1 ms steps) is cut around every grid
line of a 16-bar window (a new window every 8 bars) and averaged: drums on the grid add up, voice and bass mostly do not.
The window's offset is the median time of the attacks next to that average's peak. A band counts in a window only if
enough beats have an attack there and no second peak rivals it. Bands are compared with themselves (window against that
band's file median), so their different attack shapes cannot look like drift, and bands that disagree leave the window
not judged. ``offset_ms`` is positive when the sound is late.

Calibration. On synthetic drums with known hit times the offset and the step at the switch are within about 2 ms.
On 40 reference intros called good (beat 1 aligned first; limits tuned on the odd numbers) 8 had too few timed windows
to pass drift. The window average under-reads movement: a steady ramp of D ms shows about 0.8 D, a swing out and back
about 0.6 D, so ``DRIFT_LIMIT_MS`` reliably catches 20 ms and not 10. On a drums stem ``DRUMS_DRIFT_LIMIT_MS`` catches
8 ms on the four songs it was set on; of 25 other remade songs it could time, 4 read over it (not known to be good).

Limits. 4/4, one tempo, known and exact ``bpm``: an error of 0.01 % already reads as about 20 ms of drift over four
minutes, and from about 0.1 % the windows smear and the answer is "not judged", not "fail". Attacks are searched only
within ``REACH_S`` of a beat line, so a shift of a whole beat or half a beat is invisible, and the kick on "the and" is
listed but not timed. Offsets come from whatever attacks most regularly near the line (often hats), not from the kick
alone. Deliberate swing or a late snare is read as it sounds. The kick list is a low-band heuristic: a sharp bass note
can be listed as a kick. Numbers are measurements against the grid, not a listening verdict.
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from scipy.signal import butter, find_peaks, sosfiltfilt

from . import SAMPLE_RATE, audio_io, waveform
from .groove_types import BEATS, Check

# attack curve
HOP = 44  # ~1 ms step
RMS_WIN = 132  # 3 ms: short enough to date an attack, long enough not to follow single cycles of the treble
FLOOR_DB = (
    -45.0
)  # under the band's loud level; rises inside the noise floor do not count
MAX_RISE_DB = 18.0  # one huge attack must not outvote many ordinary ones
# added to raw times so synthetic drum hits with known starts read zero (per band: low, mid, high)
BIAS_MS = {"low": 4.0, "mid": 3.0, "high": 0.0}

# one window
WIN_BARS, STEP_BARS = 16, 8
REACH_S = 0.070  # search each side of a line; also at most REACH_BEAT of a beat
REACH_BEAT = 0.2
CLUSTER_MS = 6  # attacks this near the averaged peak belong to it
RIVAL_MS = 12  # a second peak this far away is a different event
ATTACK_PCT = 97.0  # an attack is stronger than this share of the file's curve
SUPPORT_MIN = 0.45  # share of the window's beats that need an attack at the peak
BEATS_MIN = 12  # and never fewer than this many
RIVAL_MAX = 0.7  # second peak over first
AGREE_MS = 8.0  # bands further apart than this cannot date a window
COVER_MIN = 0.5  # a pass needs at least this share of the windows judged
# A window is read against its own band's place over the file, so a band timed in one window only is that place itself and
# reads "no move" wherever it lies. A band dates windows only if it is timed in this many, spread over the file.
BAND_WINDOWS, BAND_QUARTERS = 3, 2

# limits: above what 40 good reference intros show (tuned on the odd numbers), far above the error on synthetic drums
DRIFT_LIMIT_MS = 12.0  # largest minus smallest window, timed on the finished file
# the same on a drums stem: 4 good remade songs read 1.7 to 3.0 ms, and 8 ms of injected drift read at least 5.0 on them
DRUMS_DRIFT_LIMIT_MS = 4.5
OFFSET_LIMIT_MS = 12.0  # the whole file against the line
SWITCH_LIMIT_MS = 8.0  # first 16 bars of the song against the intro

# hits (for the picture and the kick pattern)
HIT_GAP_MS = 60
HIT_PCT = 98.0
KICK_HZ = (35.0, 120.0)
KICK_RISE_DB = 5.0
KICK_UNDER_DB = 9.0  # a kick's low end comes this near the file's loud low-band level
ON_BEAT = 0.125  # share of a beat: nearer than this to a line counts as on it


# ---------------------------------------------------------------- signal


def _mono(path_or_audio, rate: int) -> np.ndarray:
    if isinstance(path_or_audio, (str, Path)):
        return audio_io.to_mono(audio_io.load(path_or_audio, rate)).astype(np.float64)
    return audio_io.to_mono(path_or_audio).astype(np.float64)


def _level(x: np.ndarray, win: int) -> np.ndarray:
    """RMS over ``win`` samples, every ``HOP``."""
    c = np.concatenate(([0.0], np.cumsum(x * x)))
    at = np.arange(0, len(x) - win + 1, HOP)
    return np.sqrt(np.maximum(c[at + win] - c[at], 0.0) / win)


def _attack_curve(band: np.ndarray) -> np.ndarray:
    """Rise in dB over 3 ms."""
    env = _level(band, RMS_WIN)
    loud = np.percentile(env, 95) if len(env) else 0.0
    db = 20 * np.log10(env + loud * 10 ** (FLOOR_DB / 20) + 1e-7)
    rise = np.zeros_like(db)
    rise[3:] = db[3:] - db[:-3]
    return np.clip(rise, 0.0, MAX_RISE_DB)


def _times(n: int, rate: int, win: int = RMS_WIN) -> np.ndarray:
    return (np.arange(n) * HOP + win / 2) / rate


# ---------------------------------------------------------------- windows


def _read(curve, times, lines, reach, floor):
    """One band over the lines: ``(offset_s, support, rival, spread_s)``, or None with too little to average."""
    if len(lines) < BEATS_MIN:
        return None
    taus = np.arange(-reach, reach + 5e-4, 0.001)
    cut = np.interp(lines[:, None] + taus, times, curve, left=0.0, right=0.0)
    mean = np.convolve(
        np.minimum(cut, MAX_RISE_DB).mean(axis=0), [0.25, 0.5, 0.25], "same"
    )
    peak = int(mean.argmax())
    if mean[peak] <= 0:
        return None
    far = np.abs(np.arange(len(taus)) - peak) > RIVAL_MS
    rival = float(mean[far].max() / mean[peak]) if far.any() else 0.0
    lo = max(peak - CLUSTER_MS, 0)
    near = cut[:, lo : peak + CLUSTER_MS + 1]
    peaks = near.max(axis=1)
    has = peaks >= floor if floor >= MAX_RISE_DB else peaks > floor  # the curve stops at the cap: nothing is over a floor there
    if has.sum() < BEATS_MIN:
        return None
    at = taus[lo + near[has].argmax(axis=1)]
    offset = float(np.median(at))
    return offset, float(has.mean()), rival, float(np.abs(at - offset).mean())


def _solid(reading) -> bool:
    return reading is not None and reading[1] >= SUPPORT_MIN and reading[2] <= RIVAL_MAX


class _Grid:
    """The attack curves of one signal against one grid."""

    def __init__(
        self, bands: dict, rate: int, bpm: float, beat1_s: float, duration: float
    ):
        self.beat = 60.0 / bpm
        self.beat1 = beat1_s
        self.beats = max(0, int((duration - beat1_s) / self.beat))
        self.reach = min(REACH_S, REACH_BEAT * self.beat)
        self.curves = {k: _attack_curve(v) for k, v in bands.items()}
        self.times = {
            k: _times(len(v), rate) + BIAS_MS[k] / 1000.0
            for k, v in self.curves.items()
        }
        self.floors = {
            k: max(float(np.percentile(v, ATTACK_PCT)), 3.0) if len(v) else 3.0
            for k, v in self.curves.items()
        }

    def lines(self, first: int, last: int) -> np.ndarray:
        return self.beat1 + np.arange(max(first, 0), min(last, self.beats)) * self.beat

    def readings(self, first: int, last: int) -> dict:
        """Solid ``{band: (offset_s, support, rival, spread_s)}`` of the beats ``first`` to ``last``."""
        lines = self.lines(first, last)
        out = {
            k: _read(self.curves[k], self.times[k], lines, self.reach, self.floors[k])
            for k in self.curves
        }
        return {k: v for k, v in out.items() if _solid(v)}


def _weight(reading) -> float:
    """A band whose attacks fall tightly together dates a window better than one a voice smears."""
    _, support, rival, spread = reading
    return support * (1.0 - rival + 0.05) / (spread * 1000 + 0.5) ** 2


def _merge(values: dict, weights: dict) -> tuple[float | None, str | None]:
    """Weighted mean of the per-band values in seconds, or None with the reason."""
    if not values:
        return None, "no regular drum attack near the beat lines"
    if (max(values.values()) - min(values.values())) * 1000 > AGREE_MS:
        return None, "the low, mid and high bands disagree"
    total = sum(weights[k] for k in values)
    return sum(values[k] * weights[k] for k in values) / total, None


def _window_starts(beats: int) -> list[tuple[int, int]]:
    size, step = WIN_BARS * BEATS, STEP_BARS * BEATS
    if beats <= size:
        return [(0, beats)] if beats else []
    starts = list(range(0, beats - size + 1, step))
    if beats - size - starts[-1] >= step // 2:
        starts.append(beats - size)
    return [(a, a + size) for a in starts]


def _timing(grid: _Grid, intro_beats: int) -> dict:
    spans = _window_starts(grid.beats)
    reads = [grid.readings(a, b) for a, b in spans]
    def enough(k) -> bool:
        """``k`` is timed often enough, in enough of the file, to have a place of its own to be compared with."""
        timed = [(a + b) / 2 for r, (a, b) in zip(reads, spans) if k in r]
        return len(timed) >= BAND_WINDOWS and len({min(int(4 * at / grid.beats), 3) for at in timed}) >= BAND_QUARTERS

    # each band's own file-wide level: windows are compared with it, never with another band
    level = {k: float(np.median([r[k][0] for r in reads if k in r])) for k in grid.curves if enough(k)}
    support = {k: sum(_weight(r[k]) for r in reads if k in r) for k in level}
    base = (
        sum(level[k] * support[k] for k in level) / sum(support.values())
        if level
        else None
    )

    def place(read: dict, first: int, last: int) -> dict:
        rel = {k: read[k][0] - level[k] for k in read if k in level}
        value, why = _merge(rel, {k: _weight(read[k]) for k in rel})
        if read and not rel:
            why = "the only attacks near the beat lines are in a band timed too seldom to be compared"
        return {
            "bar": first // BEATS + 1,
            "bars": (last - first) // BEATS,
            "at_s": round(grid.beat1 + first * grid.beat, 3),
            "offset_ms": None if value is None else round((base + value) * 1000, 2),
            "why_not": why,
            "bands": sorted(rel),
        }

    windows = [place(r, a, b) for r, (a, b) in zip(reads, spans)]
    intro_beats = min(intro_beats, grid.beats)
    after = min(intro_beats + WIN_BARS * BEATS, grid.beats)
    head, tail = grid.readings(0, intro_beats), grid.readings(intro_beats, after)
    intro = place(head, 0, intro_beats)
    entry = place(tail, intro_beats, after)
    song_windows = [
        place(
            grid.readings(a + intro_beats, b + intro_beats),
            a + intro_beats,
            b + intro_beats,
        )
        for a, b in _window_starts(grid.beats - intro_beats)
    ]
    # the step uses only bands solid on both sides, so it carries no band-to-band difference
    both = {k: tail[k][0] - head[k][0] for k in head if k in tail}
    step, step_why = _merge(
        both, {k: min(_weight(head[k]), _weight(tail[k])) for k in both}
    )
    if len(tail) > 1 and entry["offset_ms"] is None:        # late hats over drums on the grid: the song's own feel
        step, step_why = None, f"after it {entry['why_not']}"

    def middle(items):
        got = [w["offset_ms"] for w in items if w["offset_ms"] is not None]
        return (round(float(np.median(got)), 2), got) if got else (None, got)

    offset, got = middle(windows)
    return {
        "median_offset_ms": offset,
        "windows": windows,
        "windows_judged": len(got),
        "drift_ms": round(max(got) - min(got), 2) if len(got) >= 2 else None,
        "intro": intro,
        "song": {"offset_ms": middle(song_windows)[0], "windows": song_windows},
        "switch_step_ms": None if step is None else round(step * 1000, 2),
        "switch_why_not": step_why,
    }


# ---------------------------------------------------------------- hits


def _describe(times_s: np.ndarray, grid: _Grid) -> list[dict]:
    """Time, bar, beat (quarters of a beat) and distance from that grid position."""
    out = []
    for t in times_s:
        units = (t - grid.beat1) / grid.beat
        q = round(units * 4) / 4
        if q < 0 or q >= grid.beats:
            continue
        on = bool(abs(units - round(units)) <= ON_BEAT)
        q = float(round(units)) if on else q
        out.append(
            {
                "time_s": round(float(t), 4),
                "bar": int(q // BEATS) + 1,
                "beat": q % BEATS + 1,
                "offset_ms": round((units - q) * grid.beat * 1000, 2),
                "on_beat": on,
            }
        )
    return out


def _hits(mono: np.ndarray, grid: _Grid, rate: int) -> tuple[list[dict], list[dict]]:
    """``(kicks, drum hits)``. A kick is a low-band rise, dated at the sharpest attack around it."""
    total = sum(grid.curves.values())
    if not len(total):
        return [], []
    times = grid.times["high"]
    threshold = max(float(np.percentile(total, HIT_PCT)), 6.0)
    peaks, _ = find_peaks(total, height=threshold, distance=HIT_GAP_MS)
    sos = butter(2, KICK_HZ, "bandpass", fs=rate, output="sos")
    low = 20 * np.log10(_level(sosfiltfilt(sos, mono), 882) + 1e-5)
    lag = int(0.03 * rate / HOP)
    rise = np.zeros_like(low)
    rise[lag:] = low[lag:] - low[:-lag]
    loud = np.percentile(low, 90)
    starts, _ = find_peaks(rise, height=KICK_RISE_DB, distance=int(0.09 * rate / HOP))
    low_times = _times(len(low), rate, 882)
    kicks = []
    for i in starts:
        if low[i : i + lag].max() < loud - KICK_UNDER_DB:
            continue
        a, b = np.searchsorted(times, (low_times[i] - 0.065, low_times[i] + 0.010))
        if b > a and total[a + int(np.argmax(total[a:b]))] >= threshold:
            kicks.append(times[a + int(np.argmax(total[a:b]))])
    return _describe(np.unique(kicks), grid), _describe(times[peaks], grid)


# ---------------------------------------------------------------- public


def hit_times(drums: np.ndarray, rate: int) -> tuple[np.ndarray, np.ndarray]:
    """``(kicks, other hits)`` of a drum stem as times: the two lists ``measure`` reports, without a grid. "Other" is
    every strong hit more than 40 ms from a kick (snare, clap, loud hats)."""
    mono = _mono(drums, rate)
    if len(mono) < rate:
        return np.zeros(0), np.zeros(0)
    anywhere = _Grid(waveform.split_bands(mono, rate), rate, 120.0, 0.0, len(mono) / rate)
    kicks, hits = (np.array([h["time_s"] for h in part]) for part in _hits(mono, anywhere, rate))
    if len(kicks) and len(hits):
        hits = hits[[np.abs(kicks - t).min() > 0.04 for t in hits]]
    return kicks, hits


def measure(
    path_or_audio,
    *,
    bpm: float,
    beat1_s: float = 0.010,
    intro_bars: int = 8,
    drums=None,
    rate: int = SAMPLE_RATE,
) -> dict:
    """Timing of a finished file against its grid, JSON-serialisable.

    ``path_or_audio`` is a file FFmpeg reads, or mono / ``(frames, 2)`` samples at ``rate``. ``drums``, the same, cut to
    the file's timeline, replaces it for every timing number. See the module text for the method and its limits.

    ``median_offset_ms``, ``drift_ms`` (largest minus smallest window) and ``switch_step_ms`` are None when not judged.
    ``windows`` covers the whole file, ``song["windows"]`` restarts at the switch, ``intro`` is one reading over the
    intro. ``kicks`` and ``hits`` list every detection; ``share_within_10ms`` counts the on-beat ones against the line,
    and ``kick_share_by_beat`` is the share of bars with a kick on beat 1, 2, 3, 4.
    """
    if not bpm > 0 or not math.isfinite(bpm):
        raise ValueError("bpm must be a positive number")
    signal = _mono(path_or_audio if drums is None else drums, rate)
    if len(signal) < rate:
        raise ValueError("less than one second of audio")
    duration = len(signal) / rate
    grid = _Grid(waveform.split_bands(signal, rate), rate, bpm, beat1_s, duration)
    kicks, hits = _hits(signal, grid, rate)
    on = [h["offset_ms"] for h in kicks if h["on_beat"]]
    if len(on) < BEATS_MIN:
        on = [h["offset_ms"] for h in hits if h["on_beat"]]
    bars = grid.beats // BEATS
    filled = {
        (k["bar"], int(k["beat"])) for k in kicks if k["on_beat"] and k["bar"] <= bars
    }
    return {
        "bpm": float(bpm),
        "beat1_s": float(beat1_s),
        "intro_bars": int(intro_bars),
        "bars": bars,
        "duration_s": round(duration, 3),
        "source": "file" if drums is None else "drums",
        **_timing(grid, intro_bars * BEATS),
        "share_within_10ms": round(float(np.mean(np.abs(on) <= 10)), 3) if on else None,
        "kick_share_by_beat": [
            (
                round(
                    sum((bar, beat) in filled for bar in range(1, bars + 1)) / bars, 3
                )
                if bars
                else 0.0
            )
            for beat in range(1, BEATS + 1)
        ],
        "kicks": kicks,
        "hits": hits,
    }


def verdict(m: dict) -> list[Check]:
    """``grid_drift``, ``grid_offset`` and ``grid_switch`` from a ``measure`` result.

    A check without enough evidence has ``judged`` False, ``value`` None, ``passed`` True (it must not block a file) and
    a ``why`` that starts "Not judged". The drift limit is tighter when ``measure`` was given a drums stem.
    """
    judged = [w for w in m["windows"] if w["offset_ms"] is not None]
    total = len(m["windows"])
    covered = total > 0 and len(judged) >= COVER_MIN * total
    reasons = [w["why_not"] for w in m["windows"] if w["why_not"]]
    reason = (
        max(set(reasons), key=reasons.count) if reasons else "the file is too short"
    )

    # a number taken from part of the file says which part
    partly = "" if len(judged) == total else f" Only {len(judged)} of {total} stretches could be timed."

    def unknown(name, limit, why=None):
        text = (
            why or f"only {len(judged)} of {total} stretches could be timed ({reason})"
        )
        return Check(name, True, None, limit, f"Not judged: {text}.", judged=False)

    drift = m["drift_ms"]
    limit = DRUMS_DRIFT_LIMIT_MS if m["source"] == "drums" else DRIFT_LIMIT_MS
    if drift is None or (drift <= limit and not covered):
        first = unknown("grid_drift", limit)
    else:
        worst = max(judged, key=lambda w: abs(w["offset_ms"] - m["median_offset_ms"]))
        ok = drift <= limit
        why = (
            f"The beats stay within {drift:.0f} ms of each other through the file."
            if ok
            else f"The beats move {drift:.0f} ms against the grid; the worst 16 bars start at bar {worst['bar']}."
        )
        first = Check("grid_drift", ok, drift, limit, why + partly, worst["at_s"], worst["bar"])

    offset = m["median_offset_ms"]
    if offset is None or not covered:
        second = unknown("grid_offset", OFFSET_LIMIT_MS)
    else:
        side = "after" if offset > 0 else "before"
        why = f"The drums sit {abs(offset):.0f} ms {side} the grid lines (beat 1 at {m['beat1_s'] * 1000:.0f} ms)."
        if abs(offset) < 1:
            why = "The drums sit on the grid lines."
        second = Check(
            "grid_offset",
            abs(offset) <= OFFSET_LIMIT_MS,
            offset,
            OFFSET_LIMIT_MS,
            why + partly,
            m["beat1_s"],
            1,
        )

    step = m["switch_step_ms"]
    bar = m["intro_bars"] + 1
    if step is None:
        third = unknown(
            "grid_switch",
            SWITCH_LIMIT_MS,
            f"the switch cannot be timed ({m['switch_why_not']})",
        )
    else:
        side = "later" if step > 0 else "earlier"
        why = f"The song's drums come {abs(step):.0f} ms {side} against the grid than the intro's, from bar {bar}."
        if abs(step) < 1:
            why = f"No step in timing where the song comes in at bar {bar}."
        at = round(m["beat1_s"] + m["intro_bars"] * BEATS * 60.0 / m["bpm"], 3)
        third = Check(
            "grid_switch",
            abs(step) <= SWITCH_LIMIT_MS,
            step,
            SWITCH_LIMIT_MS,
            why,
            at,
            bar,
        )
    return [first, second, third]


# ---------------------------------------------------------------- picture

WIDTH_PX, HEIGHT_PX, DPI = 1080, 1620, 120
BG, INK, MUTED, DOWNBEAT, GOOD, BAD = (
    "#101114",
    "#f2f2ef",
    "#9a9a94",
    "#ff5a4f",
    "#2fd08a",
    "#ffb02e",
)
BAND_COLOURS = {"low": "#3b7be0", "mid": "#d98a1f", "high": "#f4f2ea"}


def _font() -> list[str]:
    """Inter where it is installed, else the DejaVu face matplotlib ships (which also has Arabic)."""
    from matplotlib import font_manager

    names = {f.name for f in font_manager.fontManager.ttflist}
    return [n for n in ("Inter", "DejaVu Sans") if n in names] or ["sans-serif"]


def _drawable_title(title: str | None) -> str | None:
    """Right-to-left text needs matplotlib 3.11's shaping; older versions would draw it broken and reversed."""
    if not title:
        return None
    import matplotlib

    rtl = any("\u0590" <= c <= "\u08ff" or "\ufb1d" <= c <= "\ufefc" for c in title)
    if rtl and tuple(int(v) for v in matplotlib.__version__.split(".")[:2]) < (3, 11):
        return None
    return title if len(title) <= 46 else title[:45].rstrip() + "\u2026"


def _strips(m: dict) -> list[tuple[int, str]]:
    bars, intro = m["bars"], m["intro_bars"]
    last = max(bars - 2, 0)
    want = [
        (0, "Start of the file"),
        (max(intro - 1, 0), "Where the song comes in"),
        (max(bars // 2 // 4 * 4, 0), "Middle of the song"),
        (max(int(bars * 0.9) // 4 * 4, 0), "Near the end"),
    ]
    return [(min(bar, last), name) for bar, name in want]


def picture(
    m: dict, audio, out_png, title: str | None = None, *, rate: int = SAMPLE_RATE
) -> Path:
    """Phone-readable PNG (1080 px wide): four two-bar close-ups with the grid, then every window's distance from it.

    ``m`` is ``measure``'s result, ``audio`` the file or samples to draw (the finished file, not the stem).
    """
    import matplotlib  # deferred: heavy, only the picture needs it

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    x = _mono(audio, rate)
    bands = waveform.split_bands(x, rate)
    beat = 60.0 / m["bpm"]
    b0 = m["beat1_s"]
    with plt.rc_context({"font.family": _font(), "text.color": INK}):
        fig = plt.figure(
            figsize=(WIDTH_PX / DPI, HEIGHT_PX / DPI), dpi=DPI, facecolor=BG
        )

        def axes(top, height):
            ax = fig.add_axes(
                [0.07, 1 - (top + height) / HEIGHT_PX, 0.89, height / HEIGHT_PX],
                facecolor=BG,
            )
            for spine in ax.spines.values():
                spine.set_visible(False)
            return ax

        def text(px_x, top, value, size, colour=INK, **kw):
            fig.text(
                px_x / WIDTH_PX,
                1 - top / HEIGHT_PX,
                value,
                fontsize=size,
                color=colour,
                va="top",
                **kw,
            )

        shown = _drawable_title(title)
        text(75, 36, shown or "Beat grid", 19, weight="bold", parse_math=False)
        text(
            75,
            92,
            f"{m['bpm']:g} BPM, {m['bars']} bars, intro {m['intro_bars']} bars",
            11,
            MUTED,
        )
        text(
            75,
            122,
            "Red line = beat 1   White = beats 2, 3, 4   Green arrow = kick found",
            10,
            MUTED,
        )

        for row, (bar, name) in enumerate(_strips(m)):
            top = 165 + row * 250
            text(75, top, name, 12, weight="bold")
            ax = axes(top + 68, 150)
            first = bar * BEATS
            t0, t1 = b0 + (first - 0.25) * beat, b0 + (first + 8.25) * beat
            edges = np.linspace(t0, t1, 901)
            at = np.clip((edges * rate).astype(int), 0, len(x) - 1)
            part = x[at[0] : at[-1] + 1]
            gain = max(float(np.abs(part).max()) if len(part) else 0.0, 1e-6)
            units = (edges[:-1] - b0) / beat
            for key, colour in BAND_COLOURS.items():
                peak = (
                    np.maximum.reduceat(
                        np.abs(bands[key][at[0] : at[-1] + 1]), at[:-1] - at[0]
                    )
                    / gain
                )
                ax.fill_between(units, -peak, peak, color=colour, lw=0, step="post")
            for k in range(first, first + 9):
                down = k % BEATS == 0
                ax.axvline(
                    k,
                    color=DOWNBEAT if down else "#ffffff",
                    lw=1.8 if down else 0.9,
                    alpha=1 if down else 0.7,
                )
                ax.text(k, 1.16, f"{k // BEATS + 1}.{k % BEATS + 1}", ha="center", va="bottom", fontsize=9,
                        color=INK if down else MUTED, weight="bold" if down else "normal")  # fmt: skip
            kicks = [(k["time_s"] - b0) / beat for k in m["kicks"]]
            kicks = [u for u in kicks if first - 0.2 < u < first + 8.2]
            ax.plot(
                kicks,
                [-1.14] * len(kicks),
                "^",
                color=GOOD,
                ms=7,
                mec=BG,
                clip_on=False,
            )
            ax.set(
                xlim=(first - 0.25, first + 8.25),
                ylim=(-1.05, 1.05),
                xticks=[],
                yticks=[],
            )

        text(
            75,
            1180,
            "Distance from the grid line, every 16 bars (ms, up = late)",
            12,
            weight="bold",
        )
        text(75, 1214, _summary(m), 10, MUTED)
        ax = axes(1256, 290)
        worst = max((abs(w["offset_ms"]) for w in m["windows"] if w["offset_ms"] is not None), default=0.0)
        lim = max(40, 10 * math.ceil((worst + 5) / 10))  # a reading off the chart would look like no fault
        ax.axhspan(-10, 10, color=GOOD, alpha=0.12, lw=0)
        ax.axhline(0, color=INK, lw=0.9)
        ons = [
            (k["bar"] + (k["beat"] - 1) / BEATS, k["offset_ms"])
            for k in m["kicks"]
            if k["on_beat"]
        ]
        ax.plot(
            [a for a, _ in ons],
            [b for _, b in ons],
            "o",
            color=MUTED,
            ms=2.2,
            mec="none",
            alpha=0.45,
        )
        for w in m["windows"]:
            span = (w["bar"], w["bar"] + w["bars"])
            if w["offset_ms"] is None:
                ax.plot(span, [-0.9 * lim] * 2, color=BAD, lw=2, alpha=0.7)
            else:
                ax.plot(sum(span) / 2, w["offset_ms"], "o", color=GOOD, ms=8, mec=BG)
        mids = [w["bar"] + w["bars"] / 2 for w in m["windows"]]
        values = [np.nan if w["offset_ms"] is None else w["offset_ms"] for w in m["windows"]]
        ax.plot(mids, values, color=GOOD, lw=1.6, alpha=0.8)  # a gap stays a gap
        ax.axvline(m["intro_bars"] + 1, color=DOWNBEAT, lw=1.2)
        ax.text(m["intro_bars"] + 2, 0.825 * lim, "song comes in", color=MUTED, fontsize=9)
        ax.set(
            xlim=(1, max(m["bars"] + 1, 2)),
            ylim=(-lim, lim),
            yticks=sorted({-30, -10, 0, 10, 30} | ({-lim, lim} if lim > 40 else set())),
        )
        ax.tick_params(colors=MUTED, length=0, labelsize=9)
        legend = "Green = 16-bar reading   Grey = single kicks   Orange bar = not judged   Bottom numbers = bar"
        text(75, 1580, legend, 9, MUTED)
        out_png = Path(out_png)
        out_png.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(out_png, dpi=DPI, facecolor=BG)
        plt.close(fig)
    return out_png


def _summary(m: dict) -> str:
    """The three verdict numbers, so the picture never claims more than the checks do."""
    drift, offset, step = (c.value for c in verdict(m))
    if drift is None and offset is None:
        return f"Not judged: only {m['windows_judged']} of {len(m['windows'])} stretches could be timed."
    parts = (("Off the line", offset, "+d"), ("Movement", drift, "d"), ("Step where the song starts", step, "+d"))
    words = []
    for name, value, spec in parts:
        words.append(f"{name} not judged" if value is None else f"{name} {format(round(value), spec)} ms")
    return "   ".join(words).replace("+0 ms", "0 ms")
