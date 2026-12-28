"""The deciding step: listen to the finished edit like the DJ who has to play it, and look for a better version when he
would not (DJAI-510, DJAI-512, DJAI-513, DJAI-519).

The knowledge is read before anything is judged (DJAI-526), for every song:

1. the model gets the song's measured facts and the whole pool for intros, one line an entry (``knowledge.catalogue``), and
   names the entries that matter for this song.
2. their full text comes back and it writes a short plan: what the intro needs, what to listen for, which risks, with ids.
3. ``decide`` hears the version the code prefers, with the plan's listening points as questions and not as faults.
4. where a made kick is measured as masked, the version with ``clear_kick`` is put beside the first one, whatever the verdict.
5. refused, the model ranks the actions the engine can do now from the opened entries and those ``look_up`` finds for what
   was heard; an unknown action or entry id is dropped, no usable answer leaves the fixed table ``ACTIONS``. The engine makes
   another version, which must fail no more file checks.

Two versions are compared side by side, both at the same loudness, once in each order. Only the same answer in both orders
replaces the first; anything else is a tie and the code's choice stays. Without ``rank`` and ``compare`` the table picks the
action and the other version is heard alone.

Level is proven by measurement, never by ear (DJAI-495, 499): ``level_up`` and ``level_down`` are not offered to the model.
Before the first listen a failed ``intro_level`` or ``intro_bass`` picks the step, and it is taken only when the file checks
then read better and nothing new fails.

So a wrong refusal costs requests and not the intro. Every step is written down with its reason and the pool entries.

Requests: at most ``MAX_REQUESTS`` for an accepted song and ``MAX_REFUSED`` for a refused one: two to read and plan, the first
listen (one retry), one ranking, two per comparison. An accepted song takes 3, with the kick comparison 5.

Limits: measured on files the owner judged (``docs/research/AI-EAR.md``), the question cannot judge one file alone (it refused
5 of 10 rejected and 4 of 10 accepted ones); separate answers on two versions of a song, read as a choice, were right twice,
undecided three times and wrong never. NOT measured: the two-version question asked here, the choosing of entries and the ranking
from knowledge, and the ``kind`` of a problem. That the knowledge changes a decision is not shown. So this step chooses between versions and never fails a file, and ``groove_build`` leaves it
off unless asked.
"""
from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field

from . import knowledge

SONG_BARS = 4          # bars of the song heard after the intro
MAX_VERSIONS = 2       # further versions built and heard: each costs about a minute and a paid request
BOTHERS = 3            # a problem under this severity (1 to 5) starts no rebuild
MAX_ENTRIES = 12       # pool entries the model may name, and that ``look_up`` may add
MAX_POINTS = 5         # listening points of a plan
MAX_REQUESTS = 7       # every request of one song's deciding step, retries included
MAX_REFUSED = 9        # ... of a song whose first version was refused: room for two comparisons
KINDS = ("abrupt_change", "cut_phrase", "phrase_out_of_step", "loop_obvious", "loop_seam", "voice_sudden", "voice_leak",
         "too_full", "too_empty", "energy_drop", "uneven", "off_beat", "muddy", "harsh", "bass_clash", "key_clash",
         "stray_sound", "dull", "effect_too_loud", "sounds_artificial")        # of ``knowledge.SYMPTOMS``
# What the engine can do about a kind (``groove_build.Rebuilder.plan``); every other kind asks for another passage.
ACTIONS = {"voice_leak": "clean_vocal", "too_empty": "add_beat"}
OTHER_PASSAGE = "try_next_window"
# Every action ``Rebuilder.plan`` can do, in the words the model is given.
DOES = {
    "try_next_window": "build the intro from the next best passage of the song",
    "retime": "cut another loop window so that the hits land on the grid (the engine takes the next best passage)",
    "clean_vocal": "take the window with the least voice in it, built from separated stems without the vocal",
    "straight_shape": "lay the intro straight through, without the arranged build-up shape and its turns",
    "add_beat": "add a drum layer under the song's own groove",
    "clear_kick": "make the made kick heard on a small speaker: a clear attack, and low end that stands out",
    "thin_melody_more": "thin this song's intro melody one step further, so another record fits over it",
    "thin_melody_less": "give this song's intro melody back one step",
    "level_up": "raise the intro's level by one step of 1.5 dB",
    "level_down": "lower the intro's level by one step of 1.5 dB"}
LEVEL = ("level_up", "level_down")                             # from a measurement only, never from the ear
LEVEL_CHECKS = ("intro_level", "intro_bass")                   # their value is dB over (+) or under (-) the song
KICK = "clear_kick"                                           # also compared after the plan, when offered
PASSAGES = ("try_next_window", "retime", "clean_vocal")      # another window each time: they can be asked again
QUESTION = """You are a demanding club DJ. This is an {intro}-bar intro at {bpm:g} BPM (each bar {bar:.2f} s, bar 1 starts at \
0 s) followed by the first {song} bars of the song. The intro is meant to be mixed into: steady beat, same musical phrase \
length as the song, no surprises. For each bar 1 to {bars} say in a few words what plays (drums, bass, melody, chords, voice) \
and whether it follows naturally from the bar before. Then name the moments that would bother you, or none. Many intros are \
fine: do not invent a problem. "severity" is 1 (nobody would notice) to 5 (I would not play it). "kind" is the closest of: \
{kinds}. JSON only: {{"bars":["1: ...", ...],"problems":[{{"bar":n,"what":"...","severity":n,"kind":"..."}}],\
"play_it":true or false}}"""
SURVEY_QUESTION = """You are a demanding club DJ about to judge an intro of a song. First read the list of everything \
producers and DJs know about intros (one line each, [id] then when it holds) and name the entries that matter for THIS song, \
at most {limit}. You will then get their full text.

{case}

{catalogue}

JSON only: {{"ids":["..."]}}"""
PLAN_QUESTION = """You are a demanding club DJ about to judge an intro of a song. You have not heard it yet.

{case}

The entries you named:

{knowledge}

Write your plan, short: what this song's intro needs, what you will listen for (at most {points} points, each a question the \
ear can answer), and the risks. Name the ids it rests on. Many intros are fine: a point is something to check, not a fault \
to find. JSON only: {{"needs":"...","listen_for":["..."],"risks":["..."],"entries":["..."]}}"""
POINTS = """

Before answering, also check these points and say in "bars" what you hear of each. A point is a question, not a fault: an \
intro may pass all of them, and "play_it": true is as good an answer as false.
{points}"""
RANK_QUESTION = """You are a demanding club DJ. You refused an intro of a song. Choose what the engine should do to it next.

{case}

The engine can do only these:
{actions}

What producers and DJs know about this (each entry has an id and says how it is known):

{knowledge}

Rank the actions, best first, only those that may help, with one sentence why and the ids of the entries it rests on. \
JSON only: {{"ranking":[{{"action":"...","reason":"...","entries":["..."]}}]}}"""
COMPARE_QUESTION = """You are a demanding club DJ. Two recordings follow. Each is an {intro}-bar intro of the same song at \
{bpm:g} BPM (each bar {bar:.2f} s) followed by the song's first {song} bars. Recording 1 is the first audio, recording 2 the \
second. Say in a few words what plays in each and what differs, then which you would rather mix into in a club: "1", "2", or \
"same" when you cannot tell them apart or neither is better. JSON only: {{"recording_1":"...","recording_2":"...",\
"better":"1" or "2" or "same","why":"..."}}"""


@dataclass(frozen=True)
class Problem:
    bar: int
    what: str
    severity: int
    kind: str          # one of ``KINDS``, or "" when the ear named none of them


@dataclass(frozen=True)
class Opinion:
    plays: bool
    problems: tuple[Problem, ...] = ()        # the worst first
    bars: tuple[str, ...] = ()
    usage: dict = field(default_factory=dict)

    @property
    def why(self) -> str:
        return "; ".join(f"bar {p.bar}: {p.what} ({p.severity}/5)" for p in self.problems) or "nothing named"


@dataclass(frozen=True)
class Choice:
    better: str                                      # "1", "2" or "same"
    why: str = ""
    usage: dict = field(default_factory=dict)


class NotHeard(RuntimeError):
    """The ear gave no usable answer; the message says why."""


def question(bpm: float, intro_bars: int, points=()) -> str:
    asked = QUESTION.format(intro=intro_bars, bpm=bpm, bar=240.0 / bpm, song=SONG_BARS, bars=intro_bars + SONG_BARS,
                            kinds=", ".join(f"{k} ({knowledge.SYMPTOMS[k]})" for k in KINDS))
    return asked + (POINTS.format(points="\n".join(f"- {p}" for p in points)) if points else "")


def compare_question(bpm: float, intro_bars: int) -> str:
    return COMPARE_QUESTION.format(intro=intro_bars, bpm=bpm, bar=240.0 / bpm, song=SONG_BARS)


def read_json(data: dict) -> dict:
    """The JSON object in a chat answer."""
    return json.loads(re.search(r"\{.*\}", data["choices"][0]["message"]["content"], re.S).group(0))


def read_choice(data: dict) -> dict:
    """The answer to ``COMPARE_QUESTION``. ``ValueError`` without a choice, or without a word on what each recording plays."""
    answer = read_json(data)
    if str(answer.get("better")) not in ("1", "2", "same"):
        raise ValueError("no choice between the recordings")
    if not (answer.get("recording_1") and answer.get("recording_2")):
        raise ValueError("no word on what plays: nothing shows that it listened")
    return answer


def choice(answer: dict, usage: dict | None = None) -> Choice:
    return Choice(str(answer["better"]), str(answer.get("why", ""))[:300], dict(usage or {}))


def read_answer(data: dict) -> dict:
    """The JSON of a chat answer. ``ValueError`` when it shows no listening: a verdict without a word on what plays."""
    answer = read_json(data)
    if not isinstance(answer.get("play_it"), bool) or not isinstance(answer.get("problems"), list):
        raise ValueError("no verdict or no list of problems")
    if not answer.get("bars"):
        raise ValueError("no word on what plays: nothing shows that it listened")
    return answer


def opinion(answer: dict, usage: dict | None = None) -> Opinion:
    """``read_answer``'s dictionary, checked. A problem without a usable bar or severity is dropped."""
    found = []
    for item in answer["problems"]:
        try:
            bar, severity = int(item["bar"]), int(item["severity"])
        except (KeyError, TypeError, ValueError):
            continue
        kind = item.get("kind") if item.get("kind") in KINDS else ""
        found.append(Problem(bar, str(item.get("what", ""))[:200], min(max(severity, 1), 5), kind))
    return Opinion(answer["play_it"], tuple(sorted(found, key=lambda p: (-p.severity, p.bar))),
                   tuple(str(b)[:200] for b in answer["bars"]), dict(usage or {}))


def failed_checks(version: dict) -> list[str]:
    """The names of the file checks this version failed (judged, not advisory)."""
    return [c.name for c in version.get("checks", ()) if c.judged and not c.passed and not c.advisory]


def entries(heard: Opinion, failed=(), limit: int = MAX_ENTRIES, *, styles=()) -> list:
    """The pool entries that bear on what was heard and on the checks that failed."""
    symptoms = {p.kind for p in heard.problems if p.kind and p.severity >= BOTHERS}
    symptoms |= set(failed) & knowledge.CHECKS
    return knowledge.look_up("intro", symptoms, limit, styles=styles) if symptoms else []


def advice(heard: Opinion, styles=(), failed=()) -> list[str]:
    """The ids of the entries nearest to what was heard, for the record."""
    return [e.id for e in entries(heard, failed, 5, styles=styles)]


def actions(heard: Opinion) -> list[str]:
    """The fixed table: what to try, for the worst problem first; another passage is always the last resort of a refusal."""
    named = [ACTIONS.get(p.kind, OTHER_PASSAGE) for p in heard.problems if p.severity >= BOTHERS]
    return list(dict.fromkeys([*named, OTHER_PASSAGE]))


def measured_level(version: dict) -> str | None:
    """The level step a failed level check calls for, or None. ``intro_level`` leads."""
    failed = {c.name: c for c in version.get("checks", ()) if c.name in failed_checks(version)}
    for name in LEVEL_CHECKS:
        if name in failed and failed[name].value:
            return "level_up" if failed[name].value < 0 else "level_down"
    return None


def describe_case(heard: Opinion | None, failed, facts) -> str:
    lines = [f"Measured checks it failed: {', '.join(failed) or 'none'}"]
    if heard is not None:
        said = "\n".join(f"- bar {p.bar}: {p.what} [{p.kind or 'unnamed'}], severity {p.severity}/5" for p in heard.problems)
        lines.insert(0, f"Heard:\n{said or '- nothing named'}")
    if heard is not None and heard.bars:
        lines.append("What plays:\n" + "\n".join(heard.bars))
    if facts:
        lines.append("The song: " + "; ".join(f"{k}: {v}" for k, v in facts.items()))
    return "\n".join(lines)


def survey_question(case: str) -> str:
    return SURVEY_QUESTION.format(limit=MAX_ENTRIES, case=case, catalogue=knowledge.catalogue("intro"))


def plan_question(case: str, found) -> str:
    return PLAN_QUESTION.format(case=case, knowledge=knowledge.brief(found), points=MAX_POINTS)


def check_words(question: str, answer: dict) -> dict:
    """``answer`` when it has the form ``question`` ends by asking for, else ``ValueError``. Nothing is guessed: what an
    answer names beyond the engine's actions and the pool's ids is dropped later, as before."""
    def texts(value) -> bool:
        return isinstance(value, list) and all(isinstance(i, str) for i in value)

    if 'JSON only: {"ids"' in question:
        ok, form = texts(answer.get("ids")), '"ids": a list of texts'
    elif 'JSON only: {"needs"' in question:
        ok = isinstance(answer.get("needs"), str) and all(texts(answer.get(k)) for k in ("listen_for", "risks", "entries"))
        form = '"needs": a text; "listen_for", "risks", "entries": lists of texts'
    elif 'JSON only: {"ranking"' in question:
        items = answer.get("ranking")
        ok = isinstance(items, list) and all(isinstance(i, dict) and isinstance(i.get("action"), str)
                                             and isinstance(i.get("reason"), str) and texts(i.get("entries"))
                                             for i in items)
        form = '"ranking": a list of {"action": text, "reason": text, "entries": list of texts}'
    else:
        ok, form = False, "a question of a known kind"
    if not ok:
        raise ValueError(f"not the form asked for ({form})")
    return answer


def read_plan(answer, known) -> dict:
    """The model's plan, checked and cut to size; an entry id it was not given is dropped."""
    answer = answer if isinstance(answer, dict) else {}

    def texts(name, limit):
        items = answer.get(name)
        return [str(i)[:200] for i in items if isinstance(i, str) and i][:limit] if isinstance(items, list) else []

    return {"needs": str(answer.get("needs") or "")[:400], "listen_for": texts("listen_for", MAX_POINTS),
            "risks": texts("risks", MAX_POINTS), "entries": [i for i in texts("entries", MAX_ENTRIES) if i in known]}


def rank_question(case: str, offered, found) -> str:
    return RANK_QUESTION.format(case=case, actions="\n".join(f"- {a}: {DOES[a]}" for a in offered),
                                knowledge=knowledge.brief(found))


def read_ranking(answer, offered, known) -> list[dict]:
    """The model's ranking, checked: an action the engine cannot do now is dropped, so is an entry id it was not given."""
    ranked: dict[str, dict] = {}
    items = answer.get("ranking") if isinstance(answer, dict) else None
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict):
            continue
        action, ids = item.get("action"), item.get("entries")
        if isinstance(action, str) and action in offered and action not in ranked:
            ranked[action] = {"action": action, "reason": str(item.get("reason", ""))[:300],
                              "entries": [i for i in (ids if isinstance(ids, list) else []) if isinstance(i, str) and i in known]}
    return list(ranked.values())


def decide(first: dict, hear: Callable[[dict], Opinion], make: Callable[[str, dict], dict | None], *,
           offered: Callable[[dict], list[str]] | None = None, rank: Callable[[str], tuple[dict, dict]] | None = None,
           compare: Callable[[dict, dict], Choice] | None = None, styles=(), facts: dict | None = None) -> tuple[dict, dict]:
    """``(the version to deliver, the written decision)``. A version is an attempt with a ``label``, a ``score`` (smaller
    is better: worst failed check, how many) and its ``checks``. ``hear``, ``rank`` and ``compare`` raise ``NotHeard``.
    ``make(action, version)`` returns the next version or None when that action has nothing left to try. ``offered(version)``
    lists the actions possible now and ``rank(question)`` answers ``(JSON, usage)`` to a question in words; both are needed for
    a ranking from knowledge. ``compare(a, b)`` says which of the two is better, ``a`` being recording 1. ``facts``: what is
    known of the song, no name or title."""
    steps: list[dict] = []
    record: dict = {"steps": steps}

    def listen(version: dict) -> Opinion:
        heard = hear(version)
        steps.append({"version": version["label"], "plays": heard.plays, "why": heard.why,
                      "advice": advice(heard, styles, failed_checks(version)),
                      "problems": [vars(p) for p in heard.problems], "bars": list(heard.bars), "usage": heard.usage})
        return heard

    def end(version: dict, outcome: str, reason: str) -> tuple[dict, dict]:
        return version, {"outcome": outcome, "chosen": version["label"], "reason": reason, **record}

    spent = 0                                          # requests so far; a failed one counts

    def ask(question: str) -> tuple[dict, dict]:
        nonlocal spent
        spent += 1
        return rank(question)

    opened: dict[str, object] = {}                     # the entries read for this song

    def read_first(version: dict) -> list[str]:
        """Read the pool for this song and plan; the listening points of the plan."""
        read = record["knowledge"] = {"offered": len(knowledge.catalogue("intro").splitlines()), "named": [], "opened": [],
                                      "invented": [], "usage": {}}
        case = describe_case(None, failed_checks(version), facts)
        try:
            answer, read["usage"] = ask(survey_question(case))
            ids = answer.get("ids") if isinstance(answer, dict) else None
            read["named"] = list(dict.fromkeys(i for i in ids if isinstance(i, str))) if isinstance(ids, list) else []
        except NotHeard as exc:
            read["why"] = f"no entries named: {exc}"
        named, read["invented"] = knowledge.entries(read["named"], MAX_ENTRIES)
        opened.update((e.id, e) for e in named)
        read["opened"] = list(opened)
        if not named:
            record["plan"] = {"why": "no entry to plan from"}
            return []
        try:
            answer, usage = ask(plan_question(case, named))
        except NotHeard as exc:
            record["plan"] = {"why": f"no plan: {exc}"}
            return []
        record["plan"] = {**read_plan(answer, set(opened)), "usage": usage}
        return record["plan"]["listen_for"]

    def ranking(heard: Opinion, can: list[str]) -> list[str]:
        """The actions the model ranked from the pool, or none; why it is one or the other goes to ``record``."""
        note = record["ranking"] = {"source": "table", "ranked": [], "usage": {}}
        failed = failed_checks(first)
        note["offered"] = can
        if not can:
            note["why"] = "nothing to rank"
            return []
        if compare is not None and spent + 3 > cap:
            note["why"] = f"no room for a ranking and a comparison within {cap} requests"
            return []
        opened.update((e.id, e) for e in entries(heard, failed, styles=styles))
        record["knowledge"]["opened"] = list(opened)
        if not opened:
            note["why"] = "no entry named and none found for the symptoms"
            return []
        try:
            answer, note["usage"] = ask(rank_question(describe_case(heard, failed, facts), can, list(opened.values())))
        except NotHeard as exc:
            note["why"] = f"no ranking: {exc}"
            return []
        note["ranked"] = read_ranking(answer, can, set(opened))
        items = answer.get("ranking") if isinstance(answer, dict) else None            # as answered, dropped ones too
        note["answered"] = [{"action": str(i.get("action"))[:40], "reason": str(i.get("reason", ""))[:300]}
                            for i in (items if isinstance(items, list) else []) if isinstance(i, dict)]
        if note["ranked"]:
            note["source"] = "knowledge"
        else:
            note["why"] = "the answer named no action the engine can do"
        return [r["action"] for r in note["ranked"]]

    def side_by_side(other: dict, action: str) -> bool:
        """Is ``other`` preferred to ``first`` in both orders?"""
        nonlocal spent
        spent += 2
        sides = [compare(first, other), compare(other, first)]
        wins = [sides[0].better == "2", sides[1].better == "1"]
        both = all(wins)
        steps.append({"version": other["label"], "action": action, "plays": None, "preferred": both,
                      "why": "preferred in both orders" if both else "tie: not preferred in both orders",
                      "sides": [{"first_is": v["label"], "better": c.better, "why": c.why, "usage": c.usage}
                                for v, c in zip((first, other), sides)]})
        return both

    levelled = ""
    step = measured_level(first)
    if step is not None and (other := make(step, first)) is not None:
        better = tuple(other["score"]) < tuple(first["score"]) and set(failed_checks(other)) <= set(failed_checks(first))
        record["level"] = {"action": step, "version": other["label"], "taken": better,
                           "failed_before": failed_checks(first), "failed_after": failed_checks(other)}
        if better:
            first, levelled = other, f"{step} by measurement; "

    def keep(outcome: str, reason: str) -> tuple[dict, dict]:
        return end(first, "replaced" if levelled and outcome != "replaced" else outcome, levelled + reason)

    points = read_first(first) if rank is not None else []
    try:
        heard = listen({**first, "listen_for": points} if points else first)
    except NotHeard as exc:
        return keep("not_heard", f"kept the code's preference: {exc}")
    spent += int(heard.usage.get("calls") or 1)
    refused, built = heard.why, 0
    cap = MAX_REQUESTS if heard.plays else MAX_REFUSED
    can = [a for a in offered(first) if a in DOES and a not in LEVEL] if rank is not None and offered is not None else []
    if KICK in can and compare is not None and spent + 2 <= cap:
        can.remove(KICK)                               # measured as masked: compared after the plan, whatever the verdict
        other = make(KICK, first)
        if other is not None:
            built += 1
            if tuple(other["score"][:2]) > tuple(first["score"][:2]):
                steps.append({"version": other["label"], "action": KICK, "plays": None,
                              "why": "not heard: it fails more file checks than the first version"})
            else:
                try:
                    if side_by_side(other, KICK):
                        return end(other, "replaced", f"{levelled}the made kick was masked; the clear one was preferred in "
                                                      "both orders")
                except NotHeard as exc:
                    return keep("undecided", f"the version with a clear kick was not heard: {exc}")
    if heard.plays:
        return keep("kept", f"a DJ would play it; {heard.why}")
    chosen_by_model = ranking(heard, can) if rank is not None and offered is not None else []
    queue = list(dict.fromkeys([*chosen_by_model, OTHER_PASSAGE])) if chosen_by_model else actions(heard)
    while queue and built < MAX_VERSIONS:
        action = queue[0]
        if compare is not None and spent + 2 > cap:
            record["capped"] = f"no room for another comparison within {cap} requests"
            break
        other = make(action, first)
        if other is None:
            queue.pop(0)
            continue
        built += 1
        if tuple(other["score"][:2]) > tuple(first["score"][:2]):
            steps.append({"version": other["label"], "action": action, "plays": None,
                          "why": "not heard: it fails more file checks than the first version"})
        else:
            try:
                if compare is None:
                    better = listen(other).plays
                    steps[-1]["action"] = action
                else:
                    better = side_by_side(other, action)
            except NotHeard as exc:
                return keep("undecided", f"refused ({refused}), and the other version was not heard: {exc}")
            if better:
                how = "this one would be played" if compare is None else "this one was preferred in both orders"
                return end(other, "replaced", f"{levelled}first version refused ({refused}); {how}")
        if chosen_by_model:                            # a ranking is worked down; a passage comes round again after it
            queue.pop(0)
            if action in PASSAGES:
                queue.append(action)
        elif action != OTHER_PASSAGE:                  # there is one way to do it; passages can be tried in turn
            queue.pop(0)
    return keep("undecided", f"refused ({refused}), and no other version did better: the code's preference stays")
