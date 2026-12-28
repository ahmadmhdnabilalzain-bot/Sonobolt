"""Where each sung word really starts and ends, read on the voice part (DJAI-647): the speech model's times are 7 to 18 ms off
and more, which is enough to cut into a word or to start a scratch in silence.

``measured(folder)`` takes the folder's words and moves each start to the attack in the voice nearest to it, and each end to
where that sound has died away (or where the next word starts). A word with no attack near the model's time keeps it and
says so (``measured`` false): it runs on from what came before. Kept in ``words_measured.json``.

Limits: read on the separated voice, so what the separator left of other sounds counts as voice; a word that runs into the
next has no end of its own. Tried on made-up sounds only.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from . import sections, sounds
from .song import load

NAME, VERSION = "words_measured.json", 1
REACH_MS, AFTER_MS = 150, 400        # how far from the model's start an attack is looked for; how far past its end the sound


def _measure(words: list[dict], env: np.ndarray) -> list[dict]:
    onsets = np.asarray(sounds._onsets(env), int)
    out = []
    for i, w in enumerate(words):
        k, end = int(float(w["start"]) * 1000), int(float(w["end"]) * 1000)
        near = onsets[(onsets >= k - REACH_MS) & (onsets <= k + REACH_MS)] if len(onsets) else onsets
        if not len(near) or k >= len(env):
            out.append({**w, "measured": False})
            continue
        start = int(near[np.argmin(np.abs(near - k))])
        stop = min(max(end + AFTER_MS, start + 100), len(env))
        if i + 1 < len(words):                    # not into the next word
            stop = min(stop, max(int(float(words[i + 1]["start"]) * 1000), start + 40))
        n = sounds._length(env, start, stop)
        out.append({**w, "start": start / 1000, "end": (start + max(n, 20)) / 1000, "measured": True})
    return out


def measured(folder: str | Path) -> list[dict] | None:
    """The words of a song folder with their measured times, or None when the folder has no words."""
    folder = Path(folder)
    words = sections.words_of(folder)
    if words is None:
        return None
    words = sorted(words, key=lambda w: w["start"])
    voice = folder / "vocals.npy"
    if not voice.is_file():
        return [{**w, "measured": False} for w in words]
    stamp = [VERSION, *[[p.stat().st_mtime_ns, p.stat().st_size] for p in (voice, folder / "words.json")]]
    try:
        kept = json.loads((folder / NAME).read_text(encoding="utf-8"))
        if kept["of"] == stamp:
            return kept["words"]
    except (OSError, ValueError, KeyError, TypeError):
        pass
    song = load(folder)
    x = song.read("vocals", 0, len(song.audio["vocals"])).mean(axis=1)
    found = _measure(words, sounds._envelope(x, song.rate))
    try:
        (folder / NAME).write_text(json.dumps({"of": stamp, "words": found}), encoding="utf-8")
    except OSError:                              # a folder that cannot be written is measured again next time
        pass
    return found
