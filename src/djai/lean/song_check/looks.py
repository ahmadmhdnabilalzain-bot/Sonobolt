"""What the DJ may look at by himself before he answers, and what his word on beat 1 rests on (DJAI-677).

A ``Look`` is one measurement he ordered: its text with method and limits, and ``says``: which beat of our bar each of its witnesses takes for the 1 (0: our 1 is right), or None.

* ``fold``: chord changes, bass, sung lines and low drum on the beats of our bar, over the song and by 16 bars (``count_place``).
* ``returns``: on which beat the drums come back after they were away, and the voice after a longer rest.
* ``hits``: the named bars' low and high strokes against our lines, in ms.
* ``compare``: the named bars against the same bars of the recording, a sixteenth at a time, in three bands.
* ``hear``: the named bars listened to (``hearing``).

When beat 1 is open on the sheet, ``fold`` and ``returns`` are made before he is asked, for they cost nothing. ``judged`` checks his word: "right" and "wrong" need ``LEAST`` witnesses he cites, of
different families (``FAMILY``: chords and bass are one), that say so in looks really made, and at least ``TIMES`` as many families for as against among everything that was looked at. He cannot
talk a measured fault away: a settled beat 1 only takes the doubt off, never a fault line.

Limits: these witnesses read separated parts, whose mistakes they share. A song whose harmony turns on beats 1 and 3 alike gives no witness for either.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict, dataclass, field

import numpy as np

from .. import count_place, song_repair
from ..groove_types import BEATS, Song
from . import plain, residue, sheet as sheets

KINDS = {"fold": "chord changes, bass, sung lines and low drum by beat of our bar, over the song and by 16 bars; no bars needed",
         "returns": "the beat on which the drums come back after a break and the voice after a rest; no bars needed",
         "hits": "low and high strokes of the named bars against our lines, in ms",
         "compare": "the named bars against the same bars of the original, sixteenth by sixteenth, low, middle and high band",
         "hear": "the named bars listened to by the listening model"}
WITH_BARS = frozenset({"hits", "compare", "hear"})
FAMILY = {"chords": "harmony", "bass": "harmony", "low drum": "drums", "drum returns": "drum returns", "sung lines": "voice", "voice returns": "voice"}
LEAST, TIMES = 2, 2
MOST_BARS, MOST_A_TURN, MOST_TURNS = 8, 4, 3
CARRIES, MIN_FEW, FEW_SHARE = 1.5, 4, 0.6       # the first beat against the next, in counts; events that are enough of a rare kind, and their share on one beat
AWAY_BEATS = 4.0                                # so long without a low stroke, or without the voice, is a break
BANDS = {"low": (None, 150.0), "middle": (300.0, 2500.0), "high": (2500.0, 9000.0)}


@dataclass(frozen=True)
class Look:
    name: str                                    # "L1"
    kind: str
    bars: tuple[int, int] | None
    text: str
    says: dict[str, int | None] = field(default_factory=dict)         # witness -> beat of our bar that is the 1, from 0

    def as_dict(self) -> dict:
        return asdict(self)


def _speaks(counts) -> int | None:
    """The beat that carries clearly more than any other."""
    order = sorted(range(BEATS), key=lambda k: -counts[k])
    return order[0] if counts[order[0]] >= MIN_FEW and counts[order[0]] >= CARRIES * counts[order[1]] else None


def _by_beat(times: np.ndarray, line_s: np.ndarray) -> np.ndarray:
    """How many of these moments fall nearest to each beat of the bar, the ones between two beats left out."""
    bar = np.searchsorted(line_s, times + 1e-6, side="right") - 1
    inside = (bar >= 0) & (bar < len(line_s) - 1)
    at = (times[inside] - line_s[bar[inside]]) / np.diff(line_s)[bar[inside]] * BEATS
    near = np.abs(at - np.round(at)) <= 0.2
    return np.bincount(np.round(at[near]).astype(int) % BEATS, minlength=BEATS)


def _row(counts) -> str:
    return " ".join(str(int(n)) for n in counts)


# --------------------------------------------------------------------------- the looks
def fold(song: Song) -> tuple[str, dict[str, int | None]]:
    line_s = np.array([song.grid.time_of(k) for k in range(song.bars + 1)])
    parts = count_place.read(song.stems, song.rate, line_s).parts
    named = {"chords": "chords", "chords without bass": "chords without the bass", "bass": "bass", "lines": "sung lines", "low drum": "low drum"}
    rows, seen = [], {}
    for name, told in named.items():
        if name not in parts:
            continue
        part, on = parts[name], parts[name].beats[0]
        blocks = [at for *_, at in part.blocks if sum(at) >= MIN_FEW]
        beat = _speaks(on) if part.share[0] >= count_place.SPEAKS else None
        behind = sum(max(range(BEATS), key=lambda k: at[k]) == beat for at in blocks) if beat is not None else 0
        seen[name] = beat if beat is not None and 3 * behind >= 2 * len(blocks) else None           # over the song and in two blocks of three
        rows.append(f"{told}: {part.n} events, {100 * part.share[0]:.0f} % on a beat; on beats 1 2 3 4: {_row(on)}; by blocks of {count_place.BLOCK} bars: "
                    + (" | ".join(_row(at) for *_, at in part.blocks) or "none"))
    chords = seen.get("chords") if seen.get("chords") == seen.get("chords without bass") else None         # an early bass takes the first reading along
    says = {"chords": chords, "bass": seen.get("bass"), "sung lines": seen.get("lines"), "low drum": seen.get("low drum")}
    return ("\n".join(rows) + f"\nMethod: starts of notes and strokes on the separated parts, chord changes where the notes sounding change most. A part speaks for a beat that carries {CARRIES:g} times the next, over the "
            "song and in two blocks of three. A low drum that strikes 1 and 3 alike, or every beat, says nothing. The chords speak only when both readings agree"), says


def returns(song: Song) -> tuple[str, dict[str, int | None]]:
    line_s, beat_s = np.array([song.grid.time_of(k) for k in range(song.bars + 1)]), song.bar / song.rate / BEATS
    mono = {k: count_place._mono(song.stems[k], song.rate) for k in ("drums", "vocals") if k in song.stems}
    found, rows, says = {}, [], {"drum returns": None, "voice returns": None}
    if "drums" in mono:
        hits = count_place.events({"drums": song.stems["drums"]}, song.rate, beat_s).get("low drum", np.zeros(0))
        found["drum returns"] = hits[1:][np.diff(hits) >= AWAY_BEATS * beat_s] if len(hits) > 1 else hits[:0]
    if "vocals" in mono:
        voice = song_repair.sung(song.stems["vocals"], song.rate)                                  # in steps of 10 ms
        starts, rest = np.flatnonzero(voice[1:] & ~voice[:-1]) + 1, int(AWAY_BEATS * beat_s * 100)
        found["voice returns"] = np.array([k / 100 for k in starts if k > rest and not voice[k - rest:k].any()])
    for name, times in found.items():
        on = _by_beat(np.asarray(times, float), line_s)
        first = int(np.argmax(on))
        says[name] = first if on[first] >= MIN_FEW and on[first] >= FEW_SHARE * max(len(times), 1) else None
        rows.append(f"{name}: {len(times)} times after {AWAY_BEATS:g} beats or more away; on beats 1 2 3 4: {_row(on)}, between beats {len(times) - int(on.sum())}")
    return ("\n".join(rows) or "neither drums nor voice to read") + (f"\nMethod: low strokes and the sung sound of the separated parts; one beat must hold {MIN_FEW} returns and {100 * FEW_SHARE:.0f} % of them. "
                                                                    "A pickup starts before the 1 by nature: a voice alone does not place it"), says


def hits(file: np.ndarray, grid, bars: tuple[int, int]) -> str:
    rows = []
    low, high = (plain.rises(plain.level(file, *args), plain.STRONG)[0] for args in ((), (plain.CLICK_HZ, 0.01)))
    for bar in range(bars[0], bars[1] + 1):
        a, b = grid.time_of(bar - 1), grid.time_of(bar)
        step = (b - a) / 16

        def told(times: np.ndarray) -> str:
            inside = times[(times >= a - step / 2) & (times < b - step / 2)]
            return ", ".join(f"{int(k) // 4 + 1}.{int(k) % 4 + 1} {1000 * (t - a - k * step):+.0f}" for t in inside for k in [np.round((t - a) / step)]) or "none"
        rows.append(f"bar {bar}: low strokes {told(low)}; high strokes {told(high)}")
    return "\n".join(rows) + "\nMethod: strong strokes of the finished MP3 at their nearest sixteenth (2.3 is the third of beat 2), then ms beside it. A stroke steeper in one song than in another reads a few ms off as a whole"


def compare(report: dict, file: np.ndarray, grid, bars: tuple[int, int]) -> str:
    against = sheets.beside_the_recording(report, file, grid)
    if against is None or bars[1] <= sheets.INTRO_BARS:
        return "not possible: " + ("the recording is not at hand" if against is None else "the intro has no bars of the recording to be compared with")
    source, walk = against
    rows = []
    for name, hz in BANDS.items():
        read = residue.sixteenths(file, source, walk, plain.RATE, hz=hz)
        usual = float(np.percentile([abs(x.over) for x in read], 98)) if read else 0.0
        here = [x for x in read if bars[0] <= x.bar + sheets.INTRO_BARS + 1 <= bars[1]]
        apart = sorted((x for x in here if abs(x.over) > 2), key=lambda x: -abs(x.over))[:8]
        rows.append(f"{name} band: {len(here)} sixteenths read, " + (", ".join(f"bar {x.bar + sheets.INTRO_BARS + 1} {x.place // 4 + 1}.{x.place % 4 + 1} {x.over:+.0f} dB" for x in apart) or "none more than 2 dB apart")
                    + f"; 98 % of the whole song's lie within {usual:.1f} dB")
    like = [f"{x[3]:.2f}" for k, x in enumerate(walk) if bars[0] <= k + sheets.INTRO_BARS + 1 <= bars[1]]
    return "\n".join(rows) + f"\nlikeness of these bars with the recording's: {', '.join(like) or 'none in the song part'} (1 is the same)\nMethod: each beat laid beside the recording by likeness, one level for the whole song"


@dataclass
class Eyes:
    """The looks of one song. ``song_of(actions)`` gives the kept song at its tempo with the orders that move its count, or None; ``hear(report, sheet, bars)`` as the loop's."""

    song_of: Callable[[list[str]], Song | None]
    hear: Callable | None = None

    def make(self, number: int, kind: str, bars: tuple[int, int] | None, report: dict, sheet: sheets.Sheet, actions: list[str]) -> Look:
        """One look. What goes wrong in it is its answer: it never stops the round."""
        says: dict[str, int | None] = {}
        try:
            if kind in ("fold", "returns"):
                song = self.song_of(actions)
                text, says = ("the kept song is not at hand", {}) if song is None else fold(song) if kind == "fold" else returns(song)
            else:
                from .. import tempo_grid
                grid, file = tempo_grid.of_report(report), plain.decode(str(report["output"]["path"]), trimmed=True)
                text = hits(file, grid, bars) if kind == "hits" else compare(report, file, grid, bars) if kind == "compare" else self.hear(report, sheet, (bars,)).text()
        except Exception as exc:  # noqa: BLE001 - the type only: a message may hold a name
            text, says = f"it could not be made ({type(exc).__name__})", {}
        return Look(f"L{number}", kind, bars, text, says)


# --------------------------------------------------------------------------- what he reads and what his word is worth
def told(made: list[Look]) -> str:
    rows = []
    for x in made:
        speak = "; ".join(f"{k} takes our beat {v + 1} for the 1" if v is not None else f"{k} says nothing of the 1" for k, v in x.says.items())
        rows.append(f"{x.name} {x.kind}" + (f" of bars {x.bars[0]} to {x.bars[1]}" if x.bars else "") + f":\n{x.text}" + (f"\nOF BEAT 1: {speak}" if speak else ""))
    return "\n\n".join(rows)


def asked(value, bars: int) -> tuple[tuple[str, tuple[int, int] | None], ...]:
    """The looks his answer orders. ``ValueError`` when they are no looks."""
    rows = value or []
    if not isinstance(rows, list) or len(rows) > MOST_A_TURN:
        raise ValueError(f'"looks" is [] or up to {MOST_A_TURN} looks')
    out = []
    for r in rows:
        if not isinstance(r, dict) or r.get("look") not in KINDS:
            raise ValueError(f'every look has a "look": {", ".join(KINDS)}')
        run = r.get("bars")
        if r["look"] not in WITH_BARS:
            out.append((r["look"], None))
            continue
        if not isinstance(run, list) or len(run) != 2 or any(type(b) is not int for b in run) or not 1 <= run[0] <= run[1] <= bars or run[1] - run[0] >= MOST_BARS:
            raise ValueError(f'the look {r["look"]} needs "bars": [first, last], {MOST_BARS} bars at most, from 1 to {bars}')
        out.append((r["look"], (run[0], run[1])))
    return tuple(out)


def judged(word: dict | None, made: list[Look]) -> dict | None:
    """His word on beat 1, checked: ``{"state": right | wrong | open, "beat", "because", "why"}``; None when he gave none. ``ValueError`` when it does not rest on what was looked at."""
    if word is None:
        return None
    if not isinstance(word, dict) or word.get("state") not in ("right", "wrong", "open") or not isinstance(word.get("why"), str) or not word["why"].strip():
        raise ValueError('"beat_one" is null or has a state (right, wrong, open) and a "why"')
    if word["state"] == "open":
        return {"state": "open", "beat": None, "because": [], "why": word["why"].strip()[:600]}
    beat = 1 if word["state"] == "right" else word.get("beat")
    if type(beat) is not int or not 1 <= beat <= BEATS or (word["state"] == "wrong" and beat == 1):
        raise ValueError('with "wrong", "beat" is the beat of our bar, 2 to 4, that is the 1')
    by = {x.name: x for x in made}
    cited = word.get("because")
    if not isinstance(cited, list) or not all(isinstance(c, list) and len(c) == 2 and c[0] in by and c[1] in by[c[0]].says for c in cited):
        raise ValueError(f'"because" is a list of [look, witness] as they stand under LOOKS, e.g. ["{next(iter(by), "L1")}", "chords"]')
    for name, witness in cited:
        if by[name].says[witness] != beat - 1:
            what = by[name].says[witness]
            raise ValueError(f"{witness} in {name} does not say that: it " + ("says nothing of the 1" if what is None else f"takes our beat {what + 1} for the 1"))
    if len({FAMILY[w] for _, w in cited}) < LEAST:
        raise ValueError(f"beat 1 needs {LEAST} witnesses of different kinds that agree (chords and bass are one kind): else its state is open")
    votes = {(FAMILY[w], v) for x in made for w, v in x.says.items() if v is not None}
    agree, against = ({f for f, v in votes if (v == beat - 1) is yes} for yes in (True, False))
    if len(agree) < TIMES * len(against):
        raise ValueError(f"{len(against)} kind(s) of witness say otherwise ({', '.join(sorted(against))}) against {len(agree)} for it: its state is open, or look further")
    return {"state": word["state"], "beat": beat, "because": [list(c) for c in cited], "why": word["why"].strip()[:600]}


def order_for(beat: int) -> tuple[int, ...]:
    """The sixteenths a count_shift may have to put the 1 on this beat of our bar (from 1)."""
    later = 4 * (beat - 1)
    return tuple(x for x in (later, later - 16) if abs(x) <= song_repair.MOST_SHIFT)
