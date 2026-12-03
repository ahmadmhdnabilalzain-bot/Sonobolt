"""Explicit-word detection on the lyrics block (PR-8, docs/analysis/ANALYSIS-SPEC.md section 3.2).

``apply(ctx, lyrics)`` flags words of a ``lyrics_record`` block that are on the English or Arabic list and
returns the block with ``explicit``, ``explicit_spans``, ``wordlists`` and the per-word ``explicit`` flags.

Method: normalise each ASR token (English: lower case, no punctuation, runs of repeated letters squeezed as
a second try; Arabic: no tashkeel or tatweel, alef/ya/taa-marbuta/hamza variants unified, then clitics and
pronoun suffixes stripped), then look it up as a WHOLE TOKEN in the list's expanded forms. There is no
substring matching, so "Scunthorpe"-type errors cannot happen. An ASR split of one word into two adjacent
tokens is joined when the two parts are not both ordinary words. A one-edit variant matches only for list
entries flagged ``fuzzy`` (long terms only).

Limits: the lists are provisional (strong words and slurs only), not exhaustive, and the Arabic list is
pending native-speaker review. Words ASR never wrote or misspelled by more than a variant are not found.
Whole-token matching also flags innocent uses of ambiguous words (a name, an idiom). Latin-script tokens are
checked against the English list only; Arabizi, French or Spanish words are not matched. Nothing here is a
probability or a guarantee that a track is clean.
"""
from __future__ import annotations

import copy
import hashlib
import re
import unicodedata
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from .schema import status_block

WORDLIST_DIR = Path(__file__).resolve().parent / "wordlists"
LANGS = ("en", "ar")
CLEANED_SEVERITIES = ("strong", "slur")      # mild would be listed but not cleaned (spec decision 4)
JOIN_GAP_S = 0.15                            # adjacent ASR tokens closer than this may be one split word
FUZZY_MIN_LEN = 7

_ARABIC = re.compile(r"[؀-ۿݐ-ݿࢠ-ࣿﭐ-﷿ﹰ-﻿]")
_LATIN = re.compile(r"[A-Za-zÀ-ɏ]")
_TASHKEEL = re.compile(r"[ً-ٰٟـۖ-ۭ]")
_AR_MAP = str.maketrans({"آ": "ا", "أ": "ا", "إ": "ا", "ٱ": "ا", "ى": "ي", "ی": "ي", "ې": "ي", "ة": "ه",
                         "ؤ": "و", "ئ": "ي", "ک": "ك", "ھ": "ه", "ہ": "ه", "ء": ""})
_NON_LETTER = re.compile(r"[^\w]|[\d_]", re.UNICODE)

_EN_STOP = frozenset("a an as at be by do go he hi i if in is it me my no of oh on or so to up us we am the and "
                     "you who she they what are her his him hey yo".split())
_AR_STOP = frozenset("و في من على لا ما يا ان هو هي انا انت به له مع عن كل".split())

_AR_PREFIXES = tuple(sorted({p + q + r for p in ("", "و", "ف") for q in ("", "ب", "ل", "ك", "س")
                             for r in ("", "ال")} | {"لل", "ولل", "فلل"}, key=len, reverse=True))
_AR_SUFFIXES = ("", "ي", "ك", "ه", "ها", "هم", "هن", "هما", "كم", "كن", "نا", "ني", "ون", "ين", "ان", "ات")


# ------------------------------------------------------------------ normalisation
def script_lang(text: str) -> str | None:
    """"ar" for Arabic script, "en" for Latin script (assumed English), else None."""
    if _ARABIC.search(text):
        return "ar"
    if _LATIN.search(text):
        return "en"
    return None


_CONTRACTION = re.compile(r"^(\w+?)['\u2019\u2018`\u00b4](?:s|re|ll|ve|d|m|t|em)$")


def normalize_en(token: str) -> str:
    t = unicodedata.normalize("NFKC", token).casefold()
    m = _CONTRACTION.match(t)
    if m:                       # "who're" must not become "whore"; "bitch's" still reaches "bitch"
        t = m.group(1)
    t = unicodedata.normalize("NFD", t)
    t = "".join(c for c in t if not unicodedata.combining(c))     # "fücking" -> "fucking"
    return _NON_LETTER.sub("", t)


def normalize_ar(token: str) -> str:
    t = unicodedata.normalize("NFKC", token)
    t = _TASHKEEL.sub("", t).translate(_AR_MAP)
    return _NON_LETTER.sub("", t)


def _normalize(token: str, lang: str) -> str:
    return normalize_ar(token) if lang == "ar" else normalize_en(token)


def _squeeze(s: str) -> str:
    return re.sub(r"(.)\1+", r"\1", s)


def _edit1(a: str, b: str) -> bool:
    """True if a and b differ by at most one insertion, deletion or substitution."""
    if a == b:
        return True
    if abs(len(a) - len(b)) > 1:
        return False
    if len(a) > len(b):
        a, b = b, a
    i = 0
    while i < len(a) and a[i] == b[i]:
        i += 1
    if len(a) == len(b):
        return a[i + 1:] == b[i + 1:]
    return a[i:] == b[i + 1:]


# ------------------------------------------------------------------ the lists
@dataclass(frozen=True)
class Entry:
    term: str                 # normalised lemma
    severity: str
    exact: bool = False
    fuzzy: bool = False


@dataclass
class WordList:
    lang: str
    version: str
    sha256: str
    entries: list = field(default_factory=list)
    forms: dict = field(default_factory=dict)         # surface form -> Entry
    squeezed: dict = field(default_factory=dict)      # form with repeated letters squeezed -> Entry
    fuzzy: list = field(default_factory=list)         # (form, Entry)
    lemmas: dict = field(default_factory=dict)        # Arabic: normalised lemma -> Entry (clitic stripping)

    @property
    def label(self) -> str:
        return f"{self.version} sha256:{self.sha256}"


def _en_forms(term: str, entry: Entry) -> set[str]:
    forms = {term}
    if entry.exact:
        return forms
    forms |= {term + "s", term + "es"}
    if term.endswith("y"):
        forms.add(term[:-1] + "ies")
    return forms


def _en_verb_forms(term: str) -> set[str]:
    forms = set()
    for suf in ("ed", "ing", "in", "er", "ers"):
        forms.add(term + suf)
        forms.add(term + term[-1] + suf)
        if term.endswith("e"):
            forms.add(term[:-1] + suf)
    return forms


def _parse(path: Path, lang: str) -> WordList:
    raw = path.read_bytes()
    text = raw.decode("utf-8").replace("\r\n", "\n")
    sha = hashlib.sha256(text.encode("utf-8")).hexdigest()
    version = next((ln.split(":", 1)[1].strip() for ln in text.splitlines() if ln.startswith("# version:")), "")
    if not version:
        raise ValueError(f"{path.name}: no '# version:' line")
    wl = WordList(lang=lang, version=version, sha256=sha)
    for ln in text.splitlines():
        ln = ln.strip()
        if not ln or ln.startswith("#"):
            continue
        parts = [p.strip() for p in ln.split("|")]
        term = _normalize(parts[0], lang)
        severity = parts[1] if len(parts) > 1 else "strong"
        flags = {f.strip() for f in (parts[2].split(",") if len(parts) > 2 else []) if f.strip()}
        if not term or severity not in ("strong", "slur", "mild"):
            raise ValueError(f"{path.name}: bad line {ln!r}")
        entry = Entry(term, severity, exact="exact" in flags, fuzzy="fuzzy" in flags and len(term) >= FUZZY_MIN_LEN)
        wl.entries.append(entry)
        forms = _en_forms(term, entry) if lang == "en" else {term}
        if lang == "en" and "verb" in flags:
            forms |= _en_verb_forms(term)
            if not entry.exact:
                forms |= {f + "s" for f in _en_verb_forms(term) if f.endswith(("er",))}
        for f in forms:
            wl.forms.setdefault(f, entry)
            sq = _squeeze(f)
            if len(sq) >= (4 if lang == "en" else 3):
                wl.squeezed.setdefault(sq, entry)
        if entry.fuzzy:
            wl.fuzzy.extend((f, entry) for f in sorted(forms) if len(f) >= FUZZY_MIN_LEN)
        if lang == "ar":
            wl.lemmas.setdefault(term, entry)
    return wl


@lru_cache(maxsize=None)
def load_wordlist(lang: str) -> WordList:
    if lang not in LANGS:
        raise ValueError(f"no word list for {lang!r}")
    return _parse(WORDLIST_DIR / f"{lang}.txt", lang)


# ------------------------------------------------------------------ matching
def _lookup_ar(wl: WordList, norm: str) -> Entry | None:
    hit = wl.forms.get(norm)
    if hit:
        return hit
    for pre in _AR_PREFIXES:
        if not norm.startswith(pre):
            continue
        rest = norm[len(pre):]
        for suf in _AR_SUFFIXES:
            if suf and not rest.endswith(suf):
                continue
            stem = rest[:len(rest) - len(suf)] if suf else rest
            if (pre or suf) and len(stem) < 3:
                continue
            entry = wl.lemmas.get(stem)
            if entry and not entry.exact:
                return entry
    return None


def lookup(token: str, lang: str) -> Entry | None:
    """The list entry a single token matches (whole token, after normalisation), or None."""
    if lang not in LANGS:
        return None
    wl = load_wordlist(lang)
    norm = _normalize(token, lang)
    if not norm:
        return None
    hit = _lookup_ar(wl, norm) if lang == "ar" else wl.forms.get(norm)
    if hit:
        return hit
    sq = _squeeze(norm)
    if sq != norm and len(sq) >= (4 if lang == "en" else 3):
        hit = wl.squeezed.get(sq) or (_lookup_ar(wl, sq) if lang == "ar" else None)
        if hit:
            return hit
    if len(norm) >= FUZZY_MIN_LEN:
        for form, entry in wl.fuzzy:
            if abs(len(norm) - len(form)) <= 1 and _edit1(norm, form):
                return entry
    return None


def _joinable(a: str, b: str, lang: str) -> bool:
    stop = _EN_STOP if lang == "en" else _AR_STOP
    na, nb = _normalize(a, lang), _normalize(b, lang)
    if not na or not nb:
        return False
    if na not in stop and nb not in stop:
        return True
    # one part is a fragment that is not an ordinary word ("sh" + "it")
    return any(len(n) <= 2 and n not in stop for n in (na, nb))


def term_id(lang: str, entry: Entry) -> str:
    return f"{lang}:{entry.term}"


def find(words: list[dict], severities=CLEANED_SEVERITIES) -> list[dict]:
    """Hits in ``words`` (dicts with id, text, start_s, end_s, optional lang), in time order.

    Each hit: word_ids, start_s, end_s, term_id, lang, severity. Not tied to the file system or the record."""
    hits: list[dict] = []
    used: set[int] = set()
    langs = [w.get("lang") or script_lang(w.get("text", "")) for w in words]
    for i, w in enumerate(words):
        if i in used or langs[i] not in LANGS:
            continue
        entry = lookup(w["text"], langs[i])
        ids, last = [i], i
        if entry is None and i + 1 < len(words) and langs[i + 1] == langs[i]:
            nxt = words[i + 1]
            if (nxt["start_s"] - w["end_s"] <= JOIN_GAP_S and _joinable(w["text"], nxt["text"], langs[i])
                    and lookup(nxt["text"], langs[i]) is None):
                entry = lookup(w["text"] + nxt["text"], langs[i])
                ids, last = [i, i + 1], i + 1
        if entry is None or entry.severity not in severities:
            continue
        used.update(ids)
        hits.append({"word_ids": [words[j]["id"] for j in ids], "start_s": w["start_s"],
                     "end_s": max(words[last]["end_s"], w["end_s"]), "term_id": term_id(langs[i], entry),
                     "lang": langs[i], "list": load_wordlist(langs[i]).version, "severity": entry.severity})
    return hits


LIMITS = ("Explicit flags come from a provisional list of strong words and slurs, matched as whole words in "
          "the ASR text; the lists are not exhaustive and ASR misspells or drops words, so 'no explicit words "
          "found' is not 'clean'.",
          "Latin-script words are checked against the English list and Arabic-script words against the "
          "Arabic list only; Arabizi and other languages are not checked.",
          "The Arabic list is pending native-speaker review.")


def apply(ctx, lyrics: dict) -> dict:
    """``lyrics`` with per-word ``explicit``, ``explicit`` (bool), ``explicit_spans`` and ``wordlists`` set."""
    try:
        lists = {lang: load_wordlist(lang) for lang in LANGS}
    except (OSError, ValueError, UnicodeDecodeError):
        return {**lyrics, "explicit": status_block("failed", "word lists unavailable")}
    out = copy.deepcopy(lyrics)
    words = out.get("words") or []
    hits = find(words)
    flagged = {wid for h in hits for wid in h["word_ids"]}
    for w in words:
        w["explicit"] = w["id"] in flagged
    out["words"] = words
    out["explicit_spans"] = hits
    out["explicit"] = bool(hits)
    out["wordlists"] = {lang: wl.label for lang, wl in lists.items()}
    out["limits"] = list(out.get("limits") or []) + [x for x in LIMITS if x not in (out.get("limits") or [])]
    return out
