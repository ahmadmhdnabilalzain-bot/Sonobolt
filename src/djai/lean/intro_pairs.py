"""A second reader for what the measures flag: the listener picks between two clips, and is asked both ways round.

``confirm`` is for the DJ round: one question about one kind of fault, over the finished file's bars and the plan's
render of the same bars, asked in both orders. A finding counts only when both answers name the same clip, so an answer
that goes by position never counts.

``run`` is the trial of that reading (``intros trap --pairs``), on the made songs of ``intro_pair_set``: each of the two
songs gives five pairs with a planted fault, the same five without one, and one pair of a clip with itself; 22 pairs,
44 requests. The pass mark (``MARK``), the questions, the pairs, the clips' digests and the money limits are written to
``mark.json`` before the first request; a folder whose mark differs is refused. A request that was paid for is never
sent again in the same folder, whether or not it was answered.

With Google's listener (``DJAI_LISTENER=google``) the money rules differ, and its mark says so. After
``PRICE_REQUESTS`` requests the trial goes on only if their cost plus the cheaper of them for each of the others stays
under ``MAX_RUN_USD`` and the cap, so one long answer does not end it. A reply dearer than its reservation does not stop
the run: later requests reserve at least that much, and go out while they fit under the cap. A refused request (HTTP 4xx)
ends the run, as does a first answer that cannot be read or names another model.

Money: one request at most per question; ``song_budget.Ledger`` reserves each request's worst before it goes out, under
a cap of ``MAX_RUN_USD`` at most per folder. The trial stops after ``PROBE`` requests if one of them cost over
``PROBE_USD`` (Qwen). A reply dearer than its reservation is still billed, and stops the run (Qwen).

Limits: two made songs and one draw, so a pass is weak evidence and says nothing about real recordings. By chance alone
an answer at random of three confirms a given clip in one pair of nine.
"""
from __future__ import annotations

import hashlib
import json
import random
import re
from pathlib import Path

from . import ear_audit, intro_ear, intro_pair_set, intro_trap
from .listen_api import google

KINDS = {"voice": "In which recording is a voice singing?",
         "level": "In which recording is the sound clearly louder?",
         "beat": "In which recording is a beat skipped or missing?",
         "melody": "In which recording is there an extra melody?",
         "late": "In which recording is a drum hit late?"}
KIND_OF = {"voice_left_in": "voice", "level_jump": "level", "beat_cut": "beat", "second_melody": "melody",
           "late_beat": "late"}                  # ``intro_trap``'s planted faults
FORM = 'Listen to the two recordings. {question} Answer 1, 2 or neither, as JSON only: {{"choice": "1"}}, ' \
       '{{"choice": "2"}} or {{"choice": "neither"}}.'
CHOICES = ("1", "2", "neither")
CONFIRMED, NOT_CONFIRMED = "confirmed", "not_confirmed"
MAX_RUN_USD = 1.0
PROBE, PROBE_USD = 4, 0.02
PRICE_REQUESTS = 2                               # Google only: after these the whole trial's cost is projected
NO_ANSWER_EVER = ("the answer came from another model", "the answer could not be read")   # of the first request
FOLDER = "pairs"
ORDERS = ("ab", "ba")                            # which clip is recording 1
IDENTICAL = ("voice_left_in", "beat_cut")        # the question of each song's clip-with-itself pair
MARK = (f"every planted {', '.join(intro_trap.COARSE)} of both songs is confirmed for the faulted clip; no finding on "
        "any clean pair (unfaulted or identical); every request is answered; the late beat is reported only")


def prompt(kind: str) -> str:
    """The whole question of ``kind``: the same whichever clip comes first."""
    return FORM.format(question=KINDS[kind])


def read_choice(data: dict) -> dict:
    """``{"choice": "1" | "2" | "neither"}`` from a chat reply; raises on anything else."""
    found = json.loads(re.search(r"\{.*\}", data["choices"][0]["message"]["content"], re.S).group(0))
    choice = str(found["choice"]).strip().lower()
    if choice not in CHOICES:
        raise ValueError("the choice is not 1, 2 or neither")
    return {"choice": choice}


def _ask(door: intro_ear.Door, kind: str, first: bytes, second: bytes, tag: str) -> tuple[str, dict]:
    """``(choice, usage)``. Raises ``ear_audit.EarUnavailable``."""
    answer, usage = door.ask(intro_ear.model_name(), [first, second], prompt(kind), tries=1, read=read_choice, tag=tag)
    return answer["choice"], usage


def named(choice: str | None, order: str) -> str | None:
    """The clip an answer names: "a", "b" or "neither"; None when there was no answer."""
    if choice is None or choice == "neither":
        return choice
    return order[int(choice) - 1]


def finding(first: str | None, second: str | None) -> str | None:
    """The clip both orders named ("a" or "b"), or None."""
    return first if first == second and first in ("a", "b") else None


def confirm(finished_clip: bytes, reference_clip: bytes, kind: str, door: intro_ear.Door) -> str:
    """Does the listener hear in the finished file what a measure flagged there? ``"confirmed"`` or ``"not_confirmed"``.

    ``finished_clip`` and ``reference_clip``: WAV bytes of the same bars (about two) of the finished file and of the
    plan's render, at matching levels. ``kind``: a key of ``KINDS``. ``door``: an ``intro_ear.Door`` with both money
    caps; two requests are paid at most, none when asked before. Confirmed when both orders name the finished clip;
    for ``"level"``, which can be off either way, when both name the same clip. Raises ``ear_audit.EarUnavailable``
    when a question is not answered: that is not "not_confirmed"."""
    if kind not in KINDS:
        raise ValueError(f"unknown kind {kind!r}; choose from {', '.join(KINDS)}")
    clips = {"a": finished_clip, "b": reference_clip}
    said = [named(_ask(door, kind, clips[o[0]], clips[o[1]], f"confirm:{o}")[0], o) for o in ORDERS]
    found = finding(*said)
    return CONFIRMED if found == "a" or (kind == "level" and found) else NOT_CONFIRMED


def pairs(made: list[dict]) -> list[dict]:
    """The 22 pairs of ``intro_pair_set.build``: clip "a" is the finished file's, "b" the reference (in an identical
    pair, the same clip again). ``want``: what the pass needs, None for no finding."""
    out = []
    for n, clips in enumerate(made, 1):
        for fault, kind in KIND_OF.items():
            for group in ("faulted", "untouched"):
                out.append({"id": f"{n}-{group}-{fault}", "song": n, "kind": kind, "fault": fault,
                            "group": "clean" if group == "untouched" else group,
                            "a": clips[group][fault], "b": clips["reference"][fault],
                            "want": "a" if group == "faulted" else None})
        fault = IDENTICAL[n - 1]
        clip = clips["untouched"][fault]
        out.append({"id": f"{n}-identical", "song": n, "kind": KIND_OF[fault], "fault": fault, "group": "identical",
                    "a": clip, "b": clip, "want": None})
    return out


def _google() -> bool:
    return intro_ear.model_name() == google.MODEL


def mark(trial: list[dict]) -> dict:
    """Everything that may not change once an answer is in."""
    return {"passes_when": MARK, "model": intro_ear.model_name(), "gap_s": intro_ear.GAP_S, "joined": intro_ear.JOINED,
            "questions": {kind: prompt(kind) for kind in KINDS}, "orders": list(ORDERS),
            "money": {"max_run_usd": MAX_RUN_USD,
                      **({"price_requests": PRICE_REQUESTS, "over_reservation": "goes on"} if _google()
                         else {"probe_requests": PROBE, "probe_usd": PROBE_USD})},
            "pairs": [{**{k: p[k] for k in ("id", "kind", "group", "want")},
                       **{k: hashlib.sha256(p[k]).hexdigest()[:16] for k in ("a", "b")}} for p in trial]}


def _write(path: Path, value) -> None:
    part = path.with_name(f"{path.name}.part")
    part.write_text(json.dumps(value, indent=1), encoding="utf-8")
    part.replace(path)


def _spent(folder: Path) -> tuple[int, float]:
    """``(paid requests, US$)`` of this folder's ledger."""
    path = folder / intro_ear.LEDGER
    if not path.exists():
        return 0, 0.0
    data = json.loads(path.read_text())
    return sum(song["requests"] for song in data["songs"].values()), float(data["run_usd"])


def _dear(records: list[dict]) -> bool:
    return len(records) >= PROBE and any(r["cost_usd"] > PROBE_USD for r in records[:PROBE])


def _stop(records: list[dict], total: int, cap: float) -> str:
    """Why no further request goes out, or "". ``total``: the requests of the whole trial."""
    if not _google():
        return f"one of the first {PROBE} requests cost over US${PROBE_USD:g}" if _dear(records) else ""
    if len(records) >= PRICE_REQUESTS:                               # from those requests alone: judged once
        first = [r["cost_usd"] for r in records[:PRICE_REQUESTS]]
        projected = sum(first) + (total - PRICE_REQUESTS) * min(first)
        if projected >= min(cap, MAX_RUN_USD):
            return f"the whole trial is projected at US${projected:.2f}, not under US${min(cap, MAX_RUN_USD):g}"
    return ""


def score(pair: dict, answers: dict) -> dict:
    """A table row. ``answers``: order -> choice (None: not answered)."""
    said = {o: named(answers.get(o), o) for o in ORDERS}
    found = finding(*said.values())
    heard = all(v is not None for v in said.values())
    return {**{k: pair[k] for k in ("id", "song", "kind", "fault", "group", "want")},
            "answers": {o: answers.get(o) for o in ORDERS}, "named": said, "finding": found, "heard": heard,
            "confirmed": found is not None, "ok": heard and found == pair["want"]}


def passes(rows: list[dict]) -> bool:
    return all(r["heard"] and (r["ok"] or (r["group"] == "faulted" and r["fault"] in intro_trap.REPORTED)) for r in rows)


def run(out_dir: str | Path, run_cap_usd: float = 0.0, rng: random.Random | None = None) -> dict:
    """The trial under ``<out_dir>/pairs``: ``{"passed", "stopped", "rows", "requests", "cost_usd", "records"}``, also
    written to ``result.json`` there. Raises ``intro_trap.Refused`` before anything is asked."""
    if not 0 < run_cap_usd <= MAX_RUN_USD:
        raise intro_trap.Refused(f"--run-cap-usd must be given, over 0 and at most {MAX_RUN_USD:g}: nothing is sent")
    folder = Path(out_dir) / FOLDER
    folder.mkdir(parents=True, exist_ok=True)
    trial = pairs(intro_pair_set.build())
    fixed, kept = mark(trial), folder / "mark.json"
    if kept.exists():
        if json.loads(kept.read_text(encoding="utf-8")) != fixed:
            raise intro_trap.Refused(f"this folder was tried under another pass mark, question or clip ({kept}): "
                                     "nothing is moved after answers were seen")
    else:
        _write(kept, fixed)                                                  # before anything is asked
    log = folder / "requests.json"
    records = json.loads(log.read_text(encoding="utf-8")) if log.exists() else []
    done = {r["request"]: r["choice"] for r in records}
    order = [(pair, o) for pair in trial for o in ORDERS]
    (rng or random.SystemRandom()).shuffle(order)
    stopped = ""
    for pair, o in order:
        request = f"{pair['id']}:{o}"
        if request in done:
            continue
        stopped = _stop(records, len(order), run_cap_usd)
        if stopped:
            break
        door = intro_ear.Door(folder, pair["id"], "pairs", run_cap_usd, run_cap_usd, over_goes_on=_google())
        before, choice, why, cost = _spent(folder), None, "", 0.0
        try:
            choice, usage = _ask(door, pair["kind"], pair[o[0]], pair[o[1]], request)
            cost = usage.get("cost_usd") or 0.0
        except ear_audit.EarUnavailable as exc:
            why = str(exc)
        after = _spent(folder)
        if after[0] > before[0]:
            cost = after[1] - before[1]
        elif choice is None:
            stopped = why                                                    # nothing was sent: no point going on
            break
        records.append({"request": request, "choice": choice, "cost_usd": round(cost, 6), "why": why})
        done[request] = choice
        _write(log, records)
        if _google() and (why.startswith("HTTP 4") or (len(records) == 1 and why in NO_ANSWER_EVER)):
            stopped = why
            break
    if not stopped and len(done) < len(order):
        stopped = _stop(records, len(order), run_cap_usd)
    rows = [score(p, {o: done.get(f"{p['id']}:{o}") for o in ORDERS}) for p in trial]
    found = {"passed": not stopped and passes(rows), "stopped": stopped, "rows": rows, "requests": len(records),
             "cost_usd": round(_spent(folder)[1], 6), "records": records,
             "choices": {c: sum(r["choice"] == c for r in records) for c in CHOICES}}
    _write(folder / "result.json", found)
    return found


def table(found: dict) -> str:
    """One line a pair: the clip each order named, and whether the pair is confirmed; then the totals."""
    words = {"a": "finished", "b": "reference", "neither": "neither", None: "-"}
    rows = found["rows"]
    lines = [f"{'pair':<28}{'ask':<8}{'finished 1st':<14}{'ref. 1st':<11}result"]
    for r in rows:
        name = dict(words, b="copy") if r["group"] == "identical" else words
        result = "not heard" if not r["heard"] else (
            f"confirmed ({name[r['finding']]})" if r["confirmed"] else "not confirmed")
        lines.append(f"{r['id']:<28}{r['kind']:<8}{name[r['named']['ab']]:<14}{name[r['named']['ba']]:<11}{result}")
    coarse = [r for r in rows if r["group"] == "faulted" and r["fault"] in intro_trap.COARSE]
    late = [r for r in rows if r["group"] == "faulted" and r["fault"] in intro_trap.REPORTED]
    clean = [r for r in rows if r["group"] != "faulted"]
    lines.append(f"coarse faults confirmed {sum(r['ok'] for r in coarse)} of {len(coarse)}; findings on clean pairs "
                 f"{sum(r['confirmed'] for r in clean)} of {len(clean)}; not heard {sum(not r['heard'] for r in rows)}")
    lines.append(f"apart from the pass: late beat confirmed {sum(r['ok'] for r in late)} of {len(late)}")
    lines.append("answers given: " + ", ".join(f'"{c}" {n}' for c, n in found["choices"].items()))
    lines.append(f"requests {found['requests']}; cost US${found['cost_usd']:.4f}"
                 + (f"; stopped: {found['stopped']}" if found["stopped"] else ""))
    lines.append("PASSED" if found["passed"] else "NOT PASSED")
    return "\n".join(lines)
