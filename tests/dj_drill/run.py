"""Run the drill: ask the DJ the tasks, mark what he writes by measurement, keep everything outside Git.

    DJAI_DJ_MODEL=<his pinned model> PYTHONPATH=src python tests/dj_drill/run.py --out <folder outside the repository>

``--dry`` prints the first question and asks nobody. ``--answers FILE`` marks saved answers again, with no call.
He is reached through ``structure.dj_doors`` only, with his usual brief. He sees a number for each task, never its id
or control."""
from __future__ import annotations

import argparse
import json
import logging
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tests")]

from dj_drill import all_tasks  # noqa: E402
from dj_drill.core import BASE, Task, mark  # noqa: E402
from dj_drill.songs import PITCH, songs  # noqa: E402

log = logging.getLogger("dj_drill")

RULES = """THIS IS A DRILL, NOT A MIX. Nobody will hear it. Each task below asks for one thing on the decks. Write it with the
booth's own means. The songs are made-up test sounds, so write what is asked even where your taste would say otherwise,
and change nothing the task does not ask for. There is no rehearsing, no pre-flight and no decisions list here.

Answer with one JSON object and nothing else:
{"answers": {"1": {"score": {...the whole score, changed as the task asks...},
                   "use": "one or two sentences: when you would use this in a real mix, and when you would not"},
             "2": {...}}}"""


def sheet() -> str:
    """The facts about the made-up songs."""
    facts = "\n".join(
        f"song {no}: {bpm:g} BPM, 32 bars, 4/4, first downbeat at its start. Every beat a kick, beats 2 and 4 a snare-like "
        "tick, a held bass, a held chord (instrumental). One sung word of 0.6 s on beat 1 of every bar; it is the only "
        "sound of the vocal and works as a scratch cue." for no, (bpm, *_) in PITCH.items())
    return ("THE SONGS\n" + facts + "\nsong 04 is tuned 35 cents sharp of the others.\n"
            "song 05: as song 01, but its word lasts 0.3 s and comes on every beat.\n"
            "Plays are named by their id: (a) is the play with id \"a\", usually the old song; (b) the new one.")


def question(batch: list[tuple[int, Task]]) -> str:
    asks = "\n\n".join(f"TASK {n}: {t.text}\nThe score you start from: {json.dumps(t.start or BASE)}" for n, t in batch)
    return "\n\n".join((RULES, sheet(), asks))


def answers(said: str) -> dict:
    """``{number: {"score", "use"}}`` from his reply; empty when it cannot be read."""
    found = re.search(r"\{.*\}", said, re.S)
    try:
        out = json.loads(found.group(0))["answers"] if found else {}
    except (ValueError, KeyError, TypeError):
        return {}
    return out if isinstance(out, dict) else {}


def marked(tasks: list[Task], given: dict, made: dict) -> list[dict]:
    """One row per task; ``given`` is ``{task id: {"score", "use"}}``."""
    rows = []
    for t in tasks:
        a = given.get(t.id)
        row = {"id": t.id, "control": t.control, "answered": False, "used": False, "plays": False, "measured": False,
               "findings": [], "use": ""}
        if isinstance(a, dict) and isinstance(a.get("score"), dict):
            got = mark(t, a["score"], made)
            row.update(answered=True, used=got["control"], plays=got["plays"], measured=got["measured"],
                       findings=got["findings"], use=a.get("use", ""))
        rows.append(row)
    return rows


def right(row: dict) -> bool:
    return row["used"] and row["measured"]


def summary(rows: list[dict]) -> str:
    lines = [f"{len(rows)} tasks, {sum(r['answered'] for r in rows)} answered, "
             f"{sum(map(right, rows))} with the right control and measured right"]
    for r in rows:
        if right(r):
            continue
        why = "no answer" if not r["answered"] else "; ".join(
            ([] if r["used"] else ["another control"]) + [f"{f[0]} {f[2]}".strip() for f in r["findings"] if not f[1]])
        lines.append(f"  {r['id']} [{r['control']}]: {why}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, required=True, help="folder outside the repository")
    ap.add_argument("--batch", type=int, default=6, help="tasks in one call")
    ap.add_argument("--only", nargs="*", help="task ids or controls")
    ap.add_argument("--calls", type=int, help="stop after this many calls")
    ap.add_argument("--answers", type=Path, help="mark these saved answers again, no call")
    ap.add_argument("--dry", action="store_true", help="print the first question and stop")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    out = args.out.resolve()
    if out == ROOT or ROOT in out.parents:
        ap.error("--out must be outside the repository (answers are not committed)")
    tasks = [t for t in all_tasks() if not args.only or t.id in args.only or t.control in args.only]
    batches = [list(enumerate(tasks[i:i + args.batch], i + 1)) for i in range(0, len(tasks), args.batch)]
    if args.dry:
        log.info("%s", question(batches[0]))
        return 0
    out.mkdir(parents=True, exist_ok=True)
    saved = out / "answers.json"
    given = json.loads((args.answers or saved).read_text(encoding="utf-8")) if (args.answers or saved).is_file() else {}
    if not args.answers:
        model = os.environ.get("DJAI_DJ_MODEL", "").strip()
        if not model:
            ap.error("DJAI_DJ_MODEL is not set: the DJ's model is pinned and never guessed")
        from djai.lean.booth import dj
        from djai.lean.structure import dj_doors

        door = dj_doors.door(model)
        if door is None:
            return 2
        brief, calls = dj.system(), 0
        for batch in batches:
            batch = [(n, t) for n, t in batch if t.id not in given]      # a second run asks only what is missing
            if not batch or calls == args.calls:
                continue
            calls += 1
            said = door(brief, question(batch))
            (out / f"reply-{batch[0][0]:03d}-{args.batch}.txt").write_text(said, encoding="utf-8")
            got = answers(said)
            given.update({t.id: got[str(n)] for n, t in batch if str(n) in got})
            saved.write_text(json.dumps(given, indent=1), encoding="utf-8")
            (out / f"spent-{batch[0][0]:03d}-{args.batch}.json").write_text(json.dumps(door.spent[-1:]), encoding="utf-8")
            if missing := [t.id for n, t in batch if str(n) not in got]:      # cut or out of form: no more calls
                log.warning("stopped: %d of %d tasks came back without an answer: %s", len(missing), len(batch), missing)
                break
    rows = marked(tasks, given, songs())
    (out / "marks.json").write_text(json.dumps(rows, indent=1, default=str), encoding="utf-8")
    log.info("%s", summary(rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())
