"""Explicit-word detection on the lyrics block (PR-8, docs/analysis/ANALYSIS-SPEC.md section 3.2).

``apply(ctx, lyrics)`` flags words of a ``lyrics_record`` block that are on the English list and in a category
the policy trims, and returns the block with ``explicit``, ``explicit_spans``, ``wordlists`` and the per-word
``explicit`` flags.

Policy (owner, 3 Dec 2026): words are cut; no song is refused or flagged for its themes. Each list entry
carries a category; ``wordlists/policy.json`` maps category -> trim | keep, so changing what counts as explicit
is a data change. **Songs whose lyrics are mainly Arabic are always clean by policy** (``explicit`` False,
reason ``arabic_song_clean_by_policy``) and there is no Arabic list.

Method: normalise each English ASR token (lower case, accents, punctuation, contractions), look it up as a
WHOLE TOKEN in the list's expanded forms (plural and, for verbs, -ed/-ing/-in/-er). No substring matching, so
"Scunthorpe"-type errors cannot happen. Ordinary words with a second meaning (weed, coke, gay, queer, ass ...) carry ``needs:`` / ``unless:`` context words that must (not) occur within 3 words. An ASR split of one
word into two adjacent tokens is joined when the parts are not both ordinary words. Religious expletives are listed as fixed phrases only
("oh my god"), never as single words. A one-edit variant matches
only for entries flagged ``fuzzy`` (long terms only).

Limits: the list is provisional, not exhaustive and not yet checked against UAE radio rules (primary law texts
were not read, docs/analysis/UAE-RADIO-STANDARDS.md). Context rules are word lists, not understanding: they
miss slang and flag some ordinary uses. Words ASR never wrote, or misspelled beyond a variant, are not found.
Latin-script tokens are checked as English; other languages are not. The Arabic-song test counts script, not
meaning. Nothing here is a probability or a guarantee that a track is clean.
"""
from __future__ import annotations

import copy
import hashlib
import json
import re
import unicodedata
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from .schema import status_block

WORDLIST_DIR = Path(__file__).resolve().parent / "wordlists"
LANGS = ("en",)
ARABIC_SONG_REASON = "arabic_song_clean_by_policy"
ARABIC_SHARE_MIN = 0.5            # share of Arabic-script words (of all Arabic- and Latin-script words) above which a song is "mainly Arabic"
CONTEXT_WINDOW = 3                # words on each side checked for needs:/unless:
JOIN_GAP_S = 0.15                 # adjacent ASR tokens closer than this may be one split word
FUZZY_MIN_LEN = 7

_ARABIC = re.compile(r"[؀-ۿݐ-ݿࢠ-ࣿﭐ-﷿ﹰ-﻿]")
_LATIN = re.compile(r"[A-Za-zÀ-ɏ]")
_NON_LETTER = re.compile(r"[^\w]|[\d_]", re.UNICODE)
_CONTRACTION = re.compile(r"^(\w+?)['’‘`´](?:s|re|ll|ve|d|m|t|em)$")
_STOP = frozenset("a an as at be by do go he hi i if in is it me my no of oh on or so to up us we am the and "
                  "you who she they what are her his him hey yo".split())


# ------------------------------------------------------------------ normalisation
def script_lang(text: str) -> str | None:
    """"ar" for Arabic script, "en" for Latin script (assumed English), else None."""
    if _ARABIC.search(text):
        return "ar"
    if _LATIN.search(text):
        return "en"
    return None


def normalize_en(token: str) -> str:
    t = unicodedata.normalize("NFKC", token).casefold()
    m = _CONTRACTION.match(t)
    if m:                       # "who're" must not become "whore"; "bitch's" still reaches "bitch"
        t = m.group(1)
    t = unicodedata.normalize("NFD", t)
    t = "".join(c for c in t if not unicodedata.combining(c))     # "fücking" -> "fucking"
    return _NON_LETTER.sub("", t)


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


# ------------------------------------------------------------------ the list and the policy
@dataclass(frozen=True)
class Entry:
    term: str                 # normalised lemma
    category: str
    exact: bool = False
    fuzzy: bool = False
    needs: frozenset = frozenset()
    unless: frozenset = frozenset()
    phrase: tuple = ()        # normalised words of a multi-word entry; () for a single word


@dataclass
class WordList:
    lang: str
    version: str
    sha256: str
    entries: list = field(default_factory=list)
    forms: dict = field(default_factory=dict)         # surface form -> Entry
    squeezed: dict = field(default_factory=dict)      # form with repeated letters squeezed -> Entry
    fuzzy: list = field(default_factory=list)         # (form, Entry)
    phrases: dict = field(default_factory=dict)       # first word -> [Entry, ...], longest first

    @property
    def label(self) -> str:
        return f"{self.version} sha256:{self.sha256}"


@dataclass
class Policy:
    version: str
    sha256: str
    actions: dict                                     # category -> "trim" | "keep"

    @property
    def label(self) -> str:
        return f"{self.version} sha256:{self.sha256}"


def _forms(term: str, entry: Entry, verb: bool) -> set[str]:
    forms = {term}
    if entry.exact:
        return forms
    forms |= {term + "s", term + "es"}
    if term.endswith("y"):
        forms.add(term[:-1] + "ies")
    if verb:
        for suf in ("ed", "ing", "in", "er", "ers"):
            forms |= {term + suf, term + term[-1] + suf}
            if term.endswith("e"):
                forms.add(term[:-1] + suf)
    return forms


def _words_flag(flag: str, prefix: str) -> frozenset:
    return frozenset(normalize_en(w) for w in flag[len(prefix):].split("/") if w.strip())


def _parse_policy(path: Path) -> Policy:
    raw = path.read_bytes().decode("utf-8").replace("\r\n", "\n")
    data = json.loads(raw)
    cats = data.get("categories")
    if not isinstance(cats, dict) or not cats or any(v not in ("trim", "keep") for v in cats.values()):
        raise ValueError(f"{path.name}: categories must map to trim or keep")
    return Policy(version=str(data.get("version") or ""), sha256=hashlib.sha256(raw.encode("utf-8")).hexdigest(),
                  actions=dict(cats))


def _parse(path: Path, lang: str, categories) -> WordList:
    text = path.read_bytes().decode("utf-8").replace("\r\n", "\n")
    version = next((ln.split(":", 1)[1].strip() for ln in text.splitlines() if ln.startswith("# version:")), "")
    if not version:
        raise ValueError(f"{path.name}: no '# version:' line")
    wl = WordList(lang=lang, version=version, sha256=hashlib.sha256(text.encode("utf-8")).hexdigest())
    for ln in text.splitlines():
        ln = ln.strip()
        if not ln or ln.startswith("#"):
            continue
        parts = [p.strip() for p in ln.split("|")]
        category = parts[1] if len(parts) > 1 else ""
        flags = [f.strip() for p in parts[2:] for f in p.split(",") if f.strip()]
        words = tuple(normalize_en(w) for w in parts[0].split())
        term = " ".join(words)
        if not words or not all(words) or category not in categories or (len(words) > 1) != ("phrase" in flags):
            raise ValueError(f"{path.name}: bad line {ln!r}")
        entry = Entry(term, category, exact="exact" in flags,
                      fuzzy="fuzzy" in flags and len(term) >= FUZZY_MIN_LEN,
                      needs=frozenset().union(*[_words_flag(f, "needs:") for f in flags if f.startswith("needs:")]),
                      unless=frozenset().union(*[_words_flag(f, "unless:") for f in flags if f.startswith("unless:")]),
                      phrase=words if len(words) > 1 else ())
        wl.entries.append(entry)
        if entry.phrase:
            wl.phrases.setdefault(words[0], []).append(entry)
            wl.phrases[words[0]].sort(key=lambda e: -len(e.phrase))
            continue
        forms = _forms(term, entry, "verb" in flags)
        for f in forms:
            wl.forms.setdefault(f, entry)
            sq = _squeeze(f)
            if len(sq) >= 4:
                wl.squeezed.setdefault(sq, entry)
        if entry.fuzzy:
            wl.fuzzy.extend((f, entry) for f in sorted(forms) if len(f) >= FUZZY_MIN_LEN)
    return wl


@lru_cache(maxsize=None)
def load_policy() -> Policy:
    return _parse_policy(WORDLIST_DIR / "policy.json")


@lru_cache(maxsize=None)
def load_wordlist(lang: str = "en") -> WordList:
    if lang not in LANGS:
        raise ValueError(f"no word list for {lang!r}")
    return _parse(WORDLIST_DIR / f"{lang}.txt", lang, load_policy().actions)


def clear_caches() -> None:
    load_policy.cache_clear()
    load_wordlist.cache_clear()


# ------------------------------------------------------------------ matching
def lookup(token: str, lang: str = "en") -> Entry | None:
    """The list entry a single token matches (whole token, after normalisation), or None. Context rules
    (needs/unless) are applied by ``find``, which sees the neighbouring words."""
    if lang not in LANGS:
        return None
    wl = load_wordlist(lang)
    norm = normalize_en(token)
    if not norm:
        return None
    hit = wl.forms.get(norm)
    if hit:
        return hit
    sq = _squeeze(norm)
    if sq != norm and len(sq) >= 4:
        hit = wl.squeezed.get(sq)
        if hit:
            return hit
    if len(norm) >= FUZZY_MIN_LEN:
        for form, entry in wl.fuzzy:
            if abs(len(norm) - len(form)) <= 1 and _edit1(norm, form):
                return entry
    return None


def _phrase_at(words: list[dict], i: int, langs: list) -> Entry | None:
    """The phrase entry whose words are exactly words[i:i+n] (consecutive ASR words), or None."""
    for entry in load_wordlist("en").phrases.get(normalize_en(words[i]["text"]), []):
        n = len(entry.phrase)
        if i + n <= len(words) and all(langs[j] == "en" and normalize_en(words[j]["text"]) == entry.phrase[j - i]
                                       for j in range(i, i + n)):
            return entry
    return None


def _joinable(a: str, b: str) -> bool:
    na, nb = normalize_en(a), normalize_en(b)
    if not na or not nb:
        return False
    if na not in _STOP and nb not in _STOP:
        return True
    # one part is a fragment that is not an ordinary word ("sh" + "it")
    return any(len(n) <= 2 and n not in _STOP for n in (na, nb))


def _context_ok(entry: Entry, words: list[dict], first: int, last: int) -> bool:
    if not entry.needs and not entry.unless:
        return True
    near = {normalize_en(words[j]["text"]) for j in
            [*range(max(0, first - CONTEXT_WINDOW), first), *range(last + 1, min(len(words), last + 1 + CONTEXT_WINDOW))]}
    if entry.unless & near:
        return False
    return not entry.needs or bool(entry.needs & near)


def term_id(lang: str, entry: Entry) -> str:
    return f"{lang}:{entry.term}"


def find(words: list[dict], policy: dict | None = None) -> list[dict]:
    """Trimmed-category hits in ``words`` (dicts with id, text, start_s, end_s, optional lang), in time order.

    ``policy`` is a category -> "trim" | "keep" table (default: ``wordlists/policy.json``); a category missing
    from it is trimmed, so a new category is cut until someone decides otherwise. Each hit: word_ids, start_s,
    end_s (the ASR times of the matched words), aligned_start_s / aligned_end_s (None: PR-9 fills them from
    forced alignment), time_source, term_id, lang, list, category, action."""
    actions = load_policy().actions if policy is None else policy
    hits: list[dict] = []
    used: set[int] = set()
    langs = [w.get("lang") or script_lang(w.get("text", "")) for w in words]
    for i, w in enumerate(words):
        if i in used or langs[i] != "en":
            continue
        entry = _phrase_at(words, i, langs)
        first, last = i, i + len(entry.phrase) - 1 if entry else i
        if entry is None:
            entry = lookup(w["text"])
        if entry is None and i + 1 < len(words) and langs[i + 1] == "en":
            nxt = words[i + 1]
            if (nxt["start_s"] - w["end_s"] <= JOIN_GAP_S and _joinable(w["text"], nxt["text"])
                    and lookup(nxt["text"]) is None):
                entry = lookup(w["text"] + nxt["text"])
                last = i + 1
        if entry is None or not _context_ok(entry, words, first, last):
            continue
        action = actions.get(entry.category, "trim")
        if action != "trim":
            continue
        used.update(range(first, last + 1))
        hits.append({"word_ids": [words[j]["id"] for j in range(first, last + 1)],
                     "start_s": w["start_s"], "end_s": max(words[last]["end_s"], w["end_s"]),
                     "aligned_start_s": None, "aligned_end_s": None, "time_source": "asr",
                     "term_id": term_id("en", entry), "lang": "en", "list": load_wordlist("en").version,
                     "category": entry.category, "action": action})
    return hits


def arabic_share(words: list[dict]) -> float:
    """Share of Arabic-script words among the Arabic- and Latin-script words (0.0 when there are none)."""
    scripts = [w.get("lang") or script_lang(w.get("text", "")) for w in words]
    ar, en = scripts.count("ar"), scripts.count("en")
    return ar / (ar + en) if ar + en else 0.0


def is_arabic_song(words: list[dict]) -> bool:
    return arabic_share(words) > ARABIC_SHARE_MIN


LIMITS = ("Explicit flags come from a provisional word list matched as whole words in the ASR text, with the "
          "categories the owner's clean-version policy trims; the list is not exhaustive, ASR misspells or drops "
          "words, and context rules are word lists, so 'no explicit words found' is not 'clean'.",
          "Policy and word list are provisional until the UAE radio research is final (primary law texts were "
          "not read).",
          "Only English words are checked; Latin-script words in other languages are not understood. Songs "
          "that are mainly Arabic are clean by policy and not checked.")


def apply(ctx, lyrics: dict) -> dict:
    """``lyrics`` with per-word ``explicit``, ``explicit`` (bool), ``explicit_spans`` and ``wordlists`` set."""
    try:
        wl, policy = load_wordlist("en"), load_policy()
    except (OSError, ValueError, UnicodeDecodeError):
        return {**lyrics, "explicit": status_block("failed", "word list unavailable")}
    out = copy.deepcopy(lyrics)
    words = out.get("words") or []
    arabic = is_arabic_song(words)
    hits = [] if arabic else find(words, policy.actions)
    flagged = {wid for h in hits for wid in h["word_ids"]}
    for w in words:
        w["explicit"] = w["id"] in flagged
    out["words"] = words
    out["explicit_spans"] = hits
    out["explicit"] = bool(hits)
    if arabic:
        out["explicit_reason"] = ARABIC_SONG_REASON
    else:
        out.pop("explicit_reason", None)
    out["wordlists"] = {"en": wl.label, "policy": policy.label}
    out["limits"] = list(out.get("limits") or []) + [x for x in LIMITS if x not in (out.get("limits") or [])]
    return out
