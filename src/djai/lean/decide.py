"""The deciding step: listen to the finished edit like the DJ who has to play it, and look for a better version when he
would not (DJAI-510, DJAI-512, DJAI-513).

``decide`` hears the version the code prefers. Would it be played, it stays. If not, the problems heard are looked up in
the knowledge pool, the engine's action for the worst of them makes another version, and that one is heard too. It wins only
if it would be played and is no worse in the file checks. Without such a version the code's preference stays, so a wrong
refusal costs a listen and not the intro. Every step is written down with its reason and the pool entries it rests on.

Limits: measured on files the owner judged (``docs/research/AI-EAR.md``), the question cannot judge one file alone (it refused
5 of 10 rejected and 4 of 10 accepted ones); between two versions of a song it was right twice, undecided three times and
wrong never. The ``kind`` of a problem was added to the question after that and is not measured. So this step chooses between versions and never fails a file, and
``groove_build`` leaves it off unless asked.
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
KINDS = ("abrupt_change", "cut_phrase", "phrase_out_of_step", "loop_obvious", "loop_seam", "voice_sudden", "voice_leak",
         "too_full", "too_empty", "energy_drop", "uneven", "off_beat", "muddy", "harsh", "bass_clash", "key_clash",
         "stray_sound", "dull", "effect_too_loud", "sounds_artificial")        # of ``knowledge.SYMPTOMS``
# What the engine can do about a kind (``groove_build.Rebuilder.plan``); every other kind asks for another passage.
ACTIONS = {"voice_leak": "clean_vocal", "too_empty": "add_beat"}
OTHER_PASSAGE = "try_next_window"
QUESTION = """You are a demanding club DJ. This is an {intro}-bar intro at {bpm:g} BPM (each bar {bar:.2f} s, bar 1 starts at \
0 s) followed by the first {song} bars of the song. The intro is meant to be mixed into: steady beat, same musical phrase \
length as the song, no surprises. For each bar 1 to {bars} say in a few words what plays (drums, bass, melody, chords, voice) \
and whether it follows naturally from the bar before. Then name the moments that would bother you, or none. Many intros are \
fine: do not invent a problem. "severity" is 1 (nobody would notice) to 5 (I would not play it). "kind" is the closest of: \
{kinds}. JSON only: {{"bars":["1: ...", ...],"problems":[{{"bar":n,"what":"...","severity":n,"kind":"..."}}],\
"play_it":true or false}}"""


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


class NotHeard(RuntimeError):
    """The ear gave no usable answer; the message says why."""


def question(bpm: float, intro_bars: int) -> str:
    return QUESTION.format(intro=intro_bars, bpm=bpm, bar=240.0 / bpm, song=SONG_BARS, bars=intro_bars + SONG_BARS,
                           kinds=", ".join(f"{k} ({knowledge.SYMPTOMS[k]})" for k in KINDS))


def read_answer(data: dict) -> dict:
    """The JSON of a chat answer. ``ValueError`` when it shows no listening: a verdict without a word on what plays."""
    answer = json.loads(re.search(r"\{.*\}", data["choices"][0]["message"]["content"], re.S).group(0))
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


def advice(heard: Opinion, styles=()) -> list[str]:
    """The ids of the pool entries that bear on what was heard."""
    kinds = {p.kind for p in heard.problems if p.kind and p.severity >= BOTHERS}
    return [e.id for e in knowledge.look_up("intro", kinds, 5, styles=styles)] if kinds else []


def actions(heard: Opinion) -> list[str]:
    """What to try, for the worst problem first; another passage is always the last resort of a refusal."""
    named = [ACTIONS.get(p.kind, OTHER_PASSAGE) for p in heard.problems if p.severity >= BOTHERS]
    return list(dict.fromkeys([*named, OTHER_PASSAGE]))


def decide(first: dict, hear: Callable[[dict], Opinion], make: Callable[[str, dict], dict | None], *, styles=()) -> tuple[dict, dict]:
    """``(the version to deliver, the written decision)``. A version is an attempt with a ``label`` and a ``score`` (smaller
    is better: worst failed check, how many). ``hear`` raises ``NotHeard``; ``make(action, version)`` returns the next version
    or None when that action has nothing left to try."""
    steps: list[dict] = []

    def listen(version: dict) -> Opinion:
        heard = hear(version)
        steps.append({"version": version["label"], "plays": heard.plays, "why": heard.why, "advice": advice(heard, styles),
                      "problems": [vars(p) for p in heard.problems], "bars": list(heard.bars), "usage": heard.usage})
        return heard

    def end(version: dict, outcome: str, reason: str) -> tuple[dict, dict]:
        return version, {"outcome": outcome, "chosen": version["label"], "reason": reason, "steps": steps}

    try:
        heard = listen(first)
    except NotHeard as exc:
        return end(first, "not_heard", f"kept the code's preference: {exc}")
    if heard.plays:
        return end(first, "kept", f"a DJ would play it; {heard.why}")
    refused, built = heard.why, 0
    queue = actions(heard)
    while queue and built < MAX_VERSIONS:
        action = queue[0]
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
                again = listen(other)
            except NotHeard as exc:
                return end(first, "undecided", f"refused ({refused}), and the other version was not heard: {exc}")
            steps[-1]["action"] = action
            if again.plays:
                return end(other, "replaced", f"first version refused ({refused}); this one would be played")
        if action != OTHER_PASSAGE:                    # there is one way to do it; passages can be tried in turn
            queue.pop(0)
    return end(first, "undecided", f"refused ({refused}), and no other version did better: the code's preference stays")
