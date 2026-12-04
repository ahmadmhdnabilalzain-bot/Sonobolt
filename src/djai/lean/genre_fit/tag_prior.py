"""The file's own genre tag as a weak prior for the family call (study item 5, finding A6).

A customer's ID3/Vorbis genre tag is free text: "Hip-Hop/Rap", "(17)", "Electronica", "House; Deep". It is a *weak
label*: often missing, sometimes wrong, never audited. So it is used in one way only: as a small additive prior on the
family scores, with a default weight of 0 until a measurement (agreement on the owner's songs, with a Wilson interval)
says it helps. It never overrides the audio: ``apply_prior`` adds ``weight * prior`` to scores and a weight above
``MAX_WEIGHT`` is refused, so a tag alone cannot beat a clear audio margin (the margin thresholds are 0.30 and 0.15).

The alias and family tables are ``genre_match`` (exact match after its key normalisation, no substrings); this module adds
only the ID3v1 numeric codes ("(17)", "17"), which ``genre_match`` has no use for. The whole string is tried first, so
"Drum & Bass" is one genre, then each part split on ``; , / |``.
"""
from __future__ import annotations

import re

from .. import genre_match

MAX_WEIGHT = 0.10          # below the 0.15 "Probably" margin: a tag can break a tie, never overturn a margin
# ID3v1 number -> family. Checked 3 Dec 2026 against the genre table shipped in the mutagen package.
ID3V1 = {3: "edm", 7: "hip_hop", 9: "metal", 13: "pop", 14: "rnb", 15: "hip_hop", 17: "rock", 18: "techno",
         25: "techno", 31: "edm", 35: "house", 59: "hip_hop", 79: "rock", 86: "latin", 127: "dnb"}
_CODE = re.compile(r"^\(\s*(\d{1,3})\s*\)\s*(.*)$|^(\d{1,3})$")


def _pieces(piece: str) -> list[tuple[str, str]]:
    """``(family, matched text)`` for one genre string: an ID3v1 code, then any text after "(17)"."""
    found = []
    m = _CODE.match(piece.strip())
    if m:
        code = int(m.group(1) or m.group(3))
        if code in ID3V1:
            found.append((ID3V1[code], f"id3v1:{code}"))
        piece = m.group(2) or ""
    fam = genre_match.family_of(piece)
    if fam:
        found.append((fam, genre_match.canonical(piece)))
    return found


def normalise_genre_tag(text: str | None) -> dict | None:
    """``{"family", "candidates", "matched", "raw"}`` for a tag string, or None when nothing in it is known.
    ``family`` is the first match in tag order; ``candidates`` lists every distinct family found, in order."""
    if not text or not str(text).strip():
        return None
    raw = str(text)
    found = _pieces(raw) if genre_match.family_of(raw) or _CODE.match(raw.strip()) else []
    if not found:
        for piece in genre_match.split_genres(raw):
            found += _pieces(piece)
    if not found:
        return None
    cands = list(dict.fromkeys(f for f, _ in found))
    return {"family": cands[0], "candidates": cands, "matched": [m for _, m in found], "raw": raw}


def weak_prior(text: str | None, families: list[str]) -> dict[str, float]:
    """Prior mass per family (summing to 1 over the matched candidates that are in ``families``), {} when none.
    Weak: the caller decides the weight, and the weight is capped at ``MAX_WEIGHT``."""
    got = normalise_genre_tag(text)
    if not got:
        return {}
    cands = [c for c in got["candidates"] if c in families]
    return {c: 1.0 / len(cands) for c in cands}


def apply_prior(scores: dict[str, float], prior: dict[str, float], weight: float = 0.0) -> dict[str, float]:
    """``scores + weight * prior``. Weight 0 (the default) returns the scores unchanged. Never an override: a weight
    above ``MAX_WEIGHT`` raises, so the audio's margin decides whenever it is at least 'Probably'."""
    if not 0.0 <= weight <= MAX_WEIGHT:
        raise ValueError(f"tag prior weight must be in [0, {MAX_WEIGHT}]; the tag is a weak prior, never an override")
    return {f: round(s + weight * prior.get(f, 0.0), 6) for f, s in scores.items()}
