"""What the DJ is asked about a finished song, and the only form in which he may answer (DJAI-660).

``question(sheet, offers, before)`` holds the sheet, the repairs the engine can really do on this song now, and what was tried. ``checked``
turns his answer into an ``Answer`` or raises ``ValueError``: no repair that is not offered, no fault without a line of the sheet, no claim to have
heard anything, and no "ready" over a fault he says blocks. ``brief`` is his knowledge: how a senior DJ thinks, and the pool's entries on intros,
analysis and finishing.

Two ways to him, one shape, ``ask(label, brief, question, check) -> dict``: ``by_files`` (``written``, for a run by hand) and ``by_model`` (a
door of ``structure.dj_doors``, the model named in ``DJAI_DJ_MODEL``, no other model in its place).

Limits: he reads measurements. That he calls a song ready says that nothing measured is against it in his judgement.
"""
from __future__ import annotations

import json
import logging
import os
import re
from collections.abc import Callable
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from .. import knowledge, lay_bars, new_phase, song_repair, written
from ..structure import dj_doors
from . import looks, sheet as sheets

log = logging.getLogger("djai.lean.song_check.dj")
MODEL = "DJAI_DJ_MODEL"
Ask = Callable[[str, str, str, Callable[[dict], dict]], dict]
STAGES = frozenset({"intro", "analysis", "mastering"})
OF_A_MIX = frozenset({"effects", "units", "deck", "transitions", "floors"})       # topics that say nothing of a file wanted as the same track with an intro: no effect is added to it
WEIGHTS = ("blocks", "bothers", "does not matter")
# What he can lack. Fixed names, so that the needs of a thousand songs can be counted; "other" keeps his own words.
NEEDS = {"ears": "hear the file, or a part of it", "grid": "a sure reading of bars nothing could judge, or that contradict each other",
         "words": "words, verse and chorus with their bars", "mix_out": "a sure place to leave the song", "key": "a key and tuning that say how sure they are",
         "chords": "whether the intro's chords run into the song's", "bass": "a sure reading of the bass", "original": "the untouched song beside the finished file",
         "energy": "how the energy runs through the song", "drums": "which drum plays where, in the intro and in the song",
         "check_wrong": "a check that contradicts others, or cannot be right here", "repair": "a repair the engine does not have", "other": "anything else"}
RULES = """You check whole finished songs before they go into a mix: the song at one tempo, with its 8-bar intro in front. Nobody else looks after you: \
no person listens, corrects or approves. You get one sheet of measurements for the song. You have NOT heard the file, and you say so.

- Judge the whole song, not the intro alone: every bar on the grid, the entry on the 1, the loop, the levels, the bass, the words and sections, the ways in \
and out for a mix.
- Only [ok] is a pass. [unsure] and [not measured] are holes in what you know: say whether each one matters for mixing this song, and ask for what \
would close it. Do not guess what a missing line would have said.
- A line can be wrong. When two lines contradict each other, say which one you believe and why, and name it as a need.
- Order at most one repair, from the list you are given, and only when it can mend what you name. If none can, say so and name the repair you lack.
- No song is left out. A song whose intro cannot be made right keeps its own opening, and the mix goes on with it.
- "ready_to_mix" is true when you would put this file into a paid mix as it is, going by what was measured. Refusing everything is as useless as passing everything: \
a working DJ plays records without a proof for every bar. A fault blocks when a reading says that something is wrong and a listener would hear it: kicks beside each \
other's place, a 1 in the wrong place, a cut word, a hole. A line that is only [not measured] or [unsure] blocks when other lines point the same way, not by itself: \
say what it leaves open, put it under "needs", and let the song pass when all that was measured speaks for it.
- When you pass a song with something left open, name it in "why", so that the mix can take a change there that does not lean on it.
- Two things are asked of you, and they are not one. The FILE is the intro and the whole song: the owner gets it as it is. The WAY OUT is your plan for a later mix, where the next \
song takes over; it changes nothing in the file. Lines under "mix points" are about the way out alone: they never stand against "approved", and a doubt about the way out is said under \
"way_out", not as a fault that blocks. Choose the bar and whether the voice is on or off there, or leave it open and say what you lack.
- There are two words. "ready_to_mix" means usable: the mix may play it. "approved" means perfect, without a single mistake, as far as it was measured: the file goes to \
the owner as finished. Approve only what is usable, has no [fault] line, a settled beat 1 and a settled entry; the question lists what stands against it. A song may be usable \
and not approved: then order the repair that brings it nearer, if there is one."""
INTRO_ONLY = """THIS TIME THE FILE IS NOT FOR A MIX. The owner asked for the same track with an intro in front, nothing else. Where the rules above speak of mixing, read: a DJ outside this house \
gets the file and plays it. Judge the tempo and its tag, every bar, beat 1, the drift, the 8 bars, the entry (verse 1 not skipped, no word cut, no voice left in the intro), beats laid over the song's own \
drums, the low end, clicks, level and peak, and whether the song otherwise sounds as in the original. Lines marked [for a mix only] are told for later: they are no fault and no reason to hold the file or to \
build it again. "way_out" is {"state": "open", ...} with "not asked" as its why."""
FORM = """Answer with one JSON object and nothing else:
{{"heard": false,                      # false, or the numbers of the leads under HEARD you lean on, as [1, 3]: nothing else of this file was heard
 "looks": [],                           # [] or up to {most_looks} looks you want first, as {{"look": "hits", "bars": [20, 23]}}; then the rest of this answer is asked again. Kinds: {look_kinds}
 "beat_one": null,                      # null when the sheet leaves nothing open about beat 1; else {{"state": "right" | "wrong" | "open", "beat": 3, "because": [["L1", "chords"], ["L2", "drum returns"]], "why": "..."}}
 "ready_to_mix": true or false,         # usable
 "approved": true or false,             # without a single measured mistake
 "why": "one or two plain sentences",
 "faults": [{{"line": "name of the line on the sheet", "bar": 9, "what": "plain words", "weight": "{weights}"}}],   # bar null when it is not one bar; [] if none
 "way_out": {{"state": "chosen" or "open", "bar": 57, "voice": "on" or "off", "why": "plain words"}},   # the bar of this file the next song takes over at; bar and voice null while it is open
 "repair": "one name from the list, or none",       # with "approved": true only an order about the way out: it leaves the file as it is
 "bars": [[first, last]],               # with lay_bars: the runs of bars of this file, both included, most needed first; with new_phase: [[bar, bar]], the bar it begins at; else []
 "sixteenths": null,                    # with count_shift: how many sixteenths later the count begins, minus is earlier, from -{most} to {most}; else null
 "repair_why": "what it should mend, or why none can",
 "needs": [{{"kind": "one of: {needs}", "what": "what you lack, in plain words, without any title or word of the song", "blocks": true or false}}]}}
"blocks" in needs: without it you cannot judge or repair this song. [] if you lack nothing."""


HEARD = """HEARD (by a listening model, not by you)
{text}
How much that weighs: the model is a weak witness. Tested on 28 December 2026 it named 3 of 8 planted faults, and it found faults in 4 of 4 clean clips. A lead marked CONFIRMED was measured again and stands. \
One that is not confirmed is only a lead: order a repair for it or look there again (compare, hits, hear) if other lines point the same way, else let it go; it holds no song back. That it heard nothing clears no \
fault of the sheet."""
OF_BEAT_ONE = ("song_beat_one", "beat_one", "lines_on_beat", "count_place", "switch_on_bar", "grid_offset")
LOOKS = """LOOKS (measurements you ordered, or that were made for you because beat 1 is open)
{text}
You stand in for the owner's own ears and hands: do not report a doubt while a look could settle it. Order looks until you can say one of three things of an open beat 1: "right", with at least two witnesses of \
different kinds that take our beat 1 for the 1; "wrong", with the same for another beat, and the order count_shift that puts the count there; or "open", when all looks are used, and say what each one left open. \
Only "open" holds the song. A witness that says nothing is no witness. Your word takes a doubt off, never a fault."""
WAY_OUT = "mix points"                 # the heading of the sheet's lines about a later mix


@dataclass(frozen=True)
class Answer:
    ready: bool
    approved: bool
    why: str
    faults: tuple[dict, ...]
    repair: str | None
    repair_why: str
    needs: tuple[dict, ...]
    bars: tuple[tuple[int, int], ...] = ()
    sixteenths: int | None = None
    heard: tuple[int, ...] = ()              # the leads he leans on
    looks: tuple[tuple[str, tuple[int, int] | None], ...] = ()
    beat_one: dict | None = None             # his checked word (``looks.judged``)
    way_out: dict | None = None             # {"state", "bar", "voice", "why"}


@cache
def brief(intro_only: bool = False) -> str:
    """The same bytes for every song and every turn of a run: the client reads them from its cache then, at a tenth of the price."""
    entries = [e for e in knowledge.pool() if STAGES & set(e.stages) and not (intro_only and e.id.split(".")[0] in OF_A_MIX)]
    return "\n\n".join((RULES, *([INTRO_ONLY] if intro_only else []), knowledge.mentality(), "WHAT THE PROFESSION AND YOUR EMPLOYER KNOW, on intros, analysis and finishing\n\n"
                        + knowledge.review_brief(entries)))


def beat_one_open(sheet: sheets.Sheet, word: dict | None = None) -> list[str]:
    """What is not settled about beat 1; empty when the evidence settles it. The start check may stay "not measured": a song may leave its 1 empty."""
    if word and word["state"] == "right" and not any(x.state == sheets.FAULT for x in sheet.lines if x.name in OF_BEAT_ONE):       # his looks took the doubt off
        return []
    by, found = {x.name: x for x in sheet.lines}, []
    if "song_beat_one" not in by or by["song_beat_one"].state != sheets.OK:
        found.append("beat 1 is not settled (song_beat_one)")
    if not any(n in by and by[n].state == sheets.OK for n in ("beat_one", "lines_on_beat")):
        found.append("a count half a beat off is not ruled out (beat_one, lines_on_beat)")
    return found


def of_the_file(sheet: sheets.Sheet) -> list[sheets.Line]:
    """The lines about what the owner gets. Where a later mix may leave the song changes nothing in it."""
    return [x for x in sheet.lines if x.heading != WAY_OUT]


def way_out_open(sheet: sheets.Sheet) -> list[str]:
    """What the sheet leaves open about the way out."""
    return [f"{x.name}: {x.says}" for x in sheet.lines if x.heading == WAY_OUT and x.state not in (sheets.OK, sheets.NOTE)]


def _way_out(told, sheet: sheets.Sheet) -> dict:
    if not isinstance(told, dict) or told.get("state") not in ("chosen", "open"):
        raise ValueError('"way_out" has a state: chosen or open')
    why = _text(told.get("why"), "why the way out is so")
    if told["state"] == "open":
        return {"state": "open", "bar": None, "voice": None, "why": why}
    bar = told.get("bar")
    if type(bar) is not int or not sheets.INTRO_BARS + 1 < bar <= sheet.bars + 1:
        raise ValueError(f"the way out is a bar from {sheets.INTRO_BARS + 2} to {sheet.bars + 1}, where the next song takes over")
    if told.get("voice") not in ("on", "off"):
        raise ValueError('the voice at the way out is "on" or "off"')
    return {"state": "chosen", "bar": bar, "voice": told["voice"], "why": why}


def untimed(sheet: sheets.Sheet) -> bool:
    """Neither drums nor notes could say that the song keeps its place: then few faults prove nothing."""
    by = {x.name: x.state for x in sheet.lines}
    return by.get("song_drift") == sheets.MISSING and by.get("notes_timing", sheets.MISSING) == sheets.MISSING


def against_approval(sheet: sheets.Sheet, word: dict | None = None) -> list[str]:
    """What the sheet itself puts in the way of "approved", whatever he thinks of it: a failed check, a beat 1 or an entry that is not settled."""
    by = {x.name: x for x in sheet.lines}
    found = [f"{x.name} is a fault" for x in of_the_file(sheet) if x.state == sheets.FAULT] + beat_one_open(sheet, word)
    if not any(n in by and by[n].state == sheets.OK for n in ("switch_timing", "grid_switch")):
        found.append("the timing of the entry was not read (switch_timing, grid_switch)")
    if untimed(sheet):
        found.append("nothing could time the song itself (song_drift, notes_timing): that it has few faults proves nothing")
    if "grid_known" in by:
        found.append("the grid is not known (grid_known): what nothing read is never a pass")
    return found


def question(sheet: sheets.Sheet, offers: dict[str, str], before: list[str] = (), made: list[looks.Look] = (), last: bool = True, said: dict | None = None) -> str:
    """``said``: his last answer about this very sheet: the lines that pass are then only named, he has read them. ``offers``: name -> what the repair does. ``before``: one line for each round before this one."""
    parts = [sheets.as_text(sheet, short=said is not None), "WHAT THE ENGINE CAN DO ON THIS SONG NOW\n" + ("\n".join(f"- {k}: {v}" for k, v in offers.items())
                                                                                  or "- nothing more: no repair is left")]
    stands = against_approval(sheet)
    parts.append("AGAINST \"APPROVED\"\n" + ("\n".join(f"- {x}" for x in stands) or "- nothing on the sheet: it is your judgement"))
    left = way_out_open(sheet)
    parts.append("OPEN ABOUT THE WAY OUT (does not stand against the file)\n" + ("\n".join(f"- {x}" for x in left) or "- nothing on the sheet"))
    parts.append(HEARD.format(text=sheet.heard.text() if sheet.heard else "NOT HEARD: nobody has listened to this file."))
    if made:
        parts.append(LOOKS.format(text=looks.told(made)))
    if said is not None:
        parts.append("YOUR LAST ANSWER ABOUT THIS SHEET, before the newest looks\n" + json.dumps({k: said[k] for k in ("why", "faults", "needs") if said.get(k)}, ensure_ascii=False))
    parts.append("MORE LOOKS\n" + ("- none: this is your last word on this file" if last else f"- up to {looks.MOST_A_TURN} now, as \"looks\""))
    if before:
        parts.append("WHAT WAS DONE BEFORE\n" + "\n".join(f"- {b}" for b in before))
    parts.append("KINDS OF NEEDS\n" + "\n".join(f"- {k}: {v}" for k, v in NEEDS.items()))
    return "\n\n".join((*parts, FORM.format(most_looks=looks.MOST_A_TURN, look_kinds="; ".join(f"{k}: {v}" for k, v in looks.KINDS.items()), most=song_repair.MOST_SHIFT, weights=" | ".join(WEIGHTS), needs=", ".join(NEEDS))))


def _text(value, what: str, least: int = 1) -> str:
    if not isinstance(value, str) or len(value.strip()) < least:
        raise ValueError(f"{what} is missing")
    return value.strip()[:1200]


def _bars(told, sheet: sheets.Sheet, order: str) -> tuple[tuple[int, int], ...]:
    first = sheets.INTRO_BARS + 1
    runs = told if isinstance(told, list) else []
    if not 1 <= len(runs) <= lay_bars.MOST_RUNS or any(not isinstance(r, list) or len(r) != 2 or any(type(b) is not int for b in r) or not first <= r[0] <= r[1] <= sheet.bars for r in runs):
        raise ValueError(f'"bars" names 1 to {lay_bars.MOST_RUNS} runs as [first, last], from bar {first} (the intro is made anew by other repairs) to {sheet.bars}')
    if order == new_phase.ORDER and (len(runs) != 1 or runs[0][0] != runs[0][1]):
        raise ValueError('with new_phase "bars" names one bar, as [[bar, bar]]: where the new phase begins')
    ordered = sorted(runs)
    if any(a[1] >= b[0] for a, b in zip(ordered, ordered[1:])):
        raise ValueError("the runs of bars overlap")
    return tuple((r[0], r[1]) for r in runs)


def _heard(answer: dict, sheet: sheets.Sheet) -> tuple[int, ...]:
    """The leads he leans on. He may claim nothing beside what stands under HEARD."""
    leads = {x.number for x in sheet.heard.leads} if sheet.heard and sheet.heard.heard else set()
    said = answer.get("heard")
    if said is not False and not (isinstance(said, list) and said and all(type(n) is int and n in leads for n in said)):
        raise ValueError('"heard" is false, or a list of numbers that stand under HEARD: you have heard nothing else of this file')
    return tuple(said or ())


def checked(answer: dict, sheet: sheets.Sheet, offers, made: list[looks.Look] = (), last: bool = True) -> Answer:
    """``made``: the looks he has; ``last``: he gets no more of them."""
    leans = _heard(answer, sheet)
    if not isinstance(answer.get("ready_to_mix"), bool):
        raise ValueError('"ready_to_mix" is true or false')
    names, faults, needs = {x.name for x in sheet.lines}, [], []
    for f in answer.get("faults") if isinstance(answer.get("faults"), list) else [None]:
        if not isinstance(f, dict) or f.get("line") not in names or f.get("weight") not in WEIGHTS:
            raise ValueError(f"every fault names a line of the sheet and a weight ({', '.join(WEIGHTS)})")
        bar = f.get("bar")
        if bar is not None and (type(bar) is not int or not 1 <= bar <= max(sheet.bars, 1)):
            raise ValueError(f"a bar is a whole number from 1 to {sheet.bars}, or null")
        faults.append({"line": f["line"], "bar": bar, "what": _text(f.get("what"), "what is wrong"), "weight": f["weight"]})
    for n in answer.get("needs") if isinstance(answer.get("needs"), list) else [None]:
        if not isinstance(n, dict) or n.get("kind") not in NEEDS or not isinstance(n.get("blocks"), bool):
            raise ValueError(f"every need has a kind ({', '.join(NEEDS)}) and says whether it blocks")
        needs.append({"kind": n["kind"], "what": _text(n.get("what"), "what he needs"), "blocks": n["blocks"]})
    repair = answer.get("repair")
    if repair not in (*offers, "none"):
        raise ValueError(f"repair is one of: {', '.join((*offers, 'none'))}")
    bars = _bars(answer.get("bars"), sheet, repair) if repair in (lay_bars.ORDER, new_phase.ORDER) else ()
    sixteenths = answer.get("sixteenths") if repair == song_repair.SHIFT else None
    if repair == song_repair.SHIFT and (type(sixteenths) is not int or not 1 <= abs(sixteenths) <= song_repair.MOST_SHIFT):
        raise ValueError(f'with count_shift "sixteenths" is a whole number from -{song_repair.MOST_SHIFT} to {song_repair.MOST_SHIFT}, not 0')
    wanted, word = looks.asked(answer.get("looks"), sheet.bars), None
    if wanted and last:
        raise ValueError('no more looks can be made: "looks" is [], and what is still open is said so')
    if not wanted:                                       # while he still looks, his word is not final
        word = looks.judged(answer.get("beat_one"), list(made))
        if word and word["state"] == "wrong":
            later = sixteenths if repair == song_repair.SHIFT else round(4 * song_repair.COUNT[repair]) if repair in song_repair.COUNT else None
            if any(k in offers for k in (song_repair.SHIFT, *song_repair.COUNT)) and later not in looks.order_for(word["beat"]):
                raise ValueError(f"beat 1 is wrong: the order is count_shift by {' or '.join(map(str, looks.order_for(word['beat'])))} sixteenths")
    ready, approved = answer["ready_to_mix"], answer.get("approved")
    if not isinstance(approved, bool):
        raise ValueError('"approved" is true or false')
    plan = {x.name for x in sheet.lines if x.heading == WAY_OUT}
    if ready and any(f["weight"] == "blocks" and f["line"] not in plan for f in faults):
        raise ValueError("a song that is ready has no fault that blocks")
    if approved and (not ready or repair != "none" and repair not in song_repair.LEAVE):
        raise ValueError("an approved song is ready and needs no repair but one of the way out")
    if approved and not wanted and (stands := against_approval(sheet, word)):
        raise ValueError("not to be approved: " + "; ".join(stands))
    return Answer(ready, approved, _text(answer.get("why"), "why"), tuple(faults), None if repair == "none" else repair,
                  _text(answer.get("repair_why"), "repair_why") if repair != "none" or not approved else "", tuple(needs), bars, sixteenths, leans, wanted, word, _way_out(answer.get("way_out"), sheet))


# --------------------------------------------------------------------------- the ways to him
def by_files(folder: str | Path) -> Ask:
    """Question and answer files in ``folder``; raises ``written.Waiting`` until the answer is there."""
    def ask(label: str, before: str, asked: str, check: Callable[[dict], dict]) -> dict:
        (Path(folder)).mkdir(parents=True, exist_ok=True)
        (Path(folder) / "brief.txt").write_text(before, encoding="utf-8")
        return written.ask(folder, label, "First read brief.txt in this folder: who you are and what you know.\n\n" + asked, check)
    return ask


def by_model(door: Callable[[str, str], str], tries: int = 2) -> Ask:
    """``door(brief, question) -> text``, with ``door.spent``. An answer in the wrong form is asked for once more, with the reason."""
    def ask(label: str, before: str, asked: str, check: Callable[[dict], dict]) -> dict:
        why = ""
        for _ in range(tries):
            said = door(before, asked + (f"\n\nYOUR LAST ANSWER WAS NOT TAKEN: {why}" if why else ""))
            found = re.search(r"\{.*\}", said, re.S)
            try:
                return check(json.loads(found.group(0) if found else ""))
            except ValueError as exc:
                why = str(exc)[:300]
        raise RuntimeError(f"no usable answer from the DJ: {why}")
    return ask


def from_environment() -> tuple[Ask | None, Callable[[], float]]:
    """``(ask, dollars spent so far)`` by the one door of all his written calls (``structure.dj_doors``: ``DJAI_DJ_VIA``, the model in ``DJAI_DJ_MODEL``).
    ``ask`` is None where no model is named or its way is shut: the song then goes by the measurements, and its record says so."""
    model = os.environ.get(MODEL, "").strip()
    way = dj_doors.door(model) if model else None
    if way is None:
        log.warning("the DJ cannot be asked: %s", f"{MODEL} is not set" if not model else "his way is shut")
        return None, lambda: 0.0
    return by_model(way), lambda: sum(call["usd"] for call in way.spent)
