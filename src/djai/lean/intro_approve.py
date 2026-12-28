"""The one verdict on a built intro (DJAI-655): approved, rejected or undecided, by whom, on which evidence.

What each listener heard of the delivered version is read from the build's record. A named fault of severity 3 or more, a
"would not play it", a fault of the finished-file check or a failed file check blocks approval. The DJ agent then answers
in writing (``written``) whether it stands and what the engine changes: at most ``MAX_VERSIONS`` versions, then
approved or rejected. A failed file check cannot be approved away. An approval counts for nothing until the listener
has passed the trap set (``intro_trap``) in the run folder.

Limits: the listeners have not been shown to hear faults; a verdict is not a person's acceptance.
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from pathlib import Path

from . import decide, ear_audit
from .listen_api import qwen

APPROVED, REJECTED, UNDECIDED = "approved", "rejected", "undecided"
MAX_VERSIONS = 3                    # the delivered build and two more the DJ asked for
DJ, REVIEWER, MP3, CODE = "DJ listener", "reviewer", "finished-file check", "code measurement"
LISTENERS = (DJ, REVIEWER, MP3)
TRAP_FILE = "trap.json"
QUESTION = """You are the DJ agent. Nobody else hears these intros: you decide. Intro of song {label}, version {number} of \
at most {limit}.

Named against it:
{named}

Decide in writing whether it stands, and what is changed. The engine can do only these:
{actions}

"stands": false only when what is named is wrong or does not matter (say why). "change": one action, to have the next \
version built, or "none"; "stands": true with "none" rejects the intro.
JSON only: {{"stands":true or false,"change":"...","why":"..."}}"""


def heard_of(rep: dict, label: str, ear: dict | None = None) -> list[dict]:
    """``[{"who", "plays", "faults": [{"bar", "what", "severity"}]}]`` for the version ``label``: ``plays`` None when
    that listener is not asked it; ``CODE`` entries are measurements, not a listener."""
    found = []

    def add(who: str, faults, plays: bool | None = None) -> None:
        found.append({"who": who, "plays": plays, "faults": [
            {"bar": f.get("bar"), "what": str(f.get("what") or f.get("type") or "a fault"), "severity": f.get("severity")}
            for f in faults]})

    for step in (rep.get("decision") or {}).get("steps", []):
        if step.get("version") == label and step.get("plays") is not None:
            add(DJ, step.get("problems", []), step["plays"])
    review = rep.get("review") or {}
    if review.get("first_verdict") and review.get("version") == label:
        add(REVIEWER, review["first_verdict"].get("faults", []))
    for round_ in review.get("rounds", []):
        for side, faults, paid in (("chosen", "faults", 0), ("other", "other_faults", 1)):
            if round_.get(side) == label and round_.get("orders"):
                add(REVIEWER, [f for o in round_["orders"] for f in o.get(faults, [])],
                    any(o["paid"][paid] for o in round_["orders"]))
    found += [h for h in rep.get("asked_blind", []) if h.get("version") == label]
    if ear:
        faults = [f for f in ear.get("findings", []) if ear_audit.is_fault(f)]
        measured = [f for f in faults if f.get("status") == "measured only"]
        if ear.get("status") in ("heard_ok", "heard_faults"):
            add(MP3, [f for f in faults if f not in measured])
        if measured:
            add(CODE, measured)
    return found


def heard(found: list[dict]) -> list[str]:
    """The listeners that heard the version."""
    return [who for who in LISTENERS if any(h["who"] == who for h in found)]


def both_roles(found: list[dict]) -> bool:
    return {DJ, REVIEWER} <= set(heard(found))


def blockers(found: list[dict]) -> list[str]:
    """What stands between this version and an approval, one line each."""
    lines = []
    for h in found:
        if h["plays"] is False:
            lines.append(f"{h['who']}: would not play it")
        for f in h["faults"]:
            if h["who"] in (DJ, REVIEWER) and (f["severity"] or 0) < decide.BOTHERS:
                continue
            lines.append(f"{h['who']}: bar {f['bar']}: {f['what']} (severity {f['severity']})")
    return list(dict.fromkeys(lines))


def question(label: str, number: int, named: list[str], actions: list[str]) -> str:
    offered = "\n".join(f"- {a}: {decide.DOES[a]}" for a in actions) or "- nothing more: no version or action is left"
    return QUESTION.format(label=label, number=number, limit=MAX_VERSIONS, named="\n".join(f"- {n}" for n in named),
                           actions=offered)


def checker(actions: list[str]) -> Callable[[dict], dict]:
    def check(answer: dict) -> dict:
        stands, change, why = answer.get("stands"), answer.get("change"), answer.get("why")
        if not isinstance(stands, bool) or change not in (*actions, "none") or not (isinstance(why, str) and why.strip()):
            raise ValueError(f'not the form asked for ("stands": true or false; "change": one of '
                             f'{", ".join((*actions, "none"))}; "why": a text)')
        if change != "none" and not stands:
            raise ValueError('a change is asked for only when something stands ("stands": true)')
        return {"stands": stands, "change": change, "why": why.strip()[:600]}
    return check


def verdict(label: str, found: list[dict], unmet: list[str], written: dict | None) -> dict:
    """``written``: the DJ agent's answer on this version, if one was asked. ``unmet``: the failed file checks."""
    named, listeners = blockers(found), heard(found)
    evidence = [f"heard by the {who}" for who in listeners] + named + [f"file check: {u}" for u in unmet]
    if written and written["change"] == "none":
        evidence.append(f"the DJ's written answer: {'stands' if written['stands'] else 'does not stand'}: {written['why']}")
    if unmet and not (written and written["change"] != "none"):
        decision, by, why = REJECTED, "DJ" if written and written["stands"] else "checks", "; ".join(unmet)
    elif not listeners:
        decision, by, why = UNDECIDED, None, "no listener heard this version"
    elif written:
        if written["change"] != "none":
            decision, by, why = UNDECIDED, None, f"the DJ asked for {written['change']}, which could not be built"
        else:
            decision, by, why = (REJECTED if written["stands"] else APPROVED), "DJ", written["why"]
    elif named:
        decision, by, why = UNDECIDED, None, "the DJ's written decision is needed: " + "; ".join(named)
    else:
        decision, by, why = APPROVED, "listener", "no fault at severity 3 or more, and no refusal"
    return {"decision": decision, "by": by, "why": why, "evidence": evidence, "version": label}


def verdict_unheard(label: str, found: list[str], unmet: list[str], written: dict) -> dict:
    """The DJ agent's decision from the measured sheet: ``found`` and ``unmet`` as they were shown to it."""
    decision = REJECTED if unmet or written["stands"] else APPROVED
    if written["change"] != "none":
        decision = UNDECIDED
    why = written["why"] if written["change"] == "none" else f"asked for {written['change']}, which could not be built"
    return {"decision": decision, "by": "DJ" if decision != UNDECIDED else None, "heard": False, "version": label,
            "why": "NOT HEARD by any listener or person: " + ("; ".join(unmet) if unmet else why),
            "evidence": ["NOT HEARD: decided from measurements", *found, *(f"file check: {u}" for u in unmet),
                         f"the DJ's written answer: {written['why']}"]}


def _mark() -> str:
    """What a trap-set pass holds for: the listener and the DJ's question."""
    return hashlib.sha256(f"{qwen.MODEL}\0{decide.QUESTION}".encode()).hexdigest()[:12]


def record_trap(out_dir: str | Path, passed: bool) -> None:
    (Path(out_dir) / TRAP_FILE).write_text(json.dumps({"passed": passed, "mark": _mark()}), encoding="utf-8")


def trap_status(out_dir: str | Path) -> str:
    """"passed", "failed" or "not run" for the listener and question in use now."""
    try:
        found = json.loads((Path(out_dir) / TRAP_FILE).read_text(encoding="utf-8"))
        return ("passed" if found["passed"] is True else "failed") if found["mark"] == _mark() else "not run"
    except (OSError, ValueError, KeyError, TypeError):
        return "not run"


def apply_trap(rep: dict, out_dir: str | Path, governs: bool) -> None:
    """Say on ``rep["verdict"]`` whether an approval counts. ``governs`` (the DJ decides): ``deliver`` follows the
    verdict, holding anything but a counted approval."""
    found = rep["verdict"]
    if found.get("heard") is False:                          # decided from measurements: no listener to have passed
        found.update(trap_set=trap_status(out_dir), counts=True,
                     note="nobody has heard this file: decided from measurements")
        rep["decided_by"] = "agent"
        rep["deliver"], rep["deliver_reason"] = (("ok_with_note", found["note"]) if found["decision"] == APPROVED
                                                 else ("hold", f"{found['decision']}: {found['why']}"))
        return
    status = found["trap_set"] = trap_status(out_dir)
    found["counts"] = found["decision"] != APPROVED or status == "passed"
    found["note"] = "" if found["counts"] else (f"the listener has not passed the trap set ({status}): this approval "
                                                "counts for nothing")
    if not governs:
        return
    rep["decided_by"] = "agent"
    if found["decision"] != APPROVED or not found["counts"]:
        rep["deliver"], rep["deliver_reason"] = "hold", found["note"] or f"{found['decision']}: {found['why']}"
    else:
        reason = rep.get("reason")
        rep["deliver"], rep["deliver_reason"] = ("ok_with_note", reason) if reason else ("ok", None)
