"""The owner's fifty steps (docs/PRODUCER-FIFTY-STEPS.md, DJAI-699) against the code: what the table cites exists, and the
empty cells are exactly the known ones, so that the list of gaps can only shrink.

It cannot tell whether a named tool does the step well, or whether a state is honest: those are read by a person.
"""
from __future__ import annotations

import importlib
import re
from pathlib import Path

from djai.lean import knowledge
from djai.lean.producer import checks

ROOT = Path(__file__).resolve().parents[1]
PERSON, STATES = "a person's step", ("works", "partly", "built, not wired", "missing", "a person's step")
# step: the cells nobody has filled yet. Take a pair away when it is filled; never add one.
GAPS = {"knowledge": {4, 5, 7, 14, 32, 33, 41},
        "tool": {49},
        "check": {4, 5, 49}}


def _rows() -> list[dict]:
    names = ("no", "what", "words", "knowledge", "tool", "check", "state")
    out = []
    for line in (ROOT / "docs" / "PRODUCER-FIFTY-STEPS.md").read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if line.startswith("|") and len(cells) == len(names) and cells[0].isdigit():
            out.append({**dict(zip(names, cells)), "no": int(cells[0])})
    return out


def test_all_fifty_are_there_and_every_state_is_one_of_the_five():
    rows = _rows()
    assert [r["no"] for r in rows] == list(range(1, 51))
    wrong = [(r["no"], r["state"]) for r in rows if not r["state"].startswith(STATES)]
    assert not wrong, wrong


def test_the_empty_cells_are_the_known_gaps_and_no_more():
    rows = [r for r in _rows() if not r["state"].startswith(PERSON)]
    for cell, known in GAPS.items():
        assert {r["no"] for r in rows if not r[cell]} == known, f"{cell}: fill the table, then shrink GAPS; never grow it"


def test_a_step_that_works_names_its_tool():
    assert not [r["no"] for r in _rows() if r["state"].startswith("works") and not r["tool"]]


def test_the_knowledge_named_is_in_the_pool():
    ids = [i.strip() for r in _rows() for i in r["knowledge"].split(",") if i.strip()]
    assert not knowledge.entries(ids, limit=1000)[1]


def test_the_checks_and_their_proofs_exist():
    """The check cells hold line names only (the producer reads them every time he plans); the proofs are one table below."""
    page = (ROOT / "docs" / "PRODUCER-FIFTY-STEPS.md").read_text(encoding="utf-8")
    proofs = dict(re.findall(r"^\| `(\w+)` \| (test_\w+) \|$", page, re.MULTILINE))
    tests = "\n".join(p.read_text(encoding="utf-8") for p in sorted((ROOT / "tests").glob("test_lean_producer_checks*.py")))
    for line, test in proofs.items():
        assert line in checks.NAMES, line
        assert f"\ndef {test}(" in tests, test
    for r in _rows():
        named = re.findall(r"`(\w+)`", r["check"])
        assert r["check"] == ", ".join(f"`{n}`" for n in named), (r["no"], "write the checks as `name`, `name`")
        assert not [n for n in named if n not in proofs], (r["no"], "every check needs its row in the proofs table")


def test_the_functions_named_as_tools_exist():
    producer = Path(checks.__file__).parent
    for r in _rows():
        for module, rest in re.findall(r"`([a-z_]+)\.([A-Za-z_.]+)`", r["tool"]):
            if not (producer / f"{module}.py").is_file():
                continue                                          # a sound family ("reverb.gated") or the splitter
            found = importlib.import_module(f"djai.lean.producer.{module}")
            for name in rest.split("."):
                assert hasattr(found, name), (r["no"], f"{module}.{rest}")
                found = getattr(found, name)
