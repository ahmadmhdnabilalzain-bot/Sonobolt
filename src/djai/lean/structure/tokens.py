"""Folded tokens of lyric lines and Whisper words, and fuzzy token similarity."""
from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher

from ..lyrics import drop_hallucinations, normalize

MATCH_SIM = 0.72          # token similarity counted as a match


def fold(token: str) -> str:
    """``lyrics.normalize`` + accent strip + Arabic letter-variant folding."""
    t = normalize(token)
    t = unicodedata.normalize("NFKD", t)
    t = "".join(c for c in t if not unicodedata.combining(c))
    for a, b in (("ة", "ه"), ("ى", "ي"), ("ؤ", "و"), ("ئ", "ي"), ("ء", "")):
        t = t.replace(a, b)
    return t


_SPLIT = re.compile(r"[^\w]+", re.UNICODE)


def tokenize(text: str, strip_parens: bool = False) -> list[str]:
    if strip_parens:
        text = re.sub(r"\([^)]*\)|\[[^\]]*\]", " ", text)
    return [f for f in (fold(p) for p in _SPLIT.split(text or "")) if f]


class TokenSim:
    def __init__(self):
        self.cache: dict[tuple[str, str], float] = {}

    def __call__(self, a: str, b: str) -> float:
        if a == b:
            return 1.0
        if min(len(a), len(b)) <= 2:
            return 0.0
        key = (a, b) if a < b else (b, a)
        s = self.cache.get(key)
        if s is None:
            s = SequenceMatcher(None, a, b).ratio()
            self.cache[key] = s
        return s


def clean_words(words: list[dict], min_prob: float = 0.1) -> list[dict]:
    """Whisper words, hallucinations dropped, split into folded tokens (one entry
    per token, sharing the word's times)."""
    out = []
    for i, w in enumerate(drop_hallucinations(words)):
        if w.get("p", 1.0) < min_prob:
            continue
        for tok in tokenize(w["word"]):
            out.append({"tok": tok, "start": float(w["start"]), "end": float(w["end"]),
                        "p": float(w.get("p", 1.0)), "wid": i})
    return out
