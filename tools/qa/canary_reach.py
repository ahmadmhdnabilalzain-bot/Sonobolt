"""Canary test of REACH for the two stages that cannot be tested further in words (DJAI-538): is an invented entry found in
the list and opened, by the product's own functions?

    DJAI_MIND_MODEL=<full model ID> PYTHONPATH=src python tools/qa/canary_reach.py tools/qa/canary_reach.toml OUT_DIR

``dj_mind.consult`` (a join) and ``set_mind.think`` (a set, stopped after its first question) run as in the product, with
the mind of ``canary.py`` in place of the model. Two arms: a temporary copy of the pool with the entries added, and the
real pool. One request a case. NOT tested here, and why: whether the advice is followed. At a join the decision is made by
ear (without audio the rulebook's choice plays); a set's choice takes two more requests and its first order is proposed
before any entry is opened.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import shutil
import tempfile
import tomllib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from djai.lean import dj_mind, knowledge, set_mind, setplan
from djai.lean.reason import rules

_spec = importlib.util.spec_from_file_location("canary", Path(__file__).with_name("canary.py"))
canary = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(canary)

SONGS = [{"id": f"{k + 1:02d}", "title": f"song {k + 1:02d}", "bpm": 118 + 0.5 * k, "energy": round(0.3 + 0.08 * k, 2)}
         for k in range(8)]
JOIN = {"a": "01", "b": "02", "gap_pct": 1.0, "gap_bpm": 1.0, "relation": "direct", "same_meter": True,
        "exit_line_clean": True, "b_has_line": False, "pickup_s": 0.0, "entry_db": 0.0, "entry_peak_db": -1.0,
        "hook_at_entry": False, "a_has_kick": True, "hold": None, "stems_drop_db": 8.0, "a_bars": 64, "b_bars": 64,
        "clash": 0.0}


def _chat(text: str) -> dict:
    return {"choices": [{"message": {"content": text}}]}


def join_case(case: dict, ask) -> dict:
    def hear(wav, prompt, read):
        answer = ask(case["id"], prompt)
        return read(_chat(json.dumps(answer))), 1

    facts = rules.JoinFacts(**{**JOIN, **case["facts"]})
    _, record = dj_mind.consult(dj_mind._Listening(hear, 44100, "no audio in this test"), facts,
                                "two songs of one set", [], ["regular"])
    return record


def set_case(case: dict, ask) -> dict:
    asked = []

    def put(prompt, read):
        if asked:
            raise set_mind.NotAnswered("this test stops after the first question")
        asked.append(1)
        return read(_chat(json.dumps(ask(case["id"], prompt)))), 1

    blank = {"singer": None, "style": None, "verse_db": None, "opens_beatless": None, "language": None}
    facts = {s["id"]: {**blank, "id": s["id"], "energy": s["energy"], "beats_per_bar": 4,
                       **case["facts"].get(f"s{s['id']}", {})} for s in SONGS}
    _, account = set_mind.think(SONGS, facts, setplan.plan_order(SONGS, energy_shape="build"), shape="build", ask=put)
    return account.get("entries") or {}


def run(cases: dict, out: Path, mind=canary.claude_mind, *, workers: int = 6) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    result: dict = {"pass_mark": cases["pass_mark"], "stages": {}}
    real = knowledge.FOLDER
    try:
        for stage in ("mix", "set"):
            ask = canary.Asker(mind, out / f"{stage}.requests.jsonl", int(cases["max_requests"]))
            rows = []
            for arm in ("test", "real"):
                with tempfile.TemporaryDirectory() as folder:
                    if arm == "test":
                        shutil.copytree(real, folder, dirs_exist_ok=True)
                        blocks = [e for e in cases["entry"]]
                        lines = []
                        for e in blocks:
                            lines.append("[[entry]]\n" + "\n".join(f"{k} = {json.dumps(v)}" for k, v in e.items()))
                        Path(folder, "habits.toml").write_text("\n\n".join(lines) + "\n", encoding="utf-8")
                        knowledge.FOLDER = Path(folder)
                    knowledge.pool.cache_clear()
                    mine = [c for c in cases["case"] if c["stage"] == stage]
                    one = join_case if stage == "mix" else set_case
                    with ThreadPoolExecutor(workers) as pool:
                        found = list(pool.map(lambda c, one=one: one(c, ask), mine))
                    for case, record in zip(mine, found):
                        rows.append({"case": case["id"], "arm": arm, "applies": case["applies"],
                                     "named": case["canary"] in record.get("named", []),
                                     "opened": case["canary"] in record.get("opened", [])})
                    knowledge.FOLDER = real
            opened = sum(r["opened"] for r in rows if r["arm"] == "test" and r["applies"])
            result["stages"][stage] = {
                "opened_applying": opened, "opened_near_miss": sum(r["opened"] for r in rows if r["arm"] == "test" and not r["applies"]),
                "named_real_arm": sum(r["named"] for r in rows if r["arm"] == "real"),
                "passed": opened >= cases["pass_mark"]["opened_at_least"], "requests": ask.used, "repeated": ask.repeated,
                "rows": rows}
            logged = [json.loads(line) for line in (out / f"{stage}.requests.jsonl").read_text(encoding="utf-8").splitlines()]
            result["stages"][stage] |= {k: round(sum(r.get(k, 0) for r in logged), 3)
                                        for k in ("input_tokens", "output_tokens", "usd")}
            result["stages"][stage]["not_pinned"] = sum(not r.get("pinned") for r in logged)
    finally:
        knowledge.FOLDER = real
        knowledge.pool.cache_clear()
    (out / "result.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    return result


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cases", type=Path)
    ap.add_argument("out", type=Path)
    args = ap.parse_args(argv)
    result = run(tomllib.loads(args.cases.read_text(encoding="utf-8")), args.out)
    print(json.dumps({s: {k: v for k, v in r.items() if k != "rows"} for s, r in result["stages"].items()}, indent=1))


if __name__ == "__main__":
    main()
