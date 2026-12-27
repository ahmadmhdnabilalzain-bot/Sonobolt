"""The canary harness: the real pool is never written, arms differ only by their entries, and the score follows the pass mark."""
from __future__ import annotations

import importlib.util
import json
import tomllib
from pathlib import Path

from djai.lean import knowledge

ROOT = Path(__file__).parents[1]
spec = importlib.util.spec_from_file_location("canary", ROOT / "tools/qa/canary.py")
canary = importlib.util.module_from_spec(spec)
spec.loader.exec_module(canary)
CASES = tomllib.loads((ROOT / "tools/qa/canary_intro.toml").read_text(encoding="utf-8"))


def _mind(prompt):
    """Names and follows an invented entry whenever it sees one in the list, else answers nothing special."""
    ids = [e["id"] for e in CASES["entry"] if f"[{e['id']}]" in prompt]
    if '{"ids"' in prompt:
        return json.dumps({"ids": ids}), {"pinned": True}
    return json.dumps({"choice": "A", "beat": "none", "melody": "as it is", "entries": ids}), {"pinned": True}


def test_the_arms_and_the_score(tmp_path):
    before = sorted(p.name for p in knowledge.FOLDER.glob("*.toml"))
    result = canary.run(CASES, tmp_path, _mind, workers=2)
    assert sorted(p.name for p in knowledge.FOLDER.glob("*.toml")) == before
    sizes = result["pool_sizes"]
    assert sizes["test"] == sizes["real"] + 6 and sizes["none"] == 0 and result["requests"] == 60
    assert not any(e["id"] in {r["id"] for r in CASES["entry"]} for e in [{"id": x.id} for x in knowledge.pool()])
    assert result["wrongly_used"] == 6 and not result["passed"]                   # this mind uses it everywhere
    assert result["table"]["real/applies"]["named"] == 0 and result["table"]["test/applies"]["named"] == 6


def test_an_answer_from_another_model_is_asked_again(tmp_path):
    seen = []

    def mind(prompt):
        seen.append(1)
        return '{"choice":"A"}', {"pinned": len(seen) > 1}

    ask = canary.Asker(mind, tmp_path / "log", 5)
    assert ask("t", "p") == {"choice": "A"} and (ask.used, ask.repeated) == (2, 1)


def test_the_cases_pair_each_entry_and_fix_the_mark():
    pairs = [(c["canary"], c["applies"]) for c in CASES["case"]]
    assert len(pairs) == 12 and len(set(pairs)) == 12 and CASES["pass_mark"]["found_and_followed_at_least"] == 5
    assert all(knowledge._entry(e, "habits") for e in CASES["entry"])


def test_reach_runs_the_products_own_functions_and_leaves_the_pool_as_it_was(tmp_path):
    other = importlib.util.spec_from_file_location("canary_reach", ROOT / "tools/qa/canary_reach.py")
    reach = importlib.util.module_from_spec(other)
    other.loader.exec_module(reach)
    cases = tomllib.loads((ROOT / "tools/qa/canary_reach.toml").read_text(encoding="utf-8"))

    def mind(prompt):
        return json.dumps({"ids": [e["id"] for e in cases["entry"] if f"[{e['id']}]" in prompt], "order": None}), {"pinned": True}

    before = len(knowledge.pool())
    result = reach.run(cases, tmp_path, mind, workers=2)
    for stage in ("mix", "set"):
        got = result["stages"][stage]
        assert got["opened_applying"] == 6 and got["named_real_arm"] == 0 and got["requests"] == 24
    assert len(knowledge.pool()) == before and knowledge.FOLDER.name == "topics"
