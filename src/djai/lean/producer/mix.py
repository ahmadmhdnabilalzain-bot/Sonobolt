"""The mix and master engineer's manual: his stages in order, his trouble list, and for every mixing entry of the
knowledge pool what carries it out and what proves it. The data is ``mix_steps.toml``; the order of work stays the
owner's fifty steps (``working_order``), which each stage names."""
from __future__ import annotations

import tomllib
from functools import cache
from pathlib import Path

FILE = Path(__file__).with_name("mix_steps.toml")


@cache
def manual() -> dict:
    return tomllib.loads(FILE.read_text(encoding="utf-8"))


def stages() -> list[dict]:
    return manual()["stage"]


def words() -> list[str]:
    """The trouble words the engineer knows."""
    return [t["word"] for t in manual()["trouble"]]


def _linked(name: str) -> str:
    link = manual()["links"][name]
    return f"{name} [with {', '.join(link['tools'])}; proved by {', '.join(link['checks'])}]"


def trouble(word: str) -> str:
    """The causes of ``word`` in the order to rule them out, how to measure each, the move, and the entries to read."""
    for t in manual()["trouble"]:
        if t["word"] == word.strip().lower():
            lines = [f"{t['word']}: causes in the order to rule them out"]
            for n, c in enumerate(t["causes"], 1):
                lines.append(f"{n}. {c['cause']}. Measure: {c['measure']}. Move: {c['move']}.")
                lines += [f"   - {_linked(e)}" for e in c["entries"]]
            return "\n".join(lines)
    return f"no trouble word {word!r}; the words are: {', '.join(words())}"


def stage(name: str) -> str:
    """One stage: what to do, and its entries with their tools and checks."""
    for s in stages():
        if s["id"] == name:
            own = [e for e, link in manual()["links"].items() if link["stage"] == name]
            return "\n".join([f"{s['name']} (steps {', '.join(map(str, s['fifty']))}): {s['do']}", *(f"- {_linked(e)}" for e in own)])
    return f"no stage {name!r}; the stages are: {', '.join(s['id'] for s in stages())}"


def order() -> str:
    """The stages in order, one line each."""
    return "\n".join(f"{s['id']}: {s['name']}. {s['do']}" for s in stages())
