"""Beat 1 or beat 3: which half of the bar begins it, where the two halves sound alike (DJAI-662).

A pattern that repeats every half bar gives the readers of beat 1 (``beat_one``) nothing to tell its halves apart. Rarer
events do: they tend to fall on a 1 and happen a few times a song. Each kind of event is counted on the four beats of our
bar, and each kind then has one vote between two beats half a bar apart:

* ``lines``: a sung line starts after a silence;
* ``sections``: the biggest changes of harmony and level (``one_tempo.break_tie``);
* ``returns``: the drums come back after a stop of half a bar or more;
* ``fills``: the beat after a run of busy drum beats;
* ``crashes``: a cymbal or full hit that lifts the top of the drums and rings on;
* ``first_hit``: the recording's first drum hit.

The rules and weights were written before any song was looked at through them. A kind votes for the beat that has
``LEAD`` times the other's events, ``LEAST`` at least (``first_hit``: its one event). The verdict needs ``VOTERS``
voting kinds and ``MARGIN`` more for one beat than for the other; else it says nothing.

Limits: all thresholds are first values. ``lines`` uses the same voice onsets that ``beat_one`` weighs, so it is not
independent of that reader. A song that never stops, has no fill and changes its sections by halves gets no verdict.
"""
from __future__ import annotations

import numpy as np
from scipy.signal import butter, sosfiltfilt

from . import count_place
from .one_tempo import STEMS, attacks, break_tie

BEATS = 4
NEAR = 0.25                     # an event counts for the beat within this of it
LEAD, LEAST = 1.5, 3
VOTERS, MARGIN = 3, 2
STOP_DB, BACK_DB, STOP_BEATS = 18.0, 6.0, 2
BUSY, BUSY_HITS, FILL_BEATS = 2.0, 3, 2
CRASH_HZ, CRASH_DB, RING_DB = 6000.0, 12.0, 6.0
KINDS = ("lines", "sections", "returns", "fills", "crashes", "first_hit")


def _on_beats(beats: np.ndarray) -> list[int]:
    return [int(v) for v in np.bincount(np.asarray(beats, int) % BEATS, minlength=BEATS)]


def _beat_of(times: np.ndarray, beat0: float, beat: float) -> np.ndarray:
    u = (np.asarray(times, float) - beat0) / beat
    at = np.round(u)
    return at[(np.abs(u - at) < NEAR) & (at >= 0)].astype(int)


def _returns(level: np.ndarray) -> np.ndarray:
    """Beats where the drums are back after ``STOP_BEATS`` or more beats far under their usual level."""
    usual = float(np.median(level))
    gone = level < usual - STOP_DB
    return np.array([k for k in range(STOP_BEATS, len(level))
                     if level[k] > usual - BACK_DB and gone[k - STOP_BEATS:k].all()], int)


def _after_fills(hits: np.ndarray) -> np.ndarray:
    """The beat after a run of ``FILL_BEATS`` or more beats with many more hits than the song's usual beat."""
    usual = float(np.median(hits[hits > 0])) if (hits > 0).any() else 0.0
    busy = (hits >= max(BUSY * usual, BUSY_HITS)).astype(int)
    edges = np.flatnonzero(np.diff(np.r_[0, busy, 0]))
    return np.array([b for a, b in zip(edges[::2], edges[1::2]) if b - a >= FILL_BEATS and b < len(hits)], int)


def _crashes(top_db: np.ndarray) -> np.ndarray:
    """Beats where the top jumps over the bar before and stays up into the next beat; a lasting lift counts once."""
    found: list[int] = []
    for k in range(BEATS, len(top_db) - 1):
        usual = float(np.median(top_db[k - BEATS:k]))
        if top_db[k] - usual >= CRASH_DB and top_db[k + 1] - usual >= RING_DB and k - 1 not in found:
            found.append(k)
    return np.array(found, int)


def _levels(x: np.ndarray, edges: np.ndarray) -> np.ndarray:
    """Level in dB of each beat of ``x`` between ``edges``."""
    return np.array([10 * np.log10(np.mean(x[a:b] ** 2) + 1e-6) if len(x[a:b]) else -60.0 for a, b in zip(edges, edges[1:])])


def counts(parts: dict[str, np.ndarray], rate: int, beat0: float, beat: float) -> dict[str, list[int]]:
    """``{kind: events on beat 1, 2, 3, 4 of our bar}``. ``parts``: the four stems, stereo at ``rate``; seconds."""
    first = beat0 % beat                                          # beat numbers below are counted from this beat
    offset = int(round((beat0 - first) / beat))
    drums = parts["drums"].mean(axis=1)
    n = max(0, int((len(drums) / rate - first) // beat))
    edges = (np.clip(first + np.arange(n + 1) * beat, 0, None) * rate).astype(int)
    out: dict[str, list[int]] = {}
    voice = count_place._lines(count_place._mono(parts["vocals"], rate))
    out["lines"] = _on_beats(_beat_of(voice, beat0, beat))
    starts = break_tie({k: parts[k] for k in STEMS}, rate, first * rate, beat * rate, list(range(BEATS)))["section_starts"]
    out["sections"] = [int(starts[(k + offset) % BEATS]) for k in range(BEATS)]
    out["returns"] = _on_beats(_returns(_levels(drums, edges)) - offset) if n else [0] * BEATS
    times, strengths = attacks(drums, rate)
    at = np.floor((times - first) / beat + NEAR).astype(int)
    hits = np.bincount(at[(at >= 0) & (at < n)], minlength=n)[:n]
    out["fills"] = _on_beats(_after_fills(hits) - offset)
    top = sosfiltfilt(butter(4, CRASH_HZ, "highpass", fs=rate, output="sos"), drums)
    out["crashes"] = _on_beats(_crashes(_levels(top, edges)) - offset)
    strong = times[strengths >= 0.5 * np.median(strengths)] if len(times) else times
    out["first_hit"] = _on_beats(_beat_of(strong[:1], beat0, beat))
    return out


def judge(found: dict[str, list[int]], beat: int) -> tuple[int | None, str]:
    """Between ``beat`` and the beat half a bar on (both from 0): the one the events vote for, or None, and the count."""
    other = (beat + 2) % BEATS
    votes: dict[int, list[str]] = {beat: [], other: []}
    for kind in KINDS:
        a, b = found.get(kind, [0] * BEATS)[beat], found.get(kind, [0] * BEATS)[other]
        least = 1 if kind == "first_hit" else LEAST
        if max(a, b) >= least and max(a, b) >= LEAD * min(a, b):
            votes[beat if a > b else other].append(kind)
    best, rest = sorted(votes, key=lambda k: -len(votes[k]))
    told = f"beat {best + 1}: {len(votes[best])} ({', '.join(votes[best]) or 'none'}), beat {rest + 1}: {len(votes[rest])}"
    if len(votes[best]) + len(votes[rest]) < VOTERS or len(votes[best]) - len(votes[rest]) < MARGIN:
        return None, f"the rarer events do not tell the halves of the bar apart ({told})"
    return best, f"the rarer events begin the bar on beat {best + 1}, not half a bar away ({told})"
