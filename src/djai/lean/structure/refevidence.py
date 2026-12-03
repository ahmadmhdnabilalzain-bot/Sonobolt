"""Section evidence from the reference lyric lines, on this file's own timing. Labels, times and hashes only.

Input: ``alignment.align_lines`` output (reference lines with an ``onset`` / ``end`` on our Whisper timing). Lines
sung again (same line class, ``chorus.line_classes``) form the chorus candidates (``chorus.chorus_lines``: the most
repeated multi-line pattern); lines sung once are verse candidates; a line that repeats but is not in the chorus
pattern is ``repeat``. Output per line: ``kind``, a ``repeat_id`` (short hash of the line class: the same line sung
again gets the same id, and the id depends only on the words, so it is stable between runs) and the times. Blocks
group consecutive lines of one kind; ``block_id`` hashes the class sequence. Per bar (when ``bars`` is given): the kind
of the line being sung in that bar, else ``None``.

Nothing here returns or stores lyric text (owner decision 3 Dec 2026: the reference text lives in the job's work
dir and never reaches the record). Hashes are short digests of folded tokens, for equality only.

Hook for ``analysis/sections.py`` (PR-6): ``ev = section_evidence(lines, bars)`` after ``align_lines``; use
``ev["bars"]`` (per-bar kind) and ``ev["blocks"]`` as evidence next to the audio sections, and store
``ev["lines"]`` ids / ``ev["blocks"]`` in the record as is (they carry no text).

Limits: evidence from repetition of words, not from audio; a song whose chorus is sung once, or a reference of
another edit, gives weak or wrong evidence (``chorus_found`` False, or fewer than ``MIN_LINES`` timed lines).
"""
from __future__ import annotations

import hashlib

import numpy as np

from .chorus import chorus_lines, line_classes

MIN_LINES = 4          # fewer timed lines: no evidence
KINDS = ("chorus_candidate", "verse_candidate", "repeat")


def _h(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:10]


def section_evidence(lines: list[dict], bars=None) -> dict:
    """See module doc. ``lines``: ``align_lines`` output; ``bars``: bar start times (optional)."""
    timed = [ln for ln in lines if ln.get("onset") is not None]
    out = {"method": "line repetition of reference words on our timing", "n_lines": len(timed),
           "chorus_found": False, "lines": [], "blocks": [], "bars": None}
    if len(timed) < MIN_LINES:
        return out
    cls = line_classes(timed)
    first = {}
    for ln, c in zip(timed, cls):
        first.setdefault(c, ln)
    cid = {c: _h(" ".join(ln["class_tokens"])) for c, ln in first.items()}
    count = {c: cls.count(c) for c in set(cls)}
    chorus, info = chorus_lines(cls, ntok=[len(ln["tokens"]) for ln in timed])
    out["chorus_found"] = bool(chorus)
    kinds = []
    for c in cls:
        kinds.append("chorus_candidate" if c in chorus else "repeat" if count[c] > 1 else "verse_candidate")
    for k, (ln, c, kind) in enumerate(zip(timed, cls, kinds)):
        out["lines"].append({"index": k, "ref_index": ln.get("ref_index"), "start_s": round(float(ln["onset"]), 3),
                             "end_s": round(float(ln["end"] if ln.get("end") is not None else ln["onset"]), 3),
                             "kind": kind, "repeat_id": cid[c], "repeats": count[c]})
    i = 0
    while i < len(timed):
        j = i
        while j + 1 < len(timed) and kinds[j + 1] == kinds[i]:
            j += 1
        out["blocks"].append({"kind": kinds[i], "first": i, "last": j, "n_lines": j - i + 1,
                              "start_s": out["lines"][i]["start_s"], "end_s": out["lines"][j]["end_s"],
                              "block_id": _h("|".join(cid[c] for c in cls[i:j + 1]))})
        i = j + 1
    if bars is not None and len(bars) > 1:
        starts = np.array([e["start_s"] for e in out["lines"]])
        ends = np.array([max(e["end_s"], e["start_s"] + 0.1) for e in out["lines"]])
        per_bar = []
        for b0, b1 in zip(bars[:-1], bars[1:]):
            # the line sung longest inside this bar decides it
            ov = np.clip(np.minimum(ends, b1) - np.maximum(starts, b0), 0.0, None)
            per_bar.append(kinds[int(np.argmax(ov))] if ov.max() > 0 else None)
        out["bars"] = per_bar
    return out
