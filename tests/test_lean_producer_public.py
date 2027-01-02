"""This repository is public: no score under ``docs/`` may carry the written-out tune of a song. A lead line is written there by
the tune's name (``{"tune": "hook"}``) or its notes are left out and counted (``"notes_left_out": 64``)."""
import json
import re
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"
TUNE_NAMES = re.compile(r"lead|hook|tune|melody", re.IGNORECASE)
MOST_NOTES, PITCHES = 7, 4                       # a longer single line of this many pitches or more reads as a tune


def written_tunes(x):
    """``(track name, notes)`` of every list in ``x`` that is a tune written out in a lead track."""
    if isinstance(x, dict):
        name, plays = str(x.get("name") or ""), x.get("play")
        if isinstance(plays, list) and (x.get("role") == "lead" or TUNE_NAMES.search(name)):
            for play in plays:
                rows = play.get("notes") if isinstance(play, dict) else None
                notes = [n for n in rows if isinstance(n, list) and len(n) >= 4] if isinstance(rows, list) else []
                one_at_a_time = len({(n[0], n[1]) for n in notes}) == len(notes)
                if len(notes) > MOST_NOTES and one_at_a_time and len({str(n[3]) for n in notes}) >= PITCHES:
                    yield name, len(notes)
        x = list(x.values())
    if isinstance(x, list):
        for value in x:
            yield from written_tunes(value)


def test_no_score_under_docs_writes_a_tune_out():
    found = [f"{path.relative_to(DOCS.parent)}: track {name!r}, {count} notes"
             for path in sorted(DOCS.rglob("*.json")) for name, count in written_tunes(json.loads(path.read_text(encoding="utf-8")))]
    assert not found, "write the tune by its name, or \"notes_left_out\": the count:\n" + "\n".join(found)


def test_the_guard_sees_a_written_tune_and_leaves_chords_and_short_figures():
    line = [[1, step, 1, pitch, 0.8] for step, pitch in zip(range(1, 9), ["A4", "C5", "D5", "E5"] * 2)]
    chords = [[1, 1, 4, pitch, 0.8] for pitch in ("A3", "C4", "E4", "G4")] * 2
    score = {"tracks": [{"name": "drop hook", "play": [{"notes": line}]}, {"name": "x", "role": "lead", "play": [{"notes": line}]},
                        {"name": "bass", "play": [{"notes": line}]}, {"name": "lead", "play": [{"notes": line[:7]}, {"notes": chords}]}]}
    assert list(written_tunes(score)) == [("drop hook", 8), ("x", 8)]
