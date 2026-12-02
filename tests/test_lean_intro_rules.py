"""The rule registry (``djai.lean.intro_rules``) points at real code and real tests, and no source file under
``src/djai/lean`` is written for one song (owner's standing rule, 2 Dec 2026: every rule is general).
"""

from __future__ import annotations

import importlib
import re
from pathlib import Path

import pytest

from djai.lean.intro_rules import RULES

ROOT = Path(__file__).resolve().parents[1]
LEAN = ROOT / "src" / "djai" / "lean"
TESTS = ROOT / "tests"

# Songs of this project's test sets. They may appear as evidence in docs/ and tests/, never in src/.
SONG_NAMES = (
    "Heseeny",
    "Men_Gheir",
    "Men Gheir",
    "Garee2a",
    "Narein",
    "Track06",
    "Track07",
    "El_Hob",
    "El Hob",
    "TUL8TE",
)


def resolve(path: str):
    """Import the longest module prefix of ``path`` and getattr the rest."""
    parts = path.split(".")
    for i in range(len(parts) - 1, 0, -1):
        try:
            obj = importlib.import_module(".".join(parts[:i]))
        except ModuleNotFoundError:
            continue
        for name in parts[i:]:
            obj = getattr(obj, name)
        return obj
    raise ImportError(path)


def test_every_rule_has_the_required_fields_and_unique_ids():
    assert RULES
    for r in RULES:
        assert set(r) == {"id", "ledger", "statement", "implemented_by", "tests"}, r
        assert re.fullmatch(r"DJAI-\d+", r["ledger"]), r
        assert (
            r["statement"].endswith(".")
            and r["tests"]
            and all(isinstance(t, str) for t in r["tests"])
        )
    assert len({r["id"] for r in RULES}) == len(RULES)


@pytest.mark.parametrize("rule", RULES, ids=lambda r: r["id"])
def test_implemented_by_resolves(rule):
    assert resolve(rule["implemented_by"]) is not None


@pytest.mark.parametrize("rule", RULES, ids=lambda r: r["id"])
def test_listed_tests_exist_and_are_not_empty(rule):
    for name in rule["tests"]:
        f = TESTS / name
        assert f.is_file() and f.stat().st_size > 0, f"{rule['id']}: {name}"


def test_the_decided_rules_are_all_registered():
    ledgers = {r["ledger"] for r in RULES}
    assert {
        "DJAI-011",
        "DJAI-314",
        "DJAI-315",
        "DJAI-316",
        "DJAI-317",
        "DJAI-318",
        "DJAI-319",
        "DJAI-321",
        "DJAI-322",
        "DJAI-323",
    } <= ledgers


def test_generality_guard_no_song_name_in_the_source():
    """A comment or constant written for one song is a one-off; case facts belong in data files."""
    hits = []
    for f in sorted(LEAN.rglob("*.py")):
        text = f.read_text(encoding="utf-8", errors="ignore").lower()
        hits += [f"{f.relative_to(ROOT)}: {n}" for n in SONG_NAMES if n.lower() in text]
    assert not hits, (
        "song names in src (use a generic description, keep evidence in docs/ or tests/): "
        + "; ".join(hits)
    )


def test_the_guard_would_catch_a_song_name(tmp_path):
    f = tmp_path / "x.py"
    f.write_text("# fixed for track06 only\n", encoding="utf-8")
    assert any(n.lower() in f.read_text().lower() for n in SONG_NAMES)
