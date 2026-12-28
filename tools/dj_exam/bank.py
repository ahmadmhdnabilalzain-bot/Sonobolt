"""The question bank: loading, checking and sealing. The bank itself is never in Git (the repository is public).

A bank is JSON: ``{"items": [{"id", "form", "kind", "question", "choices": [4 texts], "answer": 0-3, "source", "quote"}]}``.
``kind`` is ``sourced`` (the key rests on ``quote`` from the page at ``source``) or ``computed`` (arithmetic; ``quote`` holds
the working). Forms are different question sets taken before and after a knowledge upgrade.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

KINDS = ("sourced", "computed")
FIELDS = {"id", "form", "kind", "question", "choices", "answer", "source", "quote"}


def check(items: list[dict]) -> list[str]:
    """Every fault found, as text; empty when the bank is usable."""
    faults, seen, questions = [], set(), set()
    for item in items:
        name = item.get("id", "?")
        if set(item) != FIELDS:
            faults.append(f"{name}: fields differ {sorted(set(item) ^ FIELDS)}")
            continue
        if name in seen:
            faults.append(f"{name}: id used twice")
        seen.add(name)
        if item["question"] in questions:
            faults.append(f"{name}: question used twice")
        questions.add(item["question"])
        choices = item["choices"]
        if len(choices) != 4 or len(set(choices)) != 4:
            faults.append(f"{name}: needs four different choices")
        if item["answer"] not in (0, 1, 2, 3):
            faults.append(f"{name}: answer is not 0-3")
        if item["kind"] not in KINDS:
            faults.append(f"{name}: unknown kind")
        if not item["quote"] or (item["kind"] == "sourced" and not item["source"].startswith("https://")):
            faults.append(f"{name}: the key has no support")
    return faults


def load(path: Path) -> list[dict]:
    """The items of the bank at ``path``; ``ValueError`` with every fault."""
    items = json.loads(Path(path).read_text(encoding="utf-8"))["items"]
    if faults := check(items):
        raise ValueError("; ".join(faults))
    return items


def seal(path: Path) -> str:
    """SHA-256 of the file: committed before any run, so that a later change of a question or key shows."""
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()
