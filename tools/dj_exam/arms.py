"""Who takes the exam. Both arms get the same closed-book question; only ``pool_arm`` also gets the knowledge pool,
through the pool's own ``catalogue``, ``entries`` and ``brief`` (DJAI-524, DJAI-543).

``ask(prompt) -> (reply text, model id)`` is injected, so nothing here opens a connection.
"""
from __future__ import annotations

import json
import re
import subprocess
import tempfile
from collections.abc import Callable
from pathlib import Path

from djai.lean import knowledge

Ask = Callable[[str], tuple[str, str]]
LETTERS = "ABCD"
NAMED_LIMIT = 12
QUESTION = """A written DJ exam, closed book. Choose the one best answer.

{question}

{choices}
{material}
JSON only: {{"choice":"A, B, C or D","cites":["ids of the knowledge entries the answer rests on, or none"]}}"""
MATERIAL = """
Answer from the knowledge entries below only, and name in "cites" the ids the answer rests on. If they do not settle the
question, still choose, and give "cites" as ["not in the pool"]. House rules or product limits found in an entry do not apply
in this exam, only DJ craft.

{text}
"""
NAMING = """A written DJ exam, closed book. Before answering, name the entries of your knowledge that bear on this question,
the most important first, at most {limit}. Name only ids from the list; name none if none bears on it.

{question}

{choices}

Knowledge:
{catalogue}

JSON only: {{"ids":["..."]}}"""


def _choices(item: dict) -> str:
    return "\n".join(f"{letter}. {text}" for letter, text in zip(LETTERS, item["choices"]))


def _json(text: str) -> dict:
    found = re.search(r"\{.*\}", text, re.S)
    try:
        data = json.loads(found.group(0)) if found else {}
    except ValueError:
        data = {}
    return data if isinstance(data, dict) else {}


def _answer(item: dict, ask: Ask, material: str, opened: list[str], requests: int, models: list[str]) -> dict:
    reply, model = ask(QUESTION.format(question=item["question"], choices=_choices(item), material=material))
    data = _json(reply)
    letter = str(data.get("choice", "")).strip().upper()[:1]
    cites = data.get("cites")
    cites = [c for c in cites if isinstance(c, str) and c not in ("none", "not in the pool")] if isinstance(cites, list) else []
    return {"id": item["id"], "choice": LETTERS.index(letter) if letter and letter in LETTERS else None,
            "cites": cites, "opened": opened, "requests": requests + 1, "models": sorted({*models, model})}


def plain_arm(item: dict, ask: Ask) -> dict:
    """The model alone: what it knows from its training."""
    return _answer(item, ask, "", [], 0, [])


def pool_arm(item: dict, ask: Ask) -> dict:
    """The model with the pool: it reads one line per entry, names what bears, reads those, answers."""
    reply, model = ask(NAMING.format(limit=NAMED_LIMIT, question=item["question"], choices=_choices(item),
                                     catalogue=knowledge.catalogue(*knowledge.DJ_STAGES)))
    ids = _json(reply).get("ids")
    found, _unknown = knowledge.entries(ids if isinstance(ids, list) else [], NAMED_LIMIT)
    material = MATERIAL.format(text=knowledge.brief(found) or "(none)")
    return _answer(item, ask, material, [e.id for e in found], 1, [model])


ARMS = {"plain": plain_arm, "pool": pool_arm}


def use_pool(rev: str, repo: Path, into: Path) -> str:
    """Point the pool at its files as they were at ``rev``; the full commit id is returned."""
    def git(*args: str) -> str:
        return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True).stdout

    commit = git("rev-parse", f"{rev}^{{commit}}").strip()
    folder = "src/djai/lean/knowledge/topics"
    for name in git("ls-tree", "--name-only", commit, f"{folder}/").split():
        (into / Path(name).name).write_text(git("show", f"{commit}:{name}"), encoding="utf-8")
    knowledge.FOLDER = into
    knowledge.pool.cache_clear()
    return commit


class WrongModel(RuntimeError):
    """The run does not count: another model answered, or a tool was in reach (DJAI-542, DJAI-543)."""


def read_stream(lines: str, pinned: str) -> tuple[str, str]:
    """``(reply, model)`` from the CLI's ``stream-json`` output; ``WrongModel`` unless it was closed book on ``pinned``."""
    events = [json.loads(line) for line in lines.splitlines() if line.startswith("{")]
    start = next((e for e in events if e.get("type") == "system" and e.get("subtype") == "init"), None)
    if start is None or start.get("tools") or start.get("mcp_servers"):
        raise WrongModel("not shown to be closed book")
    said = [e["message"] for e in events if e.get("type") == "assistant"]
    models = {m.get("model") for m in said}
    end = next((e for e in events if e.get("type") == "result"), {})
    used = end.get("modelUsage") or {}
    served = (end.get("usage") or {}).get("server_tool_use") or {}
    if any(served.values()) or any(u.get("webSearchRequests") or u.get("webFetchRequests") for u in used.values()):
        raise WrongModel("a web request was made")
    if any(c.get("type") in ("tool_use", "server_tool_use") for m in said for c in m["content"]):
        raise WrongModel("a tool was called")
    if models != {pinned} or set(used) != {pinned}:
        raise WrongModel("another model answered")
    return "".join(c.get("text", "") for m in said for c in m["content"] if c.get("type") == "text"), pinned


def cli_ask(pinned: str, timeout_s: float = 300) -> Ask:
    """Ask through the Claude CLI with no tools, servers, settings or files in reach. Uses the account's model quota."""
    command = ["claude", "-p", "--model", pinned, "--tools", "", "--strict-mcp-config", "--setting-sources", "",
               "--disable-slash-commands", "--no-session-persistence", "--output-format", "stream-json", "--verbose",
               "--system-prompt", "You are sitting a written exam."]

    def ask(prompt: str) -> tuple[str, str]:
        with tempfile.TemporaryDirectory() as empty:
            done = subprocess.run(command, input=prompt, cwd=empty, capture_output=True, text=True, timeout=timeout_s,
                                  check=True)
        return read_stream(done.stdout, pinned)

    return ask
