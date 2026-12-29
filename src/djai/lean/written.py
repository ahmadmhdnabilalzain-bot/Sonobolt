"""Questions in words go to the DJ agent through files (DJAI-541, 542), never to a paid model.

``ask`` returns the answer in ``<name>.answer.json``. Without one it writes ``<name>.question.txt`` and raises
``Waiting``; an answer that is not the form asked for raises ``Refused``. Both are ``BaseException``: no stage's catch-all
may turn a missing answer into a result. The name is the song's number and a digest of the question, so a changed
question is asked again.

    python -m djai.lean.written OUT_DIR      lists the questions of every song still waiting
"""
from __future__ import annotations

import hashlib
import json
import sys
from collections.abc import Callable
from pathlib import Path

FOLDER = "questions"
ASKED, ANSWER = ".question.txt", ".answer.json"
HEAD = ("Answer in the file {name} in this folder: one JSON object in the form asked for at the end, and nothing else.\n"
        "{rule}\n")


class Stop(BaseException):
    """The step cannot go on. ``status``: the command's exit status."""

    status = 1


class Waiting(Stop):
    status = 3


class Refused(Stop):
    status = 4


def ask(folder: str | Path, label: str, question: str, check: Callable[[dict], dict]) -> dict:
    """``check`` raises ``ValueError`` with the reason when the object is not the answer asked for."""
    folder = Path(folder)
    name = f"{label}-{hashlib.sha256(question.encode()).hexdigest()[:12]}"
    asked, answered = folder / f"{name}{ASKED}", folder / f"{name}{ANSWER}"
    if not answered.exists():
        folder.mkdir(parents=True, exist_ok=True)
        head = HEAD.format(name=answered.name, rule="Use only what is written below.")
        asked.write_text(f"{head}\n{question}\n", encoding="utf-8")
        raise Waiting(f"waiting for the DJ's answer: {asked}")
    try:
        answer = json.loads(answered.read_text(encoding="utf-8"))
        if not isinstance(answer, dict):
            raise ValueError("not a JSON object")
        return check(answer)
    except (OSError, ValueError) as exc:
        raise Refused(f"answer refused, {answered}: {exc}") from exc


def pending(out_dir: str | Path) -> list[Path]:
    """The question files of a run that have no answer file yet."""
    folder = Path(out_dir) / FOLDER
    return sorted(p for p in folder.glob(f"*{ASKED}")
                  if not p.with_name(p.name.removesuffix(ASKED) + ANSWER).exists())


if __name__ == "__main__":
    for path in pending(sys.argv[1]):
        print(path)
