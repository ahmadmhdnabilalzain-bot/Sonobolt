"""The DJ: writes a whole mix for the booth, hears what the checks found, and writes it again until he signs it (DJAI-556, 573).

He gets, at every turn: how a senior DJ thinks, **every** entry and worked example of the knowledge pool (no look-up decides
for him what he may read), the booth's manual, and all songs with their facts, sections, words, scratch sounds and cue points.
He answers with the score, his decisions and the pool entries each rests on, and what he misses in the booth.

Before he writes the mix, and between two versions of it, he may rehearse (DJAI-574): he sends a join, or the same join
written two to four ways, and gets back what a DJ gets from his headphones, measured (``rehearse``).

``make(task, songs_dir, out, ask)`` runs the turns: his score is played and checked (``run.run``), the findings go back to
him with his own score. It ends when every check passed and he says he is content, or after ``rounds`` turns. ``dj.json``
in ``out`` keeps every turn: the decisions, entries that do not exist, his wishes, the booth's status.

``ask(system, question)`` is the model behind him. ``closed_book`` is ours: no tool, no file, no web (DJAI-543), and it
refuses an answer another model gave (DJAI-542).

Limits: that a decision names an entry shows that the entry exists, not that it was followed. The checks measure; that a mix
is good is said by whoever hears it. A made-up songs folder is all this was tested with; no mix has come from it yet.
"""
from __future__ import annotations

import json
import re
import subprocess
import tempfile
from collections.abc import Callable
from pathlib import Path

from .. import knowledge, scratch
from .marks import grid_marks
from . import heard, library, mode, preflight, rehearse, run as booth_run, score as booth_score, sections, sheet, song as deck_song, sounds, soundshot, turntable, wordfinder, workshop

Ask = Callable[[str, str], str]
ROUNDS = 6
REHEARSALS, JOINS_AT_ONCE, REHEARSED_BARS = 10, 8, 32      # turns he may only rehearse, joins in one of them, bars of one join
TIMEOUT_S = 1800
COMPETITION = ("This mix is a competition entry (DJAI-556, 557). A \"House limit\" or \"Closed\" on a piece of craft was written for customers' mixes and "
               "does not bind you here. What the owner himself accepted or rejected (basis: owner) still tells you his taste.")
ANSWER = """Answer with one JSON object and nothing else. To rehearse before you decide (up to 10 times, up to 8 joins each time, a join of at most 32 bars):
{"rehearse": [{"from": 9, "to": 17,   # the mix bars to try, "to" not included
               "ways": {"plain": {...}, "echo out": {...}}}]}   # 1 to 4 whole little scores, each with a name of yours
Trying the next song against the one that plays is how a DJ works: use it for order and for joins. To hand in the mix:
{"score": {...},                      # the whole score, as the booth's manual says
 "decisions": [{"what": "...", "because": "...", "entries": ["topic.name"]}],   # the choices that make this mix; [] in "entries" where the pool has nothing
 "preflight": [{"into": "b", ...}],   # one for every play that brings another song in, see THE PRE-FLIGHT
 "needs": ["..."],                    # what you miss in the booth or in the facts you were given; [] if nothing
 "content": false}                    # true only when you would hand this mix in as it is"""


NOT_READ = "\n\nYOUR LAST ANSWER COULD NOT BE READ: "


class NoAnswer(RuntimeError):
    """The model gave nothing that can be played."""


def whole_pool(competition: bool = False) -> str:
    """Every entry and every worked example, as text, what is expected of him first. In a competition entry the note about
    customers' first mixes is left out."""
    expected = [e for e in knowledge.pool() if e.topic == "expected"]
    advice = knowledge.brief([e for e in knowledge.pool() if e.topic != "expected"])
    if competition:
        advice = COMPETITION + "\n\n" + advice.removeprefix(knowledge.FIRST_MIXES).lstrip()
    examples = "\n\n".join(knowledge.lessons(knowledge.all_examples(step)) for step in knowledge.STEPS)
    return "\n\n".join(("WHAT IS EXPECTED OF YOU, read this first", knowledge.brief(expected), "WHAT THE PROFESSION KNOWS", advice,
                        "WORKED EXAMPLES", examples))


def scratches() -> str:
    """Every scratch the turntable plays by name, with its length: the names are in his hands, so he is told them."""
    length = lambda parts: sum(scratch.TECHNIQUES[p.technique].steps * p.scale * p.repeats for p in parts) / 4  # noqa: E731
    return ("SCRATCHES BY NAME, written as \"spec\": {\"pattern\": name, \"beats\": n}\n"
            "techniques (beats of one cycle; on its own, or to fill all but the last beat, which is then released): "
            + ", ".join(f"{n} ({t.steps / 4:g})" for n, t in scratch.TECHNIQUES.items())
            + "\nphrases (beats, fixed): " + ", ".join(f"{n} ({length(p):g})" for n, p in scratch.PHRASES.items()))


def system(competition: bool = False) -> str:
    """What he has before him at every turn, whatever the songs."""
    return "\n\n".join((knowledge.mentality(), whole_pool(competition), knowledge.ways(), "THE BOOTH\n\n" + booth_score.manual(),
                        "THE TURNTABLE (the \"spec\" of a scratch)\n\n" + turntable.__doc__.strip(), scratches(),
                        workshop.manual(), preflight.MANUAL, *filter(None, [soundshot.manual()]), ANSWER))


def _measured(folder: Path) -> dict:
    """The song's sheet; measured and kept now when an older or interrupted preparation left none."""
    file = folder / "sheet.json"
    if not file.is_file():
        new = file.with_suffix(".new")
        new.write_text(json.dumps(sheet.measure(deck_song.load(folder))), encoding="utf-8")
        new.replace(file)
    return json.loads(file.read_text(encoding="utf-8"))


def songs_text(songs_dir: str | Path) -> str:
    """All songs, first as a list, then each with its sheet, sections, words, scratch sounds and cue points."""
    songs_dir = Path(songs_dir)
    for folder in (p.parent for p in songs_dir.glob("*/song.json")):       # before the list, which reads the sheets too
        _measured(folder)
    listed = library.rows(songs_dir)
    if not listed:
        raise ValueError(f"no song folder in {songs_dir}")
    out = [library.text(listed)]
    for no in (r["no"] for r in listed):
        folder = songs_dir / no
        record, measured = json.loads((folder / "song.json").read_text(encoding="utf-8")), _measured(folder)
        sure = f"grid confidence {record.get('confidence')}" if record.get("confidence") else ""
        out.append(sheet.text(measured, sections.listed(folder) or record.get("sections") or [], about=sure,
                              off_wheel=mode.said(deck_song.load(folder).mode)))
        out += [mark] if (mark := grid_marks(folder)) else []
        out += [words] if (words := sections.text(folder)) else []
        out.append(heard.text(folder))
        out.append(sounds.text(folder))
    out += [shared] if (shared := wordfinder.text(songs_dir)) else []
    return "\n\n".join(out)


def tried(wishes: list, songs_dir: Path, cache: Path) -> str:
    """What his rehearsals gave, as text. One that cannot be played is said so in its place and does not stop the others."""
    out = []
    for k, wish in enumerate(wishes[:JOINS_AT_ONCE], 1):
        try:
            a, b, ways = int(wish["from"]), int(wish["to"]), dict(wish["ways"])
            if not 1 <= b - a <= REHEARSED_BARS:
                raise ValueError(f"a rehearsal is 1 to {REHEARSED_BARS} bars long")
            got = (rehearse.rehearse(next(iter(ways.values())), songs_dir, a, b, cache=cache, repair=True) if len(ways) == 1
                   else rehearse.compare(ways, songs_dir, a, b, cache=cache))
            out.append(f"REHEARSAL {k} ({', '.join(map(str, ways))})\n{got['text']}")
        except (KeyError, TypeError, ValueError, AttributeError, StopIteration, IndexError) as exc:
            out.append(f"REHEARSAL {k} could not be played: {type(exc).__name__}: {exc}")
    if len(wishes) > JOINS_AT_ONCE:
        out.append(f"Only the first {JOINS_AT_ONCE} were played.")
    return "\n\n".join(out)


REPAIRED_AT_ONCE, AROUND = 2, (1, 3)          # failed places of one mix that are tried other ways, and the bars around each


def repairs(score: dict, songs_dir: Path, receipt: dict, cache: Path) -> str:
    """For the checks that failed at a bar of the whole mix: what the booth found by trying those bars other ways."""
    failed = sorted({c["bar"] for c in receipt.get("measured", [])
                     if c.get("bar") and c["judged"] and not c["passed"] and not c["advisory"]})
    out, done = [], 0
    for bar in failed:
        first, to = max(int(bar) - AROUND[0], 1), min(int(bar) + AROUND[1], int(score["bars"]) + 1)
        if first < done or to <= first or len(out) >= REPAIRED_AT_ONCE:
            continue
        done = to
        fix = rehearse.rehearse(score, songs_dir, first, to, cache=cache, repair=True).get("repair")
        if fix and fix["changes"]:
            out.append(f"- bars {first} to {to - 1} (tried {fix['tried']} ways): " + "; ".join(fix["changes"])
                       + (". Still wrong after it: " + "; ".join(fix["left"]) if fix["left"] else ". Nothing is wrong there then."))
    return "\n".join(["REPAIRS THE BOOTH FOUND (measured, not heard; yours to take or leave):", *out]) if out else ""


def read(answer: str) -> dict:
    """His answer as ``{score, decisions, needs, content, unknown}``, ``unknown`` being entries he names that the pool does not
    hold; or as ``{rehearse}`` when he only wants to try something."""
    found = re.search(r"\{.*\}", answer, re.S)
    try:
        said = json.loads(found.group(0)) if found else None
    except ValueError as exc:
        raise NoAnswer(f"the answer is not JSON: {exc}") from exc
    if isinstance(said, dict) and isinstance(said.get("rehearse"), list) and said["rehearse"]:
        return {"rehearse": said["rehearse"]}
    if isinstance(said, dict) and isinstance(said.get("make"), list) and said["make"]:
        return {"make": said["make"]}
    if not isinstance(said, dict) or not isinstance(said.get("score"), dict):
        raise NoAnswer("the answer holds no score")
    decisions = [d for d in said.get("decisions") or [] if isinstance(d, dict)]
    named = [i for d in decisions for i in d.get("entries") or []]
    return {"score": said["score"], "decisions": decisions, "needs": [str(x) for x in said.get("needs") or []],
            "content": said.get("content") is True, "preflight": said.get("preflight"), "unknown": knowledge.entries(named, limit=len(named))[1]}


def _next(task: str, songs: str, turn: dict, found: str) -> str:
    lines = [f"YOUR TASK\n{task}", songs, "YOUR LAST SCORE\n" + json.dumps(turn["score"], ensure_ascii=False), found]
    if turn["unknown"]:
        lines.append("The pool has no entry named: " + ", ".join(turn["unknown"]))
    return "\n\n".join(lines) + "\n\nWrite the whole score again, better, or the same one with \"content\": true."


def make(task: str, songs_dir: str | Path, out: str | Path, ask: Ask, *, competition: bool = False, rounds: int = ROUNDS,
         play: Callable[[dict, Path, Path], int] = booth_run.run) -> dict:
    """``{done, turns}``. ``done`` only when every check passed on the score he is content with; else the last turn says why not."""
    songs_dir, out = Path(songs_dir), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    before, songs, turns, done = system(competition), songs_text(songs_dir), [], False
    base = question = f"YOUR TASK\n{task}\n\n{songs}"
    notes: list[str] = []                       # every rehearsal since his last score, so that he can weigh them against each other
    left = {"mix": rounds, "rehearse": REHEARSALS}

    def keep() -> None:
        (out / "dj.json").write_text(json.dumps({"done": done, "turns": turns}, indent=1, ensure_ascii=False), encoding="utf-8")

    while left["mix"] and not done:
        try:
            turn = read(ask(before, question))
            if ("rehearse" in turn or "make" in turn) and not left["rehearse"]:
                raise NoAnswer("no rehearsal is left: hand in the mix")
        except NoAnswer as exc:                 # said back to him like any other fault; it costs him the turn
            left["mix"] -= 1
            turns.append({"score": None, "status": None, "no_answer": str(exc)})
            keep()
            question = question.split(NOT_READ)[0] + f"{NOT_READ}{exc}. Answer again, in the form asked for."
            continue
        if "make" in turn:
            left["rehearse"] -= 1
            turn["found"] = workshop.make(turn["make"], songs_dir)
            turns.append(turn)
            keep()
            listed = songs_text(songs_dir)                       # with what was made
            base, songs = base.replace(songs, listed), listed
            notes.append("YOU ASKED FOR\n" + json.dumps(turn["make"], ensure_ascii=False) + "\n\n" + turn["found"])
            question = "\n\n".join((base, *notes, f"You may rehearse {left['rehearse']} more times, or hand in the mix."))
            continue
        if "rehearse" in turn:
            left["rehearse"] -= 1
            turn["found"] = tried(turn["rehearse"], songs_dir, out / "cache")
            turns.append(turn)
            keep()
            notes.append("YOU TRIED\n" + json.dumps(turn["rehearse"], ensure_ascii=False) + "\n\n" + turn["found"])
            question = "\n\n".join((base, *notes, f"You may rehearse {left['rehearse']} more times, or hand in the mix."))
            continue
        left["mix"] -= 1
        turn["status"] = play(turn["score"], songs_dir, out)
        turns.append(turn)
        facts = preflight.changes(turn["score"], songs_dir)
        wrong = preflight.problems(turn["preflight"], facts)
        done = turn["status"] == 0 and turn["content"] and not turn["unknown"] and not wrong
        keep()
        receipt = json.loads((out / "receipt.json").read_text(encoding="utf-8"))
        found = booth_run.findings(receipt)
        if turn["status"] and (fixes := repairs(turn["score"], songs_dir, receipt, out / "cache")):
            found = f"{found}\n\n{fixes}"
        base = question = _next(task, songs, turn, "\n\n".join(x for x in (found, preflight.text(facts, wrong)) if x))
        notes = []
    return {"done": done, "turns": turns}


def closed_book(model: str, used: Callable[[dict], None] | None = None) -> Ask:
    """The model through the command line client, in an empty folder, with no tool, setting or saved session."""
    def ask(before: str, question: str) -> str:
        with tempfile.TemporaryDirectory() as room, tempfile.NamedTemporaryFile("w", suffix=".txt", encoding="utf-8") as brief:
            brief.write(before)
            brief.flush()
            got = subprocess.run(["claude", "-p", "--model", model, "--effort", "high", "--tools", "", "--strict-mcp-config",
                                  "--setting-sources", "", "--disable-slash-commands", "--no-session-persistence",
                                  "--system-prompt-file", brief.name, "--output-format", "json"],
                                 input=question, capture_output=True, text=True, cwd=room, timeout=TIMEOUT_S)
        try:
            said = json.loads(got.stdout)
        except ValueError as exc:
            raise NoAnswer(f"no answer: {got.stderr[-300:]}") from exc
        if used:
            used(said)                      # paid for even when it does not count
        if said.get("is_error") or set(said.get("modelUsage") or {}) != {model}:
            raise NoAnswer(f"not answered by {model} alone: {sorted(said.get('modelUsage') or {})}")
        return said["result"]
    return ask
