"""The reviewer: a second role that hears the finished audio and names what is wrong, without the DJ's reasons (DJAI-527).

``first_verdict`` sends one clip (two with a silence between them when there is something to compare with), the measured
facts, one line per symptom and ``knowledge.review_brief``. It never gets the DJ's reasons or choice, and is not told which
recording is new: ``Case`` has no field for them, and the order of a pair follows from the audio alone. ``confirm`` asks
the pair again in the other order; a preference counts only when both orders agree. ``review`` runs at most ``ROUNDS``
rounds and ends ``ok``, ``ok_with_note`` or ``hold``.

The measured checks stand above this: a failed hard check ends ``hold`` whatever is said here, and nothing said here can
end ``hold``. Level is never judged by ear (DJAI-499): the clips of a pair are matched in loudness, the question says not to
judge it, level entries are left out of the brief and a claim about loudness is set aside (found by words, so an unusual
wording passes; it can then only ask for another version).

Audio leaves only through ``ear_audit.ask_gemini``, under ``ear_audit.sending_allowed``. ``DJAI_REVIEWER_MODEL`` names the
model (default the DJ's, ``ear_audit.MODEL``).

The joins half is not connected: ``review`` takes any ``rebuild``, ``checks`` and ``measure``, so a join can hand in the
next candidate of ``dj_mind``, the blocking findings of ``ears`` and a test of its claims.

Limits: the listening model cannot judge one file alone (``docs/research/AI-EAR.md``), and this question has not been
measured at all. An opinion here is a request for another version, never a verdict: every end is "not proven".
"""
from __future__ import annotations

import json
import logging
import os
import re
import zlib
from collections.abc import Callable
from dataclasses import asdict, dataclass, field, replace

import numpy as np

from . import audio_io, ear_audit, knowledge, loudness

ROUNDS = 2
MAX_REQUESTS = 6          # one intro or join: the first verdict, then two comparisons of two requests each, and one spare
BOTHERS = 3               # a fault under this severity (1 to 5) asks for nothing
ENTRY_LIMIT = 8           # pool entries in the brief
MAX_CLIP_S = 40.0         # each recording
GAP_S = 1.5               # silence between the two recordings of a pair
MODEL_ENV = "DJAI_REVIEWER_MODEL"
SET_SYMPTOMS = frozenset({"set_flat", "set_fatigue", "set_sameness", "wrong_neighbour", "tempo_gap", "weak_opening",
                          "weak_ending"})          # of a whole set: nothing to hear in a clip
CLIP_SYMPTOMS = tuple(s for s in knowledge.SYMPTOMS if s not in SET_SYMPTOMS)
LEVEL_TOPIC = "levels"
LEVEL_WORDS = re.compile(r"\b(loud\w*|quiet\w*|volume|lufs|decibels?|level (is )?(too )?(low|high))\b|\d\s*dB\b", re.I)
MEASURABLE = ("off_beat", "loop_seam")       # symptoms ``ear_audit`` can test in an intro under the same name
LOG = logging.getLogger(__name__)

QUESTION = """You are a second pair of ears on a DJ's work, a demanding club DJ who did not make it. {what} of {bars} bars \
follow{pair}. {facts}

Do not judge loudness or level: it is measured elsewhere{matched}.

Describe first: for each bar say in a few words what plays (drums, bass, melody, chords, voice). Then name the faults you \
hear, or none: many are fine, do not invent one. For each fault give the bar{which}, what it is, "severity" 1 (nobody would \
notice) to 5 (I would not play it), "symptom" (one of the names below) and "entries" (ids of the entries below it rests on, \
or none). {preference}

Symptoms:
{symptoms}

What to listen for, from producers, DJs and this DJ's employer (each entry has an id and says how it is known):

{knowledge}

JSON only: {{"bars":["1: ...", ...],"faults":[{{{recording}"bar":n,"what":"...","severity":n,"symptom":"...",\
"entries":["..."]}}],"better":{better}}}"""


class NotHeard(RuntimeError):
    """No usable answer. ``requests``: how many were sent."""

    def __init__(self, reason: str, requests: int = 0):
        super().__init__(reason)
        self.requests = requests


@dataclass(frozen=True, eq=False)
class Case:
    """What the reviewer is given. ``audio``: mono, at most ``MAX_CLIP_S`` used, bar 1 at its start. ``facts``: measured
    facts only, no name, title, reason or choice. ``bars``: bars in the clip. ``against``: the previous version of the same
    file or join, else an accepted reference of the same kind, else None."""

    audio: np.ndarray
    rate: int
    facts: dict
    bars: int
    styles: tuple[str, ...] = ()
    stage: str = "intro"
    against: np.ndarray | None = None


@dataclass(frozen=True)
class Fault:
    bar: int
    what: str
    severity: int
    symptom: str                          # one of ``CLIP_SYMPTOMS``, or "" when he named none of them
    entries: tuple[str, ...] = ()


@dataclass(frozen=True)
class Verdict:
    faults: tuple[Fault, ...]             # of the recording under review, the worst first
    better: str                           # "case", "against" or "none"
    bars: tuple[str, ...] = ()
    invented: tuple[str, ...] = ()        # entry ids he named that the pool does not hold
    other_faults: tuple[Fault, ...] = ()  # of the recording it was compared with
    level_claims: tuple[Fault, ...] = ()  # about loudness: set aside


@dataclass(frozen=True, eq=False)
class Version:
    """A version of the file or join. ``handle`` is the caller's own object for it."""

    audio: np.ndarray
    handle: object = None
    label: str = "first"


Ask = Callable[[bytes, str, Callable[[dict], dict]], tuple[dict, int]]


def model() -> str:
    return os.environ.get(MODEL_ENV, "").strip() or ear_audit.MODEL


def ask_model(wav: bytes, prompt: str, read: Callable[[dict], dict]) -> tuple[dict, int]:
    """``(answer, requests)`` from the listening model, one try. Raises ``NotHeard``."""
    allowed, reason = ear_audit.sending_allowed()
    if not allowed:
        raise NotHeard(reason)
    try:
        answer, usage = ear_audit.ask_gemini(model(), wav, prompt, tries=1, read=read)
    except ear_audit.EarUnavailable as exc:
        raise NotHeard(str(exc), 1) from exc
    return answer, int(usage.get("attempts", 1))


# --------------------------------------------------------------------------- what is sent
def _mono(audio: np.ndarray, rate: int) -> np.ndarray:
    return np.asarray(audio_io.to_mono(audio), np.float32)[: int(MAX_CLIP_S * rate)]


def matched(clips: list[np.ndarray], rate: int) -> list[np.ndarray]:
    """The clips at one loudness, the louder ones brought down. Unchanged when one is too short or silent to measure."""
    found = [loudness._lufs(c, rate) for c in clips]
    if any(v is None for v in found):
        return clips
    return [c * np.float32(10 ** ((min(found) - v) / 20)) for c, v in zip(clips, found)]


def _position(case: Case) -> int:
    """Where the recording under review stands in a pair: 1 or 2, from its own samples, so it tells nothing."""
    return 1 + (zlib.crc32(_mono(case.audio, case.rate).tobytes()) & 1)


def _wav(case: Case, position: int) -> bytes:
    clips = [_mono(case.audio, case.rate)]
    if case.against is not None:
        clips = matched([clips[0], _mono(case.against, case.rate)], case.rate)
        if position == 2:
            clips.reverse()
        clips = [clips[0], np.zeros(int(GAP_S * case.rate), np.float32), clips[1]]
    mono = np.concatenate(clips)
    return ear_audit.wav_bytes(mono, case.rate, 0.0, len(mono) / case.rate)


def brief_entries(case: Case, symptoms=(), with_cases: bool = True) -> list:
    """The pool entries of the stage that bear on what was measured, without the level topic. ``with_cases=False`` for an
    exam: the owner's cases would hand him the answer."""
    known = [s for s in symptoms if s in knowledge.SYMPTOMS or s in knowledge.CHECKS]
    styles = [s for s in case.styles if s in knowledge.STYLES]
    found = [e for e in knowledge.look_up(case.stage, known, 10_000, styles=styles) if e.topic != LEVEL_TOPIC]
    if known and len(found) < ENTRY_LIMIT:                  # nothing shares the symptom: still brief him on the stage
        found += [e for e in knowledge.look_up(case.stage, (), 10_000, styles=styles)
                  if e.topic != LEVEL_TOPIC and e not in found]
    found = found[:ENTRY_LIMIT]
    return found if with_cases else [replace(e, cases=()) for e in found]


def prompt_for(case: Case, symptoms=(), with_cases: bool = True) -> str:
    pair = case.against is not None
    facts = "; ".join(f"{k}: {v}" for k, v in case.facts.items())
    return QUESTION.format(
        what=("Two recordings" if pair else "A recording") + (" of an intro into a song," if case.stage == "intro"
                                                              else " of a transition between songs,"),
        bars=case.bars, pair=f" in one clip with {GAP_S:g} s of silence between them" if pair else "",
        facts=f"Measured: {facts}." if facts else "", matched=", and the two are matched" if pair else "",
        which=' and "recording" (1 or 2)' if pair else "",
        preference="Then say which of the two you would rather play: 1, 2, or 0 when neither is better." if pair
        else '"better" is 0.',
        symptoms="\n".join(f"- {s}: {knowledge.SYMPTOMS[s]}" for s in CLIP_SYMPTOMS),
        knowledge=knowledge.review_brief(brief_entries(case, symptoms, with_cases)),
        recording='"recording":n,' if pair else "", better="0, 1 or 2" if pair else "0")


# --------------------------------------------------------------------------- what comes back
def _checked(answer, pair: bool) -> dict:
    """``answer`` when it shows listening and, for a pair, a choice; else ``ValueError``."""
    if not isinstance(answer, dict) or not isinstance(answer.get("bars"), list) or not answer["bars"]:
        raise ValueError("no word on what plays: nothing shows that it listened")
    if not isinstance(answer.get("faults"), list):
        raise ValueError("no list of faults")
    better = answer.get("better", None if pair else 0)
    if pair and (isinstance(better, bool) or better not in (0, 1, 2)):
        raise ValueError("no choice between the recordings")
    return answer


def _reader(pair: bool) -> Callable[[dict], dict]:
    def read(data: dict) -> dict:
        text = data["choices"][0]["message"]["content"]
        return _checked(json.loads(re.search(r"\{.*\}", text, re.S).group(0)), pair)
    return read


def _faults(case: Case, items: list, position: int) -> dict:
    """The claimed faults, checked: without a usable bar or severity a fault is dropped."""
    mine, other, level, invented = [], [], [], []
    for item in items:
        if not isinstance(item, dict):
            continue
        bar, severity = item.get("bar"), item.get("severity")
        if not all(type(v) in (int, float) and float(v).is_integer() for v in (bar, severity)) or not 1 <= bar <= case.bars:
            continue
        ids = item.get("entries")
        named = [i for i in ids if isinstance(i, str)] if isinstance(ids, list) else []
        opened, unknown = knowledge.entries(named, len(named))
        invented += unknown
        symptom = item.get("symptom") if item.get("symptom") in CLIP_SYMPTOMS else ""
        fault = Fault(int(bar), str(item.get("what", ""))[:200], min(max(int(severity), 1), 5), symptom,
                      tuple(e.id for e in opened))
        if case.against is not None and item.get("recording") != position:
            if item.get("recording") in (1, 2):
                other.append(fault)
        elif symptom != "effect_too_loud" and LEVEL_WORDS.search(fault.what):
            level.append(fault)
        else:
            mine.append(fault)
    return {"faults": tuple(sorted(mine, key=lambda f: (-f.severity, f.bar))), "other_faults": tuple(other),
            "level_claims": tuple(level), "invented": tuple(dict.fromkeys(invented))}


def first_verdict(case: Case, ask: Ask = ask_model, *, symptoms=(), position: int | None = None,
                  with_cases: bool = True) -> Verdict:
    """One request. ``symptoms``: what was measured, to pick the entries. ``position``: where ``case.audio`` stands in a
    pair (else from its samples). Raises ``NotHeard``."""
    position = position or _position(case)
    pair = case.against is not None
    answer, _ = ask(_wav(case, position), prompt_for(case, symptoms, with_cases), _reader(pair))
    try:
        _checked(answer, pair)
    except ValueError as exc:
        raise NotHeard(str(exc), 1) from exc
    better = "none"
    if pair and answer["better"]:
        better = "case" if answer["better"] == position else "against"
    return Verdict(better=better, bars=tuple(str(b)[:200] for b in answer["bars"]), **_faults(case, answer["faults"], position))


def confirm(case: Case, fault: Fault | None, ask: Ask = ask_model, *, symptoms=()) -> bool:
    """The pair again in the other order: is ``case.audio`` preferred there too? ``fault`` is what the new version answers;
    it is never put in the question, which would tell him what is new. Raises ``NotHeard``."""
    if case.against is None:
        return False
    return first_verdict(case, ask, symptoms=symptoms, position=3 - _position(case)).better == "case"


def intro_claim(case: Case, fault: Fault) -> bool | None:
    """Do the numbers show a claim on an intro? None when code cannot judge it."""
    bpm, intro = case.facts.get("bpm"), case.facts.get("intro bars")
    if case.stage != "intro" or fault.symptom not in MEASURABLE or not bpm or not intro or fault.bar > intro:
        return None
    found = ear_audit.measure({"type": fault.symptom, "bar": fault.bar, "beat": 1.0}, _mono(case.audio, case.rate),
                              ear_audit.Geometry(float(bpm), int(intro), 0.0), case.rate)
    return {"confirmed": True, "not confirmed": False}.get(found["status"])


# --------------------------------------------------------------------------- the DJ's side and the rounds
def answer(faults: list[Fault], rebuild: Callable[[Fault], Version | str]) -> list[dict]:
    """A fix or a reason for each fault, the worst first, until one gives a new version: ``{"fault", "version", "reason"}``."""
    out = []
    for fault in faults:
        try:
            made = rebuild(fault)
        except Exception as exc:  # noqa: BLE001 - a failed rebuild keeps the version there was
            made = f"the rebuild failed ({type(exc).__name__}: {exc})"
        new = isinstance(made, Version)
        out.append({"fault": fault, "version": made if new else None, "reason": "" if new else str(made)})
        if new:
            break
    return out


@dataclass
class _Budget:
    ask: Ask
    limit: int
    sent: int = 0
    failed: list = field(default_factory=list)

    def __call__(self, wav: bytes, prompt: str, read: Callable[[dict], dict]) -> tuple[dict, int]:
        if self.sent >= self.limit:
            raise NotHeard(f"the budget of {self.limit} requests is spent")
        try:
            out, sent = self.ask(wav, prompt, read)
        except Exception as exc:
            self.sent += getattr(exc, "requests", 1)
            raise NotHeard(str(exc) if isinstance(exc, NotHeard) else f"{type(exc).__name__}") from exc
        self.sent += sent
        return out, sent


def _judged(checks: Callable, version: Version) -> tuple[tuple, list[str]]:
    """``((how many checks failed, the worst), their names)``; smaller is better. A check that cannot run is a failure."""
    try:
        found = checks(version.audio)
        return (len(found["failed"]), float(found["worst"])), list(found["failed"])
    except Exception as exc:  # noqa: BLE001 - not judged is not a pass
        return (1, float("inf")), [f"checks_not_run ({type(exc).__name__})"]


def review(case: Case, rebuild: Callable[[Fault], Version | str], ask: Ask, checks: Callable[[np.ndarray], dict], *,
           reasons=None, measure: Callable[[Case, Fault], bool | None] = intro_claim, limit: int = MAX_REQUESTS) -> dict:
    """``{"end", "version", "rounds", "disputed", "invented", "level_claims", "requests", "why"}``; never raises.
    ``version`` is the one to deliver. ``reasons``: the DJ's, added to the record after the first verdict and never sent."""
    first = Version(case.audio)
    out = {"end": "ok_with_note", "version": first, "rounds": [], "disputed": [], "invented": [], "level_claims": [],
           "requests": 0, "why": "not reviewed"}
    budget = _Budget(ask, limit)
    versions = [(first, *_judged(checks, first))]
    chosen, preferred = None, False
    try:
        verdict = first_verdict(case, budget, symptoms=versions[0][2])
        out["invented"] += verdict.invented
        out["level_claims"] += [asdict(f) for f in verdict.level_claims]
        out["first_verdict"] = {"faults": [asdict(f) for f in verdict.faults], "better": verdict.better,
                                "bars": list(verdict.bars)}
        if reasons is not None:
            out["dj_reasons"] = reasons
        left = []
        for fault in (f for f in verdict.faults if f.severity >= BOTHERS):
            try:
                shown = measure(case, fault)
            except Exception as exc:  # noqa: BLE001 - a claim that cannot be tested stays a claim
                LOG.warning("reviewer: a claim could not be measured (%s)", type(exc).__name__)
                shown = None
            (out["disputed"].append(asdict(fault)) if shown is False else left.append(fault))
        if not left:
            chosen, out["why"] = first, "no fault at severity 3 or more that the numbers leave standing"
            preferred = True
        else:
            out["why"] = "a fault was named and no version did better"
        current = first
        for _ in range(ROUNDS if left else 0):
            if not left:
                break
            replies = answer(left, rebuild)
            done = {id(r["fault"]) for r in replies}
            record = {"faults": [asdict(f) for f in left], "preferred": None,
                      "answers": [{"fault": asdict(r["fault"]), "version": r["version"].label if r["version"] else None,
                                   "reason": r["reason"]} for r in replies]}
            out["rounds"].append(record)
            left = [f for f in left if id(f) not in done]
            new, fault = replies[-1]["version"], replies[-1]["fault"]
            if new is None:
                break
            score, failed = _judged(checks, new)
            versions.append((new, score, failed))
            if score > next(s for v, s, _ in versions if v is current):
                record["preferred"] = False
                record["not_heard"] = "it fails more checks than the version there was"
                continue
            if budget.sent + 2 > budget.limit:
                out["why"] = f"no room for another comparison within {limit} requests"
                break
            pair = replace(case, audio=new.audio, against=current.audio)
            seen = first_verdict(pair, budget, symptoms=failed)
            out["invented"] += [i for i in seen.invented if i not in out["invented"]]
            record["preferred"] = seen.better == "case" and confirm(pair, fault, budget, symptoms=failed)
            if record["preferred"]:
                chosen, preferred, out["why"] = new, True, "a new version was preferred in both orders"
                break
    except NotHeard as exc:
        out["why"] = f"not reviewed: {exc}" if "first_verdict" not in out else f"the new version was not heard: {exc}"
        preferred = False
    except Exception as exc:  # noqa: BLE001 - the reviewer never takes the build down
        LOG.error("reviewer failed (%s)", type(exc).__name__)
        out["why"] = f"not reviewed: {type(exc).__name__}: {exc}"
        preferred = False
    if chosen is None:
        chosen = min(versions, key=lambda v: v[1])[0]          # the better checks; ``min`` keeps the first on a tie
    failed = next(f for v, _, f in versions if v is chosen)
    out["version"], out["requests"] = chosen, budget.sent
    if failed:
        out["end"], out["why"] = "hold", f"failed checks: {', '.join(failed)}; {out['why']}"
    else:
        out["end"] = "ok" if preferred else "ok_with_note"
    return out


# --------------------------------------------------------------------------- the intro of a groove build
def intro_case(attempt: dict, styles=(), facts: dict | None = None, reference: np.ndarray | None = None) -> Case:
    """An attempt of ``groove_build`` as the reviewer hears it: its intro and the first bars of the song."""
    from . import decide, groove_build             # deferred: ``groove_build`` imports this module

    edit = attempt["edit"]
    start, _, end = groove_build._ear_span(edit)
    mono = np.asarray(edit.audio.mean(axis=1), np.float32)[int(start * edit.rate):int(end * edit.rate)]
    known = {"bpm": edit.bpm, "intro bars": edit.intro_bars, "bar length": f"{240.0 / edit.bpm:.2f} s", **(facts or {})}
    return Case(mono, edit.rate, known, edit.intro_bars + decide.SONG_BARS, tuple(styles), "intro", reference)


def review_intro(best: dict, rebuild, rep: dict, *, ask: Ask = ask_model, reference: np.ndarray | None = None) -> dict:
    """``review`` over a build's attempt: ``rebuild`` is its ``groove_build.Rebuilder``. The account goes to
    ``rep["review"]`` and the trace; the attempt to go on with is returned. Never raises."""
    from . import decide, groove_build

    try:
        genre = str(rebuild.song.report.get("genre", "")).strip().lower()
        styles = (genre,) if genre in knowledge.STYLES else ()
        facts = {"style": styles[0]} if styles else {}
        if rebuild.song.report.get("language") == "ar":
            facts["vocals"] = "Arabic"
        case = intro_case(best, styles, facts, reference)
        attempts = {id(case.audio): best}
        count = 0

        def make(fault: Fault) -> Version | str:
            nonlocal count
            wanted = decide.ACTIONS.get(fault.symptom, decide.OTHER_PASSAGE)
            for action in dict.fromkeys((wanted, decide.OTHER_PASSAGE)):
                planned = rebuild.plan(action, best)
                if planned is None:
                    continue
                count += 1
                made = rebuild.build(f"review{count}_{action}", planned, best)
                if made is None:
                    continue
                audio = intro_case(made).audio
                attempts[id(audio)] = made
                return Version(audio, made, made["label"])
            return "nothing left to try for this fault"

        def checks(audio: np.ndarray) -> dict:
            attempt = attempts[id(audio)]                    # ``file_check`` and ``grid_view``, made when it was built
            return {"failed": [c.name for c in groove_build.failures(attempt["checks"])], "worst": attempt["score"][0]}

        with groove_build._stage(rep["trace"], "review") as line:
            found = review(case, make, ask, checks, reasons=rep.get("decision"))
            line.update(decision=found["end"], reason=found["why"])
        version = found.pop("version")
        chosen = version.handle or best
        rep["review"] = {**found, "version": chosen["label"], "model": model()}
        return chosen
    except Exception as exc:  # noqa: BLE001 - the reviewer never takes the build down
        LOG.error("reviewer failed (%s)", type(exc).__name__)
        rep["review"] = {"end": "ok_with_note", "why": f"not reviewed: {type(exc).__name__}: {exc}", "requests": 0,
                         "version": best.get("label")}
        return best


def delivery(rep: dict, deliver: str, reason: str | None) -> tuple[str, str | None]:
    """The build's own ``deliver`` with the review's note: it can turn "ok" into "ok_with_note", never anything into
    "hold", which is for the checks on the delivered file."""
    found = rep.get("review") or {}
    if deliver == "ok" and found.get("end") != "ok":
        return "ok_with_note", f"review: {found.get('why', 'not reviewed')}"
    return deliver, reason
