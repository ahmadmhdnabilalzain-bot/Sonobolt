"""The delivered file as another DJ program opens it: its own tempo tag, a first beat, one straight grid; and its kicks against the source (DJAI-662).

Nothing of our tempo map, beat 1 or stems is used for the grid. ``read_grid`` reads the tempo tag as text, takes the first strong low hit as the first beat
and lays a line on every beat to the end; every bar's pattern is read against the song's own on those lines. The tempo the hits really keep is found on its own (``kept_tempo``) and compared with the tag. The file is decoded twice:
with the encoder's start delay cut off (what a program does that reads the header) and with it left in.

``compare_kicks`` follows the song part of the file through the untouched source, bar by bar, by its sound above the low end, and compares every low
drum hit of the source with the same place of the file: there, weaker, gone, or with a second hit beside it.

Limits: which hit a given program takes for its first beat, and how it treats the header, is not known here and no program was run. A low hit is a kick, a bass note
or a hand drum: the file does not say which. A bar whose pattern changes, or that has too few hits, is not judged by the grid; a song that lags as a whole
is seen by its first beat only. A kick that is gone under a hat that stays reads as a thin one. A second hit closer than ``CLOSE_S`` melts into the
first. The kicks of the intro are not compared, because the source has no such intro. A bar with no match in the source is
"not measured". A tempo more than ``SPAN`` away from the tag is not searched for.
"""
from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter1d, maximum_filter1d
from scipy.signal import butter, sosfilt, sosfiltfilt, stft

from .. import audio_io, bar_check
from ..groove_types import BEATS
from ..tempo_grid import TempoGrid

RATE = audio_io.SAMPLE_RATE
LOW_HZ = (35.0, 150.0)
CLICK_HZ = (1500.0, 6000.0)        # where the stroke of a drum is
SPAN = 0.015                       # the tempo is searched this share around the tag
SWAY = 0.04                        # share by which the source's bar may be longer or shorter than the one before it
ON_LINE = 1 / 8                    # beats: an early hit this near a line is meant for it
FIRST_S = 0.05                     # the first line this near our beat 1 is on it: a soft kick takes about as long to be there
OFF_S, DRIFT_S = 0.025, 0.010      # one hit off its line (as ``bar_check``); start to end of the song (the DJ's judgement, not a measurement)
STRONG = 0.5                       # of a usual strong hit: weaker ones are ghosts
MIN_HITS = 16
BINS, SMOOTH_S = 1600, 0.012      # of one bar's drawing
ENV_RATE = 1000                    # per second, about: 44 samples a step
HOP_S = (RATE // ENV_RATE) / RATE
CLOSE_S = 0.030
WEAK_DB, GONE_DB = -4.0, -12.0
SECOND, TAIL_SLACK_S = 0.2, 0.012              # a second hit right after a kick: this share of the kick over what the source has,
#                                                in the low end and in the stroke. The low end alone also changes when kick and bass are stretched apart
GHOST, NEAR_S, EDGE_S = 0.15, 0.025, 0.04    # a hit is extra when the source has not even a faint one this near
SECOND_MAPPED = 0.14               # the low end's limit where a kick is read with a map, which then asks for an onset the source lacks; the click's stays SECOND
LOW_MAPPED_S = 0.05                # ... and its size is read over this long a window, so that two low notes that beat are not read as a hit
STRONGER_DB = 2.5                  # a hit of the source that ours has this much louder is remarked with its level; it is no second hit
MOVED_S = 0.030                    # a source's hit this near, which the file has nowhere else, is that hit moved, not a new one: the reach of ``_attack``
FRAME_S = 0.01
ODD = 0.05                         # no player changes his tempo so much for one bar: a choice, not a measurement
PLACED = 1 / 16                       # bars either way that the build's own word for the song's place is refined within
MIN_LIKE = 0.7                     # a bar must match the source this well to be compared


@dataclass(frozen=True)
class Reading:
    """One plain grid on one way of decoding the file."""
    first_s: float                 # the first beat, from the start of the audio
    bars: int
    judged: int                    # bars whose low hits and strokes can both be told from the song's own pattern
    worst_ms: float                # of the bars where the two agree
    worst_bar: int                 # from 1, counted from the first beat
    off: tuple[int, ...]           # bars where both sit more than ``OFF_S`` away, the same way
    drift_ms: float                # start to end, by the tempo the hits keep


def tempo_tag(path: str | Path) -> str | None:
    """The tempo tag as it is written, None without one."""
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format_tags", "-of", "json", str(Path(path).absolute())],
                         capture_output=True, check=True).stdout
    tags = {k.lower(): v for k, v in (json.loads(out).get("format", {}).get("tags") or {}).items()}
    return next((str(tags[k]).strip() for k in ("tbpm", "bpm") if tags.get(k)), None)


def decode(path: str | Path, *, trimmed: bool) -> np.ndarray:
    """Mono. ``trimmed`` False: the encoder's start delay and end padding stay in."""
    cmd = ["ffmpeg", "-v", "error", *([] if trimmed else ["-flags2", "+skip_manual"]), "-i", str(Path(path).absolute()), "-map", "0:a:0", "-f", "f32le",
           "-ac", "1", "-ar", str(RATE), "-"]
    return np.frombuffer(subprocess.run(cmd, check=True, capture_output=True).stdout, "<f4").copy()


def level(mono: np.ndarray, band: tuple[float, float] = LOW_HZ, size_s: float = 0.03) -> np.ndarray:
    """Level of one band, the low end if none is named, ``ENV_RATE`` a second."""
    size, hop = int(size_s * RATE), RATE // ENV_RATE
    total = np.concatenate(([0.0], np.cumsum(np.pad(sosfiltfilt(butter(4, band, "bandpass", fs=RATE, output="sos"), mono), size // 2) ** 2)))
    return np.sqrt(np.maximum(total[size:] - total[:-size], 0)[::hop] / size)


def level_so_far(mono: np.ndarray, size_s: float = 0.015) -> np.ndarray:
    """``level`` of the low end read one way only, each step from what came up to it: a hit that follows cannot be heard in the beginning of the one before."""
    size, hop = int(size_s * RATE), RATE // ENV_RATE
    total = np.concatenate(([0.0], np.cumsum(np.pad(sosfilt(butter(4, LOW_HZ, "bandpass", fs=RATE, output="sos"), mono), (size, 0)) ** 2)))
    return np.sqrt(np.maximum(total[size:] - total[:-size], 0)[::hop] / size)


def rises(env: np.ndarray, least: float) -> tuple[np.ndarray, np.ndarray]:
    """``(times, sizes)`` of the places where the low end jumps up by more than ``least`` of a usual strong hit: the steepest point of each jump."""
    step = int(0.015 * ENV_RATE)
    padded = np.pad(env, step)
    rise = np.maximum(padded[2 * step:] - padded[:-2 * step], 0)
    if not rise.any():
        return np.zeros(0), np.zeros(0)
    top = rise == maximum_filter1d(rise, 2 * int(CLOSE_S * ENV_RATE) + 1)
    usual = np.percentile(rise[top & (rise > 0.1 * rise.max())], 75)
    at = np.flatnonzero(top & (rise > least * usual))
    at = at[np.diff(at, prepend=-10) > 1]                                     # a flat top is one hit
    return at * HOP_S, rise[at] / usual


def low_hits(mono: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    return rises(level(mono), STRONG)


def kept_tempo(times: np.ndarray, power: np.ndarray, near: float) -> float:
    """The one tempo the hits keep best, searched around ``near``: the beat, its half and its quarter together."""
    span = max(float(times[-1] - times[0]), 1.0)
    weight = np.sqrt(power / power.max())

    def fit(tempos):
        turns = np.outer(tempos / 60.0, times)
        return sum(np.abs((weight * np.exp(2j * np.pi * k * turns)).sum(axis=1)) for k in (1, 2, 4))

    coarse = np.arange(near * (1 - SPAN), near * (1 + SPAN), 60 * 0.05 / span)
    best = float(coarse[np.argmax(fit(coarse))])
    fine = best + np.linspace(-1, 1, 201) * 60 * 0.05 / span
    return float(fine[np.argmax(fit(fine))])


def pattern_lags(times: np.ndarray, power: np.ndarray, first: float, beat: float, bars: int) -> list[float | None]:
    """Per bar, the seconds its hits sit after the song's usual bar, looked for up to half a beat either way. The whole bar is compared, not the beat: a syncopated
    beat looks like itself half a beat later, a bar does not. None: another pattern, too few hits, or two places that fit alike."""
    place = (times - first + beat / 2) / (BEATS * beat)                    # the 1 is not at the edge
    drawn = np.zeros((bars, BINS))
    inside = (place >= 0) & (place < bars)
    np.add.at(drawn, (place[inside].astype(int), (place[inside] % 1 * BINS).astype(int)), np.sqrt(power[inside]))
    drawn = gaussian_filter1d(drawn, SMOOTH_S / (BEATS * beat) * BINS, axis=1, mode="wrap")
    usual = np.median(drawn, axis=0) if (np.median(drawn, axis=0) > 0).any() else drawn.mean(axis=0)
    reach = BINS // (2 * BEATS)
    shifts = np.arange(-reach, reach + 1)
    turned = np.stack([np.roll(usual, k) for k in shifts])
    out: list[float | None] = []
    for bar in range(bars):
        if np.count_nonzero(place[inside].astype(int) == bar) < bar_check.MIN_ATTACKS // 2:
            out.append(None)
            continue
        fits = turned @ drawn[bar] / (np.linalg.norm(usual) * np.linalg.norm(drawn[bar]) + 1e-12)
        k = int(np.argmax(fits))
        away = np.abs(shifts - shifts[k]) > reach // 3
        sure = fits[k] >= bar_check.MIN_MATCH and fits[away].max(initial=0.0) <= bar_check.RIVAL * fits[k] and 0 < k < len(shifts) - 1
        out.append(float(shifts[k] / BINS * BEATS * beat) if sure else None)
    return out


def read_grid(mono: np.ndarray, bpm: float) -> Reading | None:
    """None when the file has too few low hits for a grid. A bar is read by its whole pattern against the song's own (``pattern_lags``), so a drum that is
    played beside the beat all along is no fault, and a bar that moves is one only where the low hits and the strokes say so together."""
    times, power = low_hits(mono)
    if len(times) < MIN_HITS:
        return None
    beat = 60.0 / bpm
    first = float(times[0])
    early = times[times < first + 8 * BEATS * beat]
    away = (early - first) / beat
    away = (away - np.round(away)) * beat
    first += float(np.median(away[np.abs(away) < ON_LINE * beat]))         # one early or late hit does not place the whole grid
    bars = int((len(mono) / RATE - first) / (BEATS * beat))
    strokes = rises(level(mono, CLICK_HZ, 0.01), GHOST)
    low, high = (pattern_lags(t, p, first, beat, bars) for t, p in (rises(level(mono), GHOST), strokes))
    both = {k + 1: (a + b) / 2 for k, (a, b) in enumerate(zip(low, high, strict=True)) if a is not None and b is not None and abs(a - b) <= bar_check.AGREE_S}
    judged = sum(a is not None and b is not None for a, b in zip(low, high, strict=True))
    worst = max(both, key=lambda k: abs(both[k]), default=0)
    drift = (float(times[-1]) - first) * (bpm / kept_tempo(times, power, bpm) - 1)
    return Reading(first, bars, judged, 1000 * abs(both.get(worst, 0.0)), worst, tuple(k for k, v in both.items() if abs(v) > OFF_S), 1000 * drift)


# --------------------------------------------------------------------------- the kicks against the source
def picture(mono: np.ndarray) -> np.ndarray:
    """``(bands, frames)``: the sound from about 170 Hz to 6 kHz, ``FRAME_S`` a frame, loud and soft drawn together. Two bars of one groove differ in it, by their
    singing and playing, where their low ends are the same."""
    hop, size = int(FRAME_S * RATE), 2048
    spectrum = np.abs(stft(mono, RATE, nperseg=size, noverlap=size - hop, padded=True)[2][8:288])
    return np.log1p(200 * spectrum.reshape(40, 7, -1).mean(axis=1)).astype(np.float32)


def _cut(shown: np.ndarray, start_s: float, seconds: float, count: int) -> np.ndarray:
    at = np.clip((start_s + np.arange(count) * seconds / count) / FRAME_S, 0, shown.shape[1] - 2)
    low = at.astype(int)
    part = (at - low).astype(np.float32)
    return (shown[:, low] * (1 - part) + shown[:, low + 1] * part).ravel()


def _like(a: np.ndarray, b: np.ndarray) -> float:
    a, b = a - a.mean(), b - b.mean()
    return float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-12))


def _best(theirs: np.ndarray, ours: np.ndarray, starts: np.ndarray, lengths: np.ndarray) -> tuple[float, float, float]:
    """``(start, length, likeness)`` of the stretch of ``theirs`` that is most like ``ours``."""
    found = np.array([[_like(_cut(theirs, a, n, len(ours) // len(theirs)), ours) for n in lengths] for a in starts])
    i, k = np.unravel_index(int(np.argmax(found)), found.shape)
    return float(starts[i]), float(lengths[k]), float(found[i, k])


Bar = tuple[float, float, float, float]        # file time, source time, source length, likeness


def follow(ours: np.ndarray, theirs: np.ndarray, entry_s: float, bar_s: float, their_bar_s: float, about_s: float, placed: bool = False) -> list[Bar]:
    """Every bar of the song part in the source, both as a ``picture``. ``about_s``: where the source has the entry; ``placed``: the build knows it, nothing is searched. Else it is a belief: Bars of one groove look alike, so the way is walked
    from that bar, the one before and the one after, and the one that fits the whole song best is kept."""
    bars = int((ours.shape[1] * FRAME_S - entry_s) / bar_s)
    if bars < 1:
        return []
    walks = [_walk(ours, theirs, entry_s, bar_s, their_bar_s, about_s + k * their_bar_s, bars, PLACED if placed else 0.5) for k in ((0,) if placed else (0, -1, 1))]
    return max(walks, key=lambda w: np.mean([like for *_, like in w]))


def _walk(ours: np.ndarray, theirs: np.ndarray, entry_s: float, bar_s: float, their_bar_s: float, about_s: float, bars: int, around: float = 0.5) -> list[Bar]:
    """Bar by bar from ``about_s`` (``around`` bars either way), each with a length of its own: a player's tempo is not one number."""
    wide = min(4, bars)
    first = _cut(ours, entry_s, wide * bar_s, 50 * wide)
    at, long, _ = _best(theirs, first, about_s + their_bar_s * np.linspace(-around, around, 65), wide * their_bar_s * np.linspace(1 - SWAY, 1 + SWAY, 7))
    long /= wide
    out = []
    for bar in range(bars):
        shape = _cut(ours, entry_s + bar * bar_s, bar_s, 100)
        a, n, like = _best(theirs, shape, at + np.arange(-0.08, 0.0801, 0.01), long * np.linspace(1 - SWAY, 1 + SWAY, 7))
        a, n, like = _best(theirs, shape, a + np.arange(-0.008, 0.0081, 0.002), n * np.linspace(1 - SWAY / 4, 1 + SWAY / 4, 5))
        if like < MIN_LIKE:                                                   # lost: a part of the song may be left out or come twice here
            b, m, again = _best(theirs, shape, at + np.arange(-0.6, 0.601, 0.01) * their_bar_s / 2, their_bar_s * np.linspace(1 - SWAY, 1 + SWAY, 5))
            a, n, like = (b, m, again) if again > like else (a, n, like)
        if like >= MIN_LIKE:
            at, long = a, n
        out.append((entry_s + bar * bar_s, at, long, like))
        at += long
    return out


@dataclass(frozen=True)
class Kicks:
    compared: int
    gone: tuple[int, ...]                 # bars of the finished file, from 1, one entry a kick
    weak: tuple[int, ...]
    thin: tuple[int, ...]                 # the stroke is there, its low end is weaker
    extra: tuple[int, ...]                # a low hit the source does not have there
    blind: tuple[int, ...]                # bars with no match in the source
    odd: tuple[int, ...]                  # bars that take clearly more or less of the source than their neighbours: something was skipped, repeated or squeezed
    pace: tuple[float, float] | None      # the slowest and the fastest bar: seconds of the source in it, against the usual bar (1.0)
    weakest_db: float = 0.0               # of the weaker ones
    like: float = 0.0                     # how like the source the compared bars are, the middle one, 1 is the same
    walk: tuple[Bar, ...] = ()            # where every bar of the file lies in the source
    stronger: tuple = ()                  # (bar, dB): a hit of the source that ours has louder, read with a ``clock`` only


def compare_kicks(file: np.ndarray, source: np.ndarray, drums: np.ndarray | None, *, entry_s: float, bar_s: float, their_bar_s: float, about_s: float,
                  intro_bars: int, placed: bool = False, clock: list | None = None, made: list | None = None) -> Kicks:
    """``file``, ``source``, ``drums`` (the source's own drums, None: the hits are looked for in the whole source): mono.

    A kick is looked for where the file rises as the source does (``_attack``). Anything before the kick that the source has not, a soft hit or a tail of the
    laid beat, can draw that fit up to 30 ms early, and the kick's own body or the source's next note then reads as a second hit. With ``clock`` (the build's
    ``source_map``; [] where there is none) every kick is read at the fitted place AND at the place the map gives (``map_place``), which needs no fit, and a
    loss or a second hit counts only when it shows at both. A rise of the file is then also not new when it is a source's hit moved (``MOVED_S``) or when
    the file has no kick of its own over the source there (``_a_kick_of_its_own``), and what
    stands over the source after a kick is a second hit only when it begins where the source has no hit: else it is a hit of the source, louder
    (``stronger``). None reads at the fit alone, as the build's own callers do.

    ``made``: the source's seconds at which the build says a kick of its own made beat lies: a hit there is written, no second hit."""
    ours, theirs = level(file), level(source)
    kicks, _ = low_hits(source if drums is None else drums)
    faint, _ = rises(theirs, GHOST)
    heard, _ = rises(ours, STRONG)
    click_ours, click_theirs = (level(x, CLICK_HZ, 0.01) for x in (file, source))
    struck, _ = rises(click_ours, GHOST)
    faint_strokes, _ = rises(click_theirs, GHOST)
    risen = rises(ours, GHOST)[0] if clock is not None else None
    written = np.asarray(made or [], float)
    rows, new, blind = [], [], []
    walk = follow(picture(file), picture(source), entry_s, bar_s, their_bar_s, about_s, placed)
    for k, (here, there, long, like) in enumerate(walk):
        number, stretch = intro_bars + 1 + k, bar_s / long
        inside = kicks[(kicks >= there - EDGE_S) & (kicks < there + long - EDGE_S)]
        if like < MIN_LIKE:
            blind.append(number)
            continue
        for hit in inside:
            place = _attack(ours, theirs, here + (hit - there) * stretch, hit)
            places = (place,) if clock is None else (place, map_place(clock, here, there, hit, stretch, bar_s))
            rows.append((number, _peak(ours, place), _peak(theirs, hit), places, hit))
        for hit in heard[(heard >= here - EDGE_S) & (heard < here + bar_s - EDGE_S)]:
            stroke = struck[np.abs(struck - hit) <= NEAR_S]                          # without one the low end only moved
            if _none_near(faint, there + (hit - here) / stretch) and any(_none_near(faint_strokes, there + (at - here) / stretch) for at in stroke):
                if (risen is None or not _moved(faint, there + (risen - here) / stretch, there + (hit - here) / stretch)) and _none_near(written, there + (hit - here) / stretch):
                    new.append((number, hit, there + (hit - here) / stretch))
    gain = float(np.median([g / max(w, 1e-9) for _, g, w, *_ in rows])) if rows else 1.0
    usual = float(np.median([want for _, _, want, _, _ in rows])) if rows else 0.0            # a kick of this song
    length = _kick_length(theirs, [h for *_, h in rows])
    extra = [number for number, hit, at in new if clock is None or _a_kick_of_its_own(ours, theirs, hit, at, gain, usual, length)]
    lost = [(number, 20 * np.log10(max(*(_peak(ours, p) for p in places), 1e-9) / max(want * gain, 1e-9))) for number, _, want, places, _ in rows]
    wide = None                                                                             # the low end over the longer window, for the map's reading
    if clock is not None:
        long_ours, long_theirs = (level(x, size_s=LOW_MAPPED_S) for x in (file, source))
        wide = (long_ours, long_theirs, float(np.median([_peak(long_ours, p[0]) / max(_peak(long_theirs, h), 1e-9) for *_, p, h in rows])) if rows else 1.0,
                level_so_far(file), level_so_far(source))
    strokes = [(_peak(click_ours, places[0]), _peak(click_theirs, hit)) for *_, places, hit in rows]
    click_gain = float(np.median([g / max(w, 1e-9) for g, w in strokes])) if rows else 1.0
    extra += [number for (number, _, want, places, hit), (_, stroke) in zip(rows, strokes, strict=True)
              if not np.any((written > hit + 0.015 - TAIL_SLACK_S) & (written < hit + 0.15 + TAIL_SLACK_S))      # ours, written to lie in the tail's window
              and all(_tail(click_ours, click_theirs, p, hit, click_gain) > SECOND * stroke for p in places)
              and _doubled((ours, theirs, gain), wide, places, hit, faint if clock is not None else None)]
    stronger, said = [], set()                                                              # each hit of the source once
    for number, _, want, places, hit in rows if clock is not None else ():
        after = faint[(faint > hit + 0.05) & (faint <= hit + 0.15 + NEAR_S)]                # the source's own hits in the tail's window
        for other in (hit, *after):                                                         # the kick itself first
            db = min(20 * np.log10(max(_peak(ours, p + other - hit), 1e-9) / max(gain * (want if other == hit else _peak(theirs, other)), 1e-9)) for p in places)
            if db >= STRONGER_DB and _none_near(written, other):
                if not any(abs(other - x) <= NEAR_S for x in said):
                    stronger.append((number, round(float(db), 1)))
                    said.add(float(other))
                break
    whole = [20 * np.log10(max(*(_peak(click_ours, p) for p in places), 1e-9) / max(want * click_gain, 1e-9)) > WEAK_DB
             for (_, want), (*_, places, _) in zip(strokes, rows, strict=True)]
    return Kicks(len(rows), tuple(n for (n, db), stroke in zip(lost, whole, strict=True) if db <= GONE_DB and not stroke),
                 tuple(n for (n, db), stroke in zip(lost, whole, strict=True) if GONE_DB < db <= WEAK_DB and not stroke),
                 tuple(n for (n, db), stroke in zip(lost, whole, strict=True) if db <= WEAK_DB and stroke), tuple(sorted(extra)), tuple(blind),
                 tuple(intro_bars + 1 + k for k in odd_bars(walk)), pace(walk), float(min((db for _, db in lost if GONE_DB < db <= WEAK_DB), default=0.0)), float(np.median([like for *_, like in walk])), tuple(walk), tuple(stronger))


def map_place(clock: list, here: float, there: float, hit: float, stretch: float, bar_s: float) -> float:
    """Where the file has the source's second ``hit`` by the build's own map (``source_map``, [song second, source second] a bar), counted from the line of this
    bar (``here`` in the file, ``there`` in the source). Where the map does not reach, the bar's own place: the bar runs evenly, ``stretch`` as long."""
    if len(clock) > 1:
        k = min(range(len(clock)), key=lambda i: abs(clock[i][1] - there))
        other = k + 1 if k == 0 or (hit >= clock[k][1] and k + 1 < len(clock)) else k - 1
        if abs(clock[k][1] - there) < 0.25 * bar_s / stretch and clock[other][1] != clock[k][1]:
            pace = (clock[other][0] - clock[k][0]) / (clock[other][1] - clock[k][1])
            # a next row far off this bar's own speed lies across a cut (music left out or played again): the bar's own speed, never across it
            return here + (hit - clock[k][1]) * (pace if abs(pace / stretch - 1) <= ODD else stretch)
    return here + (hit - there) * stretch


def compare_song(file: np.ndarray, source: np.ndarray, drums: np.ndarray | None, *, grid: TempoGrid, from_bar: int, natives: list[float], about_s: float,
                 placed: bool = False, later_s: list[float] = (), seams: dict[int, float] | None = None, clock: list | None = None, made: list | None = None) -> Kicks:
    """``compare_kicks`` over a file of one tempo or more, stretch by stretch: ``grid`` of the file, its song part from ``from_bar`` (from 0) on, and the recording's own
    tempo in each stretch (``natives``). ``about_s``: where the recording has that bar (``placed``: known, not believed); a later stretch begins at its
    second in ``later_s``, or, where the build did not say, where the one before it ended.
    ``seams``: bars of the file (from 0) at which it goes on at another second of the recording, by order (``new_phase``)."""
    found: list[Kicks] = []
    for k, (part, native) in enumerate(zip(grid.parts(len(file) / RATE), [*natives, *natives[-1:] * len(grid.anchors)])):
        if found and k <= len(later_s):
            about_s = later_s[k - 1]
        if part.first_bar + part.bars <= from_bar:
            continue
        first = max(part.first_bar, from_bar)
        cuts = sorted(b for b in seams or {} if first < b < part.first_bar + part.bars)
        for start, stop in zip([first, *cuts], [*cuts, None]):
            about_s = (seams or {}).get(start, about_s)
            until = part.end_s if stop is None else grid.time_of(stop)
            end = len(file) if until >= len(file) / RATE else int((until + 0.02) * RATE)          # the last bar whole
            one = compare_kicks(file[:end], source, drums, entry_s=grid.time_of(start), bar_s=part.anchor.bar_s, their_bar_s=60.0 * BEATS / native, about_s=about_s,
                                intro_bars=start, placed=placed or bool(found) or start in (seams or {}), clock=clock, made=made)
            found.append(one)
            if one.walk:
                about_s = one.walk[-1][1] + one.walk[-1][2]
    if len(found) == 1:
        return found[0]
    if not found:
        return Kicks(0, (), (), (), (), (), (), None)

    def all_of(name: str) -> tuple:
        return tuple(x for k in found for x in getattr(k, name))
    paces = [k.pace for k in found if k.pace]
    walk = all_of("walk")
    return Kicks(sum(k.compared for k in found), *(all_of(n) for n in ("gone", "weak", "thin", "extra", "blind", "odd")),
                 (min(a for a, _ in paces), max(b for _, b in paces)) if paces else None, min(k.weakest_db for k in found),
                 float(np.median([like for *_, like in walk])) if walk else 0.0, walk, all_of("stronger"))


def in_file(walk: tuple[Bar, ...], source_s: float) -> float | None:
    """The second of the file that plays ``source_s`` of the untouched song; None outside the song part or in a bar that has no match."""
    for (here, there, long, like), after in zip(walk, [*walk[1:], None], strict=True):
        if there <= source_s < there + long and like >= MIN_LIKE:
            bar = after[0] - here if after else walk[1][0] - walk[0][0] if len(walk) > 1 else long
            return here + (source_s - there) / long * bar
    return None


def pace(walk: list[Bar]) -> tuple[float, float] | None:
    takes = [long for *_, long, like in walk if like >= MIN_LIKE]
    return (float(min(takes) / np.median(takes)), float(max(takes) / np.median(takes))) if takes else None


def odd_bars(walk: list[Bar]) -> list[int]:
    """Places in ``walk`` whose bar takes ``ODD`` more or less of the source than the four around it, by where the next bar begins there."""
    takes = np.diff([there for _, there, _, _ in walk])
    sure = [min(walk[k][3], walk[k + 1][3]) >= MIN_LIKE for k in range(len(takes))]
    out = []
    for k, took in enumerate(takes):
        near = [takes[j] for j in range(max(0, k - 2), min(len(takes), k + 3)) if j != k and sure[j]]
        if sure[k] and len(near) >= 2 and abs(took / np.median(near) - 1) > ODD:
            out.append(k)
    return out


def _attack(ours: np.ndarray, theirs: np.ndarray, place: float, hit: float) -> float:
    """``place`` moved to where the file rises as the source does up to this hit. Only the rise is read, so a second hit after it moves nothing."""
    span = np.arange(-0.06, 0.012, HOP_S)
    axis = np.arange(max(len(ours), len(theirs))) * HOP_S
    wanted = np.interp(hit + span, axis[:len(theirs)], theirs)
    shifts = np.arange(-0.03, 0.0301, 0.002)
    return place + float(shifts[int(np.argmax([_like(wanted, np.interp(place + d + span, axis[:len(ours)], ours)) for d in shifts]))])


def _over(ours: np.ndarray, theirs: np.ndarray, place: float, hit: float, gain: float) -> np.ndarray:
    """How far a band stands over the source's, step by step from 15 to 150 ms after a kick; the source counts ``TAIL_SLACK_S`` early or late."""
    slack, begin, end = (int(round(s / HOP_S)) for s in (TAIL_SLACK_S, 0.015, 0.15))
    i, j = int(place / HOP_S), int(hit / HOP_S)
    if j < slack or i + end > len(ours) or j + end + slack >= len(theirs):
        return np.zeros(1)
    cover = np.lib.stride_tricks.sliding_window_view(theirs[j + begin - slack:j + end + slack], 2 * slack + 1).max(axis=1)
    return ours[i + begin:i + end] / max(gain, 1e-9) - cover


def _tail(ours: np.ndarray, theirs: np.ndarray, place: float, hit: float, gain: float) -> float:
    """The most a band stands over the source's in the 150 ms after a kick."""
    return float(_over(ours, theirs, place, hit, gain).max())


def _kick_length(theirs: np.ndarray, hits: list) -> float:
    """How long after its loudest the low end of this song's kicks is down to half: nine in ten of them, between 0.05 and 0.15 s."""
    half = []
    for hit in hits:
        a = max(0, int((hit - 0.02) / HOP_S))
        body = theirs[a:a + int(0.08 / HOP_S)]
        if len(body):
            top = a + int(np.argmax(body))
            under = np.flatnonzero(theirs[top:top + int(0.15 / HOP_S)] < theirs[top] / 2)
            half.append(under[0] * HOP_S if len(under) else 0.15)
    return float(np.clip(np.percentile(half, 90), 0.05, 0.15)) if half else 0.15


def _a_kick_of_its_own(ours: np.ndarray, theirs: np.ndarray, place: float, at_s: float, gain: float, usual: float, length: float) -> bool:
    """Does the file have, over the source's low end where it rises at ``place`` (``at_s`` in the source, which counts ``TAIL_SLACK_S`` early or late), a peak
    as a kick has one: ``SECOND_MAPPED`` of a usual kick of the song high, and down to half of itself within the ``length`` its kicks take? What stays
    under the source, a small swell of a quiet low end, and a low note that holds are no hit put on top of it."""
    slack, lead, body = (int(round(s / HOP_S)) for s in (TAIL_SLACK_S, 0.01, 0.08))
    n = lead + body + int(0.15 / HOP_S)
    i, j = int(place / HOP_S) - lead, int(at_s / HOP_S) - lead
    if i < 0 or j < slack or i + n > len(ours) or j + n + slack >= len(theirs):
        return True
    cover = np.lib.stride_tricks.sliding_window_view(theirs[j - slack:j + n + slack], 2 * slack + 1).max(axis=1)[:n]
    over = ours[i:i + n] / max(gain, 1e-9) - cover
    top = int(np.argmax(over[:lead + body]))
    return bool(over[top] > SECOND_MAPPED * usual and np.any(over[top:top + int(length / HOP_S)] < over[top] / 2))


def _doubled(near: tuple, wide: tuple | None, places: tuple, hit: float, rises: np.ndarray | None) -> bool:
    """The low end's half of a second hit. ``near``: the file's level, the source's, and the file's over the source's on the whole. Without ``rises`` (the
    build's own reading) what stands over the source after the kick must be ``SECOND`` of it. With the source's rises (the map's reading) it must begin
    where the source has no later hit and be ``SECOND_MAPPED`` of the kick over ``LOW_MAPPED_S`` (``wide``); a kick that is louder from its first
    milliseconds has its tail that much louder, and so has every later hit of the source in the window."""
    ours, theirs, gain = near
    want = _peak(theirs, hit)
    if rises is None:
        return min(_tail(ours, theirs, p, hit, gain) for p in places) > SECOND * want
    long_ours, long_theirs, long_gain, *begun = wide
    later = rises[rises > hit + NEAR_S]
    long_want = _peak(long_theirs, hit)
    # levelled only by what both places read: on the steep side of a hit a few ms between them double one of the two
    louder = min(_louder(begun, gain, p, hit) for p in places)
    for place in places:
        over = np.flatnonzero(_over(ours, theirs, place, hit, gain * louder) > SECOND_MAPPED * want)
        # over already where the window opens, it is the kick itself, louder; beginning on a later hit of the source, it is that hit
        if not len(over) or over[0] == 0 or not _none_near(later, hit + 0.015 + over[0] * HOP_S):
            return False
        size = _over(long_ours, long_theirs, place, hit, long_gain * louder)
        for other in later[later - hit < 0.15 + NEAR_S]:
            mine = min(_louder(begun, gain, p + other - hit, other) for p in places)
            if mine > louder:
                since = max(0, int((other - NEAR_S - hit - 0.015) / HOP_S))
                again = _over(long_ours, long_theirs, place, hit, long_gain * mine)
                size[since:] = np.minimum(size[since:], again[since:])
        if size.max() <= SECOND_MAPPED * long_want:
            return False
    return True


def _louder(begun: list, gain: float, place: float, hit: float) -> float:
    """How much louder the file's hit at ``place`` begins than the source's ``hit``, against the whole, never under 1. ``begun``: both read by
    ``level_so_far``, to 18 ms after the hit: over the whole hit a second one inside it would count as loudness."""
    ours, theirs = (float(env[max(0, int((at - 0.02) / HOP_S)):max(1, int((at + 0.018) / HOP_S))].max(initial=0.0)) for env, at in zip(begun, (place, hit), strict=True))
    return max(ours / max(gain * theirs, 1e-9), 1.0)


def _moved(theirs: np.ndarray, ours: np.ndarray, at_s: float) -> bool:
    """Is the rise at ``at_s`` (all in the source's seconds) a hit of the source that moved: one within ``MOVED_S`` of it which no rise of the file is near?"""
    return any(_none_near(ours, hit) for hit in theirs[np.abs(theirs - at_s) <= MOVED_S])


def _none_near(times: np.ndarray, at_s: float) -> bool:
    return not np.any(np.abs(times - at_s) <= NEAR_S)


def _peak(env: np.ndarray, at_s: float) -> float:
    """The loudest low end from just before a hit until its body is over."""
    a = max(0, int((at_s - 0.02) / HOP_S))
    return float(env[a:a + int(0.08 / HOP_S)].max(initial=0.0))
