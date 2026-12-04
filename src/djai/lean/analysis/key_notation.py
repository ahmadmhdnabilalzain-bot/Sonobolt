"""Key notation normaliser (BUILD-LIST 37; findings 353 F5, 359 F15).

One canonical key is `(tonic pitch class 0-11 with C = 0, mode "major" | "minor")`. Every notation is a view:

- Camelot: `8A` = A minor, `8B` = C major (number 1-12, letter A minor / B major).
- Open Key: `1m` = A minor, `1d` = C major (number = Camelot number minus 7, mod 12; `d` major, `m` minor).
- Traditional: `A minor`, `C# minor`, `Db major`, in the spelling rule of `key.SPELLING` or forced flat / sharp.
- Common tag spellings: `Am`, `A min`, `a minor`, `F#m`, `Gbmaj`, `Bb`, `8a`, `08A`, `1M`... (see `parse_key`).

`parse_key` is deliberately strict: text it cannot read raises `ValueError` rather than guessing, and
`try_parse_key` returns `None`. A key tag is the customer's hint, not truth; this module only converts.

Limits: no chord symbols (`Am7`), no modes beyond major / minor (`dorian`), no tuning, no "no key" markers.
A bare lowercase note (`a`) is read as major; a bare note letter is always major.
"""
from __future__ import annotations

import re

SHARP_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
FLAT_NAMES = ("C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B")
# Spec spelling (fewest accidentals, sharps win ties); kept equal to analysis.key.SPELLING (a test checks it).
SPEC_NAMES = {"major": ("C", "Db", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"),
              "minor": ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "Bb", "B")}

_NOTE_PC = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
_MODE_WORDS = {"": "major", "maj": "major", "major": "major", "ionian": "major",
               "m": "minor", "min": "minor", "minor": "minor", "aeolian": "minor"}

_WHEEL_RE = re.compile(r"^(\d{1,2})([abdm])$", re.IGNORECASE)
_NOTE_RE = re.compile(r"^([A-Ga-g])([#♯b♭]?)(.*)$")


def _check(tonic_pc: int, mode: str) -> tuple[int, str]:
    if mode not in ("major", "minor"):
        raise ValueError(f"mode must be 'major' or 'minor', got {mode!r}")
    return int(tonic_pc) % 12, mode


# ------------------------------------------------------------------ emit
def to_camelot(tonic_pc: int, mode: str) -> str:
    pc, mode = _check(tonic_pc, mode)
    rel_major = (pc + 3) % 12 if mode == "minor" else pc      # a minor key shares its number with its relative major
    return f"{(8 + 7 * rel_major) % 12 or 12}{'A' if mode == 'minor' else 'B'}"


def to_open_key(tonic_pc: int, mode: str) -> str:
    num = int(to_camelot(tonic_pc, mode)[:-1])
    return f"{(num - 7 - 1) % 12 + 1}{'m' if mode == 'minor' else 'd'}"


def to_traditional(tonic_pc: int, mode: str, spelling: str = "spec") -> str:
    """`'A minor'`. ``spelling``: 'spec' (fewest accidentals), 'flat' or 'sharp'."""
    pc, mode = _check(tonic_pc, mode)
    if spelling == "spec":
        names = SPEC_NAMES[mode]
    elif spelling == "flat":
        names = FLAT_NAMES
    elif spelling == "sharp":
        names = SHARP_NAMES
    else:
        raise ValueError(f"unknown spelling {spelling!r}")
    return f"{names[pc]} {mode}"


def to_short(tonic_pc: int, mode: str, spelling: str = "spec") -> str:
    """Tag-style name: `Am`, `C`, `F#m`."""
    pc, mode = _check(tonic_pc, mode)
    return to_traditional(pc, mode, spelling).split()[0] + ("m" if mode == "minor" else "")


def wheel_seq(tonic_pc: int, mode: str) -> int:
    """Sort index 0-23 along the Camelot wheel: 1A, 1B, 2A, 2B, ... 12B."""
    code = to_camelot(tonic_pc, mode)
    return (int(code[:-1]) - 1) * 2 + (0 if code[-1] == "A" else 1)


def notations(tonic_pc: int, mode: str) -> dict:
    """Every notation of one key."""
    pc, mode = _check(tonic_pc, mode)
    return {"tonic_pc": pc, "mode": mode, "camelot": to_camelot(pc, mode), "open_key": to_open_key(pc, mode),
            "traditional": to_traditional(pc, mode), "traditional_flat": to_traditional(pc, mode, "flat"),
            "traditional_sharp": to_traditional(pc, mode, "sharp"), "short": to_short(pc, mode),
            "seq": wheel_seq(pc, mode)}


# ------------------------------------------------------------------ parse
def _parse_wheel(num: int, letter: str) -> tuple[int, str]:
    if not 1 <= num <= 12:
        raise ValueError(f"wheel number out of range 1-12: {num}")
    if letter in ("a", "b"):                                   # Camelot
        mode = "minor" if letter == "a" else "major"
        camelot_num = num
    else:                                                      # Open Key: Camelot number = open number + 7
        mode = "minor" if letter == "m" else "major"
        camelot_num = (num + 7 - 1) % 12 + 1
    for pc in range(12):
        major_pc = (pc + 3) % 12 if mode == "minor" else pc
        if (8 + 7 * major_pc) % 12 == camelot_num % 12:
            return pc, mode
    raise ValueError("unreachable")                            # pragma: no cover


def parse_key(text: str) -> tuple[int, str]:
    """`(tonic_pc, mode)` from any supported spelling; ValueError when unreadable.

    Accepted: Camelot (`8A`, `08a`), Open Key (`1m`, `1d`, case-insensitive), tag names
    (`Am`, `A min`, `a minor`, `F#m`, `Gb major`, `Bbmaj`, `C`, `Db`, `A♭m`), enharmonics (`Cb`, `E#`,
    `Fb`, `B#`). A digit-first string is a wheel code; a letter-first string is a note name. Spaces,
    hyphens and underscores are ignored. A trailing `M` after a note (`AM`) means major, `m` minor.
    """
    if not isinstance(text, str):
        raise ValueError(f"not a key string: {text!r}")
    s = re.sub(r"[\s_\-]+", "", text.strip())
    if s.lower().endswith("key"):
        s = s[:-3]
    if not s:
        raise ValueError("empty key string")
    w = _WHEEL_RE.match(s)
    if w:
        return _parse_wheel(int(w.group(1)), w.group(2).lower())
    n = _NOTE_RE.match(s)
    if not n:
        raise ValueError(f"unreadable key: {text!r}")
    letter, acc, rest = n.group(1), n.group(2), n.group(3)
    mode = "major" if rest == "M" else _MODE_WORDS.get(rest.lower())
    if mode is None:
        raise ValueError(f"unreadable key mode {rest!r} in {text!r}")
    pc = _NOTE_PC[letter.upper()] + (1 if acc in ("#", "♯") else -1 if acc in ("b", "♭") else 0)
    return pc % 12, mode


def try_parse_key(text) -> tuple[int, str] | None:
    try:
        return parse_key(text)
    except ValueError:
        return None


def normalise(text: str) -> dict | None:
    """All notations for any readable key spelling, or None."""
    k = try_parse_key(text)
    return None if k is None else notations(*k)
