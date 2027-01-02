"""A second reading of a song's drift, where the drum stretches fail it or cannot read it: the single attacks (DJAI-538, 662).

``grid_view`` reads a stretch of 16 bars from the average of the bands that show a regular attack. One band alone, or the
hats of a song, can sit some milliseconds apart from what a DJ mixes on. The lead's decision (1 January 2027): the kick
counts. It is read also where the stretches pass: a kick bent under hats that keep the grid fails there (``of_kick``).
Where that reading is over its limit or has too few stretches:

1. **The kick** (the drums' low end, by its single attacks). Where it can be read and moves more than the limit, that is
   a fault, whatever else reads flat. Where it keeps its place in every stretch that fails, they are no fault, and the line
   says that the hats come early over a steady kick, by how much and in which bars.
2. **Where the kick cannot say**, a stretch that puts the reading over the limit counts only when the single attacks of the
   drums confirm that it moved. Where the drum part keeps its place within the limit through the song, and within
   ``FLAT_MS`` in that stretch, it is not read, and said so.
3. **Where too few stretches are left or could be read**, the first of kick, bass, melody and drum hits that reads enough
   of them says how far the song moves, each against its own place. Only where none does the drift stays not known.

No limit is changed. Limits: a part's place in a stretch is the median of its attacks near the place it keeps through the
song; where half of them lie further than ``TIGHT_MS`` from it, or there are under ``MIN_HITS``, the part says nothing of
that stretch. A part that drags and rushes on purpose reads as a move.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from . import line_fit
from .grid_view import BEATS_MIN as MIN_HITS, COVER_MIN
from .one_tempo import attacks

FLAT_MS = 2.0              # single attacks this near their own place confirm no move of a stretch
TIGHT_MS = 8.0
# The kick overrules the other parts, so it is held tighter. 7 ms is the least at which the kick a map bent on a real song
# is still read in half its stretches; above it the kick's hits on the songs measured (up to 22 ms) say nothing of 4.5 ms.
KICK_TIGHT_MS = 7.0
NO_KICK_DB = -30.0         # a low end this far under the drum part is the other drums' leakage, not a kick
KICK_FLOOR = 0.2           # an attack under this share of the low end's loud attacks is no kick
PARTS = ("drums", "bass", "other")
ORDER = ("kick", "bass", "other", "drums")        # who is asked where the stretches cannot be read
NAMES = {"kick": "kick", "drums": "drums", "bass": "bass", "other": "melody"}
BEATS = 4


@dataclass(frozen=True)
class Second:
    passed: bool | None          # None: nothing could read it
    value: float | None          # ms
    why: str


def kick_attacks(drums: np.ndarray, rate: int) -> tuple[np.ndarray, np.ndarray]:
    """The attacks of the drums' low end; none where that holds next to nothing of the drum part (no kick is played)."""
    low = line_fit.kick_of(drums, rate)
    if np.mean(np.square(low, dtype=float)) <= np.mean(np.square(drums, dtype=float)) * 10 ** (NO_KICK_DB / 10):
        return np.zeros(0), np.zeros(0)
    times, strengths = attacks(low, rate)
    if not len(times):
        return times, strengths
    # the stronger half, and of those none of the low end's small stirrings
    kicks = strengths >= max(np.median(strengths), KICK_FLOOR * np.percentile(strengths, 95))
    return times[kicks], strengths[kicks]


def parts(stems: dict[str, np.ndarray], rate: int) -> list[tuple[str, np.ndarray, np.ndarray]]:
    """``(name, times, strengths)`` of the kick and of every part there is, in the order they are asked."""
    return [("kick", *kick_attacks(stems["drums"], rate)), *((name, *attacks(stems[name], rate)) for name in PARTS if name in stems)]


def _kick_moved(windows: list[dict], kick: list[float | None], limit_ms: float) -> Second | None:
    """The kick's own word: a fault where it moves more than the limit, steady where it does not, None where it cannot be
    read in enough stretches."""
    known = [v for v in kick if v is not None]
    if len(known) < max(math.ceil(COVER_MIN * len(windows)), 1):
        return None
    moved_by = max(known) - min(known)
    if moved_by <= limit_ms:
        return Second(True, round(moved_by, 2), f"The kick keeps its place within {moved_by:.0f} ms by its single attacks.")
    middle = float(np.median(known))
    moved = [i for i, v in enumerate(kick) if v is not None and abs(v - middle) > limit_ms / 2]
    return Second(False, round(moved_by, 2), f"the kick moves {moved_by:.0f} ms against the grid by its single attacks ({_bars(windows, moved)}).")


def of_kick(windows: list[dict], limit_ms: float, stems: dict[str, np.ndarray], rate: int, bpm: float, beat1_s: float) -> Second | None:
    """The kick read on its own, also where the drum stretches pass: a kick bent under hats that keep the grid is what a
    listener hears."""
    if not windows:
        return None
    return _kick_moved(windows, places(*kick_attacks(stems["drums"], rate), bpm, beat1_s, windows, every=True, tight_ms=KICK_TIGHT_MS),
                       limit_ms)


def places(times: np.ndarray, strengths: np.ndarray, bpm: float, beat1_s: float, windows: list[dict],
           every: bool = False, tight_ms: float = TIGHT_MS) -> list[float | None]:
    """Where one part's attacks lie in each of ``grid_view``'s stretches, ms after the beat lines; None where it says nothing.
    The weaker half of a part's attacks is left out, unless ``every`` one is already a hit (the kick's are chosen so)."""
    times, strengths = np.asarray(times, float), np.asarray(strengths, float)
    if len(times) < MIN_HITS:
        return [None] * len(windows)
    if not every:
        strong = strengths >= np.median(strengths)
        times, strengths = times[strong], strengths[strong]
    beat = 60.0 / bpm
    kept = line_fit._place(times, strengths, beat1_s, beat) - beat1_s          # where most of them lie inside a beat
    at = np.round((times - beat1_s - kept) / beat)
    late = times - beat1_s - kept - at * beat
    bar, near = at // BEATS, np.abs(late) < line_fit.NEAR_S
    out = []
    for w in windows:
        here = near & (bar >= w["bar"] - 1) & (bar < w["bar"] - 1 + w["bars"])
        values = late[here]
        tight = len(values) >= MIN_HITS and np.median(np.abs(values - np.median(values))) <= tight_ms / 1000
        out.append(float(1000 * (kept + np.median(values))) if tight else None)
    return out


def _bars(windows: list[dict], chosen: list[int]) -> str:
    spans: list[list[int]] = []
    for i in sorted(chosen):
        first, last = windows[i]["bar"], windows[i]["bar"] + windows[i]["bars"] - 1
        if spans and first <= spans[-1][1] + 1:
            spans[-1][1] = max(spans[-1][1], last)
        else:
            spans.append([first, last])
    return "bars " + ", ".join(f"{a}-{b}" for a, b in spans)


def weigh(windows: list[dict], limit_ms: float, heard: list[tuple[str, np.ndarray, np.ndarray]], bpm: float,
          beat1_s: float) -> Second | None:
    """What the single attacks say of a drift reading that is over ``limit_ms`` or has too few stretches. ``windows``:
    ``grid_view``'s, ``{"bar", "bars", "offset_ms"}``; ``heard``: ``parts``. None: the stretches' own reading stands."""
    total = len(windows)
    if not total:
        return None
    need = max(math.ceil(COVER_MIN * total), 1)
    offsets = {i: float(w["offset_ms"]) for i, w in enumerate(windows) if w["offset_ms"] is not None}
    seen = {name: places(times, strengths, bpm, beat1_s, windows, every=name == "kick", tight_ms=KICK_TIGHT_MS if name == "kick" else TIGHT_MS)
            for name, times, strengths in heard}
    nowhere = [None] * total
    why_not_kick = ""                       # said where the kick is there but too scattered to be asked
    for name, times, strengths in heard:
        if name == "kick" and sum(v is not None for v in seen[name]) < need:
            loose = places(times, strengths, bpm, beat1_s, windows, every=True, tight_ms=math.inf)
            if sum(v is not None for v in loose) >= need:
                why_not_kick = f" The kick's hits are too scattered to judge it (over {KICK_TIGHT_MS:g} ms from their middle inside a stretch)."

    def spread(values: list[float]) -> float:
        return max(values) - min(values)

    failing = len(offsets) >= 2 and spread(list(offsets.values())) > limit_ms
    if failing:
        middle = float(np.median(list(offsets.values())))
        apart = [i for i, v in offsets.items() if abs(v - middle) > limit_ms / 2]      # the stretches the kick has to answer for
        kick = seen.get("kick", nowhere)
        known = [v for v in kick if v is not None]
        said = _kick_moved(windows, kick, limit_ms)
        if said is not None and not said.passed:                             # where the kick can be read and moves: a fault
            return said
        if said is not None and all(kick[i] is not None for i in apart):
            early, late = min(offsets, key=offsets.__getitem__), max(offsets, key=offsets.__getitem__)
            return Second(True, round(spread(known), 2), f"hats early over a steady kick, {offsets[late] - offsets[early]:.0f} ms, in "
                          f"{_bars(windows, [early])} against {_bars(windows, [late])}: the kick keeps its place within "
                          f"{spread(known):.0f} ms by its single attacks.")
        drums, kept, unread = seen.get("drums", nowhere), dict(offsets), []
        steady = [v for v in drums if v is not None]
        if len(steady) < need or spread(steady) > limit_ms:
            return None                                                      # nothing says the drum part keeps its place
        while spread(list(kept.values())) > limit_ms:
            middle = float(np.median(list(kept.values())))
            worst = max(kept, key=lambda i: abs(kept[i] - middle))
            others = [drums[i] for i in kept if i != worst and drums[i] is not None]
            if drums[worst] is None or not others or abs(drums[worst] - float(np.median(others))) > FLAT_MS:
                return None                                                  # they moved, or nothing says they did not
            unread.append(worst)
            del kept[worst]
        if len(kept) >= need:
            far = max(abs(offsets[i] - float(np.median(list(kept.values())))) for i in unread)
            return Second(True, round(spread(list(kept.values())), 2), f"{_bars(windows, unread)} not read: the stretch reads {far:.0f} ms "
                          f"apart there, while the single attacks of the drums keep their place within {FLAT_MS:g} ms. The rest stays "
                          f"within {spread(list(kept.values())):.0f} ms.{why_not_kick}")
    for name in ORDER:                                   # the kick, then the bass, then the melody; the drums' own hits last
        values = seen.get(name, nowhere)
        known = [v for v in values if v is not None]
        if len(known) >= need:
            value = spread(known)
            return Second(value <= limit_ms, round(value, 2), f"read by the single attacks of the {NAMES[name]}, as the drum stretches could "
                          f"not be ({len(offsets)} of {total} read): its place moves {value:.0f} ms, in {len(known)} of {total} stretches."
                          f"{'' if name == 'kick' else why_not_kick}")
    if failing:
        return None
    most = max((sum(v is not None for v in values) for values in seen.values()), default=0)
    return Second(None, None, f"no part gives enough single attacks either: at most {most} of {total} stretches, {need} needed.")
