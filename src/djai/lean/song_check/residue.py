"""Low hits of the finished file that the untouched song does not have, or has weaker or not at all, read from what is left when the song is taken out of the file (DJAI-660).

Two loudness curves cannot show a second hit beside a kick: the kick's own tail covers it. So the low end of the recording is laid under the file bar by bar (``plain.follow``),
put exactly in place and at the file's level beat by beat, and subtracted. What is left of a kick that is right is little; what was added stands alone.

``read`` gives every ``Hit`` that stands out of the song's own usual remainder (its ``floor``): a stretch that bends the wave, a limiter and the MP3 leave something everywhere,
and a hit is told only when it is ``OVER`` times that. ``seen_db`` says how soft a hit this song lets us see: under it the reading says nothing.

A hit reads up to 3 dB softer than it was put in, for the limiter holds it down with the kick beside it.

Limits: the low end only (``BANDS``), so a doubled clap or hat is not seen. A bass note that was moved reads as a hit too. Places where the file does not follow the recording
(``plain.MIN_LIKE``) are not read.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
from scipy.ndimage import median_filter, uniform_filter1d
from scipy.signal import butter, correlate, resample, sosfiltfilt

BANDS = ((35.0, 72.0), (72.0, 150.0))    # each put in place for itself: a stretch shifts them against each other
PIECES, MIN_PIECES = 8, 16               # of a bar: half beats
STEP = 21                              # 44.1 kHz to 2.1 kHz
REACH_S, FINE_S = 0.02, 0.0002          # a beat is put in place within this, this finely
WINDOW_S = 0.02
OVER, OVER_MOST, LEAST = 3.0, 1.5, 0.1  # times the usual remainder of a piece, times that of all but a fifth of them, and never under this share of a usual kick (-20 dB)
APART_S = 0.06
WEAKER, LOUDER = 0.63, 1.6             # a hit of the song itself is told from 4 dB of change on
SAME = 0.5                             # what is left is this like the song there: the song's own hit, louder or weaker


@dataclass(frozen=True)
class Hit:
    file_s: float
    source_s: float
    db: float                           # against a usual kick of the song
    kind: str                           # "extra", "louder", "weaker"
    plain: bool = True                  # False: it may be the trace of a stretch
    rise_db: float = 0.0                # how far the file's low end stands over the recording's there, 40 ms at a time


@dataclass(frozen=True)
class Residue:
    hits: tuple[Hit, ...]
    seen_db: float                      # softer hits than this are not seen
    pieces: int                         # half beats that were read


def _low(x: np.ndarray, rate: int, band: tuple[float, float]) -> np.ndarray:
    return sosfiltfilt(butter(2, band, "bandpass", fs=rate, output="sos"), np.asarray(x, np.float64))[::STEP]


def _size(x: np.ndarray, window: int) -> np.ndarray:
    return np.sqrt(np.maximum(uniform_filter1d(x ** 2, window), 0.0))        # a running mean of squares may end a hair under 0


def _at(x: np.ndarray, places: np.ndarray) -> np.ndarray:
    """``x`` between its samples, by a cubic through the four around each place."""
    k = np.clip(np.floor(places).astype(int), 1, len(x) - 3)
    t = places - k
    a, b, c, d = x[k - 1], x[k], x[k + 1], x[k + 2]
    return b + 0.5 * t * (c - a + t * (2 * a - 5 * b + 4 * c - d + t * (3 * (b - c) + d - a)))


def _without(ours: np.ndarray, theirs: np.ndarray, rows: list, fs: float) -> list[tuple | None]:
    """One band of the file with the song taken out, piece by piece: ``(what is left, the song as laid under it, first sample, places in the song)``."""
    shifts, fine = np.arange(-REACH_S, REACH_S + 1e-9, 10 * FINE_S) * fs, np.arange(-0.0024, 0.0025, FINE_S) * fs
    found: list[tuple | None] = []
    for here, there, pace, long in rows:
        a, n = int(round(here * fs)), int(round(long * fs))
        if a < 0 or a + n > len(ours) or (there - 2 * REACH_S) * fs < 2 or (there + long * pace + 2 * REACH_S) * fs + 3 > len(theirs):
            found.append(None)
            continue
        base, x, best = there * fs + (np.arange(n) + a - here * fs) * pace, ours[a:a + n], 0.0
        for step in (shifts, fine):
            tried = np.stack([_at(theirs, base + best + v) for v in step])
            power = np.linalg.norm(tried, axis=1) + 1e-9
            score = tried @ x / power
            i = int(np.argmax(score))
            best += float(step[i])
        found.append((best, float(score[i] / power[i]), a, base, x, float(power[i])))
    good = [k for k, f in enumerate(found) if f]
    if len(good) < MIN_PIECES:
        return [None] * len(rows)
    loud = np.array([found[k][5] for k in good])
    sure = loud > 0.2 * np.median(loud)                          # a piece without low end says nothing of place and level
    place, level = (median_filter(np.interp(np.arange(len(good)), np.flatnonzero(sure), np.array([found[k][m] for k in good])[sure]), size, mode="nearest")
                    for m, size in ((0, 3), (1, 7)))
    out: list[tuple | None] = [None] * len(rows)
    for k, usual, gain in zip(good, place, level):
        own, _, a, base, x, _ = found[k]
        # its own place, or its neighbours' where that leaves less: a piece with an added hit may have been drawn to it
        under = min((_at(theirs, base + s) * gain for s in (own, usual)), key=lambda u: float(np.sum((x - u) ** 2)))
        out[k] = (x - under, under, a, base)
    return out


def _explained(lows: list, hit: Hit, pace: float, fs: float, usual_kick: float) -> float:
    """dB of what is left at a hit when the recording is laid under the 140 ms around it once more, for itself: moved by up to ``NEAR_S`` and at its own level. The same sound that
    only lies a hair beside its place leaves nothing now; a hit that was added no move of the song explains."""
    a, n = int(round((hit.file_s - 0.06) * fs)), int(0.14 * fs)
    left = np.zeros(n)
    for ours, theirs in lows:
        if a < 0 or a + n > len(ours) or (hit.source_s - 0.06 - NEAR_S) * fs < 2 or (hit.source_s + 0.1 + NEAR_S) * fs + 3 > len(theirs):
            return hit.db
        x, base = ours[a:a + n], (hit.source_s - 0.06) * fs + np.arange(n) * pace
        tried = np.stack([_at(theirs, base + s) for s in np.arange(-NEAR_S, NEAR_S, 2 * FINE_S) * fs])
        power = np.sum(tried ** 2, axis=1) + 1e-12
        gain = np.clip(tried @ x / power, 0.5, 1.6)                 # the song's own level there, give or take a limiter
        rest = x - gain[:, None] * tried
        left += rest[int(np.argmin(np.sum(rest ** 2, axis=1)))]
    size = max(int(WINDOW_S * fs), 1)
    return round(float(20 * np.log10(_size(left, size)[size:-size].max(initial=1e-9) / usual_kick + 1e-9)), 1)


def _kick_share(source: np.ndarray, drums: np.ndarray | None, rate: int) -> float:
    """How loud a usual low hit of the drums is against the loud places of the whole song's low end, where bass and kick sound together."""
    if drums is None:
        return 1.0
    size = max(int(WINDOW_S * rate / STEP), 1)
    song, beat = (_size(sum(_low(x, rate, band) for band in BANDS), size) for x in (source, drums))
    step = max(int(0.25 * rate / STEP), 1)                      # the loudest place of every quarter second
    n = min(len(song), len(beat)) // step * step
    song, beat = (x[:n].reshape(-1, step).max(axis=1) for x in (song, beat))
    played = beat > 0.2 * beat.max(initial=0.0)
    return float(np.clip(np.percentile(beat[played], 75) / max(np.percentile(song, 75), 1e-12), 0.1, 1.0)) if played.any() else 1.0


def read(file: np.ndarray, source: np.ndarray, walk: tuple, rate: int, *, drums: np.ndarray | None = None, min_like: float = 0.7) -> Residue:
    """``walk``: ``plain.Bar`` of every bar. ``drums``: those of ``source``, for how loud a kick alone is."""
    fs = rate / STEP
    rows = []                                                    # (second of the file, of the source, source seconds in one of the file, length) of every piece
    for k, (here, there, long, like) in enumerate(walk):
        if like < min_like:
            continue
        bar = walk[k + 1][0] - here if k + 1 < len(walk) else (here - walk[k - 1][0] if k else long)
        rows += [(here + p * bar / PIECES, there + p * long / PIECES, long / bar, bar / PIECES) for p in range(PIECES)]
    lows = [(_low(file, rate, band), _low(source, rate, band)) for band in BANDS]
    best: list = []
    for keeps_pitch in (False, True):                            # played faster, or stretched with its pitch kept: whichever fits this song
        laid = [(h, t, 1.0 if keeps_pitch else p, n) for h, t, p, n in rows]
        bands = [_without(ours, theirs, laid, fs) for ours, theirs in lows]
        both = [(b[0][0] + b[1][0], b[0][1] + b[1][1], b[0][2], b[0][3]) for b in zip(*bands) if all(b)]
        if both and (not best or np.median([np.sum(x[0] ** 2) / (np.sum(x[1] ** 2) + 1e-12) for x in both]) < np.median([np.sum(x[0] ** 2) / (np.sum(x[1] ** 2) + 1e-12) for x in best])):
            best = both
    both = best
    if len(both) < MIN_PIECES:
        return Residue((), 0.0, len(both))
    size = max(int(WINDOW_S * fs), 1)
    usual_kick = max(float(np.percentile([_size(u, size).max() for _, u, *_ in both], 75)) * _kick_share(source, drums, rate), 1e-12)
    curves = [_size(r, size) / usual_kick for r, *_ in both]
    tops = np.array([c.max() for c in curves])
    least = max(LEAST, OVER * float(np.median(tops)), OVER_MOST * float(np.percentile(tops, 80)))
    hits: list[Hit] = []
    for (r, u, a, base), c in zip(both, curves):
        while c.max(initial=0.0) > least:
            k = int(np.argmax(c))
            lo, hi = max(k - int(0.03 * fs), 0), k + int(0.03 * fs)
            p, q = r[lo:hi], u[lo:hi]
            alike = float(p @ q / (np.linalg.norm(p) * np.linalg.norm(q) + 1e-12)) if np.linalg.norm(q) > 0.3 * np.linalg.norm(p) else 0.0
            start = k
            while start > 0 and c[start - 1] > 0.5 * c[k]:
                start -= 1
            of_it = 1 + float(p @ q / max(float(q @ q), 1e-12))                 # the song's own hit there, as a share of what it should be
            if abs(alike) >= SAME and WEAKER < of_it < LOUDER:
                c[max(k - int(APART_S * fs), 0):k + int(APART_S * fs)] = 0      # a limiter holds a peak by a decibel or two: no fault of a kick
                continue
            hit = Hit((a + start) / fs, float(base[start]) / fs, round(float(20 * np.log10(c[k])), 1), "louder" if alike >= SAME else "weaker" if alike <= -SAME else "extra")
            if not hits or hit.file_s - hits[-1].file_s > APART_S:          # the end of one piece and the start of the next are one place
                hits.append(hit)
            c[max(k - int(APART_S * fs), 0):k + int(APART_S * fs)] = 0
    pace = float(np.median([base[1] - base[0] for *_, base in both]))
    hits = [replace(h, db=min(h.db, _explained(lows, h, pace, fs, usual_kick))) for h in hits]
    hits = [h for h in hits if h.db >= 20 * np.log10(least)]
    return Residue(tuple(sorted(hits, key=lambda h: h.file_s)), round(float(20 * np.log10(least)), 1), len(both))


PLAIN_DB, TAIL_S = -15.0, 0.2           # from here on a hit is no trace of a stretch; what follows a hit this soon and softer is its tail
NEAR_S = 0.03                           # how far the song may lie beside its place at a hit
FITS_DB = -10.0                         # a song whose own remainder hides hits softer than this under a kick was bent: ``read`` proves nothing there


def standing_out(file: np.ndarray, source: np.ndarray, walk: tuple, rate: int, drums: np.ndarray | None = None) -> tuple[tuple[Hit, ...], str]:
    """``(hits, how far this could see)`` by both readings: ``read`` where the recording's waves fit the file's, ``risen`` always; one place is told once."""
    by_wave, by_level = read(file, source, walk, rate, drums=drums), risen(file, source, walk, rate)
    if not by_wave.pieces and not by_level.pieces:
        return (), ""
    fits = by_wave.pieces > 0 and by_wave.seen_db <= FITS_DB
    levels = _levels(file, source, walk, rate, 0.7)
    hits = []
    for h in by_wave.hits if fits else ():
        rise = levels.rise(h.file_s) if levels else 0.0
        hits.append(replace(h, plain=h.db >= max(PLAIN_DB, by_wave.seen_db + 4), rise_db=round(rise, 1)))
    hits += [h for h in by_level.hits if not any(abs(h.file_s - x.file_s) <= 2 * APART_S for x in hits)]
    hits = [h for h in hits if not any(0 < h.file_s - x.file_s <= TAIL_S and (x.kind == "weaker" or h.db <= x.db - 6) for x in hits)]        # its own tail
    far = (f"hits down to {-by_wave.seen_db:.0f} dB under a usual kick can be seen" if fits else
           f"the song was stretched so that its waves no longer fit: only places that stand {by_level.seen_db:.1f} dB or more over the recording can be seen, not a soft hit beside a kick")
    return tuple(sorted(hits, key=lambda h: h.file_s)), far


LEVEL_S, HOP_S, SLACK_S = 0.04, 0.01, 0.02
RISEN_DB, RISEN_OVER, HEARD_DB, LASTS_S = 2.5, 1.5, -18.0, 0.04
FAR_DB, FAINT_DB = 6.0, -26.0           # a place this far over the recording is told however soft it is, down to this under a usual loud place


@dataclass(frozen=True)
class _Levels:
    """The low end of file and recording side by side, every ``HOP_S`` of the bars that were found, ``LEVEL_S`` at a time."""

    file_s: np.ndarray
    source_s: np.ndarray
    got: np.ndarray                     # dB, the file
    over: np.ndarray                    # dB over the loudest the recording is within ``SLACK_S``, the usual difference taken off
    top: float                          # the file's loud places

    def rise(self, at_s: float) -> float:
        """How far the file stands over the recording at a hit: the most of the 60 ms from it on."""
        near = (self.file_s >= at_s - 0.02) & (self.file_s <= at_s + 0.06)
        return float(self.over[near].max()) if near.any() else 0.0


def _levels(file: np.ndarray, source: np.ndarray, walk: tuple, rate: int, min_like: float) -> _Levels | None:
    fs = rate / STEP
    ours, theirs = (sum(_low(x, rate, band) for band in BANDS) for x in (file, source))
    size = max(int(LEVEL_S * fs), 1)
    ours, theirs = (20 * np.log10(_size(x, size) + 1e-7) for x in (ours, theirs))
    rows = []
    for k, (here, there, long, like) in enumerate(walk):
        if like < min_like:
            continue
        bar = walk[k + 1][0] - here if k + 1 < len(walk) else (here - walk[k - 1][0] if k else long)
        at = np.arange(0, bar, HOP_S)
        rows.append((here + at, there + at * long / bar))
    if len(rows) < 4:
        return None
    t, s = (np.concatenate(x) for x in zip(*rows))
    inside = (t * fs < len(ours) - 1) & (s * fs > SLACK_S * fs) & ((s + SLACK_S) * fs < len(theirs) - 1)
    t, s = t[inside], s[inside]
    got = ours[(t * fs).astype(int)]
    cover = np.max([theirs[((s + d) * fs).astype(int)] for d in np.linspace(-SLACK_S, SLACK_S, 9)], axis=0)
    top = float(np.percentile(got, 97))
    loud = got > top + HEARD_DB
    if loud.sum() < 50:
        return None
    return _Levels(t, s, got, got - cover - float(np.median((got - cover)[loud])), top)


def risen(file: np.ndarray, source: np.ndarray, walk: tuple, rate: int, *, min_like: float = 0.7) -> Residue:
    """The same question by loudness alone, for a file whose waves were bent: where the low end stands over the recording's by more than it does anywhere in most of the
    song. Deafer beside a kick than ``read``, but nothing a stretch does to the wave disturbs it."""
    seen = _levels(file, source, walk, rate, min_like)
    if seen is None:
        return Residue((), 0.0, 0)
    loud = seen.got > seen.top + HEARD_DB
    limit = max(RISEN_DB, RISEN_OVER * float(np.percentile(seen.over[loud], 97)))
    high = loud & (seen.over > limit) | (seen.got > seen.top + FAINT_DB) & (seen.over > max(FAR_DB, 2 * limit))
    hits, k, t = [], 0, seen.file_s
    while k < len(t):
        if not high[k]:
            k += 1
            continue
        end = k
        while end + 1 < len(t) and high[end + 1] and t[end + 1] - t[end] < 2 * HOP_S:
            end += 1
        if t[end] - t[k] >= LASTS_S - HOP_S / 2:
            i = k + int(np.argmax(seen.over[k:end + 1]))
            hits.append(Hit(float(t[k]), float(seen.source_s[k]), round(float(seen.got[i] - seen.top), 1), "extra", rise_db=round(float(seen.over[i]), 1)))
        k = end + 1
    return Residue(tuple(hits), round(limit, 1), len(t))


@dataclass(frozen=True)
class Sixteenth:
    """The low end of a quarter of a beat: file against recording, both in dB under a usual kick of the file."""

    bar: int                             # of the walk, from 0
    place: int                           # 0 to 15
    file_db: float
    song_db: float

    @property
    def over(self) -> float:
        return self.file_db - self.song_db


READ_DB, BESIDE_S = 20.0, 0.03


def sixteenths(file: np.ndarray, source: np.ndarray, walk: tuple, rate: int, *, min_like: float = 0.7, hz: tuple[float | None, float] = (None, 150.0)) -> list[Sixteenth]:
    """Every sixteenth of the bars found, its low end (under 150 Hz) in the file and in the recording at one level for the whole song. Each beat of the recording is put in
    place for itself. A sixteenth is read where either stands less than ``READ_DB`` under the loud ones.

    The method is the hand reading that named the doubled hits of three real songs (29 December 2026); in bars where nothing was laid the two differed by 0.3 dB at most
    on four real songs. ``hz``: another band than the low end. ``walk``: ``plain.Bar`` of every bar."""
    low = butter(4, hz[1], "lowpass", fs=rate, output="sos") if hz[0] is None else butter(4, hz, "bandpass", fs=rate, output="sos")
    ours, theirs = (sosfiltfilt(low, np.asarray(x, np.float64)) for x in (file, source))
    slack, beats = int(BESIDE_S * rate), []
    for k, (here, there, long, like) in enumerate(walk):
        if like < min_like:
            continue
        bar = walk[k + 1][0] - here if k + 1 < len(walk) else (here - walk[k - 1][0] if k else long)
        for q in range(4):
            a = ours[int(round((here + q * bar / 4) * rate)):int(round((here + (q + 1) * bar / 4) * rate))]
            i, j = int(round((there + q * long / 4) * rate)) - slack, int(round((there + (q + 1) * long / 4) * rate)) + slack
            if len(a) < 0.2 * rate or i < 0 or j > len(theirs):
                continue
            wide = resample(theirs[i:j], int(round((j - i) * bar / long)))
            if len(wide) < len(a):
                continue
            match, power = correlate(wide, a, mode="valid", method="fft"), np.cumsum(np.pad(wide ** 2, (1, 0)))
            at = int(np.argmax(match / np.sqrt(np.maximum(power[len(a):] - power[:-len(a)], 1e-9 * power[-1] + 1e-20))))      # by likeness: bare, it slides to the louder hit
            beats.append((k, q, a, wide[at:at + len(a)]))
    if len(beats) < 16:
        return []

    def rms(x: np.ndarray) -> float:
        return float(np.sqrt(np.mean(x ** 2)) + 1e-9)
    gain = float(np.median([rms(a) / rms(b) for _, _, a, b in beats]))
    step = int(0.02 * rate)
    blocks = np.square(ours[:len(ours) // step * step]).reshape(-1, step).mean(axis=1)
    kick = 20 * np.log10(np.sqrt(np.percentile((blocks[1:] + blocks[:-1]) / 2, 95)) + 1e-9)
    found = [Sixteenth(k, 4 * q + p, 20 * np.log10(rms(x)) - kick, 20 * np.log10(gain * rms(y)) - kick)
             for k, q, a, b in beats for p, (x, y) in enumerate(zip(np.array_split(a, 4), np.array_split(b, 4)))]
    loud = float(np.percentile([f.file_db for f in found], 95)) - READ_DB
    return [f for f in found if max(f.file_db, f.song_db) >= loud]
