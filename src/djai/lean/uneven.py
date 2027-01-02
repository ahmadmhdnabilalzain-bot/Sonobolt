"""Unevenness that we made: the recording's own drum hits, in the recording and in the finished file (DJAI-662).

It judges what the build did and never the player. A remake that hands a timing step over earlier beats can move the
struck kicks of a bar, and a bar too thin for the other readings then passes unread.

Rule, written before the real songs were read with it:

* A struck beat: the drums part of the recording has a hit within ``NEAR`` of a beat of where the build's map puts that
  beat. The hit is then looked for in the finished file, up to ``SEARCH_S`` from where an unbent map would leave it, by
  how its rise matches the recording's. (The stored map has bar lines only: what was bent inside a bar shows there.)
* A bar with fewer than ``STRUCK`` struck beats at the mapped places may have a wrong map (bar lines moved, file and
  count with them): its beats are then looked for where the drummer's own line through the struck bars about it puts them.
* Windows of ``WINDOWS`` bars that have ``STRUCK`` struck beats each, sliding bar by bar, never across a jump in the
  song's bars (a looped intro). In each, one straight line
  through the recording's hits and one through the same hits in the file: the same yardstick on both sides.
* Only where the recording is even there (its worst hit within ``EVEN_S`` of its line) is anything said. A fault: the
  file's worst hit lies more than ``OVER`` of a beat further from its line than the recording's does.
* One fault a place: differing bars nearer to each other than the long window are one place, with its largest
  difference. Named is the bar where what we did (file time less recording time) changes most from the bar before; the
  other differing bars are "around" it. A long window's line tilts, so its largest difference can stand at its far end,
  where nothing was moved.
* A bar in no even window, and a bar with fewer than ``STRUCK`` struck beats, is "not known", never a fault.

``EVEN_S``: 15 ms, decided on 2 January 2027 before song 114 was read. At 5 ms eight built songs had 0 to 55 % of their
bars judged; at 15 ms about three times as many bars where it was low, and still no fault. A looser limit cannot make a
false fault (the file must still be ``OVER`` of a beat worse than the recording). Limits: where the playing itself is
loose, moves smaller than about ``EVEN_S``; bars without struck hits; a bend slower than the long window (that is the
drift line's).

Measured on made songs (ten of each, one bar moved): a move of 12 ms is never seen; 20 ms is found in 10 of a steady
player's songs and in 7 where the playing spreads 7 to 12 ms; 30 ms and more always. Without ``EVEN_S`` there was no
false fault under a spread of 15 to 25 ms, but 20 ms was found in none of 10 there and 40 ms in 6: the expectation set
for taking the limit out (20 and 40 ms in 9 of 10) was not met.
"""
from __future__ import annotations

import numpy as np

from .one_tempo import attacks, onset_envelope

NEAR = 0.125               # beats from the mapped beat within which a hit is that beat's: nearer to it than to the sixteenth beside
STRUCK = 3                 # struck beats a bar needs to be judged
OVER = 0.025               # of a beat: 11.5 ms at 130 BPM
WINDOWS = (3, 8)           # bars to a straight line: inside three bars a step handed back over five is only another tempo
EVEN_S = 0.015             # the recording's worst hit this near its line: even there
SEARCH_S = 0.15
BEFORE_S, AFTER_S = 0.03, 0.08        # the rise of the recording's hit that is matched
REACH, SKIP = 8, 2                    # bars each side of a bar line that give its straight line, less those this near it
MOVE_S = 0.06                         # a bar line this far off that line, and off what the drummer does there, has been moved
MATCH = 0.5                           # correlation below which the hit was not found in the file
FAINT = 0.2                           # a hit weaker than this share of the usual one is not a struck beat


def _found(ours: tuple, theirs: tuple, hit: float, expect: float) -> float | None:
    """Where the finished file rises as the recording does at ``hit``, searched about ``expect``; None where nowhere."""
    (env, times), (source, source_times) = ours, theirs
    step = float(times[1] - times[0])
    wanted = np.interp(hit + np.arange(-BEFORE_S, AFTER_S, step), source_times, source)
    lags = np.arange(-SEARCH_S, SEARCH_S + step / 2, step)
    have = np.stack([np.interp(expect + lag + np.arange(-BEFORE_S, AFTER_S, step), times, env) for lag in lags])
    a, b = have - have.mean(axis=1, keepdims=True), wanted - wanted.mean()
    like = (a @ b) / (np.linalg.norm(a, axis=1) * np.linalg.norm(b) + 1e-12)
    best = int(np.argmax(like))
    return None if like[best] < MATCH else float(expect + lags[best])


def read(source: np.ndarray, drums: np.ndarray, file: np.ndarray, rate: int, places: list) -> dict:
    """``source``, ``drums`` (the recording's drums part) and ``file``: mono at ``rate``. ``places``: bars of the file in
    order as ``(bar of the file from 1, bar of the song it plays from 0, recording seconds of its four beats, file seconds)``.

    ``{"verdict": "fault" | "ok" | "not known", "off": [{"bar", "song_bar", "ms", "around"}], "unknown": [{"bar",
    "song_bar", "hits"}], "uneven": [bars where the recording itself is not even], "worst_ms", "judged"}``."""
    times, strengths = attacks(drums, rate)
    theirs, ours = onset_envelope(source, rate), onset_envelope(file, rate)
    usual = float(np.median(strengths)) if len(strengths) else 0.0
    times = times[strengths >= FAINT * usual]
    bars = []                    # per bar: [(beat number, recording second, file second of the hit, beat length in the file)]
    for k, (_, song_bar, rec, out) in enumerate(places):
        rec, out = np.asarray(rec, float), np.asarray(out, float)
        pace = (out[-1] - out[0]) / (rec[-1] - rec[0])                      # file seconds to a recording second
        beat = float(np.diff(rec).mean())
        here = []
        for j in range(len(rec)):
            if not len(times):
                break
            hit = float(times[np.argmin(np.abs(times - rec[j]))])
            if abs(hit - rec[j]) > NEAR * beat:
                continue
            at = _found(ours, theirs, hit, out[j] + (hit - rec[j]) * pace)
            if at is not None:
                here.append((4 * song_bar + j, hit, at, float(np.diff(out).mean())))
        bars.append(here)
    # a bar with too few hits at the mapped beats may have a wrong map: its beats are then found by the drummer's own line
    first = [list(here) for here in bars]
    for k, (_, song_bar, rec, out) in enumerate(places):
        if len(first[k]) >= STRUCK or not len(times):
            continue
        near = [row for d in range(-max(WINDOWS), max(WINDOWS) + 1) if d and 0 <= k + d < len(places)
                and places[k + d][1] == song_bar + d and len(first[k + d]) >= STRUCK for row in first[k + d]]
        if len(near) < 2 * STRUCK:
            continue
        slope, start = np.polyfit([n for n, *_ in near], [hit for _, hit, *_ in near], 1)
        rec, out = np.asarray(rec, float), np.asarray(out, float)
        pace = (out[-1] - out[0]) / (rec[-1] - rec[0])
        here = []
        for j in range(len(rec)):
            due = start + slope * (4 * song_bar + j)
            hit = float(times[np.argmin(np.abs(times - due))])
            if abs(hit - due) > NEAR * slope:
                continue
            at = _found(ours, theirs, hit, out[j] + (hit - rec[j]) * pace)
            if at is not None:
                here.append((4 * song_bar + j, hit, at, float(np.diff(out).mean())))
        if len(here) >= STRUCK:
            bars[k] = here
    struck = [k for k, here in enumerate(bars) if len(here) >= STRUCK]
    differs, judged, worst = {}, set(), 0.0          # ``differs``: per bar, the most its hits lie further off in the file
    jumps = {k for k in range(1, len(places)) if places[k][1] != places[k - 1][1] + 1}
    runs: list[list[int]] = []                       # struck bars between two jumps of the song's bars
    for k in struck:
        if runs and not any(j in jumps for j in range(runs[-1][-1] + 1, k + 1)):
            runs[-1].append(k)
        else:
            runs.append([k])
    for length in WINDOWS:
        for window in (run[first:first + length] for run in runs for first in range(len(run) - length + 1)):
            n, rec, at = (np.array([row[i] for k in window for row in bars[k]]) for i in (0, 1, 2))
            played, made = np.polyfit(n, rec, 1), np.polyfit(n, at, 1)
            was = np.abs(rec - np.polyval(played, n))
            if was.max() > EVEN_S:
                continue
            judged.update(window)
            pace = made[0] / played[0]
            now = np.abs(at - np.polyval(made, n))
            over = float(now.max() - was.max() * pace)
            worst = max(worst, over)
            limit = OVER * bars[window[0]][0][3]
            if over <= limit:
                continue
            owner = np.array([k for k in window for _ in bars[k]])
            for k in window:
                most = float((now - was * pace)[owner == k].max())
                if most > limit:
                    differs[k] = max(differs.get(k, 0.0), most)
    groups: list[list[int]] = []
    for k in sorted(differs):
        if groups and k - groups[-1][-1] < max(WINDOWS):
            groups[-1].append(k)
        else:
            groups.append([k])
    pace = float(np.median([np.ptp(out) / np.ptp(rec) for _, _, rec, out in places])) if places else 1.0          # the map's own
    change = np.r_[np.nan, np.diff([float(np.mean([at - pace * hit for _, hit, at, _ in here])) if here else np.nan for here in bars])]
    change[list(jumps)] = np.nan
    off = []
    for group in groups:
        near = [k for k in range(max(group[0] - 1, 0), min(group[-1] + 2, len(bars))) if np.isfinite(change[k])]
        top = max(near, key=lambda k: round(1000 * abs(change[k]))) if near else group[0]
        off.append({"bar": places[top][0], "song_bar": places[top][1] + 1, "ms": round(1000 * max(differs[k] for k in group), 1),
                    "around": [places[k][0] for k in group if k != top]})
    unknown = [{"bar": places[k][0], "song_bar": places[k][1] + 1, "hits": len(here)} for k, here in enumerate(bars) if len(here) < STRUCK]
    verdict = "fault" if off else "ok" if judged else "not known"
    return {"verdict": verdict, "off": off, "unknown": unknown, "uneven": [places[k][0] for k in struck if k not in judged],
            "worst_ms": round(1000 * worst, 1), "judged": len(judged)}


def _straight(x: np.ndarray, y: np.ndarray) -> tuple[float, float]:
    """``(slope, start)`` of a line that a few odd points do not bend: the median slope of all pairs (Theil-Sen)."""
    i, j = np.triu_indices(len(x), 1)
    slope = float(np.median((y[j] - y[i]) / (x[j] - x[i])))
    return slope, float(np.median(y - slope * x))


def moves(drums: np.ndarray, rate: int, clock: list) -> dict:
    """Bar lines the build's map moves and the drummer does not, read on the map and the recording's drums part alone.

    Rule, written before any real map was read: for every bar line a straight line through the map's bar lines up to
    ``REACH`` bars either side, less ``SKIP`` each side of it, and the map's move is its distance from that line. The
    drummer's move is the same for the hits on the four beats about the line, against a line through his hits in those
    outer bars (named by their own line; only where nothing is struck there, where the map says). A fault: the map's move
    is over ``MOVE_S`` and differs from the drummer's by over ``MOVE_S``. Under two hits about the line, or under two
    outer bar lines on either side of it (the song's first and last bars): "not known".

    ``clock``: the build's ``source_map``, ``[song second, recording second]`` a bar line.
    ``{"verdict", "off": [{"song_bar", "map_ms", "hits_ms", "around"}], "unknown": [song bars], "read", "lines": {index: (map's move, drummer's), seconds}}``; a bar line is
    named by the song bar it begins, from 1."""
    times, strengths = attacks(drums, rate)
    times = times[strengths >= FAINT * float(np.median(strengths))] if len(times) else times
    at = np.array([row[1] for row in clock], float)
    nearest = lambda due: float(times[np.argmin(np.abs(times - due))]) if len(times) else np.inf
    found, unknown, read, lines = {}, [], 0, {}
    for k in range(len(at)):
        outer = np.array([j for j in range(max(k - REACH, 0), min(k + REACH + 1, len(at))) if abs(j - k) > SKIP])
        if min((outer < k).sum(), (outer > k).sum()) < 2:      # a line reached out from one side alone proves nothing
            unknown.append(k + 1)
            continue
        bar, first = _straight(outer.astype(float), at[outer])
        beat, map_move = bar / 4, float(at[k] - (first + bar * k))
        want = np.array([4 * j + i for j in outer for i in range(4)], float)
        slope, start = beat, first
        for _ in range(2):                                  # his line from the map's first guess, then from his own hits
            due = start + slope * want
            hit = np.array([nearest(d) for d in due])
            ok = np.abs(hit - due) <= NEAR * beat
            if ok.sum() < 8:
                break
            slope, start = _straight(want[ok], hit[ok])
        moved = []
        for n in range(max(4 * k - 2, 0), 4 * k + 2):
            due = start + slope * n
            for place in (due, float(np.interp(n / 4, np.arange(len(at)), at))):   # where he would strike it; else where the map says
                if abs(nearest(place) - place) <= NEAR * beat:
                    moved.append(nearest(place) - due)
                    break
        if ok.sum() < 8 or len(moved) < 2:
            unknown.append(k + 1)
            continue
        read += 1
        his = float(np.median(moved))
        lines[k] = (map_move, his)
        if abs(map_move) > MOVE_S and abs(map_move - his) > MOVE_S:
            found[k] = (map_move, his)
    groups: list[list[int]] = []
    for k in sorted(found):
        if groups and k - groups[-1][-1] <= SKIP:
            groups[-1].append(k)
        else:
            groups.append([k])
    off = []
    for group in groups:
        top = max(group, key=lambda k: abs(found[k][0] - found[k][1]))
        off.append({"song_bar": top + 1, "map_ms": round(1000 * found[top][0], 1), "hits_ms": round(1000 * found[top][1], 1),
                    "around": [k + 1 for k in group if k != top]})
    return {"verdict": "fault" if off else "ok" if read else "not known", "off": off, "unknown": unknown, "read": read, "lines": lines}
