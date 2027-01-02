"""A second reading of a song's drift, where the drum stretches fail it or cannot read it: the single attacks (DJAI-538, 662).

``grid_view`` reads a stretch of 16 bars from the average of the bands that show a regular attack. One band alone, or the
hats of a song, can sit some milliseconds apart from what a DJ mixes on. The lead's decision (1 January 2027): the kick
counts. It is read also where the stretches pass: a kick bent under hats that keep the grid fails there (``of_kick``).
Where that reading is over its limit or has too few stretches:

1. **The kick** (the drums' low end, by its single attacks). Where it can be read and moves more than ``KICK_LIMIT_MS``
   **and our render added that move**, it is a fault, whatever else reads flat: what the render adds is the fault, what the
   recording has is a remark, up to the sheet's limit for a whole song; past that the recording's own wander is ours too. Where the kick passes in every stretch that fails, they are no fault, and the line says that
   the hats come early over a steady kick, by how much and in which bars.
2. **Where the kick cannot say**, a stretch that puts the reading over the limit counts only when the single attacks of the
   drums confirm that it moved. Where the drum part keeps its place within the limit through the song, and within
   ``FLAT_MS`` in that stretch, it is not read, and said so.
3. **Where too few stretches are left or could be read**, the first of kick, bass, melody and drum hits that reads enough
   of them says how far the song moves, each against its own place. Only where none does the drift stays not known.

The kick has its own limit (``KICK_LIMIT_MS``); the stretches and the other parts keep theirs. Limits: a part's place in a stretch is the median of its attacks near the place it keeps through the
song; where half of them lie further than ``TIGHT_MS`` from it, or there are under ``MIN_HITS``, the part says nothing of
that stretch. A part that drags and rushes on purpose reads as a move.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from . import grid_view, line_fit
from .file_check import DRIFT_LIMIT_MS as SONG_LIMIT_MS   # the sheet's limit for a whole song (``one_tempo``)
from .grid_view import BEATS_MIN as MIN_HITS, COVER_MIN
from .one_tempo import attacks

FLAT_MS = 2.0              # single attacks this near their own place confirm no move of a stretch
TIGHT_MS = 8.0
# The kick overrules the other parts, so it is held tighter. 7 ms is the least at which the kick a map bent on a real song
# is still read in half its stretches; above it the kick's hits on the songs measured (up to 22 ms) are too scattered.
KICK_TIGHT_MS = 7.0
# The file against the recording (2 January 2027). Made songs without drift and without scatter read up to 2.0 ms.
WORSE_MS = 2.0
COMMON_MIN = 5             # stretches both must be timed in before either is blamed
# How far the kick may move. Taken from what is heard, the smaller of two published thresholds, less this reading's noise:
# - one displaced beat in an even row: 2.5 % of the beat interval above 240 ms, so 11.5 ms at 130 beats a minute, the
#   smallest from 100 to 130 (Friberg and Sundberg, J. Acoust. Soc. Am. 98, 1995, doi 10.1121/1.413218);
# - a kick against other instruments still heard as one with them: 13 ms for trained ears, 20 ms for all (Camara and
#   others, thresholds of asynchrony in a groove, preprint of 2025, psyarxiv jsg94; not two kicks, not peer reviewed);
# - this reading's own noise: 2.45 ms, the most it read on click tracks put through the remake.
KICK_LIMIT_MS = 2.5 / 100 * 60000 / 130 - 2.45         # 11.5 - 2.45 = 9.1 ms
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
    limit: float | None = None   # ms, where ``value`` is held to another limit than the stretches'
    source: str = ""             # who was asked: ``ORDER``'s name; "" where nothing or the stretches spoke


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


@dataclass(frozen=True)
class Recording:
    places: list[float | None]   # the recording's own kick in each stretch, ms off its own straight line
    added: list[float]           # what the time map puts on top of that in each stretch, ms (one constant apart)


def every_beat(source_map, bpm: float, beat1_s: float) -> np.ndarray:
    """The second of the recording at every beat of the song, from what a build keeps of its time map: ``source_map``,
    ``[second of the song, second of the recording]`` of every bar line."""
    song, recording = np.asarray(source_map, float).reshape(-1, 2).T
    if len(song) < 2:
        return np.zeros(0)
    at = beat1_s + np.arange(BEATS * len(song)) * 60.0 / bpm
    out = np.interp(at, song, recording)
    past = at > song[-1]                                       # the last bar runs on as the one before it
    out[past] = recording[-1] + (at[past] - song[-1]) * (recording[-1] - recording[-2]) / (song[-1] - song[-2])
    return out


def _middle_slope(beat: np.ndarray, late: np.ndarray) -> float:
    """Seconds a beat that ``late`` grows: the middle of the slopes between blocks of ``line_fit.BLOCK_BEATS`` beats."""
    block = beat // line_fit.BLOCK_BEATS
    points = [(float(np.median(beat[block == b])), float(np.median(late[block == b]))) for b in np.unique(block)
              if (block == b).sum() >= line_fit.BLOCK_HITS]
    low, high = line_fit.NEAR_BEATS
    slopes = [(y1 - y0) / (x1 - x0) for i, (x0, y0) in enumerate(points) for x1, y1 in points[i + 1:] if low <= x1 - x0 <= high]
    return float(np.median(slopes)) if slopes else 0.0


def record_places(record: tuple[np.ndarray, np.ndarray], source_s, bpm: float, windows: list[dict]) -> Recording | None:
    """The recording's kick in the same stretches, ms against the recording's **own** straight line, in the song's time.
    ``record``: its ``kick_attacks``; ``source_s``: the second of the recording at every beat of the song (the time map).
    The map only says which beat each hit is; the line's tempo is read from the hits themselves, so a tempo we laid wrong
    is not taken for the recording's. It is the middle slope between four-bar blocks, which a move of some bars or a splice
    does not tilt."""
    times, strengths = (np.asarray(v, float) for v in record)
    src = np.asarray(source_s, float)
    if len(src) < 2:
        return None
    inside = (times >= src[0] - line_fit.NEAR_S) & (times <= src[-1] + line_fit.NEAR_S)
    times, strengths = times[inside], strengths[inside]
    if len(times) < MIN_HITS:
        return None
    at = np.interp(times, src, np.arange(len(src), dtype=float))        # in beats of the song
    kept = line_fit._place(at, strengths, 0.0, 1.0)
    beat = np.round(at - kept)
    period = float(np.median(np.diff(src)))
    late = (at - kept - beat) * period
    for _ in range(line_fit.ROUNDS):
        near = np.abs(late) < line_fit.NEAR_S
        if near.sum() < MIN_HITS:
            return None
        period += _middle_slope(beat[near], late[near])
        late = times - period * beat
        late = late - line_fit._place(late, strengths, 0.0, period)
    near = np.abs(late) < line_fit.NEAR_S
    bar, out = beat // BEATS, []
    for w in windows:
        values = late[near & (bar >= w["bar"] - 1) & (bar < w["bar"] - 1 + w["bars"])]
        tight = len(values) >= MIN_HITS and np.median(np.abs(values - np.median(values))) <= KICK_TIGHT_MS / 1000
        out.append(float(1000 * np.median(values) * (60.0 / bpm) / period) if tight else None)
    count = np.arange(len(src), dtype=float)
    onto = 1000 * (period * count - src) * (60.0 / bpm) / period          # the map against the recording's own line
    added = []
    for w in windows:
        here = onto[(count // BEATS >= w["bar"] - 1) & (count // BEATS < w["bar"] - 1 + w["bars"])]
        added.append(float(np.median(here)) if len(here) else 0.0)
    return Recording(out, added)


def _kick_moved(windows: list[dict], kick: list[float | None], recorded: Recording | None) -> Second | None:
    """The kick's own word: a fault where our render moves it more than ``KICK_LIMIT_MS``, steady or the recording's own
    where it does not, None where it cannot be read in enough stretches. ``recorded``: ``record_places``, or None where
    nothing says what the recording does (then every move counts)."""
    known = [v for v in kick if v is not None]
    need = max(math.ceil(COVER_MIN * len(windows)), 1)
    if len(known) < need:
        return None
    moved_by = max(known) - min(known)
    over = moved_by > KICK_LIMIT_MS
    middle = float(np.median(known))
    moved = [i for i, v in enumerate(kick) if v is not None and abs(v - middle) > KICK_LIMIT_MS / 2]
    added = None
    if recorded is not None:
        pairs = {i: v - r for i, (v, r) in enumerate(zip(kick, recorded.places)) if v is not None and r is not None}
        if len(pairs) >= need and all(i in pairs for i in moved):      # the recording is read where the kick moves
            added = max(pairs.values()) - min(pairs.values())
    same = added is not None and added <= FLAT_MS
    if not over:
        return Second(True, round(moved_by, 2), f"The kick keeps its place within {moved_by:.0f} ms by its single attacks"
                      f"{', as in the recording' if same else ''}.", KICK_LIMIT_MS, "kick")
    said = f"kick moves {moved_by:.0f} ms against the grid by its single attacks ({_bars(windows, moved)})"
    if added is None:
        return Second(False, round(moved_by, 2), f"the {said}.", KICK_LIMIT_MS, "kick")
    if added <= KICK_LIMIT_MS and moved_by > SONG_LIMIT_MS:     # the recording's own wander is a remark only up to here
        own = [r for v, r in zip(kick, recorded.places) if v is not None and r is not None]
        return Second(False, round(moved_by, 2), f"the recording itself moves {max(own) - min(own):.0f} ms here ({_bars(windows, moved)}); it "
                      f"needs the fitted map. The {said}; over {SONG_LIMIT_MS:.0f} ms a recording's own movement is a fault too.", SONG_LIMIT_MS, "kick")
    if added <= KICK_LIMIT_MS:
        own = [r for v, r in zip(kick, recorded.places) if v is not None and r is not None]
        return Second(True, round(added, 2), f"The {said}, as in the recording: the render adds {added:.0f} ms. Only what "
                      f"the render adds is a fault (over {KICK_LIMIT_MS:.0f} ms); the players' own, {max(own) - min(own):.0f} ms, "
                      f"is a remark.", KICK_LIMIT_MS, "kick")
    return Second(False, round(added, 2), f"the {said}, and the render added {added:.0f} ms of it. What the render adds is a "
                  f"fault (over {KICK_LIMIT_MS:.0f} ms); what the recording has is a remark.", KICK_LIMIT_MS, "kick")


def of_kick(windows: list[dict], stems: dict[str, np.ndarray], rate: int, bpm: float, beat1_s: float,
            recorded: Recording | None = None) -> Second | None:
    """The kick read on its own, also where the drum stretches pass: a kick bent under hats that keep the grid is what a
    listener hears."""
    if not windows:
        return None
    return _kick_moved(windows, places(*kick_attacks(stems["drums"], rate), bpm, beat1_s, windows, every=True, tight_ms=KICK_TIGHT_MS),
                       recorded)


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


def _lead(windows: list[dict], lead: dict[int, float]) -> str:
    """How much further the drum stretches lie before the kick from some stretch on: the one cut that leaves both sides
    nearest their own middle. Only the change is said: the two readings take a hit's time differently, so their difference
    at one place means little. A stretch is 16 bars, so the bar it names is good to half of that."""
    order = sorted(lead)
    if len(order) < 2:
        return ""
    sides = [([lead[i] for i in order[:k]], [lead[i] for i in order[k:]]) for k in range(1, len(order))]
    cut = min(range(len(sides)), key=lambda k: sum(float(np.abs(np.subtract(v, np.median(v))).sum()) for v in sides[k])) + 1
    before, after = (float(np.median(v)) for v in sides[cut - 1])
    if after <= before:
        return ""
    return f" From the stretch at bar {windows[order[cut]]['bar']} on they lead it by {after - before:.0f} ms more than before, as in the recording."


def weigh(windows: list[dict], limit_ms: float, heard: list[tuple[str, np.ndarray, np.ndarray]], bpm: float,
          beat1_s: float, recorded: Recording | None = None) -> Second | None:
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
        said = _kick_moved(windows, kick, recorded)
        if said is not None and not said.passed:                             # the render moved the kick: a fault
            return said
        # where the kick is silent, it still decides if the render adds nothing anywhere: what is there is the recording's
        untouched = recorded is not None and spread(recorded.added) <= KICK_LIMIT_MS
        silent = [i for i in apart if said is not None and kick[i] is None]
        if said is not None and (not silent or untouched):
            early, late = min(offsets, key=offsets.__getitem__), max(offsets, key=offsets.__getitem__)
            why = (f"hats early over a steady kick, {offsets[late] - offsets[early]:.0f} ms, in {_bars(windows, [early])} against "
                   f"{_bars(windows, [late])}: the kick keeps its place within {spread(known):.0f} ms by its single attacks"
                   f"{', as in the recording' if 'as in the recording' in said.why else ''}."
                   if spread(known) <= KICK_LIMIT_MS else said.why)      # a kick that moves as the recording's does is not "steady"
            if silent:
                why += (f" In {_bars(windows, silent)} no kick can be read, and the render adds nothing there: the map stays within "
                        f"{spread(recorded.added):.0f} ms of the recording's own line.")
            if "as in the recording" in said.why:                          # a time map moves the hats as it moves the kick
                why += _lead(windows, {i: kick[i] - v for i, v in offsets.items() if kick[i] is not None})
            return Second(True, said.value, why, KICK_LIMIT_MS)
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
        if name == "kick" and (said := _kick_moved(windows, values, recorded)) is not None:
            return Second(said.passed, said.value, f"read by the single attacks of the kick, as the drum stretches could not be "
                          f"({len(offsets)} of {total} read), in {len(known)} of {total} stretches. {said.why}", said.limit, "kick")
        if name != "kick" and len(known) >= need:
            value = spread(known)
            return Second(value <= limit_ms, round(value, 2), f"read by the single attacks of the {NAMES[name]}, as the drum stretches could "
                          f"not be ({len(offsets)} of {total} read): its place moves {value:.0f} ms, in {len(known)} of {total} stretches."
                          f"{why_not_kick}", source=name)
    if failing:
        return None
    most = max((sum(v is not None for v in values) for values in seen.values()), default=0)
    return Second(None, None, f"no part gives enough single attacks either: at most {most} of {total} stretches, {need} needed.")


# --------------------------------------------------------------- the file against the untouched recording
def readings(parts: dict[str, np.ndarray], rate: int, bpm: float, beat1_s: float, windows: list[dict], name: str) -> list[float | None]:
    """One reading in each of ``windows``, ms off the beat lines: the "stretches" of ``grid_view`` on the drums, or one
    part's single attacks (``name`` of ``ORDER``). The same for the file and for the recording."""
    if name == "stretches":
        drums = parts["drums"]
        view = grid_view.measure(drums, bpm=bpm, beat1_s=beat1_s, intro_bars=0, drums=drums, rate=rate)
        found = {(w["bar"], w["bars"]): w["offset_ms"] for w in view["windows"]}
        return [found.get((w["bar"], w["bars"])) for w in windows]
    times, strengths = kick_attacks(parts["drums"], rate) if name == "kick" else attacks(parts[name], rate)
    return places(times, strengths, bpm, beat1_s, windows, every=name == "kick", tight_ms=KICK_TIGHT_MS if name == "kick" else TIGHT_MS)


def record_readings(record: dict[str, np.ndarray], rate: int, source_map, bpm: float, beat1_s: float, end_s: float,
                    windows: list[dict], name: str) -> list[float | None]:
    """``readings`` of the untouched recording in the song's ``windows``, in ms of the song: its own audio against the
    straight line the bar lines of ``source_map`` average to. Not through the bent map, which would excuse a bend the map
    itself makes. ``end_s``: the length of the song, so that both have the same stretches."""
    song, recording = np.asarray(source_map, float).reshape(-1, 2).T
    ratio, start = np.polyfit(song, recording, 1)                     # recording second = start + ratio * song second
    first = float(start + ratio * beat1_s)
    lead = int(np.ceil(max(-first, 0.0) * rate))                      # silence where the song's beat 1 lies before the record
    length = lead + int(round((first + ratio * (end_s - beat1_s)) * rate))
    cut = {}
    for part in {"drums", name} & set(record):
        x = record[part]
        out = np.zeros((length, *x.shape[1:]), x.dtype)
        out[lead:lead + len(x)] = x[:max(length - lead, 0)]
        cut[part] = out
    found = readings(cut, rate, bpm / ratio, first + lead / rate, windows, name)
    return [None if v is None else float(v / ratio) for v in found]


def against_record(ours: list[float | None], record: list[float | None], limit_ms: float) -> Second:
    """Whether a reading over ``limit_ms`` is our fault: only where the file reads more than ``WORSE_MS`` worse than the
    untouched recording does, on the stretches both are timed in, ``COMMON_MIN`` at least; fewer: not known. Worse is
    also a move over the limit between two stretches where the recording holds its place (within ``WORSE_MS``): a player
    who is loose elsewhere does not hide it, and a map that straightens a wandering recording is not blamed for moving it.
    What the recording has itself is a remark only up to ``SONG_LIMIT_MS``: past it the song needs a map that follows it."""
    both = [(a, b) for a, b in zip(ours, record) if a is not None and b is not None]
    if len(both) < COMMON_MIN:
        return Second(None, None, f"The recording and the file are both timed in {len(both)} of the same stretches only "
                                  f"({COMMON_MIN} needed), so whose movement this is is not known.")
    mine, its = (max(v) - min(v) for v in zip(*both))
    moved = max((abs(a - c) for i, (a, b) in enumerate(both) for c, d in both[i + 1:] if abs(b - d) <= WORSE_MS), default=0.0)
    said = f"In the {len(both)} stretches both are timed in, the file moves {mine:.1f} ms, the untouched recording {its:.1f} ms"
    if its > limit_ms:
        said += f": the players' own, {its:.0f} ms"
    if mine > limit_ms and mine - its > WORSE_MS:
        return Second(False, round(mine, 2), f"{said}. The file is worse by {mine - its:.1f} ms.", round(its + WORSE_MS, 2))
    if mine > limit_ms and moved > limit_ms:
        return Second(False, round(moved, 2), f"{said}. The file moves {moved:.1f} ms between two stretches where the "
                                              f"recording holds its place.", limit_ms)
    if mine > max(limit_ms, SONG_LIMIT_MS):
        return Second(False, round(mine, 2), f"{said}. Over {SONG_LIMIT_MS:.0f} ms a recording's own movement is a fault too: it needs "
                                             f"the fitted map.", SONG_LIMIT_MS)
    return Second(True, round(mine, 2), f"{said}.", round(max(limit_ms, its + WORSE_MS), 2))


SAID = {"stretches": "drum stretches", "kick": "kick", "drums": "drum hits", "bass": "bass", "other": "melody"}


def _in_both(ours: list[float | None], record: list[float | None]) -> list[tuple[float, float]]:
    return [(a, b) for a, b in zip(ours, record) if a is not None and b is not None]


def decide(read: dict[str, tuple[list[float | None], list[float | None]]], asked: str) -> Second:
    """``against_record`` on the reading that counts. ``read``: name to ``(file, recording)`` of every reading taken on
    both; ``asked``: the one that failed the file; the others are written beside the one that decides.

    The line asks whether **our beat** moves. So a kick that failed answers for itself: one our render bends under steady
    hats is heard. Then the drums, by whichever drum reading (the stretches, the drum hits) is timed on both sides in the
    most stretches, ``COMMON_MIN`` at least; the failing one where the two are alike. Only without such a drum reading
    the bass, and then the melody: they can be timed in more places, but a map that follows the drums moves them off the
    straight line the recording is read on, and they are not the beat."""
    common = {name: len(_in_both(*pair)) for name, pair in read.items()}
    drums = [n for n in ("stretches", "drums") if common.get(n, 0) >= COMMON_MIN]
    if asked == "kick":
        name = asked
    elif drums:
        name = max(drums, key=lambda n: (common[n], n == asked))
    else:
        name = next((n for n in ("bass", "other") if common.get(n, 0) >= COMMON_MIN), asked)
    limit = KICK_LIMIT_MS if name == "kick" else grid_view.DRUMS_DRIFT_LIMIT_MS
    said = against_record(*read[name], limit)
    beside = []
    for other, pair in read.items():
        if other != name and common[other] >= 2:
            mine, its = (max(v) - min(v) for v in zip(*_in_both(*pair)))
            beside.append(f"{SAID[other]} {mine:.1f} / {its:.1f} ms in {common[other]}")
    why = f"By the {SAID[name]}. {said.why}"
    if beside:
        why += f" Also read, file / recording: {', '.join(beside)}."
    return Second(said.passed, said.value, why, said.limit, name)
