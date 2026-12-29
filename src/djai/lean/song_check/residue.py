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
from scipy.signal import butter, sosfiltfilt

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
    return Residue(tuple(sorted(hits, key=lambda h: h.file_s)), round(float(20 * np.log10(least)), 1), len(both))


PLAIN_DB, TAIL_S = -15.0, 0.2           # from here on a hit is no trace of a stretch; what follows a hit this soon and softer is its tail
ROUGH_DB = -19.0
FITS_DB = -10.0                         # a song whose own remainder hides hits softer than this under a kick was bent: ``read`` proves nothing there


def standing_out(file: np.ndarray, source: np.ndarray, walk: tuple, rate: int, drums: np.ndarray | None = None) -> tuple[tuple[Hit, ...], str]:
    """``(hits, how far this could see)`` by both readings: ``read`` where the recording's waves fit the file's, ``risen`` always; one place is told once."""
    by_wave, by_level = read(file, source, walk, rate, drums=drums), risen(file, source, walk, rate)
    if not by_wave.pieces and not by_level.pieces:
        return (), ""
    fits = by_wave.pieces > 0 and by_wave.seen_db <= FITS_DB
    # where the waves fit only roughly, what is left proves an added hit only where the file is louder there as well
    rough = by_wave.seen_db > ROUGH_DB
    hits = [replace(h, plain=h.db >= PLAIN_DB and (not rough or any(abs(h.file_s - x.file_s) <= APART_S for x in by_level.hits))) for h in by_wave.hits] if fits else []
    hits += [h for h in by_level.hits if not any(abs(h.file_s - x.file_s) <= 2 * APART_S for x in hits)]
    hits = [h for h in hits if not any(0 < h.file_s - x.file_s <= TAIL_S and (x.kind == "weaker" or h.db <= x.db - 6) for x in hits)]        # its own tail
    far = (f"hits down to {-by_wave.seen_db:.0f} dB under a usual kick can be seen" + (", but the song was stretched unevenly: a hit is a fault only where the file is louder there too" if rough else "") if fits else
           f"the song was stretched so that its waves no longer fit: only places that stand {by_level.seen_db:.1f} dB or more over the recording can be seen, not a soft hit beside a kick")
    return tuple(sorted(hits, key=lambda h: h.file_s)), far


LEVEL_S, HOP_S, SLACK_S = 0.04, 0.01, 0.02
RISEN_DB, RISEN_OVER, HEARD_DB, LASTS_S = 2.5, 1.5, -18.0, 0.04


def risen(file: np.ndarray, source: np.ndarray, walk: tuple, rate: int, *, min_like: float = 0.7) -> Residue:
    """The same question by loudness alone, for a file whose waves were bent: where the low end stands over the recording's, ``LEVEL_S`` at a time, by more than it does
    anywhere in most of the song. Deafer beside a kick than ``read``, but nothing a stretch does to the wave disturbs it. ``source_s`` of a hit is where the song was read."""
    fs, hop = rate / STEP, HOP_S
    ours, theirs = (sum(_low(x, rate, band) for band in BANDS) for x in (file, source))
    size = max(int(LEVEL_S * fs), 1)
    ours, theirs = (20 * np.log10(_size(x, size) + 1e-7) for x in (ours, theirs))
    rows = []
    for k, (here, there, long, like) in enumerate(walk):
        if like < min_like:
            continue
        bar = walk[k + 1][0] - here if k + 1 < len(walk) else (here - walk[k - 1][0] if k else long)
        at = np.arange(0, bar, hop)
        rows.append((here + at, there + at * long / bar))
    if len(rows) < 4:
        return Residue((), 0.0, 0)
    t, s = (np.concatenate(x) for x in zip(*rows))
    inside = (t * fs < len(ours) - 1) & (s * fs > SLACK_S * fs) & ((s + SLACK_S) * fs < len(theirs) - 1)
    t, s = t[inside], s[inside]
    got = ours[(t * fs).astype(int)]
    cover = np.max([theirs[((s + d) * fs).astype(int)] for d in np.linspace(-SLACK_S, SLACK_S, 9)], axis=0)
    loud = got > np.percentile(got, 97) + HEARD_DB
    if loud.sum() < 50:
        return Residue((), 0.0, 0)
    over = got - cover
    over -= np.median(over[loud])
    limit = max(RISEN_DB, RISEN_OVER * float(np.percentile(over[loud], 97)))
    top, hits, k = float(np.percentile(got, 97)), [], 0
    high = loud & (over > limit)
    while k < len(t):
        if not high[k]:
            k += 1
            continue
        end = k
        while end + 1 < len(t) and high[end + 1] and t[end + 1] - t[end] < 2 * hop:
            end += 1
        if t[end] - t[k] >= LASTS_S - hop / 2:
            i = k + int(np.argmax(over[k:end + 1]))
            hits.append(Hit(float(t[k]), float(s[k]), round(float(got[i] - top), 1), "extra"))
        k = end + 1
    return Residue(tuple(hits), round(limit, 1), len(t))
