"""What the DJ lacked, over all songs, as one ranked list: from it the engine is improved (DJAI-660).

A line holds a kind of need (``dj.NEEDS``), on how many songs he named it, on how many it stopped him, which repair was missing, and a few song
numbers. His own words are kept apart in each song's record: they are free text and may slip, so they are not put into this list. No title, no
word of a song, no path.
"""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

from .dj import NEEDS

EXAMPLES = 5


def ranked(records: list[dict]) -> list[dict]:
    """``records``: ``loop.check_song``'s. The needs that stop him come first, then those on the most songs. A song counts once."""
    songs, stopped, lines = defaultdict(set), defaultdict(set), defaultdict(lambda: defaultdict(set))
    for record in records:
        for round_ in record["rounds"]:
            answer = round_.get("answer") or {}
            for need in answer.get("needs", []):
                songs[need["kind"]].add(record["song"])
                if need["blocks"]:
                    stopped[need["kind"]].add(record["song"])
            if answer and not answer["ready"] and not answer["repair"]:
                for fault in answer["faults"]:                       # a fault nothing on offer could mend
                    lines["repair"][fault["line"]].add(record["song"])
    for kind in lines:
        songs[kind] |= set().union(*lines[kind].values())
    return sorted(({"need": kind, "means": NEEDS[kind], "songs": len(who), "stopped_him_on": len(stopped[kind]), "of": len(records),
                    "for_the_lines": {name: len(on) for name, on in sorted(lines[kind].items(), key=lambda x: (-len(x[1]), x[0]))},
                    "for_example": sorted(who)[:EXAMPLES]} for kind, who in songs.items()),
                  key=lambda n: (-n["stopped_him_on"], -n["songs"], n["need"]))


def text(found: list[dict]) -> str:
    if not found:
        return "He lacked nothing."
    return "\n".join(f"{k}. {n['means']}: on {n['songs']} of {n['of']} songs, stopped him on {n['stopped_him_on']}"
                     + (f"; for {', '.join(f'{a} ({b})' for a, b in n['for_the_lines'].items())}" if n["for_the_lines"] else "")
                     for k, n in enumerate(found, 1))


def collect(folder: str | Path) -> list[dict]:
    """The records ``loop`` wrote in ``folder``, ranked."""
    return ranked([json.loads(p.read_text(encoding="utf-8")) for p in sorted(Path(folder).glob("*_checked.json"))])
