"""What the grid analysis says about a song it is not sure of, shown beside the song. It is about the analysis grid, not the
deck's own one-tempo grid; nothing is said when the song folder holds no such note."""
from __future__ import annotations

import json
from pathlib import Path

FILES = ("analysis_v2.json", "analysis.json")        # the newer first


def grid_marks(folder: str | Path) -> str:
    """One line, or "" when there is no file, no ``grid_marks`` or nothing to say."""
    for name in FILES:
        try:
            marks = json.loads((Path(folder) / name).read_text(encoding="utf-8"))["grid_marks"]
            doubts = [str(s) for s in marks.get("not_sure") or []]
            live = marks.get("live_tempo") is True
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            continue
        said = (["not sure: " + "; ".join(doubts)] if doubts else []) + (["played at a live tempo"] if live else [])
        return f"analysis grid: {'; '.join(said)}" if said else ""
    return ""
