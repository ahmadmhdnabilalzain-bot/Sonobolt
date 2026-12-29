"""The DJ builds a mix one passage at a time, beside the reference, until it is ready for the owner (DJAI-643, 646, 647).

``work(task, songs_dir, out, ask, reference)``: he hands in the mix so far and names the passage he works on (``opening``,
``blend``, ``word_change`` ... ``beside.KINDS``, and its mix bars). Only those bars are played. In this order, and the next only
when the one before it is in order:

0. for a passage that brings another song in, the pre-flight in writing (``preflight``): a change that is wrong there is not played;
1. the booth's checks on these bars (``rehearse``), and whether the change is carried or goes thin (``carry``);
2. he says himself that he is content;
3. a scratched change is played once more without its scratches, and the checks must pass there too;
4. his passage beside the reference's, where the reference has one of that kind (``beside``). That ear can only reject.

Then the passage holds, and he goes on to the next. What holds may not change any more: earlier passages are played again and compared.
The songs may be given, so a passage that does not hold after ``tries`` is not the end (DJAI-656): he drops that way and takes another across the
same gap, ``TRIED_WAYS`` in all. Only then the work stops, not ready. With the last passage the whole mix is played and checked once.
Only a mix that is ready for the owner is written, to ``out/ready_for_the_owner``; any other leaves ``joins.json`` and no audio.

"Holds" and "ready" never mean "as good as the reference": no check and no ear here can say that. Only the owner accepts.

``lesson``: one kind of change as the whole task, in the order in which he learns them (``LESSONS``, DJAI-646).

Limits: ``beside`` and ``rehearse`` state theirs. That every passage holds does not say that the whole is good.
"""
from __future__ import annotations

import json
import shutil
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np

from .. import knowledge, reviewer
from . import beside, carry, crossfader, dj, engine, kinds, placing, preflight, rehearse, run as booth_run, workshop

TRIES = 8               # of one way through a passage
TRIED_WAYS = 3          # ways through one passage before the work stops
PASSAGES = 40           # in one mix
COMPARISONS = 40        # with the reference, in all, two requests each
SAME_DB = -40.0         # a held passage has not changed when the difference lies this far under it
WAY = """HOW YOU WORK ON THIS MIX: ONE PASSAGE AT A TIME

Build the mix from its first bar. Hand in the mix as far as it goes and name the ONE passage you are working on. Only its bars are played. \
It holds when the checks pass, you are content, and your ears, given your passage and the reference's of the same kind without knowing \
which is whose, do not call yours the worse. Those ears are poor and can only reject; when they do not, that is no praise. A scratched \
change must pass the checks without its scratches too. Then go on to the next passage. Do not change bars that hold. Do not go on from a passage \
that does not hold: find what is wrong with it, change that, and try it again. When the songs and their order are given, "they do not fit" is no \
answer: THE WAYS ACROSS give two for every gap.

A change must be carried by beat, level and energy. A word that links two songs does not do that by itself: take the words away in your \
mind, and if the change is then a hard jump, it is a hard jump with the words too.

You never sign a mix as equal to the reference: when all of it holds it is ready for the owner, and he alone decides. If you would not \
play it to him, say so with "content": false: that is an honest result.

Answer with one JSON object and nothing else. To try something first, as often as you are told:
{"rehearse": [{"from": 9, "to": 17, "ways": {"plain": {...}, "echo out": {...}}}]}
To hand in a passage:
{"score": {...},                      # the mix so far, from bar 1 to the end of this passage
 "passage": {"kind": "opening", "from": 1, "to": 6, "last": false},   # kinds: """ + ", ".join(beside.KINDS) + """; "to" not included; "last": the mix ends here
 "decisions": [{"what": "...", "because": "...", "entries": ["topic.name"]}],
 "preflight": [{"into": "b", ...}],   # one for every play that brings another song in within this passage, see THE PRE-FLIGHT
 "needs": ["..."],
 "content": false}                    # true when you would let your passage be heard beside the reference; false to see the checks only"""
# The kinds of change in the order he learns them, each with the entry of the pool that says when it fits, when not and what to listen for
LESSONS = {"blend": "transitions.kind-normal-blend", "scratched_change": "transitions.kind-scratched-change",
           "vocal_loop": "transitions.kind-vocal-loop", "word_change": "transitions.kind-word-play"}
READY = "ready_for_the_owner"


@dataclass
class Passage:
    kind: str
    first: int
    to: int
    last: bool = False


@dataclass
class Played:
    """Bars [first, to) of a score: ``fine`` when every check on them was judged and passed. ``audio``: mono."""
    fine: bool
    text: str
    audio: np.ndarray = field(default_factory=lambda: np.zeros(0, np.float32))
    rate: int = 0


Play = Callable[[dict, Path, int, int, Path], Played]


def play_bars(score: dict, songs_dir: Path, first: int, to: int, cache: Path) -> Played:
    """The booth's rehearsal of these bars, and their sound."""
    got = rehearse.rehearse(score, songs_dir, first, to, cache=cache, repair=True)    # what failed comes back with a way out
    if got.get("refused"):
        return Played(False, got["text"])
    songs = booth_run.load_songs(score, songs_dir)
    done = engine.render(crossfader.expand(score), songs, first, to, cache=cache)
    return Played(not any(not p["meant"] for p in got["problems"]), got["text"], done.audio.mean(axis=1), next(iter(songs.values())).rate)


def read(answer: str) -> dict:
    """``dj.read``'s answer, and with a score the ``passage`` it is about."""
    turn = dj.read(answer)
    if "score" not in turn:
        return turn
    said = json.loads(answer[answer.index("{"):answer.rindex("}") + 1]).get("passage")
    try:
        passage = Passage(said["kind"], int(said["from"]), int(said["to"]), said.get("last") is True)
    except (KeyError, TypeError, ValueError) as exc:
        raise dj.NoAnswer("the answer names no passage with kind, from and to") from exc
    if passage.kind not in beside.KINDS or not 1 <= passage.first < passage.to:
        raise dj.NoAnswer(f"a passage is one of {', '.join(beside.KINDS)} and has whole bars, \"to\" after \"from\"")
    return {**turn, "passage": passage}


def changed(before: np.ndarray, now: np.ndarray) -> bool:
    n = min(len(before), len(now))
    if abs(len(before) - len(now)) > 2 or not n:
        return True
    off, loud = (float(np.sqrt(np.mean(np.square(x[:n], dtype=np.float64)))) for x in (before[:n] - now[:n], before))
    return off > loud * 10 ** (SAME_DB / 20)


class _Work:
    """One mix in the making: what holds, and what is said to him next."""

    def __init__(self, songs_dir: Path, out: Path, reference: tuple[dict, int], listen: reviewer.Ask, play: Play, whole, ears: int, lesson: str | None):
        self.songs_dir, self.out, self.listen, self.play, self.whole, self.ears, self.lesson = songs_dir, out, listen, play, whole, ears, lesson
        self.reference, self.rate = reference
        self.held: list[tuple[Passage, np.ndarray]] = []
        self.known: dict[str, dict] = {}            # what ``kinds`` reads of a song, once
        self.until: list[int] = []                  # the bar up to which each one holds: the next may begin inside it

    def _problem(self, turn: dict) -> str | None:
        """Why this passage may not be tried here."""
        score, p = turn["score"], turn["passage"]
        if self.lesson and p.kind != self.lesson:
            return f"this lesson is about one kind of change only: {self.lesson}"
        end = self.held[-1][0].to if self.held else 1
        soonest = self.held[-1][0].first + 1 if self.held else 1
        if p.to <= end or not soonest <= p.first <= end:
            return (f"what holds ends at bar {end}: the next passage starts there, or at bar {soonest} at the earliest, and ends after it, "
                    "so that no bar is left out")
        facts = preflight.changes(score, self.songs_dir, p.first, p.to)
        wrong = preflight.problems(turn["preflight"], facts, word_link=p.kind == "word_change")
        if p.kind == "word_change":                            # the word is the point of it: off its own beat it is a mistake
            wrong += placing.warnings(score, booth_run.load_songs(score, self.songs_dir))
        if wrong:
            return preflight.text(facts, wrong)
        for (q, sound), until in zip(self.held, self.until):
            stop = min(until, p.first)
            now = self.play(score, self.songs_dir, q.first, stop, self.out / "cache")
            if changed(sound[:len(now.audio)], now.audio):
                return f"bars {q.first} to {stop} hold already and sound different now: leave them as they were"
        return None

    def across(self, turn: dict) -> str:
        """The ways over the gaps of the songs that meet in this passage."""
        out, p = [], turn["passage"]
        for f in preflight.changes(turn["score"], self.songs_dir, p.first, p.to):
            try:
                for no in f["songs"]:
                    self.known[no] = self.known.get(no) or kinds.facts(self.songs_dir / no)
                got = kinds.across(*(self.known[no] for no in f["songs"]))
            except (OSError, ValueError, KeyError):
                continue
            out.append(f"{f['out_of']} into {f['into']}: " + (f"check the grid of song {', '.join(got['first'])} first; " if got["first"] else "")
                       + f"gaps: {', '.join(got['gaps']) or 'none measured'}; ways across: {', then '.join(got['ways'])}")
        return "\n".join(out)

    def attempt(self, turn: dict) -> tuple[bool, str]:
        """``(holds, what he is told)``."""
        score, p = turn["score"], turn["passage"]
        if why := self._problem(turn):
            return False, "NOT TRIED: " + why
        got = self.play(score, self.songs_dir, p.first, p.to, self.out / "cache")
        if not got.fine:
            return False, got.text + "\n\nDOES NOT HOLD: the checks come first; your ears were not asked."
        came = [f["at"] for f in preflight.changes(score, self.songs_dir, p.first, p.to)]
        if left := carry.problems(score, got.audio, got.rate, p.first, p.to, came):
            return False, "\n\n".join((got.text, *left, "DOES NOT HOLD: the change is not carried."))
        if turn["unknown"]:
            return False, "DOES NOT HOLD: the pool has no entry named " + ", ".join(turn["unknown"])
        if not turn["content"]:
            return False, got.text + "\n\nThe checks pass. You did not say that you are content, so it was not put beside the reference."
        if p.kind == "scratched_change":
            bare = self.play({**score, "scratches": []}, self.songs_dir, p.first, p.to, self.out / "cache")
            if not score.get("scratches") or not bare.fine:
                why = "there is no scratch in it" if not score.get("scratches") else "without its scratches the change does not pass:\n" + bare.text
                return False, f"{got.text}\n\nDOES NOT HOLD: {why}"
        known = self.reference.get(p.kind, [])
        if known and got.rate != self.rate:
            return False, f"NOT COMPARED: the reference runs at {self.rate} samples a second and your mix at {got.rate}"
        heard = []
        for passage in known:
            if self.ears <= 0:
                return False, "\n\n".join((got.text, *heard, "NOT COMPARED: no comparison is left. It does not hold."))
            self.ears -= 1
            try:
                result = beside.compare(p.kind, got.audio, passage, got.rate, self.listen)
            except (reviewer.NotHeard, ValueError) as exc:
                return False, "\n\n".join((got.text, *heard, f"NOT COMPARED: {exc}. It does not hold."))
            heard.append(result["text"])
            if beside.rejected(result):
                return False, "\n\n".join((got.text, *heard, "DOES NOT HOLD."))
        if not known:
            heard.append(f"NOT COMPARED: the reference has no passage of the kind {p.kind}")
        if p.last and (left := self.finish(score)):
            return False, "\n\n".join((got.text, *heard, "This passage holds, the whole mix does not pass:", left))
        if self.held:
            self.until[-1] = min(self.until[-1], p.first)
        self.held.append((p, got.audio))
        self.until.append(p.to)
        return True, "\n\n".join((got.text, *heard, "IT HOLDS, for the owner to hear. That is not a yes from him."))

    def finish(self, score: dict) -> str | None:
        """The whole mix, played and checked; kept for the owner when it passes, else what is wrong with it."""
        trial = self.out / "trial"
        status = self.whole(score, self.songs_dir, trial)
        found = booth_run.findings(json.loads((trial / "receipt.json").read_text(encoding="utf-8")))
        if status == 0:
            shutil.rmtree(self.out / READY, ignore_errors=True)
            trial.rename(self.out / READY)
            return None
        shutil.rmtree(trial)
        return found


def work(task: str, songs_dir: str | Path, out: str | Path, ask: dj.Ask, reference: tuple[dict, int], *,
         listen: reviewer.Ask = reviewer.ask_model, tries: int = TRIES, ways: int = TRIED_WAYS, comparisons: int = COMPARISONS, play: Play = play_bars, lesson: str | None = None,
         whole: Callable[[dict, Path, Path], int] = booth_run.run) -> dict:
    """``{ready, held, turns}``. ``reference``: what ``beside.load`` gives. ``ready``: every passage held and the whole passed the checks, so
    that the owner may hear it; it is never an acceptance. ``lesson``: one of ``LESSONS``."""
    if lesson is not None and lesson not in LESSONS:
        raise ValueError(f"no lesson called {lesson!r}: {', '.join(LESSONS)}")
    songs_dir, out = Path(songs_dir), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    shutil.rmtree(out / READY, ignore_errors=True)                       # an older one is not this one
    before = dj.system(True).removesuffix(dj.ANSWER) + WAY
    if lesson:
        task = f"{task}\n\nTHIS LESSON: every passage is a {lesson}.\n" + knowledge.brief(knowledge.entries([LESSONS[lesson]])[0])
    songs, state = dj.songs_text(songs_dir), _Work(songs_dir, out, reference, listen, play, whole, comparisons, lesson)
    turns, notes, score, ready = [], [], None, False
    left, rehearsals, more = tries, dj.REHEARSALS, ways - 1

    def keep() -> dict:
        made = {"ready": ready, "held": [asdict(p) for p, _ in state.held], "turns": turns}
        (out / "joins.json").write_text(json.dumps(made, indent=1, ensure_ascii=False), encoding="utf-8")
        return made

    while left and not ready and len(state.held) < PASSAGES:
        holds = ("WHAT HOLDS: " + "; ".join(f"{p.kind} bars {p.first} to {p.to}" for p, _ in state.held)
                 + "\nTHE MIX SO FAR\n" + json.dumps(score, ensure_ascii=False)) if state.held else "Nothing holds yet: start with bar 1."
        question = "\n\n".join((f"YOUR TASK\n{task}", songs, holds, *notes,
                                f"You have {left} tries left for this passage and may rehearse {rehearsals} more times."))
        try:
            turn = read(ask(before, question))
            if "score" not in turn and not rehearsals:
                raise dj.NoAnswer("no rehearsal is left: hand in the passage")
        except dj.NoAnswer as exc:
            left -= 1
            turns.append({"no_answer": str(exc)})
            notes.append(f"YOUR LAST ANSWER COULD NOT BE READ: {exc}. Answer again, in the form asked for.")
            keep()
            continue
        if "score" not in turn:
            rehearsals -= 1
            if "make" in turn:
                found = workshop.make(turn["make"], songs_dir)
                songs = dj.songs_text(songs_dir)
            else:
                found = dj.tried(turn["rehearse"], songs_dir, out / "cache")
            turns.append({**turn, "found": found})
            notes.append("YOU TRIED\n" + json.dumps(turn, ensure_ascii=False) + "\n\n" + found)
            keep()
            continue
        held, found = state.attempt(turn)
        turns.append({**turn, "passage": asdict(turn["passage"]), "held": held, "found": found})
        if held:
            score, notes, left, rehearsals, more = turn["score"], [], tries, dj.REHEARSALS, ways - 1
            ready = turn["passage"].last
        else:
            left -= 1
            notes.append("YOU HANDED IN\n" + json.dumps({"passage": asdict(turn["passage"]), "score": turn["score"]}, ensure_ascii=False)
                         + "\n\n" + found)
            if not left and more:                              # the way was wrong, not the songs
                left, more = tries, more - 1
                notes = [notes[-1], f"THIS WAY DID NOT HOLD IN {tries} TRIES. The songs are given: drop this way and cross the gap by another one.",
                         state.across(turn)]
        keep()
    return keep()
