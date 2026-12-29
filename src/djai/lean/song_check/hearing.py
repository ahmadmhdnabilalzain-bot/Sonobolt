"""What a listener hears in the finished file, for the DJ beside his sheet (DJAI-676: "keep his listening always on").

``Ears.hear`` sends two mono files to the one listener of ``listen_api``: the whole intro through eight bars after the entry; and, cut together with silence between them, the end of the
file and the places the sheet is unsure of or the DJ asked for. No title, no words and no reason go with them. What comes back are leads with a time.

A lead weighs nothing by itself: on 28 December 2026 this listener named 3 of 8 planted faults and faulted 4 of 4 clean clips. ``Ears`` therefore measures each place once more:

* the sheet already has a fault of that kind there: ``confirmed`` by its line;
* after the entry, a sixteenth within a beat of it differs from the untouched recording in the low, middle or high band by ``CLEAR_DB`` and by clearly more than the song's own sixteenths
  do (``OVER`` times their ``USUAL`` share): ``confirmed``, and the sheet gets the fault line ``heard_confirmed``;
* else it is noted, and holds nothing back. Hearing never clears a measured fault.

No answer after ``TRIES`` requests, no key, no money: ``Hearing.heard`` is False and says why. The money is ``song_budget.Ledger``'s: a cap a song and a cap a run, kept in a file.

Limits: a lead inside the intro is only held against the sheet's lines, for the intro has no recording to be compared with. A click or a wrong note between two loud sounds changes no
sixteenth and stays unconfirmed.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path

import numpy as np

from .. import listen_api, tempo_grid
from . import plain, residue, sheet as sheets

AFTER_BARS, END_S, GAP_S = 8, 10.0, 1.0
MOST_OURS = 2
MOST_PLACES, AROUND = 6, 1                      # places cut out for one file; bars either side
TRIES = 2
SONG_USD, RUN_USD = 0.15, 0.70
CLEAR_DB, USUAL, OVER = 4.0, 98, 1.5
BANDS = {"low": (None, 150.0), "middle": (300.0, 2500.0), "high": (2500.0, 9000.0)}
KINDS = {"drum": ("kicks", "low_sixteenths", "added_hits", "bars_off", "plain_grid", "one_tempo", "switch_timing", "grid_switch", "song_drift", "grid_drift"),
         "click": ("clicks", "intro_crop"), "gap": ("intro_gaps", "song_gaps"), "voice": ("lyric_before_entry", "intro_vocal", "instrumental_start"),
         "level": ("intro_level", "intro_steady", "intro_end", "intro_bass", "loudness", "true_peak"), "notes": ("intro_phrase", "switch_on_bar"), "other": ()}
ASK = """This file holds {pieces} of one song, {how}. Listen for faults of editing only: a drum hit that is late, doubled or missing (drum); a click or crackle (click); \
a hole or a stop (gap); a voice that is cut off or left over (voice); a sudden jump in loudness (level); notes or chords that clash or are cut (notes); anything else that \
is plainly broken (other). The style of the music is no fault. A clean piece has an empty list: say so rather than guess.
Answer with one JSON object and nothing else, one entry for every piece:
{{"pieces": [{{"piece": 1, "faults": [{{"at_s": 12.5, "kind": "one of: {kinds}", "what": "a few plain words, no lyrics"}}]}}]}}
"at_s" counts from the start of that piece."""


@dataclass(frozen=True)
class Place:
    start_s: float                               # of the file
    end_s: float
    why: str                                     # never sent


@dataclass(frozen=True)
class Lead:
    number: int                                  # from 1, as the DJ names it
    at_s: float
    bar: int
    beat: float
    kind: str
    what: str
    confirmed: bool = False
    by: str = "measured again, nothing found"


@dataclass(frozen=True)
class Hearing:
    heard: bool
    why: str = ""                                # why not
    places: tuple[Place, ...] = ()
    leads: tuple[Lead, ...] = ()
    usd: float = 0.0
    requests: int = 0

    def as_dict(self) -> dict:
        return asdict(self)

    def text(self) -> str:
        """The block the DJ reads."""
        if not self.heard:
            return f"NOT HEARD: {self.why}. Nobody has listened to this file."
        rows = [f"- {x.number}: bar {x.bar} beat {x.beat:.1f} ({x.at_s:.1f} s), {x.kind}: {x.what} | {'CONFIRMED' if x.confirmed else 'not confirmed'}, {x.by}" for x in self.leads]
        return ("Listened to: " + "; ".join(f"{p.start_s:.1f} to {p.end_s:.1f} s ({p.why})" for p in self.places) + ". Nothing else was heard.\n"
                + ("\n".join(rows) or "- no fault was heard there"))


def from_dict(said: dict) -> Hearing:
    return Hearing(**{**said, "places": tuple(Place(**p) for p in said["places"]), "leads": tuple(Lead(**x) for x in said["leads"])})


@dataclass
class Ears:
    """One song's listening. ``money``: a ``song_budget.Ledger`` or ``listen_api.Budget``."""

    listener: listen_api.Listener
    money: listen_api.Money
    kept: Path | None = None                     # folder: a file that was heard is not paid for again, also not by the next start
    known: dict[tuple, Hearing] = field(default_factory=dict)

    def hear(self, report: dict, sheet: sheets.Sheet, asked: tuple[tuple[int, int], ...] = ()) -> Hearing:
        path = str((report.get("output") or {}).get("path"))
        if (path, asked) not in self.known:
            self.known[path, asked] = self._once(report, sheet, path, asked)
        return self.known[path, asked]

    def _once(self, report: dict, sheet: sheets.Sheet, path: str, asked: tuple[tuple[int, int], ...]) -> Hearing:
        """Whatever goes wrong here costs the DJ a witness and never the song its round."""
        try:
            note = None if self.kept is None else self.kept / f"{hashlib.sha256(Path(path).read_bytes() + repr(asked).encode()).hexdigest()}.json"
            if note is not None and note.is_file():
                return from_dict(json.loads(note.read_text(encoding="utf-8")))
            found = self._hear(report, sheet, path, asked)
        except Exception as exc:  # noqa: BLE001 - the type only: a message may hold a name
            return Hearing(False, f"it could not be listened to ({type(exc).__name__})")
        if note is not None and found.heard:
            note.parent.mkdir(parents=True, exist_ok=True)
            note.write_text(json.dumps(found.as_dict(), indent=1, ensure_ascii=False), encoding="utf-8")
        return found

    def _hear(self, report: dict, sheet: sheets.Sheet, path: str, asked: tuple[tuple[int, int], ...]) -> Hearing:
        mono, grid = plain.decode(path, trimmed=True), tempo_grid.of_report(report)
        first, others = places(sheet, grid, len(mono) / plain.RATE, asked, ours_after(report))
        found, usd, requests = [], 0.0, 0
        for group in ([first] if first else [], others):
            if not group:
                continue
            try:
                got = listen_api.listen(self.listener, cut(mono, group), plain.RATE, question(len(group)), self.money, tries=TRIES, accept=lambda text, n=len(group): read(text, n))
            except listen_api.ListenerOff as exc:
                return Hearing(False, str(exc), usd=round(usd, 5), requests=requests)
            except listen_api.ListenerFailed as exc:
                return Hearing(False, f"the listener gave no usable answer in {exc.requests} tries ({exc})", usd=round(usd + exc.cost_usd, 5), requests=requests + exc.requests)
            usd, requests = usd + (got.cost_usd or 0.0), requests + got.requests
            found += [(min(group[k].start_s + at, group[k].end_s), kind, what) for k, at, kind, what in read(got.text, len(group))]
        leads = [Lead(n, round(at, 2), int(grid.bar_at(at)) + 1, round(1 + 4 * (grid.bar_at(at) % 1), 1), kind, what) for n, (at, kind, what) in enumerate(sorted(found), 1)]
        return Hearing(True, places=tuple([*([first] if first else []), *others]), leads=tuple(measured_again(leads, report, sheet, mono, grid)), usd=round(usd, 5), requests=requests)


# --------------------------------------------------------------------------- what is sent
def places(sheet: sheets.Sheet, grid: tempo_grid.TempoGrid, long_s: float, asked: tuple[tuple[int, int], ...] = (),
           ours: tuple[int, ...] = ()) -> tuple[Place | None, list[Place]]:
    """``ours``: bars of the song under which our own beat plays: how strong it is there is a matter of ear, so the first of them are always heard. The intro through eight bars after the entry (left out when the DJ asks for single bars), and the other places."""
    entry = sheets.INTRO_BARS

    def bars(first: int, last: int, why: str) -> Place:                       # from 1, both included
        return Place(round(max(grid.time_of(max(first - 1, 0)), 0.0), 3), round(min(grid.time_of(last), long_s), 3), why)
    if asked:
        return None, [bars(a, b, "the DJ asked for it") for a, b in asked]
    head = bars(1, entry + AFTER_BARS, "the intro and the entry")
    head = replace(head, start_s=0.0)
    wanted = [(bar, "our beat under the song") for bar in ours[:: 2 * AROUND + 1][:MOST_OURS]]
    doubts = [x for x in sheet.lines if x.state == sheets.UNSURE and x.bars]
    for turn in range(max((len(x.bars) for x in doubts), default=0)):        # every line's first place before any line's second
        wanted += [(x.bars[turn], x.name) for x in doubts if turn < len(x.bars)]
    taken: list[Place] = []
    for bar, name in wanted:
        if len(taken) == MOST_PLACES:
            break
        place = bars(bar - AROUND, bar + AROUND, name)
        if place.end_s > head.end_s and place.end_s - place.start_s > 0.5 and not any(p.start_s < place.end_s and place.start_s < p.end_s for p in taken):
            taken.append(place)
    end = Place(round(max(long_s - END_S, 0.0), 3), round(long_s, 3), "the end of the file")
    return head, [*sorted(taken, key=lambda p: p.start_s), end]


def ours_after(report: dict) -> tuple[int, ...]:
    """Bars of the file, from 1, after the part that is heard anyway, under which the build laid a beat of ours."""
    shift, runs = sheets.INTRO_BARS - int(report.get("entry_bar") or 0) + 1, ((report.get("groove") or {}).get("beat_under") or {}).get("runs") or []
    bars = {b + shift for r in runs if r.get("bars") for b in range(r["bars"][0], r["bars"][1] + 1) if b not in (r.get("own_drums_bars") or [])}
    return tuple(sorted(b for b in bars if b > sheets.INTRO_BARS + AFTER_BARS))


def cut(mono: np.ndarray, group: list[Place]) -> np.ndarray:
    gap, out = np.zeros(int(GAP_S * plain.RATE), np.float32), []
    for place in group:
        out += [mono[int(place.start_s * plain.RATE):int(place.end_s * plain.RATE)].astype(np.float32), gap]
    return np.concatenate(out[:-1])


def question(pieces: int) -> str:
    return ASK.format(pieces="one piece" if pieces == 1 else f"{pieces} pieces", how="from its start" if pieces == 1 else f"with {GAP_S:g} second of silence between them",
                      kinds=", ".join(KINDS))


def read(text: str, pieces: int) -> list[tuple[int, float, str, str]]:
    """``(piece from 0, second in it, kind, words)`` of every fault. ``ValueError`` when the answer is not the form or leaves a piece out."""
    found = re.search(r"\{.*\}", text, re.S)
    rows = json.loads(found.group(0) if found else "")["pieces"]
    if sorted(int(r["piece"]) for r in rows) != list(range(1, pieces + 1)):
        raise ValueError("not one entry for every piece")
    return [(int(r["piece"]) - 1, max(float(f["at_s"]), 0.0), f["kind"] if f.get("kind") in KINDS else "other", " ".join(str(f.get("what") or "").split())[:160]) for r in rows for f in r["faults"]]


# --------------------------------------------------------------------------- what is measured again
def measured_again(leads: list[Lead], report: dict, sheet: sheets.Sheet, mono: np.ndarray, grid: tempo_grid.TempoGrid) -> list[Lead]:
    out, bands = [], None
    for lead in leads:
        line = next((x for x in sheet.lines if x.state == sheets.FAULT and x.name in KINDS[lead.kind] and (not x.bars or any(abs(b - lead.bar) <= 1 for b in x.bars))), None)
        if line is not None:
            out.append(replace(lead, confirmed=True, by=f"the sheet has it: {line.name}"))
            continue
        if lead.bar <= sheets.INTRO_BARS:
            out.append(replace(lead, by="no line of the sheet has a fault of that kind there"))
            continue
        if bands is None:
            bands = _bands(report, mono, grid)
        told = _differs(bands, lead)
        out.append(lead if told is None else replace(lead, by="the recording was not at hand to compare with") if told == "" else replace(lead, confirmed=True, by=told))
    return out


def _bands(report: dict, mono: np.ndarray, grid: tempo_grid.TempoGrid) -> dict[str, list[residue.Sixteenth]]:
    """Every sixteenth of the song part against the recording, in three bands. Empty without the recording."""
    against = sheets.beside_the_recording(report, mono, grid)
    if against is None:
        return {}
    source, walk = against
    return {name: residue.sixteenths(mono, source, walk, plain.RATE, hz=hz) for name, hz in BANDS.items()}


def _differs(bands: dict[str, list[residue.Sixteenth]], lead: Lead) -> str | None:
    """The clearest difference within a beat of the lead; None when nothing stands out, "" when nothing could be compared."""
    at, best = (lead.bar - 1 - sheets.INTRO_BARS) * 16 + 4 * (lead.beat - 1), None
    if not any(bands.values()):
        return ""
    for name, rows in bands.items():
        usual = float(np.percentile([abs(r.over) for r in rows], USUAL)) if rows else 0.0
        for r in rows:
            if abs(r.bar * 16 + r.place - at) <= 4 and abs(r.over) >= max(CLEAR_DB, OVER * usual) and (best is None or abs(r.over) > abs(best[1].over)):
                best = name, r
    if best is None:
        return None
    name, r = best
    return f"bar {r.bar + sheets.INTRO_BARS + 1} beat {r.place // 4 + 1}.{r.place % 4 + 1} is {r.over:+.0f} dB beside the recording in the {name} band"


def onto(sheet: sheets.Sheet, hearing: Hearing) -> sheets.Sheet:
    """``sheet`` with what was heard, and a fault line for what only the ear led to and the measurement confirmed."""
    new = [x for x in hearing.leads if x.confirmed and not x.by.startswith("the sheet has it")]
    line = [sheets.Line("the song", "heard_confirmed", sheets.FAULT, "a listener named it and the measurement confirms it: " + "; ".join(f"{x.kind}, {x.by}" for x in new),
                        "a listening model on the finished MP3, each place then compared with the untouched recording in three bands", len(new), 0, tuple(sorted({x.bar for x in new})))] if new else []
    return replace(sheet, lines=(*(x for x in sheet.lines if x.name != "heard_confirmed"), *line), heard=hearing)


def together(one: Hearing | None, more: Hearing) -> Hearing:
    """What was heard before with what was heard now, numbered through."""
    if one is None or not one.heard:
        return more
    if not more.heard:
        return replace(one, usd=round(one.usd + more.usd, 5), requests=one.requests + more.requests)
    leads = [replace(x, number=n) for n, x in enumerate((*one.leads, *more.leads), 1)]
    return Hearing(True, "", (*one.places, *more.places), tuple(leads), round(one.usd + more.usd, 5), one.requests + more.requests)


def from_environment(ledger: Path, song: str, song_usd: float = SONG_USD, run_usd: float = RUN_USD, listener: Callable[[], listen_api.Listener] | None = None,
                     kept: Path | None = None) -> Ears:
    """The house's listener with the money stop of ``ledger``. Whether anything may be sent is asked at the first request (``listen_api.allowed``)."""
    from ..listen_api import qwen
    from ..song_budget import Ledger
    return Ears((listener or qwen.Qwen)(), Ledger(ledger, song, song_usd, run_usd), kept)


def ready() -> str | None:
    """Why nothing could be sent now, or None. Sends nothing."""
    from ..listen_api import qwen
    try:
        listen_api.allowed(qwen.Qwen.name)
        qwen._url()
    except listen_api.ListenerOff as exc:
        return str(exc)
    return None
