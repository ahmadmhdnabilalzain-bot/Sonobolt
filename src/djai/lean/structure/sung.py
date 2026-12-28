"""When every line is sung, the held last word included, and the verse and chorus bars: for others to call (DJAI-569).

``lines_and_bars(folder)`` reads a song folder's ``structure.json`` and voice. The aligner ends a line at its last
letter, so a held word is followed on the voice part: while the voice stays within ``UNDER_DB`` of its loud level, up
to the next line. ``UNDER_DB`` and ``GAP_FRAMES`` were chosen on the owner's 16 songs with our splitter's voice parts
and no labels: the ends that sit on the sharpest fall in the voice. Research data only scored the result (DJAI-240): on
66 word-timed songs (voice parts by another splitter), line ends within 0.3 s of the true end went from 70 and 74 % to
87 and 88 %. Bars count from 0, ``end_bar``
exclusive; how sure each part is, is in docs/lyrics/MEASURED.md. The answer holds lyric text.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from .folder import FILE

FRAME_S = 0.02
UNDER_DB = 12.0              # under the voice's 95th percentile
GAP_FRAMES = 1               # a dip this short does not end the word
HELD_S = 6.0                 # never follow a word further


def voiced(voice: np.ndarray, rate: int) -> np.ndarray:
    """For every 20 ms of the mono voice part: is it sung?"""
    hop = int(rate * FRAME_S)
    frames = len(voice) // hop
    if not frames:
        return np.zeros(0, bool)
    db = 10 * np.log10(np.mean(np.asarray(voice[:frames * hop], np.float64).reshape(frames, hop) ** 2, axis=1) + 1e-14)
    return db > np.percentile(db, 95) - UNDER_DB


def held_end(sung: np.ndarray, end_s: float, next_start_s: float) -> float:
    """``end_s`` moved on while the voice goes on, never past ``next_start_s`` and never back."""
    stop = min(next_start_s, end_s + HELD_S)
    i = last = int(end_s / FRAME_S)
    while i < min(int(stop / FRAME_S), len(sung)) and i - last <= GAP_FRAMES:
        if sung[i]:
            last = i + 1
        i += 1
    return max(end_s, min(last * FRAME_S, stop))


def lines_and_bars(folder: str | Path, rate: int = 44100) -> dict | None:
    """``{"lines": [{start_s, end_s, certainty, text}], "verses": [...], "choruses": [...]}``; each part
    ``{number, start_bar, end_bar, start_s, end_s, certainty}``. None without a record or a voice part."""
    folder = Path(folder)
    if not ((folder / FILE).is_file() and (folder / "vocals.npy").is_file()):
        return None
    record = json.loads((folder / FILE).read_text(encoding="utf-8"))
    voice = np.load(folder / "vocals.npy", mmap_mode="r")
    sung = voiced(voice.mean(axis=1, dtype=np.float64) if voice.ndim == 2 else voice, rate)
    rows = sorted((r for s in record["sections"] for r in s["lines"]), key=lambda r: r["start_s"])
    starts = [r["start_s"] for r in rows]
    lines = []
    for n, row in enumerate(rows):
        later = next((s for s in starts[n + 1:] if s > row["start_s"] + 0.05), float("inf"))
        lines.append({"start_s": row["start_s"], "end_s": round(held_end(sung, row["end_s"], later), 2),
                      "certainty": row["certainty"], "text": row["text"]})
    keys = ("number", "start_bar", "end_bar", "start_s", "end_s", "certainty")
    parts = {name: [{k: s[k] for k in keys} for s in record["sections"] if s["label"] == label]
             for name, label in (("verses", "verse"), ("choruses", "chorus"))}
    return {"lines": lines, **parts}
