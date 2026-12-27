"""Canary test of an agent's knowledge (DJAI-538): is an entry found, opened, followed, named, and left alone where it does
not apply?

    DJAI_MIND_MODEL=<full model ID> PYTHONPATH=src python tools/qa/canary.py CASES.toml OUT_DIR

``CASES.toml`` holds invented entries nobody could guess (``[[entry]]``, pool format), the ``stage``, the ``question`` the
agent answers in JSON, and ``[[case]]`` pairs: facts where an entry applies and near-misses where it does not, each with the
answer fields that follow the entry (``expect``). Three arms: the real pool, a temporary COPY of it with the entries added
(the real pool is never written) and no pool. Where there is a pool the agent is asked twice, as in the product: first it
names entries from the one-line catalogue, then it answers with their full text.

The mind is any callable ``prompt -> (text, meta)``; ``claude_mind`` calls the ``claude`` command in print mode, a fresh
context without tools, settings, files or web, pinned to ``DJAI_MIND_MODEL``. An answer from any other model does not count
and is asked again. ``OUT_DIR`` gets ``requests.jsonl`` (every request and answer) and ``result.json``.

The pass mark is in the case file and is read before the first request. Limits: the cases are invented and small, so this
shows that the knowledge is reached and used, not that the decisions are good; what the model knows from training stays in
every arm; the arms without the entries give the rate at which the expected answer comes by chance.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import tomllib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from djai.lean import knowledge

ARMS = ("real", "test", "none")
MODEL_ENV = "DJAI_MIND_MODEL"
SYSTEM = "You are a DJ deciding for one song. You have no tools and no audio. Answer with one JSON object and nothing else."


def claude_mind(prompt: str, *, timeout_s: int = 600) -> tuple[str, dict]:
    """One fresh print-mode call. ``meta``: whether only the pinned model answered, seconds, tokens and dollars."""
    model = os.environ[MODEL_ENV]
    with tempfile.TemporaryDirectory() as empty:          # nothing of the repository is in reach
        begun = time.time()
        done = subprocess.run(
            ["claude", "-p", prompt, "--model", model, "--tools", "", "--strict-mcp-config", "--setting-sources", "",
             "--disable-slash-commands", "--no-session-persistence", "--system-prompt", SYSTEM, "--output-format", "json"],
            cwd=empty, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=timeout_s, check=False)
    reply = json.loads(done.stdout)
    usage = reply.get("usage") or {}
    return str(reply.get("result", "")), {
        "pinned": set(reply.get("modelUsage") or {}) == {model}, "seconds": round(time.time() - begun),
        "input_tokens": sum(int(usage.get(k) or 0) for k in ("input_tokens", "cache_creation_input_tokens",
                                                             "cache_read_input_tokens")),
        "output_tokens": int(usage.get("output_tokens") or 0), "usd": float(reply.get("total_cost_usd") or 0)}


def read_json(text: str) -> dict:
    found = re.search(r"\{.*\}", text, re.S)
    try:
        answer = json.loads(found.group(0)) if found else {}
    except ValueError:
        answer = {}
    return answer if isinstance(answer, dict) else {}


class Asker:
    """Requests through ``mind``, each written down; one repeat when the answer is not the pinned model's or not JSON."""

    def __init__(self, mind, log: Path, limit: int):
        self.mind, self.log, self.limit, self.used, self.repeated = mind, log, limit, 0, 0

    def __call__(self, tag: str, prompt: str) -> dict:
        for attempt in (0, 1):
            if self.used >= self.limit:
                raise RuntimeError(f"the request limit of {self.limit} is used up")
            self.used += 1
            text, meta = self.mind(prompt)
            with self.log.open("a", encoding="utf-8") as f:
                f.write(json.dumps({"tag": tag, "attempt": attempt, "prompt": prompt, "answer": text, **meta}) + "\n")
            answer = read_json(text)
            if meta.get("pinned") and answer:
                return answer
            self.repeated += 1
        return {}


def catalogue_of(entries) -> str:
    return "\n".join(f"[{e.id}] {e.when}" + (f" (only for: {', '.join(e.styles)})" if e.styles else "") for e in entries)


def pools(cases: dict, folder: Path) -> dict:
    """The entries of each arm. The test arm is a copy of the real topics in ``folder`` with the invented ones added."""
    stage = cases["stage"]
    real = [e for e in knowledge.pool() if stage in e.stages]
    shutil.copytree(knowledge.FOLDER, folder, dirs_exist_ok=True)
    added = [knowledge._entry(raw, raw["id"].split(".", 1)[0]) for raw in cases["entry"]]
    if taken := {e.id for e in real} & {e.id for e in added}:
        raise ValueError(f"an invented id is already in the pool: {sorted(taken)}")
    copy = [e for path in sorted(folder.glob("*.toml")) for e in knowledge.read_topic(path) if stage in e.stages]
    return {"real": real, "test": sorted([*copy, *added], key=lambda e: e.id), "none": []}


def one(case: dict, arm: str, entries: list, cases: dict, ask: Asker) -> dict:
    stated = f"{case['text'].strip()}\n\n{cases['question'].strip()}"
    named = []
    if entries:
        survey = ask(f"{case['id']}/{arm}/name", (
            "Before deciding, read the list of everything in your knowledge (one line each, [id] then when it holds) and name "
            f"the entries that matter for THIS case, at most 12.\n\n{case['text'].strip()}\n\n{catalogue_of(entries)}\n\n"
            'JSON only: {"ids":["..."]}'))
        known = {e.id: e for e in entries}
        named = [i for i in survey.get("ids", []) if i in known][:12]
        stated = f"The entries you named:\n\n{knowledge.brief([known[i] for i in named])}\n\n{stated}"
    answer = ask(f"{case['id']}/{arm}/decide", stated)
    canary = case["canary"]
    return {"case": case["id"], "arm": arm, "canary": canary, "applies": case["applies"], "answered": bool(answer),
            "named": canary in named, "opened": canary in named,
            "followed": bool(answer) and all(str(answer.get(k, "")).strip().lower() == v.lower()
                                             for k, v in case["expect"].items()),
            "cited": canary in (answer.get("entries") or []), "answer": answer}


def score(rows: list[dict], mark: dict) -> dict:
    def count(arm, applies, what):
        return sum(1 for r in rows if r["arm"] == arm and r["applies"] == applies and what(r))
    found = count("test", True, lambda r: r["named"] and r["followed"])
    misused = count("test", False, lambda r: r["followed"] or r["cited"])
    table = {f"{arm}/{'applies' if a else 'near-miss'}": {
        k: count(arm, a, lambda r: r[k]) for k in ("answered", "named", "followed", "cited")}
        for arm in ARMS for a in (True, False)}
    return {"found_and_followed": found, "wrongly_used": misused, "pass_mark": mark,
            "passed": found >= mark["found_and_followed_at_least"] and misused <= mark["wrongly_used_at_most"],
            "table": table}


def run(cases: dict, out: Path, mind=claude_mind, *, workers: int = 6) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    ask = Asker(mind, out / "requests.jsonl", int(cases["max_requests"]))
    with tempfile.TemporaryDirectory() as folder:
        arms = pools(cases, Path(folder) / "topics")
    jobs = [(case, arm) for arm in ARMS for case in cases["case"]]
    with ThreadPoolExecutor(workers) as pool:
        rows = list(pool.map(lambda j: one(j[0], j[1], arms[j[1]], cases, ask), jobs))
    logged = [json.loads(line) for line in (out / "requests.jsonl").read_text(encoding="utf-8").splitlines()]
    result = {**score(rows, cases["pass_mark"]), "requests": ask.used, "repeated": ask.repeated,
              "not_pinned": sum(not r.get("pinned") for r in logged),
              **{k: round(sum(r.get(k, 0) for r in logged), 3) for k in ("input_tokens", "output_tokens", "usd", "seconds")},
              "pool_sizes": {a: len(v) for a, v in arms.items()}, "rows": rows}
    (out / "result.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    return result


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cases", type=Path)
    ap.add_argument("out", type=Path)
    args = ap.parse_args(argv)
    result = run(tomllib.loads(args.cases.read_text(encoding="utf-8")), args.out)
    print(json.dumps({k: v for k, v in result.items() if k != "rows"}, indent=1))


if __name__ == "__main__":
    main()
