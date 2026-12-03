"""Genre strings from file tags: exact matching, an alias table and a family table.

Why: matching a wanted genre as a substring makes ``rock`` match ``punk rock`` and ``rock en espanol``,
``house`` match ``warehouse`` and ``pop`` match ``k-pop`` and ``synthpop``. Here a tag matches a wanted
genre only when their keys are equal (or, for ``family_of``, when the table says the tag belongs to the family).

``genre_key`` is ``textkey`` tokens joined with no separator, so ``Hip-Hop``, ``Hip Hop`` and ``HipHop`` collide
and an Arabic or Cyrillic tag keeps its letters.

Limits: ``ALIASES`` and ``FAMILIES`` are the author's judgement, not measured against any tag corpus; their
coverage of real tag spellings is not measured. The family names are the ones in ``genre_rules.json`` so the
audio genre and the tag genre can be compared, but a tag family is a prior, never an override of what the audio says.
"""
from __future__ import annotations

import re

from . import textkey

_LIST_SPLIT = re.compile(r"[;,/•|]+|\s+&\s+(?=\S)")

# spelling key -> canonical key (both are genre_key outputs)
ALIASES = {
    "hiphop": "hiphop", "rap": "hiphop", "hiphoprap": "hiphop", "rapmusic": "hiphop",
    "rb": "rnb", "randb": "rnb", "rhythmandblues": "rnb", "rnb": "rnb", "rnbsoul": "rnb",
    "dnb": "drumandbass", "db": "drumandbass", "drumnbass": "drumandbass", "drumbass": "drumandbass", "drumandbass": "drumandbass",
    "ukgarage": "ukgarage", "garage": "ukgarage", "2step": "ukgarage",
    "edm": "edm", "electronicdancemusic": "edm", "dance": "edm", "electronic": "electronic", "electronica": "electronic",
    "deephouse": "deephouse", "techhouse": "techhouse", "progressivehouse": "progressivehouse", "house": "house",
    "techno": "techno", "trance": "trance", "dubstep": "dubstep", "trap": "trap",
    "reggaeton": "reggaeton", "regueton": "reggaeton", "reggaetone": "reggaeton",
    "afrobeats": "afrobeats", "afrobeat": "afrobeats", "afropop": "afrobeats", "afro": "afrobeats",
    "amapiano": "amapiano", "piano": "amapiano",
    "arabic": "arabic", "arab": "arabic", "arabicpop": "arabic", "khaleeji": "arabic", "khaliji": "arabic",
    "shaabi": "arabic", "sha3bi": "arabic", "عربي": "arabic", "عربية": "arabic",
    "latin": "latin", "latino": "latin", "latinpop": "latin", "salsa": "latin", "bachata": "latin", "cumbia": "latin",
    "pop": "pop", "popmusic": "pop", "kpop": "kpop", "synthpop": "synthpop", "dancepop": "pop",
    "rock": "rock", "punkrock": "punkrock", "hardrock": "hardrock", "altrock": "altrock", "alternativerock": "altrock",
    "alternative": "altrock", "indierock": "altrock", "indie": "altrock", "metal": "metal", "heavymetal": "metal",
    "soul": "soul", "funk": "funk", "ballad": "ballad", "ballads": "ballad", "balada": "ballad",
    "рок": "rock", "поп": "pop", "рэп": "hiphop", "реп": "hiphop",
}

# canonical key -> family name used in genre_rules.json (None: no family in that table)
FAMILIES = {
    "house": "house", "deephouse": "house", "techhouse": "house", "progressivehouse": "house",
    "techno": "techno", "trance": "edm", "dubstep": "edm", "drumandbass": "edm", "ukgarage": "edm",
    "edm": "edm", "electronic": "edm",
    "hiphop": "hip_hop", "trap": "trap", "rnb": "rnb", "soul": "rnb", "funk": "rnb",
    "pop": "pop", "kpop": "pop", "synthpop": "pop",
    "rock": "rock", "punkrock": "rock", "hardrock": "rock", "altrock": "rock", "metal": "metal",
    "reggaeton": "reggaeton", "afrobeats": "afrobeats", "amapiano": "amapiano", "arabic": "arabic",
    "latin": "latin", "ballad": "ballad",
}


def genre_key(s: str | None) -> str:
    """Whole-string comparison key: ``Hip-Hop`` == ``hip hop`` == ``HipHop``."""
    return "".join(textkey.tokens(s))


def canonical(s: str | None) -> str:
    """Key of the canonical genre for a tag spelling; an unknown spelling is its own key."""
    k = genre_key(s)
    return ALIASES.get(k, k)


def split_genres(value: str | list[str] | None) -> list[str]:
    """A tag value as separate genres. A list is taken as given; a string is split on ``; , / |``."""
    if not value:
        return []
    parts = value if isinstance(value, list) else _LIST_SPLIT.split(value)
    return [p.strip() for p in parts if p and p.strip()]


def genre_matches(tag_value: str | list[str] | None, wanted: str) -> bool:
    """True when one whole genre of ``tag_value`` equals ``wanted`` after aliasing. Never a substring:
    ``Punk Rock`` does not match ``rock``, ``Warehouse`` does not match ``house``."""
    want = canonical(wanted)
    return bool(want) and any(canonical(g) == want for g in split_genres(tag_value))


def family_of(genre: str | None) -> str | None:
    """Family of one genre string by the table, or None when the table has no entry."""
    return FAMILIES.get(canonical(genre))


def tag_families(tag_value: str | list[str] | None) -> list[str]:
    """Distinct families of a tag value, in order of first appearance; unknown genres are skipped."""
    out: list[str] = []
    for g in split_genres(tag_value):
        f = family_of(g)
        if f and f not in out:
            out.append(f)
    return out
