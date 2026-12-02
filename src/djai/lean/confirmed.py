"""Facts about a song confirmed from outside the audio (DJAI-323).

The engine's own first-vocal decision rests on the vocal stem and the lyrics transcription, and both can be wrong: a
sung opening chorus that the transcription missed was skipped (Track06, 2 Dec 2026). The owner's rule: a confirming
agent checks the song's structure (verse / chorus order) against a source that labels it, today Genius, and the
engine uses what the agent confirmed. Until the agent runs on its own (planned: the Anthropic API), the person or
session acting as that agent writes ``WORK/<song stem>/confirmed.json``::

    {"source": "genius.com + owner", "checked_by": "claude session", "first_vocal_s": 45.0,
     "opens_with": "chorus", "note": "free text"}

``first_vocal_s`` is the time in the original recording where the first main vocal section (verse or chorus) begins.
The engine moves its first-vocal bar to the bar that starts nearest to that time and records what it changed in
``analysis.json`` under ``confirmed``. A missing file changes nothing. A malformed file is an error, never ignored.
Method and limits: the bar is the grid's nearest bar start, so the grid's own error (tens of ms) carries over; the
file is trusted as given, and nothing here checks it against the audio.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

CONFIRMED_FILE = "confirmed.json"
MAX_TOLERANCE_BARS = 0.75          # the confirmed time may sit at most this far (in bars) from a bar start


def load_confirmed(work: Path) -> dict | None:
    """The confirmed facts of the song whose work folder is ``work``, or None when there is no file."""
    path = Path(work) / CONFIRMED_FILE
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"{CONFIRMED_FILE} is not valid JSON ({type(exc).__name__})") from None
    if not isinstance(data, dict):
        raise ValueError(f"{CONFIRMED_FILE} must hold a JSON object")
    t = data.get("first_vocal_s")
    if isinstance(t, bool) or not isinstance(t, (int, float)) or not np.isfinite(t) or t < 0:
        raise ValueError(f"{CONFIRMED_FILE}: first_vocal_s must be a number of seconds, 0 or more")
    return data


def bar_for_time(bar_times, t_s: float) -> int | None:
    """Index of the bar whose start is nearest to ``t_s``, or None when the time is more than
    ``MAX_TOLERANCE_BARS`` bars away from every bar start (the confirmed time does not fit the grid)."""
    bars = np.asarray(bar_times, dtype=float)
    if len(bars) < 2:
        return None
    k = int(np.argmin(np.abs(bars[:-1] - t_s)))
    bar_len = float(bars[k + 1] - bars[k])
    return k if abs(float(bars[k]) - t_s) <= MAX_TOLERANCE_BARS * bar_len else None
