"""Unicode-safe text keys for titles, artists and genre strings.

The older key in ``energy`` encoded to ASCII and dropped everything else, so an Arabic, Cyrillic or CJK
title became the empty key and matched anything or nothing. This key is NFKC + casefold, keeps every
letter and digit of every script, and treats everything else (punctuation, symbols, spaces) as a
separator. Latin accents are folded (``Beyonce`` == ``Beyoncé``) because online catalogues disagree
about them; marks on other scripts are kept because they can change the word.

Limits: a script without spaces (Chinese, Japanese) gives one token per run of letters, so two
titles match only when those runs are equal; no word segmentation, no transliteration, no synonyms.
"""
from __future__ import annotations

import unicodedata


def _fold_latin_marks(s: str) -> str:
    """Drop combining marks that follow a Latin base letter; keep every other script's marks."""
    out: list[str] = []
    base_latin = False
    for c in unicodedata.normalize("NFKD", s):
        if unicodedata.category(c).startswith("M"):
            if base_latin:
                continue
            out.append(c)
            continue
        base_latin = unicodedata.name(c, "").startswith("LATIN")
        out.append(c)
    return unicodedata.normalize("NFKC", "".join(out))


def tokens(s: str | None) -> list[str]:
    """Casefolded runs of letters, digits and combining marks, in order. ``None`` gives ``[]``."""
    text = _fold_latin_marks(unicodedata.normalize("NFKC", s or "")).casefold()
    out: list[str] = []
    cur: list[str] = []
    for c in text:
        if c.isalnum() or unicodedata.category(c).startswith("M"):
            cur.append(c)
        elif cur:
            out.append("".join(cur))
            cur = []
    if cur:
        out.append("".join(cur))
    return out


def text_key(s: str | None) -> str:
    """One comparison key: the tokens joined by a single space."""
    return " ".join(tokens(s))
