"""The DJ builds a competition mix one passage at a time and signs it only beside the reference (DJAI-643).

``work(task, songs_dir, out, ask, reference)``: he hands in the mix so far and names the passage he works on (``opening``,
``word_change``, ``change``, ``beat_drop`` or ``ending``, and its mix bars). Only those bars are played. In this order, and the next only
when the one before it is in order:

0. for a passage that brings another song in, the pre-flight in writing (``preflight``): a change that is wrong there is not played;
1. the booth's checks on these bars (``rehearse``);
2. he says himself that he is content;
3. his passage beside the reference's (``beside``): his ears must not find his the worse one.

Then the passage holds, and he goes on to the next. What holds may not change any more: earlier passages are played again and compared.
A passage that does not hold after ``tries`` ends the work, unsigned. With the last passage the whole mix is played and checked once.
Only a signed mix is written, to ``out/signed``; an unsigned one leaves ``joins.json`` and no audio, so there is nothing to send.

Limits: ``beside`` and ``rehearse`` state theirs. That every passage holds does not say that the whole is good.
"""
from __future__ import annotations

import json
import shutil
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np

from .. import reviewer
from . import beside, crossfader, dj, engine, preflight, rehearse, run as booth_run, workshop

TRIES = 8               # of one passage
PASSAGES = 40           # in one mix
COMPARISONS = 40        # with the reference, in all, two requests each
SAME_DB = -40.0         # a held passage has not changed when the difference lies this far under it
WAY = """HOW YOU WORK ON THIS MIX: ONE PASSAGE AT A TIME

Build the mix from its first bar. Hand in the mix as far as it goes and name the ONE passage you are working on. Only its bars are played. \
It holds when the checks pass, you are content, and your ears, given your passage and the reference's of the same kind without knowing \
which is whose, do not call yours the worse. Then go on to the next passage. Do not change bars that hold. Do not go on from a passage \
that does not hold: find what is wrong with it, change that, and try it again.

A change must be carried by beat, level and energy. A word that links two songs does not do that by itself: take the words away in your \
mind, and if the change is then a hard jump, it is a hard jump with the words too.

You sign the mix by finishing it this way. If you cannot reach the reference, say so: an unsigned mix is not sent, and that is an honest result.

Answer with one JSON object and nothing else. To try something first, as often as you are told:
{"rehearse": [{"from": 9, "to": 17, "ways": {"plain": {...}, "echo out": {...}}}]}
To hand in a passage:
{"score": {...},                      # the mix so far, from bar 1 to the end of this passage
 "passage": {"kind": "opening", "from": 1, "to": 6, "last": false},   # kinds: """ + ", ".join(beside.KINDS) + """; "to" not included; "last": the mix ends here
 "decisions": [{"what": "...", "because": "...", "entries": ["topic.name"]}],
 "preflight": [{"into": "b", ...}],   # one for every play that brings another song in within this passage, see THE PRE-FLIGHT
 "needs": ["..."],
 "content": false}                    # true when you would let your passage be heard beside the reference; false to see the checks only"""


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
    got = rehearse.rehearse(score, songs_dir, first, to, cache=cache)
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

    def __init__(self, songs_dir: Path, out: Path, reference: tuple[dict, int], listen: reviewer.Ask, play: Play, whole, ears: int):
        self.songs_dir, self.out, self.listen, self.play, self.whole, self.ears = songs_dir, out, listen, play, whole, ears
        self.reference, self.rate = reference
        self.held: list[tuple[Passage, np.ndarray]] = []
        self.until: list[int] = []                  # the bar up to which each one holds: the next may begin inside it

    def _problem(self, turn: dict) -> str | None:
        """Why this passage may not be tried here."""
        score, p = turn["score"], turn["passage"]
        if p.kind not in self.reference:
            return f"there is no reference passage of the kind {p.kind}: use one of {', '.join(self.reference)}"
        end = self.held[-1][0].to if self.held else 1
        soonest = self.held[-1][0].first + 1 if self.held else 1
        if p.to <= end or not soonest <= p.first <= end:
            return (f"what holds ends at bar {end}: the next passage starts there, or at bar {soonest} at the earliest, and ends after it, "
                    "so that no bar is left out")
        facts = preflight.changes(score, self.songs_dir, p.first, p.to)
        if wrong := preflight.problems(turn["preflight"], facts, word_link=p.kind == "word_change"):
            return preflight.text(facts, wrong)
        for (q, sound), until in zip(self.held, self.until):
            stop = min(until, p.first)
            now = self.play(score, self.songs_dir, q.first, stop, self.out / "cache")
            if changed(sound[:len(now.audio)], now.audio):
                return f"bars {q.first} to {stop} hold already and sound different now: leave them as they were"
        return None

    def attempt(self, turn: dict) -> tuple[bool, str]:
        """``(holds, what he is told)``."""
        score, p = turn["score"], turn["passage"]
        if why := self._problem(turn):
            return False, "NOT TRIED: " + why
        got = self.play(score, self.songs_dir, p.first, p.to, self.out / "cache")
        if not got.fine:
            return False, got.text + "\n\nDOES NOT HOLD: the checks come first; your ears were not asked."
        if turn["unknown"]:
            return False, "DOES NOT HOLD: the pool has no entry named " + ", ".join(turn["unknown"])
        if not turn["content"]:
            return False, got.text + "\n\nThe checks pass. You did not say that you are content, so it was not put beside the reference."
        if got.rate != self.rate:
            return False, f"NOT COMPARED: the reference runs at {self.rate} samples a second and your mix at {got.rate}"
        heard = []
        for passage in self.reference[p.kind]:
            if self.ears <= 0:
                return False, "\n\n".join((got.text, *heard, "NOT COMPARED: no comparison is left. It does not hold."))
            self.ears -= 1
            try:
                result = beside.compare(p.kind, got.audio, passage, got.rate, self.listen)
            except (reviewer.NotHeard, ValueError) as exc:
                return False, "\n\n".join((got.text, *heard, f"NOT COMPARED: {exc}. It does not hold."))
            heard.append(result["text"])
            if not beside.holds(result):
                return False, "\n\n".join((got.text, *heard, "DOES NOT HOLD."))
        if p.last and (left := self.finish(score)):
            return False, "\n\n".join((got.text, *heard, "This passage holds, the whole mix does not pass:", left))
        if self.held:
            self.until[-1] = min(self.until[-1], p.first)
        self.held.append((p, got.audio))
        self.until.append(p.to)
        return True, "\n\n".join((got.text, *heard, "IT HOLDS."))

    def finish(self, score: dict) -> str | None:
        """The whole mix, played and checked; kept as signed when it passes, else what is wrong with it."""
        trial = self.out / "trial"
        status = self.whole(score, self.songs_dir, trial)
        found = booth_run.findings(json.loads((trial / "receipt.json").read_text(encoding="utf-8")))
        if status == 0:
            shutil.rmtree(self.out / "signed", ignore_errors=True)
            trial.rename(self.out / "signed")
            return None
        shutil.rmtree(trial)
        return found


def work(task: str, songs_dir: str | Path, out: str | Path, ask: dj.Ask, reference: tuple[dict, int], *,
         listen: reviewer.Ask = reviewer.ask_model, tries: int = TRIES, comparisons: int = COMPARISONS, play: Play = play_bars,
         whole: Callable[[dict, Path, Path], int] = booth_run.run) -> dict:
    """``{signed, held, turns}``. ``reference``: what ``beside.load`` gives. ``signed`` only when every passage held and the whole passed."""
    songs_dir, out = Path(songs_dir), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    shutil.rmtree(out / "signed", ignore_errors=True)                       # an older one is not this one
    before = dj.system(True).removesuffix(dj.ANSWER) + WAY
    songs, state = dj.songs_text(songs_dir), _Work(songs_dir, out, reference, listen, play, whole, comparisons)
    turns, notes, score, signed = [], [], None, False
    left, rehearsals = tries, dj.REHEARSALS

    def keep() -> dict:
        made = {"signed": signed, "held": [asdict(p) for p, _ in state.held], "turns": turns}
        (out / "joins.json").write_text(json.dumps(made, indent=1, ensure_ascii=False), encoding="utf-8")
        return made

    while left and not signed and len(state.held) < PASSAGES:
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
            score, notes, left, rehearsals = turn["score"], [], tries, dj.REHEARSALS
            signed = turn["passage"].last
        else:
            left -= 1
            notes.append("YOU HANDED IN\n" + json.dumps({"passage": asdict(turn["passage"]), "score": turn["score"]}, ensure_ascii=False)
                         + "\n\n" + found)
        keep()
    return keep()
