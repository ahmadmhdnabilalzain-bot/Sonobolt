"""The reviewer: a second role that hears the finished audio and names what is wrong, without the DJ's reasons (DJAI-527).

``first_verdict`` sends one clip (two with a silence between them when there is something to compare with), the measured
facts, one line per symptom and ``knowledge.review_brief``. It never gets the DJ's reasons or choice, and is not told which
recording is new: ``Case`` has no field for them, and the order of a pair follows from the audio alone. ``confirm`` asks
the pair again in the other order; a preference counts only when both orders agree. ``review`` runs at most ``ROUNDS``
rounds and ends ``ok``, ``ok_with_note`` or ``hold``.

A real song is heard only with ``owner_heard`` (``--owner-heard``, DJAI-476: new renders go to the owner first); without
it nothing is rendered or sent. Even then this is report only: the build he heard is judged, faults and proposed fixes are
written down, and nothing is rebuilt or sent again unless ``hear_rebuilds`` (``--hear-rebuilds``, ``owner_gate``). With a folder of accepted recordings (``pick_reference``) the first verdict is a comparison;
without one the result says "single file, weak evidence".

The measured checks stand above this: a failed hard check ends ``hold`` whatever is said here, and nothing said here can
end ``hold``. Level is never judged by ear (DJAI-499): the clips of a pair are matched in loudness, the question says not to
judge it, level entries are left out of the brief and a claim about loudness is set aside (found by words, so an unusual
wording passes; it can then only ask for another version).

Audio leaves only through ``ear_audit.ask_gemini``, under ``ear_audit.sending_allowed``. ``DJAI_REVIEWER_MODEL`` names the
model (default the DJ's, ``ear_audit.MODEL``).

``review`` takes any ``rebuild``, ``checks`` and ``measure``. ``review_intro`` hands in a groove build's; ``review_joins``
runs after ``dj_mind.think``: each join is rendered by itself, the joins ``transition_judge`` rates lowest go first, a
fix is the next candidate of ``dj_mind``, the checks are the blocking findings of ``ears`` at that join, and the requests
are what ``dj_mind`` left of its mix budget. A join that ends ``hold`` is written down and the mix still renders.

Limits: the listening model cannot judge one file alone (``docs/research/AI-EAR.md``), and this question has not been
measured at all. An opinion here is a request for another version, never a verdict: every end is "not proven". A join is
judged on a two-song render without the master, so its levels are close to the mix's, not the delivered file's, and no
limit of ``ears`` was checked on such an excerpt.
"""
from __future__ import annotations

import csv
import json
import logging
import math
import os
import re
import tempfile
import zlib
from collections.abc import Callable
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path

import numpy as np
import soundfile as sf
import soxr

from . import SAMPLE_RATE, audio_io, dj_mind, ear_audit, knowledge, loudness, owner_gate
from .mix import deck as md
from .reason import rules

ROUNDS = 2
MAX_REQUESTS = 6          # one intro or join: the first verdict, then two comparisons of two requests each, and one spare
BOTHERS = 3               # a fault under this severity (1 to 5) asks for nothing
ENTRY_LIMIT = 8           # pool entries in the brief
MAX_CLIP_S = 40.0         # each recording
GAP_S = 1.5               # silence between the two recordings of a pair
MODEL_ENV = "DJAI_REVIEWER_MODEL"
REFERENCE_LIST = "references.csv"     # in the references folder: file,bpm,stage,intro_bars,style
TEMPO_CLASS_BPM = 8.0                 # a reference within this is of the same tempo class (a first guess)
SINGLE_FILE = "single file, weak evidence"
SET_SYMPTOMS = frozenset({"set_flat", "set_fatigue", "set_sameness", "wrong_neighbour", "tempo_gap", "weak_opening",
                          "weak_ending"})          # of a whole set: nothing to hear in a clip
CLIP_SYMPTOMS = tuple(s for s in knowledge.SYMPTOMS if s not in SET_SYMPTOMS)
LEVEL_TOPIC = "levels"
LEVEL_WORDS = re.compile(r"\b(loud\w*|quiet\w*|volume|lufs|decibels?|level (is )?(too )?(low|high))\b|\d\s*dB\b", re.I)
MEASURABLE = ("off_beat", "loop_seam")       # symptoms ``ear_audit`` can test in an intro under the same name
# The symptoms ``ears`` measures at a join, as (the critic that must have run, its finding codes).
JOIN_CLAIMS = {"off_beat": ("beats", ("flam", "beat_slip")), "bass_clash": ("clash", ("double_bass",))}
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


# --------------------------------------------------------------------------- accepted references
def references_problem(folder: str | Path) -> str | None:
    """Why ``folder`` cannot be used, or None. It holds private recordings: never inside a Git checkout."""
    folder = Path(folder).resolve()
    if any((p / ".git").exists() for p in (folder, *folder.parents)):
        return "the references folder is inside a Git checkout: keep private recordings outside it"
    if not (folder / REFERENCE_LIST).is_file():
        return f"no {REFERENCE_LIST} in the references folder"
    return None


def pick_reference(folder: str | Path | None, stage: str, bpm: float, styles=(), *, exclude=()) -> tuple | None:
    """``(mono, rate)`` of the accepted recording of ``stage`` nearest in kind: the same tempo class first, then the same
    style, then the nearest tempo. ``stage`` "intro" rows give their intro and the first bars of the song, "mix" rows the
    whole clip. ``exclude``: files under review. None when the folder has nothing usable; never raises."""
    if folder is None:
        return None
    try:
        if why := references_problem(folder):
            raise ValueError(why)
        from . import decide, groove_finish              # deferred: only this needs them

        with open(Path(folder) / REFERENCE_LIST, newline="", encoding="utf-8") as f:
            rows = [r for r in csv.DictReader(f) if (r.get("stage") or "intro") == stage]
        banned = {Path(p).resolve() for p in exclude}
        rows = [r for r in rows if (Path(folder) / r["file"]).resolve() not in banned]

        def order(row):
            gap = abs(float(row["bpm"]) - bpm)
            return gap > TEMPO_CLASS_BPM, (row.get("style") or "").lower() not in styles, gap, row["file"]

        for row in sorted(rows, key=order):
            path = Path(folder) / row["file"]
            if not path.is_file():
                continue
            mono = audio_io.load(path, ear_audit.SAMPLE_RATE).mean(axis=1)
            if stage == "intro":
                start = int(groove_finish.PREROLL_S * ear_audit.SAMPLE_RATE)
                bars = int(row["intro_bars"]) + decide.SONG_BARS
                mono = mono[start:start + int(bars * 240.0 / float(row["bpm"]) * ear_audit.SAMPLE_RATE)]
            return mono, ear_audit.SAMPLE_RATE
    except Exception as exc:  # noqa: BLE001 - a reference is a help, never a reason to stop
        LOG.warning("reviewer: no reference used (%s: %s)", type(exc).__name__, exc)
    return None


def against_reference(case: Case, folder, *, exclude=()) -> Case:
    """``case`` compared with an accepted reference of its kind, when the folder holds one."""
    found = pick_reference(folder, case.stage, float(case.facts.get("bpm") or 0.0), case.styles, exclude=exclude)
    if found is None:
        return case
    mono, rate = found
    return replace(case, against=np.asarray(soxr.resample(mono, rate, case.rate), np.float32))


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
           reasons=None, measure: Callable[[Case, Fault], bool | None] = intro_claim, limit: int = MAX_REQUESTS,
           hear_rebuilds: bool = False, propose: Callable[[Fault], str] | None = None) -> dict:
    """``{"end", "version", "rounds", "disputed", "invented", "level_claims", "requests", "why"}``; never raises.
    ``version`` is the one to deliver. ``reasons``: the DJ's, added to the record after the first verdict and never sent.
    ``case.audio`` is taken as the build the owner heard. Without ``hear_rebuilds`` it is the only one: ``rebuild`` is not
    called, ``propose(fault)`` says in words what would be tried, and ``why`` says "report only"."""
    first = Version(case.audio)
    out = {"end": "ok_with_note", "version": first, "rounds": [], "disputed": [], "invented": [], "level_claims": [],
           "requests": 0, "why": "not reviewed"}
    budget = _Budget(ask, limit)
    versions = [(first, *_judged(checks, first))]
    chosen, preferred = None, False
    try:
        verdict = first_verdict(case, budget, symptoms=versions[0][2])
        out["evidence"] = SINGLE_FILE if case.against is None else "compared with an accepted recording"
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
        blocked = owner_gate.refusal(True, new_audio=True, hear_rebuilds=hear_rebuilds)
        if blocked and left:
            out["why"] = "a fault was named"
            out["rounds"].append({"faults": [asdict(f) for f in left], "preferred": None,
                                  "answers": [{"fault": asdict(f), "version": None, "reason": blocked,
                                               "proposed": propose(f) if propose else ""} for f in left]})
            left = []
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
                left.insert(0, fault)                            # still open: the next round may try another version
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
            left.insert(0, fault)
    except NotHeard as exc:
        out["why"] = f"not reviewed: {exc}" if "first_verdict" not in out else f"the new version was not heard: {exc}"
        preferred = False
    except Exception as exc:  # noqa: BLE001 - the reviewer never takes the build down
        LOG.error("reviewer failed (%s)", type(exc).__name__)
        out["why"] = f"not reviewed: {type(exc).__name__}: {exc}"
        preferred = False
    if chosen is None:
        chosen = min(versions, key=lambda v: v[1])[0]          # the better checks; ``min`` keeps the first on a tie
    if "first_verdict" in out and not hear_rebuilds:
        out["why"] += f"; {owner_gate.REPORT_ONLY}"
    if out.get("evidence") == SINGLE_FILE:
        out["why"] += f"; {SINGLE_FILE}"
    failed = next(f for v, _, f in versions if v is chosen)
    out["version"], out["requests"] = chosen, budget.sent
    if failed:
        out["end"], out["why"] = "hold", f"failed checks: {', '.join(failed)}; {out['why']}"
    else:
        out["end"] = "ok" if preferred else "ok_with_note"
    return out


# --------------------------------------------------------------------------- the intro of a groove build
def intro_case(attempt: dict, styles=(), facts: dict | None = None) -> Case:
    """An attempt of ``groove_build`` as the reviewer hears it: its intro and the first bars of the song."""
    from . import decide, groove_build             # deferred: ``groove_build`` imports this module

    edit = attempt["edit"]
    start, _, end = groove_build._ear_span(edit)
    mono = np.asarray(edit.audio.mean(axis=1), np.float32)[int(start * edit.rate):int(end * edit.rate)]
    known = {"bpm": edit.bpm, "intro bars": edit.intro_bars, "bar length": f"{240.0 / edit.bpm:.2f} s", **(facts or {})}
    return Case(mono, edit.rate, known, edit.intro_bars + decide.SONG_BARS, tuple(styles), "intro")


def review_intro(best: dict, rebuild, rep: dict, *, ask: Ask = ask_model, owner_heard: bool = False,
                 references: str | Path | None = None, hear_rebuilds: bool = False) -> dict:
    """``review`` over a build's attempt: ``rebuild`` is its ``groove_build.Rebuilder``. The account goes to
    ``rep["review"]`` and the trace; the attempt to go on with is returned. Never raises."""
    from . import decide, groove_build

    blocked = owner_gate.refusal(owner_heard) if ask is ask_model else None
    # the deciding step put another version in place of the one that was built: that is new audio
    if not blocked and (rep.get("decision") or {}).get("outcome") == "replaced":
        blocked = owner_gate.refusal(True, new_audio=True, hear_rebuilds=hear_rebuilds)
    if blocked:
        rep["review"] = {"end": "ok_with_note", "why": f"not reviewed: {blocked}", "requests": 0,
                         "version": best.get("label")}
        return best
    try:
        genre = str(rebuild.song.report.get("genre", "")).strip().lower()
        styles = (genre,) if genre in knowledge.STYLES else ()
        facts = {"style": styles[0]} if styles else {}
        if rebuild.song.report.get("language") == "ar":
            facts["vocals"] = "Arabic"
        case = against_reference(intro_case(best, styles, facts), references)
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
            found = review(case, make, ask, checks, reasons=rep.get("decision"), hear_rebuilds=hear_rebuilds,
                           propose=lambda f: decide.DOES[decide.ACTIONS.get(f.symptom, decide.OTHER_PASSAGE)])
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


# --------------------------------------------------------------------------- the joins of a mix
@dataclass(frozen=True, eq=False)
class Join:
    """One version of a join by itself: what is heard, and what ``ears`` finds there."""

    audio: np.ndarray
    findings: tuple[dict, ...] = ()       # at this join only
    rating: float | None = None           # ``transition_judge``'s, lower is worse
    failed_critics: tuple[str, ...] = ()


def render_join(a, b, shape, *, rate: int = SAMPLE_RATE, overlap: int = 8) -> Join:
    """The clip of ``dj_mind.join_clip`` (the same bars, rendered the same way), with ``ears`` run over the render before it
    is thrown away: ``join_clip`` keeps only the sound."""
    from . import ears                                  # deferred: the critics and the renderer are only needed here
    from .mix import plan, render

    exit_bar = a.exit_bar if a.exit_bar is not None else len(a.bar_frames) - 1
    start = max(0, exit_bar - 8 - dj_mind.LEAD_BARS)
    end = min(md.cue_bar(b) + 8, len(b.bar_frames) - 1)
    ta = dj_mind._bars(a, start, min(exit_bar + 1, len(a.bar_frames) - 1), exit_bar=exit_bar - start)
    tb = dj_mind._bars(b, 0, end, exit_bar=None, exit_stems=None)
    planned = plan([ta, tb], overlap=overlap, allow_cuts=True, techniques=[shape], rate=rate)
    skip = int(ta.bar_frames[max(0, exit_bar - start - 8)])
    with tempfile.TemporaryDirectory() as tmp:
        render([ta, tb], planned, tmp, rate=rate, master=False)
        audio, _ = sf.read(Path(tmp) / "mix.wav", start=skip, dtype="float32", always_2d=True)
        report = ears.critique(tmp, write=False)
    seams = report.get("seams") or []
    first, last = (seams[0]["overlap_start_s"] - 0.5, seams[0]["handover_s"] + 0.5) if seams else (math.inf, -math.inf)
    here = tuple(f for f in report["findings"] if (f.get("where") or {}).get("seam") == 0
                 or (f.get("time_s") is not None and first <= f["time_s"] <= last))
    rated = (report.get("transitions") or {}).get("joins") or [{}]
    return Join(audio.mean(axis=1), here, rated[0].get("rating"), tuple(report.get("critics_failed") or ()))


def join_checks(join: Join) -> dict:
    """The blocking findings of ``ears`` at the join, and the worst of them. A critic that did not run is not a pass."""
    from .ears.report import BLOCK, effective

    bad = [f for f in join.findings if effective(f) >= BLOCK]
    return {"failed": [f["code"] for f in bad] + [f"not_run_{c}" for c in join.failed_critics],
            "worst": max((effective(f) for f in bad), default=0.0)}


def join_claim(join: Join, fault: Fault) -> bool | None:
    """Do the critics show a claim on this join? None when they do not measure it or did not run."""
    critic, codes = JOIN_CLAIMS.get(fault.symptom, (None, ()))
    if critic is None or critic in join.failed_critics:
        return None
    return any(f.get("code") in codes for f in join.findings)


def join_candidates(a, b, row: dict, note: dict, current, previous: list[str], *, regular_only: bool = True,
                    total_joins: int = 1, want=None) -> list[tuple[str, object]]:
    """``[(name, shape)]`` still to try for a join: other details of the regular transition, or, when every technique is
    open, ``dj_mind.candidates``. None where the mixer cuts whatever is asked."""
    if (note.get("mixer_plays") or {}).get("technique", "regular") != "regular" or "facts" not in row:
        return []
    if regular_only:
        found = list(dj_mind.REGULAR_VERSIONS.items())
    else:
        _, facts = dj_mind._facts_of(row)
        decision = rules.decide(facts, rules.SetState(previous=tuple(previous), total_joins=total_joins,
                                                      want=want or rules.LONG_PLAY,
                                                      rejected=tuple(row.get("rejected_by_dry_run") or ())))
        found = dj_mind.candidates(decision, facts, a, b)
        if current.semitones:          # a pitch the chooser applied to the incoming deck holds for every version
            found = [(n, replace(s, semitones=current.semitones, bed_harmony_out=current.bed_harmony_out)) for n, s in found]
    return [(n, s) for n, s in found if s != current]


def _join_case(a, b, row: dict, join: Join, rate: int) -> Case:
    facts = {"bpm": round(float(a.bpm), 1), "next song's bpm": round(float(b.bpm), 1)}
    measured = row.get("facts") or {}
    for key, name in (("gap_pct", "tempo gap in %"), ("entry_db", "next song enters, dB against the leaving one")):
        if measured.get(key) is not None:
            facts[name] = measured[key]
    bars = max(1, math.ceil(len(join.audio) / rate / (240.0 / a.bpm) - 0.25))
    return Case(join.audio, rate, facts, bars, dj_mind.styles_of((a, b)), "mix")


def review_joins(decks: list, shapes: list, acct: dict, *, ask: Ask = ask_model, rate: int = SAMPLE_RATE, overlap: int = 8,
                 regular_only: bool = True, render: Callable[..., Join] = render_join, owner_heard: bool = False,
                 references: str | Path | None = None, hear_rebuilds: bool = False) -> tuple[list, dict]:
    """``review`` over the joins ``dj_mind.think`` decided, the worst rated first: ``(shapes, account)``, the account with
    ``reviewer`` added and the rows of changed joins updated. Never raises."""
    shapes, acct = list(shapes), dict(acct)
    spent = int((acct.get("dj_mind") or {}).get("requests", 0))
    left = max(0, dj_mind.MAX_REQUESTS_PER_MIX - spent)
    account = acct["reviewer"] = {"model": model(), "requests": 0, "joins": [], "why": ""}
    if ask is ask_model:                                        # nothing may leave: render nothing
        allowed, reason = ear_audit.sending_allowed()
        if blocked := owner_gate.refusal(owner_heard) or (None if allowed else reason):
            account["why"] = f"not reviewed: {blocked}"
            return shapes, acct
    try:
        rows = acct["joins"] = [dict(r) for r in acct["joins"]]
        notes = (acct.get("dj_mind") or {}).get("joins") or [{}] * len(rows)
        heard: dict[int, Join] = {}
        for k in range(len(rows)):
            try:
                heard[k] = render(decks[k], decks[k + 1], shapes[k], rate=rate, overlap=overlap)
            except Exception as exc:  # noqa: BLE001 - one join never costs the others, nor the mix
                account["joins"].append({"join": k, "end": "ok_with_note", "requests": 0,
                                         "why": f"not reviewed: it could not be rendered ({type(exc).__name__})"})
        for k in sorted(heard, key=lambda k: (heard[k].rating is None, heard[k].rating or 0.0, k)):
            if account["requests"] >= left:
                account["joins"].append({"join": k, "end": "ok_with_note", "requests": 0,
                                         "why": "not reviewed: the mix's listening budget is spent"})
                continue
            try:
                entry = _review_join(k, decks, shapes, rows, notes, heard[k], ask, rate, overlap, regular_only, render,
                                     min(MAX_REQUESTS, left - account["requests"]), acct.get("targets"), references, hear_rebuilds)
            except Exception as exc:  # noqa: BLE001 - as above
                LOG.error("reviewer: join %d not reviewed (%s)", k, type(exc).__name__)
                entry = {"join": k, "end": "ok_with_note", "requests": 0, "why": f"not reviewed: {type(exc).__name__}: {exc}"}
            account["requests"] += entry["requests"]
            account["joins"].append(entry)
            if entry["end"] == "hold":
                LOG.warning("reviewer: join %d still fails a measured check: %s", k, entry["why"])
        acct["family_counts"] = {fam: sum(s.family == fam for s in shapes) for fam in sorted({s.family for s in shapes})}
        acct["bass_held_joins"] = f"{sum(s.bass_in_bars > 0 for s in shapes)} of {len(shapes)}"
    except Exception as exc:  # noqa: BLE001 - the reviewer never takes the mix down
        LOG.error("reviewer failed on the joins (%s)", type(exc).__name__)
        account["why"] = f"not reviewed: {type(exc).__name__}: {exc}"
    return shapes, acct


def _review_join(k: int, decks: list, shapes: list, rows: list, notes: list, first: Join, ask: Ask, rate: int,
                 overlap: int, regular_only: bool, render: Callable[..., Join], limit: int, want, references,
                 hear_rebuilds: bool) -> dict:
    """Join ``k``: its account; a better version is put in ``shapes`` and ``rows``."""
    a, b, row = decks[k], decks[k + 1], rows[k]
    case = against_reference(_join_case(a, b, row, first, rate), references)
    versions = {id(case.audio): first}
    options = join_candidates(a, b, row, notes[k], shapes[k], [r.get("chosen", "") for r in rows[:k]],
                              regular_only=regular_only, total_joins=len(rows), want=want)

    def rebuild(fault: Fault) -> Version | str:
        if not options:
            return "no other version of this join can play"
        name, shape = options.pop(0)
        join = render(a, b, shape, rate=rate, overlap=overlap)
        versions[id(join.audio)] = join
        return Version(join.audio, (name, shape), name)

    reasons = {key: notes[k].get(key) for key in ("choice", "why") if notes[k].get(key)}
    found = review(case, rebuild, ask, lambda audio: join_checks(versions[id(audio)]), reasons=reasons or None,
                   measure=lambda c, f: join_claim(versions[id(c.audio)], f), limit=limit, hear_rebuilds=hear_rebuilds,
                   propose=lambda f: ", ".join(n for n, _ in options) or "no other version of this join can play")
    version = found.pop("version")
    if version.handle:
        name, shape = version.handle
        shapes[k] = shape
        regular = name in dj_mind.REGULAR_VERSIONS
        row.update(chosen="regular" if regular else name, rule="reviewer", family=shape.family,
                   bass_in_bars=shape.bass_in_bars, semitones=shape.semitones,
                   reason="Another version after the second role's review.", **({"variant": name} if regular else {}))
    return {"join": k, "rating": first.rating, **found, "version": version.label}
