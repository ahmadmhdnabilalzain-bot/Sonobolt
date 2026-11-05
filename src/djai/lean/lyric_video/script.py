"""Writing systems: direction, Arabic shaping and visual order, with the standard library only.

Pillow here has no Raqm (no FriBiDi), and a shaping dependency would make frames differ between machines. The Arabic
Presentation Forms cover contextual letters and lam-alef, and ``unicodedata`` carries the tables: each form decomposes
to its letter with an <isolated>, <final>, <initial> or <medial> tag.

Limits: no font ligatures beyond lam-alef and no kashida. Harakat are dropped, since they would need mark positioning.
Hebrew gets direction and order only. Indic, Thai and other scripts that need a real shaper are not shown (the renderer
hides any word its fonts can't draw), so they never come out as broken text.
"""
from __future__ import annotations

import re
import unicodedata

_MIRROR = str.maketrans("()[]{}<>«»", ")(][}{><»«")
_ZWJ, _ZWNJ, _TATWEEL, _LAM = "‍", "‌", "ـ", "ل"


def _tables() -> tuple[dict[str, dict[str, str]], dict[str, dict[str, str]]]:
    forms: dict[str, dict[str, str]] = {}
    lam_alef: dict[str, dict[str, str]] = {}
    # FE70 first: the base block every Arabic font carries; FB50 adds Persian and Urdu letters
    for cp in [*range(0xFE70, 0xFEFD), *range(0xFB50, 0xFE00)]:
        parts = unicodedata.decomposition(chr(cp)).split()
        if len(parts) < 2 or parts[0] not in ("<isolated>", "<final>", "<initial>", "<medial>"):
            continue
        tag, base = parts[0][1:-1], [chr(int(x, 16)) for x in parts[1:]]
        if len(base) == 1:
            forms.setdefault(base[0], {}).setdefault(tag, chr(cp))
        elif len(base) == 2 and base[0] == _LAM and base[1] in "اآأإ":
            lam_alef.setdefault(base[1], {}).setdefault(tag, chr(cp))
    return forms, lam_alef


_FORMS, _LAM_ALEF = _tables()


def _joins_forward(c: str) -> bool:
    return c == _TATWEEL or c == _ZWJ or "initial" in _FORMS.get(c, {}) or "medial" in _FORMS.get(c, {})


def _joins_back(c: str) -> bool:
    return c == _TATWEEL or c == _ZWJ or "final" in _FORMS.get(c, {})


def is_rtl_char(c: str) -> bool:
    return unicodedata.bidirectional(c) in ("R", "AL")


def direction(text: str) -> str:
    """Base direction by the strong letters' majority; "ltr" when there are none."""
    rtl = sum(is_rtl_char(c) for c in text)
    ltr = sum(unicodedata.bidirectional(c) == "L" for c in text)
    return "rtl" if rtl > ltr else "ltr"


def script_of(word: str) -> str:
    """"arabic", "hebrew", "latin" or "other", from the word's first letter (digits and marks say nothing)."""
    for c in word:
        if c.isalpha():
            name = unicodedata.name(c, "")
            for s in ("ARABIC", "HEBREW", "LATIN"):
                if name.startswith(s):
                    return s.lower()
            return "other"
    return "latin"


def shape_arabic(word: str, has_glyph=None) -> str:
    """Logical-order presentation forms. ``has_glyph``: a form the font lacks falls back to the next plainer one."""
    has_glyph = has_glyph or (lambda c: True)
    letters = [c for c in unicodedata.normalize("NFC", word) if unicodedata.category(c) != "Mn"]
    out, i = [], 0
    while i < len(letters):
        c = letters[i]
        prev = letters[i - 1] if i else ""
        nxt = letters[i + 1] if i + 1 < len(letters) else ""
        back = bool(prev) and _joins_forward(prev) and prev != _ZWNJ
        if c == _LAM and nxt in _LAM_ALEF:
            tag = "final" if back else "isolated"
            lig = _LAM_ALEF[nxt].get(tag, "")
            if lig and has_glyph(lig):
                out.append(lig)
                i += 2
                continue
        forms = _FORMS.get(c)
        if forms:
            forward = bool(nxt) and _joins_back(nxt) and _joins_forward(c)
            tag = ("medial" if back and forward and "medial" in forms else
                   "final" if back and "final" in forms else
                   "initial" if forward and "initial" in forms else "isolated")
            pick = forms.get(tag, c)
            out.append(pick if has_glyph(pick) else forms.get("isolated", c))
        elif c not in (_ZWJ, _ZWNJ):
            out.append(c)
        i += 1
    return "".join(out)


def visual(word: str, has_glyph=None) -> str:
    """The word in left-to-right drawing order: right-to-left runs reversed and mirrored, digit runs left as written."""
    if not any(is_rtl_char(c) for c in word):
        return word
    shaped = shape_arabic(word, has_glyph)
    runs: list[str] = []
    for c in shaped:
        number = unicodedata.bidirectional(c) in ("EN", "AN")
        if runs and runs[-1][0] == ("n" if number else "r"):
            runs[-1] += c
        else:
            runs.append(("n" if number else "r") + c)
    return "".join(r[1:] if r[0] == "n" else r[1:][::-1].translate(_MIRROR) for r in reversed(runs))


def display_word(word: str) -> str:
    """Trailing commas and full stops don't sit well in display type. Question and exclamation marks stay, they carry
    the delivery."""
    return re.sub(r"[,.;:،؛]+([\"”’']?)$", r"\1", word.strip()).strip()
