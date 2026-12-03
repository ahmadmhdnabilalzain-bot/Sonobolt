"""The file's own genre tag as a weak prior for the family call (study item 5, finding A6).

A customer's ID3/Vorbis genre tag is free text: "Hip-Hop/Rap", "(17)", "Electronica", "House; Deep". It is a *weak
label*: often missing, sometimes wrong, never audited. So it is used in one way only: as a small additive prior on the
family scores, with a default weight of 0 until a measurement (agreement on the owner's songs, with a Wilson interval)
says it helps. It never overrides the audio: ``apply_prior`` adds ``weight * prior`` to scores and a weight above
``MAX_WEIGHT`` is refused, so a tag alone cannot beat a clear audio margin (the margin thresholds are 0.30 and 0.15).

Matching is exact after NFKC + casefold + whitespace squeeze. The whole string is tried first, then each part split on
``;`` ``,`` ``/`` ``|`` and ``\\`` (so "Hip-Hop/Rap" is found whole as an alias and "Rock/Pop" yields two candidates).
No substring, stemming or fuzzy matching: "Afrobeats" is a family, "Afro-Cuban jazz" is None.
"""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

TABLE_PATH = Path(__file__).with_name("genre_tag_map.json")
MAX_WEIGHT = 0.10          # below LIKELY_MARGIN 0.15: a tag can break a tie, never overturn a margin
_SPLIT = re.compile(r"[;,/|\\]+")
_ID3V1 = re.compile(r"^\(\s*(\d{1,3})\s*\)\s*(.*)$")
_TABLE: dict | None = None


def table() -> dict:
    """``{"alias": {normalised string: family}, "id3v1": {number: family}}`` from the JSON, built once."""
    global _TABLE
    if _TABLE is None:
        raw = json.loads(TABLE_PATH.read_text(encoding="utf-8"))
        alias: dict[str, str] = {}
        for family, names in raw["aliases"].items():
            for name in names:
                key = normalise_text(name)
                if alias.setdefault(key, family) != family:
                    raise ValueError(f"alias {name!r} maps to two families")
        _TABLE = {"alias": alias, "id3v1": dict(raw["id3v1"]), "sha256": _hash(raw)}
    return _TABLE


def _hash(raw: dict) -> str:
    import hashlib
    return hashlib.sha256(json.dumps(raw, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def normalise_text(text: str) -> str:
    """NFKC, casefold, collapse whitespace."""
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", text or "").casefold()).strip()


def normalise_genre_tag(text: str | None) -> dict | None:
    """``{"family", "candidates", "matched", "raw"}`` for a tag string, or None when nothing in it is a known alias.
    ``family`` is the first match in tag order; ``candidates`` lists every distinct family found, in order."""
    if not text or not str(text).strip():
        return None
    t = table()
    raw = str(text)
    found: list[tuple[str, str]] = []

    def add(piece: str) -> None:
        key = normalise_text(piece)
        m = _ID3V1.match(key)
        if m:                                    # "(17)" or "(17)Rock": number first, then any text after it
            fam = t["id3v1"].get(str(int(m.group(1))))
            if fam:
                found.append((fam, f"id3v1:{int(m.group(1))}"))
            key = normalise_text(m.group(2))
        elif key.isdigit() and str(int(key)) in t["id3v1"] and len(key) <= 3:
            found.append((t["id3v1"][str(int(key))], f"id3v1:{int(key)}"))
            return
        if key in t["alias"]:
            found.append((t["alias"][key], key))

    whole = normalise_text(raw)
    if whole in t["alias"]:
        found.append((t["alias"][whole], whole))
    else:
        for piece in _SPLIT.split(raw):
            if piece.strip():
                add(piece)
    if not found:
        return None
    cands: list[str] = []
    for fam, _ in found:
        if fam not in cands:
            cands.append(fam)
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


def agreement(tag_family: str | None, audio_family: str) -> bool | None:
    """True/False when the tag mapped to a family, None when it did not (no evidence either way). For the weak-label
    audit on the owner's songs: report the rate with a Wilson interval, never call it accuracy."""
    return None if tag_family is None else tag_family == audio_family
