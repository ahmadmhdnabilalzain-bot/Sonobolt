"""The CI's fast tier is dealt over parallel jobs: together they must run every test, each once."""
import importlib.util
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("root_conftest", ROOT / "conftest.py")
root_conftest = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(root_conftest)


def test_every_test_is_in_exactly_one_part_and_the_parts_are_alike_in_size():
    ids = [f"tests/test_a.py::test_{i}[x-{i % 7}]" for i in range(3000)]
    sizes = [sum(root_conftest.in_part(i, f"{k}/3") for i in ids) for k in (1, 2, 3)]
    assert sum(sizes) == len(ids) and all(sum(root_conftest.in_part(i, f"{k}/3") for k in (1, 2, 3)) == 1 for i in ids)
    assert min(sizes) > 900


@pytest.mark.parametrize("part", ["0/3", "4/3"])
def test_a_part_that_does_not_exist_is_refused(part):
    with pytest.raises(pytest.UsageError):
        root_conftest.in_part("tests/test_a.py::test_x", part)


def test_the_workflow_runs_all_the_parts_it_divides_by():
    text = (ROOT / ".github/workflows/lean-tests.yml").read_text(encoding="utf-8")
    parts = [int(v) for v in re.search(r"part: \[([\d, ]+)\]", text).group(1).split(",")]
    of = int(re.search(r"DJAI_TEST_PART: \$\{\{ matrix.part \}\}/(\d+)", text).group(1))
    assert parts == list(range(1, of + 1))
    assert 'test "$RESULT" = success' in text


def test_the_full_tier_runs_all_the_parts_it_divides_by():
    full = (ROOT / ".github/workflows/lean-tests.yml").read_text(encoding="utf-8").split("\n  test-full:\n")[1].split("\n  test-full-e2e:\n")[0]
    parts = [int(v) for v in re.search(r"part: \[([\d, ]+)\]", full).group(1).split(",")]
    of = int(re.search(r"DJAI_TEST_PART: \$\{\{ matrix.part \}\}/(\d+)", full).group(1))
    assert parts == list(range(1, of + 1)) and "fail-fast: false" in full and '-m "not slow"' not in full
