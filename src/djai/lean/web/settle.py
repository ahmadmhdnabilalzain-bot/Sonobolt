"""One step between the render and the hold: the mix is mended until it can go out, and nothing waits for a person (DJAI-658, 660, 661).

Off unless ``Settings.settle`` (``DJAI_SETTLE=1``). Off, ``pipeline.check_and_finish`` holds a mix as before.

``settle(run, result, review)`` is called with a mix ``check_and_finish`` would hold. It collects every reason with the songs it belongs to, asks the DJ what plays plainly (by
the one door of ``song_check.dj``), renders again, checks again, and keeps the better mix. Three renders more at most; the last one plays every song plainly with plain fades.
When the DJ is not there, crashes, answers out of form or his cost cap is spent, the rule answers in his place: first the songs that are named, then all.

Three things the DJ cannot wave through: a song heard for over two minutes, two voices over each other, and a clean version that is not proven clean. What only the critic says he can:
its ear has never been shown to agree with the owner's.

A clean version without proof is made from the songs' parts (``djai.lean.clean_song``): known words sing, a line with a marked or doubtful word plays without the voice, and a
song whose words are not known plays without it throughout. A song without parts is separated once more; without them it is left out of a clean mix. With fewer than two songs left the
order fails, and its money is released at once. This is the only way an order ends here without a mix.

``job["review"]["settled"]`` is the record: every round with its reasons, who decided (DJ or rule), what was played plainly, and what is still open in the mix that went out.

Limits: a plain fade cannot be off the beat or put two voices over each other, but nobody has heard whether it is a good one. Song numbers go to the DJ, never a title or a word.
"""
from __future__ import annotations

import shutil
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass
from typing import TYPE_CHECKING

from .util import event

if TYPE_CHECKING:
    from .pipeline import JobRun

ROUNDS = 3
SHARE_OF_AGE = 0.9                 # no new render is begun that could end after this share of the job's age limit
HARD = ("too_long", "two_voices", "not_clean")
SEVERE = 0.5                       # as ``ears.report.BLOCK``
RULES = """You are the DJ in charge of a finished mix. A program checked it and would not send it out as it is. Nobody else looks after it. You have NOT heard it, and you say so.

- Songs are numbers. "Plainly" means: the song keeps its own opening, no edit of ours, and fades in and out where nothing better is known.
- Playing one song plainly costs that song its made intro and its blends. Playing all plainly costs the whole mix its craft. Take the smallest change that cures what is named.
- "send" true sends the mix as it is. You may, when what the checker says would not be heard or does not matter. You may not while a reason marked MUST BE MENDED is open.
- The checker is a program whose taste has never been proven right."""
FORM = """Answer with one JSON object and nothing else:
{"heard": false, "send": true or false, "plain": [numbers of the songs to play plainly, [] for none], "all_plain": true or false, "why": "one or two plain sentences"}"""


@dataclass(frozen=True)
class Reason:
    code: str
    songs: tuple[str, ...]
    says: str                       # numbers and fixed words only: ``job.json`` outlives the audio

    @property
    def hard(self) -> bool:
        return self.code in HARD


@dataclass(frozen=True)
class Order:
    by: str                         # "DJ" or "rule"
    why: str
    plain: tuple[str, ...] = ()
    all_plain: bool = False
    send: bool = False


Ask = Callable[[str, str, str, Callable[[dict], dict]], dict]


# --------------------------------------------------------------------------- why it would be held
def reasons(result: dict, review: dict, version: str | None) -> list[Reason]:
    rows = [r for r in result.get("tracklist") or [] if r.get("start_s") is not None]
    ids = [r["id"] for r in rows]
    out = [Reason("too_long", (t["id"],), f"heard for {t['span_s']:.0f} seconds; two minutes is the most") for t in (result.get("track_limit") or {}).get("over") or []]
    for r in (result.get("vocal_clash") or {}).get("failed") or []:
        pair = tuple(x for x in (r.get("from"), r.get("to")) if x in ids)
        out.append(Reason("two_voices", pair[1:] or pair, f"two voices over each other for {float(r.get('after_s') or 0):.1f} seconds where it comes in"))
    if version == "clean" and result.get("clean_status") not in ("ok", "from_parts"):
        out.append(Reason("not_clean", (), "a clean version was ordered and is not proven clean"))
    own = int(review.get("blocking") or 0) - len(out)                          # the holds above are counted in it too
    if review.get("status") == "checked" and (review.get("verdict") == "reject" or own > 0):                  # else its notes hold nothing
        for f in review.get("top_findings") or []:
            if review.get("verdict") != "reject" and float(f.get("severity") or 0.0) < SEVERE:
                continue
            at = f.get("time_s")
            playing = [r["id"] for r in rows if at is not None and float(r["start_s"]) <= float(at) <= float(r.get("end_s") or 0)]
            out.append(Reason("checker", tuple(playing[-1:]), f"the checker's {f.get('critic')} listener: {f.get('code')} ({f.get('severity')})"))
        if not any(r.code == "checker" for r in out):
            out.append(Reason("checker", (), f"the checker's verdict is {review.get('verdict')}, {review.get('score')} of 10"))
    return out


def rank(found: list[Reason], review: dict) -> tuple:
    """Smaller is better: what must be mended, then what the checker says, then its score."""
    return sum(r.hard for r in found), int(review.get("blocking") or 0), review.get("verdict") == "reject", -float(review.get("score") or 0.0)


# --------------------------------------------------------------------------- what is done about it
def by_rule(found: list[Reason], plain: set[str], round_no: int) -> Order:
    named = tuple(dict.fromkeys(s for r in found for s in r.songs if s not in plain))
    if round_no < ROUNDS and named:
        return Order("rule", "the songs that are named play plainly", named)
    return Order("rule", "nothing smaller is left: every song plays plainly, joined by plain fades", all_plain=True)


def question(result: dict, found: list[Reason], plain: set[str], round_no: int) -> str:
    number = {r["id"]: k for k, r in enumerate(result.get("tracklist") or [], 1)}
    rows = [f"- {number[r['id']]}: from {r.get('start')} to {r.get('end')}, {r.get('bpm') or 'tempo not known'} BPM, key {r.get('key') or 'not known'}"
            + (", plays plainly already" if r["id"] in plain else "") for r in result.get("tracklist") or []]
    named = [f"- song {', '.join(str(number[s]) for s in r.songs if s in number) or 'not named'}: {r.says}" + (" (MUST BE MENDED)" if r.hard else "") for r in found]
    return "\n\n".join((f"Try {round_no} of {ROUNDS}. After the last one every song plays plainly.", "THE MIX\n" + "\n".join(rows), "WHAT WAS FOUND\n" + "\n".join(named), FORM))


def checker(result: dict, found: list[Reason], plain: set[str]) -> Callable[[dict], dict]:
    ids = [r["id"] for r in result.get("tracklist") or []]

    def check(answer: dict) -> dict:
        numbers, send, whole, why = (answer.get(k) for k in ("plain", "send", "all_plain", "why"))
        if answer.get("heard") is not False:
            raise ValueError('"heard" is false: you have not heard this mix')
        if not isinstance(send, bool) or not isinstance(whole, bool) or not isinstance(numbers, list) or not isinstance(why, str) or not why.strip():
            raise ValueError("not the form asked for")
        if any(type(n) is not int or not 1 <= n <= len(ids) for n in numbers):
            raise ValueError(f"songs are numbers from 1 to {len(ids)}")
        if send and any(r.hard for r in found):
            raise ValueError("something that must be mended is still open")
        songs = tuple(ids[n - 1] for n in dict.fromkeys(numbers) if ids[n - 1] not in plain)
        if not send and not whole and not songs:
            raise ValueError("nothing would change: name a song that does not play plainly yet, all_plain, or send")
        return {"send": send, "all_plain": whole and not send, "plain": () if send else songs, "why": why.strip()[:300]}
    return check


def decide(result: dict, found: list[Reason], plain: set[str], round_no: int, ask: Ask | None, spent: Callable[[], float], cap_usd: float) -> Order:
    if any(r.code == "not_clean" for r in found):                             # nobody has to think about that one, and nothing smaller is enough
        return Order("rule", "not proven clean: every song is made clean from its parts and plays plainly", all_plain=True)
    if ask is None or round_no >= ROUNDS or spent() >= cap_usd:
        return by_rule(found, plain, round_no)
    try:
        return Order("DJ", **ask("mix", RULES, question(result, found, plain, round_no), checker(result, found, plain)))
    except Exception as exc:          # noqa: BLE001 - an order never waits for him; the type only
        order = by_rule(found, plain, round_no)
        return Order(order.by, f"{order.why} (the DJ gave no usable answer: {type(exc).__name__})", order.plain, order.all_plain)


def dj_door() -> tuple[Ask | None, Callable[[], float]]:
    """The DJ by the environment's one door; ``(None, no cost)`` when it cannot be opened, whatever the reason."""
    try:
        from ..song_check import dj      # deferred: the web layer must not load the audio stack at import
        return dj.from_environment()
    except Exception as exc:          # noqa: BLE001 - without him the rule decides
        event("dj_door_shut", error=type(exc).__name__)
        return None, lambda: 0.0


# --------------------------------------------------------------------------- the rounds
class _Kept:
    """A rendered mix put aside whole, so that a worse or failed render never costs it."""

    def __init__(self, run: JobRun, result: dict, review: dict, found: list[Reason], number: int):
        self.run, self.result, self.review, self.found, self.number = run, result, review, found, number
        self.folder = run.jd / "work" / "settle" / str(number)
        self.plain = {s["id"]: s.get("plain") for s in run.songs}
        self.status = {s["id"]: (s["status"], s.get("error")) for s in run.songs}
        self.order, self.fade_all, self.clean_files = list(run.order), run.fade_all, run.clean_files

    def aside(self) -> None:
        shutil.rmtree(self.folder, ignore_errors=True)
        self.folder.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(self.run.out), str(self.folder))
        self.run.out.mkdir(parents=True)
        if (plan := self.folder / "set_plan.json").is_file():
            shutil.copy2(plan, self.run.out / plan.name)

    def back(self) -> None:
        if not self.folder.is_dir():
            return
        shutil.rmtree(self.run.out, ignore_errors=True)
        shutil.move(str(self.folder), str(self.run.out))
        for s in self.run.songs:
            s["status"], s["error"] = self.status[s["id"]]
            s.pop("plain", None) if self.plain[s["id"]] is None else s.update(plain=self.plain[s["id"]])
        self.run.order, self.run.fade_all, self.run.clean_files = self.order, self.fade_all, self.clean_files


def settle(run: JobRun, result: dict, review: dict, *, ask: Ask | None = None, spent: Callable[[], float] = lambda: 0.0,
           clock: Callable[[], float] = time.monotonic) -> tuple[dict, dict]:
    """``(result, review)`` of the mix that goes out; ``review["held"]`` is False. Raises ``JobError`` for a clean order nothing can be made clean for."""
    from .pipeline import JobError      # deferred: the pipeline imports this module
    version = run.job.get("version")
    best = _Kept(run, result, review, reasons(result, review, version), 0)
    record: list[dict] = []
    longest = 0.0
    number = 0
    while best.review.get("held"):
        number += 1
        unclean = any(r.code == "not_clean" for r in best.found)
        if number > ROUNDS and not unclean:
            break
        if number > ROUNDS + 1:
            break
        if not unclean and run.job_seconds_left(SHARE_OF_AGE) < longest:
            record.append({"round": number, "by": "rule", "why": "no time is left for another render", "outcome": "not begun"})
            break
        plain = {s["id"] for s in run.songs if s.get("plain")}
        if not best.found:                                                    # the check itself did not run: it is run once more, the mix stays
            if number > 1:
                break
            again = run.judged(best.result)
            record.append({"round": number, "by": "rule", "why": "the check did not run and is run again", "outcome": "checked" if again.get("status") == "checked" else "still not checked"})
            best.review, best.found = again, reasons(best.result, again, version)
            continue
        order = decide(best.result, best.found, plain, number, ask, spent, run.settings.settle_cap_usd)
        entry = {"round": number, "reasons": [asdict(r) for r in best.found], "by": order.by, "why": order.why, "plain": list(order.plain), "all_plain": order.all_plain}
        record.append(entry)
        if order.send:
            entry["outcome"] = "sent as it is"
            break
        best.aside()
        began = clock()
        try:
            for s in run.songs:
                if s["id"] in order.plain or (order.all_plain and s["id"] in run.order):
                    run.play_plain(s, "the check of the finished mix")
            run.fade_all = run.fade_all or order.all_plain
            if unclean:
                run.make_clean()
            fresh = run.describe(run.render())
            judged = run.judged(fresh)
        except Exception as exc:          # noqa: BLE001 - the mix that is there still stands; the type only
            entry["outcome"] = f"the new render failed ({type(exc).__name__})"
            best.back()
            if unclean:
                raise JobError("This order asked for a clean version, and it could not be made. Nothing is owed for it.") from None
            if order.all_plain:
                break
            continue
        finally:
            longest = max(longest, clock() - began)
        found = reasons(fresh, judged, version)
        if rank(found, judged) <= rank(best.found, best.review):
            entry["outcome"] = "better" if rank(found, judged) < rank(best.found, best.review) else "as good, kept"
            shutil.rmtree(best.folder, ignore_errors=True)
            best = _Kept(run, fresh, judged, found, number)
        else:
            entry["outcome"] = "worse, the one before stays"
            best.back()
        if order.all_plain and not any(r.code == "not_clean" for r in best.found):
            break                                                             # nothing plainer exists
    if any(r.code == "not_clean" for r in best.found):
        raise JobError("This order asked for a clean version, and it could not be made. Nothing is owed for it.")
    shutil.rmtree(run.jd / "work" / "settle", ignore_errors=True)
    review = {**best.review, "held": False, "settled": {"rounds": record, "delivered_round": best.number, "open": [asdict(r) for r in best.found], "usd": round(spent(), 4)}}
    review.pop("hold_reason", None)
    event("mix_settled", job=run.job["id"], rounds=len(record), delivered_round=best.number, open=len(best.found))
    run.log(f"the check's {len(record)} step(s) are done; the mix goes out" + (f" with {len(best.found)} open point(s) on record" if best.found else ""))
    return best.result, review
