"""The measured sheet the DJ agent approves an intro from when nobody can hear it (DJAI-655, 657).

``sheet`` puts together how the intro was built (the plan), what the measures find on the finished file, and the pool
entries that bear on it; the DJ agent answers in writing (``written``). Nothing is sent to a listener.

Limits: a measure that is silent is no proof; the verdict says the file has not been heard.
"""
from __future__ import annotations

from . import decide, knowledge

ENTRIES = 8
SYMPTOM_OF = {"foreign_tones": "key_clash", "bar_phase": "phrase_out_of_step", "second_hit": "off_beat",
              "level_step": "abrupt_change", "abrupt_switch": "abrupt_change", "leftover_vocal": "voice_leak",
              "dropout": "energy_drop", "loop_seam": "loop_seam", "off_beat": "off_beat"}
QUESTION = """You are the DJ agent. You have NOT heard this file and nobody has: you decide from measurements. Intro of \
song {label}, version {number} of at most {limit}.

How it was built:
{plan}

What the measures find on the finished file:
{found}

File checks of the build it does not meet (they cannot be approved away):
{unmet}

What the measures cannot tell: whether it sounds good, whether the loop bores, whether a moment sounds odd.{blind}

What producers and DJs know that bears on it:
{knowledge}

Decide in writing. The engine can do only these:
{actions}

"stands": true when something speaks against this intro, false to approve it. "change": one action, to have the next \
version built, or "none"; "stands": true with "none" rejects the intro.
JSON only: {{"stands":true or false,"change":"...","why":"..."}}"""


def plan(rep: dict) -> str:
    """The build's own account of what it did; no name of the song."""
    finish, entry = rep.get("finish") or {}, rep.get("entry_table") or {}
    lines = {"tempo": f"{rep.get('bpm'):g} BPM, {rep.get('intro_bars')} intro bars" if rep.get("bpm") else None,
             "made from": rep.get("source"), "beat added": rep.get("beat_added"),
             "last bar": "; ".join(str(finish[k]) for k in ("shape", "reason") if finish.get(k)) or None,
             "entry": entry.get("reason") or rep.get("entry_source")}
    return "\n".join(f"- {name}: {value}" for name, value in lines.items() if value) or "- not recorded"


def entries(found: list[dict]) -> list:
    symptoms = {SYMPTOM_OF.get(f["check"], f["check"]) for f in found}
    symptoms &= set(knowledge.SYMPTOMS) | knowledge.CHECKS
    return ((knowledge.look_up("intro", symptoms, ENTRIES) if symptoms else [])
            or knowledge.look_up("intro", (), ENTRIES))


def line(finding: dict) -> str:
    """One finding of the measures in words."""
    where = "" if finding["bar"] is None else f", bar {finding['bar']}"
    return f"{finding['check']}{where}: {finding['what']}"


def question(label: str, number: int, limit: int, rep: dict, found: list[dict], unmet: list[str], actions: list[str],
             blind: list[str]) -> str:
    def rows(items, empty: str) -> str:
        return "\n".join(f"- {i}" for i in items) or f"- {empty}"

    said = [line(f) for f in found]
    return QUESTION.format(
        label=label, number=number, limit=limit, plan=plan(rep), found=rows(said, "nothing fires"),
        unmet=rows(unmet, "none"), blind="".join(f" {b}" for b in blind), knowledge=knowledge.brief(entries(found)),
        actions=rows((f"{a}: {decide.DOES[a]}" for a in actions), "nothing more: no version or action is left"))
