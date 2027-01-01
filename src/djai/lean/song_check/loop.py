"""One song: check it, have it repaired, check it again, until the DJ approves it or nothing helps (DJAI-658, 660, 662).

``check_song`` builds nothing itself: ``engine.build(actions)`` makes the file with these repairs in turn and gives its report, ``engine.own_opening(actions)``
the song at one tempo with its own first bars in place of an intro, ``engine.offers(report)`` what can still be done.

* A repair that makes more lines fail than before is not kept: he is told, and the better file stays.
* At most ``ROUNDS`` questions, and none once ``cap_usd`` is reached. Then, or when nothing is left that helps, the song keeps its own opening.
* What blocks the song but does not lie in its made intro (the way out, the key, where beat 1 is) is not cured by dropping the intro: the file stays, ``outcome``
  is ``open points`` and ``open`` names the lines, so that the mix can take a change that does not lean on them.
* ``outcome``: ``approved`` (usable and without a measured mistake: for the owner), ``usable`` (the mix may play it),
  ``usable, beat 1 open`` (nothing else is wrong, but where its 1 is was not settled: it is held, not finished), ``open points``, ``own opening`` (it goes into the mix without a made intro) or ``no usable sound``. The last is for a
  file that cannot be read or is silent or broken: the one reason to leave a song out.
* ``hear``: a listener hears every file the DJ is asked about before he is asked. ``record["heard"]`` says what was heard of the file it ends with.
* ``eyes``: he may order looks (``looks``) before he answers, up to ``looks.MOST_TURNS`` times for a file; with beat 1 open two of them are made for him. His word on beat 1 is checked against them.
* When the DJ cannot be reached or gives no usable answer, the song goes the same way, by the measurements alone, and the record says that he did
  not judge it. No order waits for anybody.

``written.Waiting`` passes through: a run by hand stops at the question and is started again with the answer.

Limits: a repair is one whole new build. The DJ has not heard any of it.
"""
from __future__ import annotations

import hashlib
import json
import logging
from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path
from typing import Protocol

from .. import song_repair
from . import dj, hearing, looks, sheet as sheets

log = logging.getLogger("djai.lean.song_check")
ROUNDS, CAP_USD = 3, 0.50
OWN_OPENING = "own_opening"
HELD = "usable, beat 1 open"
APPROVED, READY, OPEN, OWN, BROKEN = "approved", "usable", "open points", "own opening", "no usable sound"
OF_THE_INTRO = frozenset({"intro", "leftover voice", "loop joins", "level", "bass"})      # headings an own opening can cure
AGAIN = {"lay_bars", "new_phase", "less_beat_after"}                # may be asked for again with other bars
NOT_CURED = frozenset({"beat_one"})                                                      # the song's own first bars are counted the same way


class Engine(Protocol):
    def build(self, actions: list[str]) -> dict: ...
    def own_opening(self, actions: list[str]) -> dict: ...
    def action(self, said: dict, report: dict) -> str: ...
    def offers(self, report: dict, actions: list[str]) -> dict[str, str]: ...


Measure = Callable[[dict], sheets.Sheet]
Hear = Callable[[dict, sheets.Sheet, tuple[tuple[int, int], ...]], hearing.Hearing]


def _path(report: dict) -> str:
    return str((report.get("output") or {}).get("path"))


def _digest(path: str | None) -> str | None:
    """sha256 (hex) of the very file the verdict is about."""
    if not path or not Path(path).is_file():
        return None
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def verdict(outcome: str, by: str, file: str | None, sheet: sheets.Sheet, way_out: dict | None = None, word: dict | None = None) -> dict:
    """For whoever hands the file on: ``decision`` (the outcome), ``counts``: True only for his own "approved" of this file, ``mp3_sha256``, ``beat_one``: "settled" or
    "not settled" by the evidence of the sheet or by the DJ's looks (``looks.judged``), and ``way_out``: his plan for a later mix (``state`` chosen or open, ``bar`` of the file, ``voice``, ``why``), which says nothing of the file."""
    digest = _digest(file)
    return {"decision": outcome, "by": by, "counts": outcome == APPROVED and by == "DJ" and digest is not None, "mp3_sha256": digest,
            "beat_one": "not settled" if dj.beat_one_open(sheet, word) else "settled",
            "way_out": way_out or {"state": "open", "bar": None, "voice": None, "why": "the DJ did not decide it"}}


def _weight(sheet: sheets.Sheet) -> tuple[int, int]:
    return len(sheet.faults()), len(sheet.open())


def _broken(sheet: sheets.Sheet) -> bool:
    return any(x.name in ("audio", "file") and x.state != sheets.OK for x in sheet.lines)


def _in_the_intro(sheet: sheets.Sheet, names: list[str]) -> bool:
    return any(x.name in names and x.heading in OF_THE_INTRO and x.name not in NOT_CURED for x in sheet.lines)


def _note(sheet: sheets.Sheet) -> dict:
    return {"faults": [x.name for x in sheet.faults()], "open": [x.name for x in sheet.open()], "lines": [asdict(x) for x in sheet.lines], **({"heard": sheet.heard.as_dict()} if sheet.heard else {})}


def check_song(song: str, engine: Engine, ask: dj.Ask | None, measure: Measure, *, rounds: int = ROUNDS, cap_usd: float = CAP_USD,
               spent: Callable[[], float] = lambda: 0.0, hear: Hear | None = None, eyes: looks.Eyes | None = None) -> dict:
    """The record of one song: ``{song, outcome, by, why, file, rounds: [{actions, sheet, answer}], usd, verdict}``."""
    actions: list[str] = []
    report = engine.build(actions)
    record: dict = {"song": song, "outcome": None, "by": None, "why": "", "file": None, "open": [], "rounds": [], "usd": 0.0, "listen_usd": 0.0}

    def seen_and_heard(report: dict) -> sheets.Sheet:
        """The sheet of a file the DJ will be asked about: a listener hears it first (DJAI-676)."""
        found = measure(report)
        if hear is None or ask is None or _broken(found):
            return found
        return listened(report, found, hear(report, found, ()))

    def listened(report: dict, found: sheets.Sheet, now: hearing.Hearing) -> sheets.Sheet:
        record["listen_usd"] = round(record["listen_usd"] + now.usd, 5)
        return hearing.onto(found, hearing.together(found.heard, now))
    best = seen_and_heard(report)
    best_report, best_actions = report, []
    told: list[str] = []
    refused: set[str] = set()                               # repairs that made it worse: not offered again
    started = spent()
    usable: tuple[str, dict, sheets.Sheet] | None = None                  # the last file he called usable, and why

    plan: dict | None = None                                               # his last word on the way out
    made: list[looks.Look] = []                                             # what he looked at, of the present file
    words: dict[str, dict] = {}                                             # file -> his checked word on its beat 1

    def close(outcome: str, by: str, why: str, of: dict, seen: sheets.Sheet) -> dict:
        file = (of.get("output") or {}).get("path")
        word = record["beat_one"] = words.get(_path(of))
        if outcome in (READY, OWN) and (beat := dj.beat_one_open(seen, word)):
            outcome, record["open"] = HELD if outcome == READY else outcome, [*record["open"], *beat]
        record["heard"] = seen.heard.as_dict() if seen.heard else {"heard": False, "why": "nobody was asked to listen to this file"}
        record.update(outcome=outcome, by=by, why=why, file=file, usd=round(spent() - started, 4), verdict=verdict(outcome, by, file, seen, plan if by == "DJ" else None, word))
        return record

    def own(by: str, why: str) -> dict:
        kept = engine.own_opening(best_actions)
        seen = measure(kept)
        record["rounds"].append({"actions": ["own_opening"], "sheet": _note(seen), "answer": None})
        if _broken(seen):
            return close(BROKEN, "measurement", "the song has no sound that can be used: " + "; ".join(x.says for x in seen.lines if x.name in ("audio", "file")), kept, seen)
        return close(OWN, by, why, kept, seen)

    def alone(why: str) -> dict:
        """The way without the DJ: the measurements decide, and the record says so."""
        if usable:
            return close(READY, "DJ", f"{usable[0]} ({why})", *usable[1:])
        faults = [x.name for x in best.faults()]
        if _in_the_intro(best, faults):
            return own("measurement", why)
        if faults:
            record["open"] = faults
            return close(OPEN, "measurement", why, best_report, best)
        if dj.untimed(best):
            record["open"] = ["notes_timing"]
            return close(OPEN, "measurement", f"{why}; neither its drums nor its notes could time the song, so it does not count as clean", best_report, best)
        return close(READY, "measurement", f"{why}; nothing measured is over its limit", best_report, best)

    if _broken(best):
        return own("measurement", "no file with an intro could be made")
    for number in range(1, rounds + 1):
        offers = {k: v for k, v in engine.offers(best_report, best_actions).items() if k not in refused and not (best.intro_only and k in song_repair.LEAVE)}
        entry: dict = {"actions": list(best_actions), "sheet": _note(best), "answer": None}
        record["rounds"].append(entry)
        if ask is None:
            return alone("the DJ was not asked")
        if spent() - started >= cap_usd:
            return alone(f"the cost cap of ${cap_usd:g} for one song is reached")
        before: dict | None = None
        for turn in range(looks.MOST_TURNS + 1):              # he looks until he can say, within the turns and the money
            last = eyes is None or turn == looks.MOST_TURNS or spent() - started >= cap_usd
            if eyes is not None and turn == 0 and not made and dj.beat_one_open(best):
                made += [eyes.make(n, kind, None, best_report, best, best_actions) for n, kind in enumerate(("fold", "returns"), 1)]
            try:
                said = ask(song, dj.brief(best.intro_only), dj.question(best, offers, told, made, last, before), lambda a: asdict(dj.checked(a, best, offers, made, last)))
            except Exception as exc:  # noqa: BLE001 - no answer must not stop an order; ``written.Stop`` is no Exception and passes
                log.warning("song %s: the DJ gave no answer (%s)", song, type(exc).__name__)
                entry["no_answer"] = type(exc).__name__
                return alone("the DJ gave no usable answer")
            if not said["looks"]:
                break
            before = said
            for kind, bars in said["looks"]:
                if kind == "hear" and hear is not None:       # what is heard belongs to the sheet too: a confirmed lead is a fault
                    now = hear(best_report, best, (bars,))
                    best = listened(best_report, best, now)
                    made.append(looks.Look(f"L{len(made) + 1}", kind, bars, now.text()))
                else:
                    made.append(eyes.make(len(made) + 1, kind, bars, best_report, best, best_actions))
        entry.update(sheet=_note(best), looks=[x.as_dict() for x in made])
        if said["beat_one"]:
            words[_path(best_report)] = said["beat_one"]
        entry["answer"] = said
        plan = said.get("way_out")
        if said["approved"] and said["repair"]:                 # the file is finished; only where a later mix leaves it is ordered otherwise
            moved = engine.build([*best_actions, engine.action(said, best_report)])
            now, was = (_digest((r.get("output") or {}).get("path")) for r in (moved, best_report))
            if now is not None and now == was:
                words.setdefault(_path(moved), words.get(_path(best_report)))
                best_report, best = moved, hearing.onto(measure(moved), best.heard) if best.heard else measure(moved)
            else:
                plan = {**(plan or {}), "state": "open", "why": f"{(plan or {}).get('why', '')} ({said['repair']} was ordered and would have changed the file, so it was left)"}
        if said["approved"]:
            return close(APPROVED, "DJ", said["why"], best_report, best)
        if said["ready"]:                                  # the mix has its file; a repair may still bring it to "approved"
            usable = (said["why"], best_report, best)
        if said["ready"] and said["repair"] in (None, OWN_OPENING):
            return close(READY, "DJ", said["why"], best_report, best)
        blocking = [f["line"] for f in said["faults"] if f["weight"] == "blocks"]
        if said["repair"] is None and blocking and not usable and not _in_the_intro(best, blocking):
            record["open"] = blocking
            return close(OPEN, "DJ", said["why"], best_report, best)
        if said["repair"] in (None, OWN_OPENING):
            return close(READY, "DJ", *usable) if usable else own("DJ", said["repair_why"] or said["why"])
        if number == rounds:
            break
        action = engine.action(said, best_report)
        actions = [*best_actions, action]
        report = engine.build(actions)
        sheet = seen_and_heard(report)
        if _broken(sheet) or _weight(sheet) > _weight(best):
            refused.update({said["repair"]} - AGAIN)
            told.append(f"round {number}: you asked for {said['repair']}. The new file is worse ({len(sheet.faults())} faults: "
                        f"{', '.join(x.name for x in sheet.faults()) or 'no file'}), so the one before stays")
        else:
            told.append(f"round {number}: you asked for {said['repair']}, " + (report.get("told") or "it was done") + "; this sheet is the new file's")
            best, best_report, best_actions, made = sheet, report, actions, []
    if usable:
        return close(READY, "DJ", *usable)
    return own("DJ", f"not ready after {rounds} rounds")


def write(record: dict, folder: str | Path) -> Path:
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{record['song']}_checked.json"
    path.write_text(json.dumps(record, indent=1, ensure_ascii=False, default=float), encoding="utf-8")
    return path
