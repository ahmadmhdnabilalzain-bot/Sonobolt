"""Word links between two songs: exact and rhyme only, no embeddings, no phrase meaning (DJAI-154, step 6).

Rule, from docs/TRANSITION-STUDY.md section 6 and section 10's wordplay plan: when a line of A ends on the word a
line of B starts on, and the handover falls within 0.25 s on a beat, prefer that pairing. The shapes the study read
at 3Style seams: last word of A is the first of B (3 cases, under 0.2 s), one word chained across two consecutive
seams, and parallel stutters (one repeated word answered by another). Rhyme comes from the study's engineering plan,
not from a measured seam.

Handover: B locked to A's bars at A's tempo, seconds from the end of A's word to the start of B's word. Bars must
lock: with any beat allowed, 0.25 s is always reachable at 120 BPM, so the limit would refuse nothing.

``trusted``: the word came from ``lyrics_ref``, re-timed on this file's Whisper words. Whisper alone misreads sung
words, so its links stay untrusted, and a rhyme stays untrusted because spelling is not pronunciation.

Limits: nobody has judged these links by ear; a link says the words and the grid allow it, not that it sounds good.
Word times are Whisper's, whose error (median 0.07-0.28 s on line starts, ``structure.onsets``) is the size of the
limit, so a passing handover still needs its render checked. Line splitting is heuristic (line-start F1 0.63).
Tempo pairs are compared as they stand: half or double time is refused. The Arabic path is an exact match after
letter normalisation, with no prefix stripping, and makes no rhyme claim. Rhyme is claimed for English only.

Lyrics: words live in memory only. ``Word.text`` is left out of ``repr``, and a ``Link`` holds a hash, never a word.
"""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from dataclasses import dataclass, field, replace
from functools import lru_cache
from pathlib import Path

import numpy as np

from ..lyrics_ref import fetch_reference, reference_lines
from ..music.track import Track, bar_index
from ..structure.alignment import align_lines
from ..structure.asr_lines import VOCABLES, asr_tokens, pseudo_lines
from ..structure.onsets import calibrated_onset
from ..structure.tokens import MATCH_SIM, TokenSim, clean_words, fold

MAX_HANDOVER_S = 0.25       # study section 10 item 3; its 3 clear cases were under 0.2 s
ON_BEAT_S = 0.10            # provisional, my first guess, no listener: about a 32nd at 100 BPM plus Whisper's error
MAX_TEMPO_GAP = 0.08        # study section 5: over 8 % the drums go and the beat is let go, so no grid to hand over on
MIN_REPEATS = 2             # provisional: the study names a repeated word, not a count. Whisper can invent repeats
MIN_COVERAGE = 0.2          # as structure.build: a reference matching less than this is another edit
MIN_SYNCED_LINES = 3        # ... unless it is synced and this many lines still matched

_EN = """a an the and or but so if of to in on at by for from with as is am are was were be been being it its i me my
mine you your yours he him his she her hers we us our ours they them their this that these those there here not no
do does did done have has had will would can could shall should may might must just than then too very all some any
what when where who why how which while don t s m d ll ve re ain gonna wanna gotta cause up down out off over
into like get got let know say said go going come came make made"""
_ES = """el la los las un una unos unas y o pero si de del a al en con por para que como es son soy eres fue ser estar
esta este esto estoy yo tu te ti me mi mis tus su sus se lo le les nos nosotros ella ellos no ni mas muy ya hay"""
_FR = """le la les un une des du de et ou mais si a au aux en dans sur pour par avec que qui est es suis sont etre
je tu il elle on nous vous ils elles me te se lui leur mon ma mes ton ta tes son sa ses ce cet cette ne pas plus j l
c d n qu y"""
_AR = """من في على الى إلى عن مع هذا هذه ذلك تلك انا أنا انت انتي هو هي نحن هم كل ما لا لم لن قد كان كانت يا و ف ب ل ك
اللي ده دي دا مش مو شو ليش ايش بس لو اذا إذا كيف ليه عشان علشان يعني اه اي"""
_BASE_STOP = frozenset(fold(w) for w in f"{_EN} {_AR}".split()) | VOCABLES       # code-switching is common: always on
_LANG_STOP = {lang: frozenset(fold(w) for w in text.split()) for lang, text in (("es", _ES), ("fr", _FR))}

_STOPS = {"English": frozenset(fold(w) for w in _EN.split()), "Spanish": _LANG_STOP["es"], "French": _LANG_STOP["fr"]}
LANGUAGE_LEAST = 8          # different small words of one language, under which nothing is said: "la", "el" and "ya" are also Arabic in
                            # Latin letters, so a few of them, however often, tell nothing


def content_word(word: str, language: str | None = None) -> str | None:
    """The folded word when it says something by itself, else ``None``: small words and sung syllables link nothing."""
    tok = fold(_bare(word)).strip(".,!?\"'")
    small = _STOPS.get((language or "").strip().title(), frozenset())
    return tok if len(tok) >= 3 and tok not in _BASE_STOP and tok not in small else None


def language_of(words: list[str]) -> str | None:
    """English, Spanish, French or Arabic, by script and small words; ``None`` where that is not clear. A reading of the whole text: a
    song that changes language, or one of a language not listed here, comes out as its larger part or as nothing."""
    letters = [c for w in words for c in w if c.isalpha()]
    if letters and sum("\u0600" <= c <= "\u06ff" for c in letters) > len(letters) / 2:
        return "Arabic"
    told = {fold(w) for w in words}
    counts = sorted(((sum(w in own for w in told), name) for name, own in _STOPS.items()), reverse=True)
    return counts[0][1] if counts[0][0] >= max(LANGUAGE_LEAST, 2 * counts[1][0]) else None


# English spellings that don't settle the sound: love/move, bear/fear, head/bead, now/know, good/food, come/home.
_AMBIGUOUS_RIMES = frozenset("ough ove ood ear ead own ow ost omb ind eak ould oot ea eat ome one ose ive ave ere oul".split())
_INFLECTIONS = ("ing", "ed", "es", "er", "ly", "s", "y")      # a shared ending alone is not a rhyme
_VOWELS = re.compile(r"[aeiouy]+")


@dataclass(frozen=True)
class Word:
    """One content word of a line. ``text`` is folded lyric text: in memory only, never write it out."""
    text: str = field(repr=False)
    start_s: float
    end_s: float
    bar: int
    repeats: int        # sung this many times in a row at its end of the line


@dataclass(frozen=True)
class Line:
    index: int
    first: Word | None      # None: no content word, or no Whisper word to time it by
    last: Word | None
    lead_s: float           # sung before ``first`` in this line
    tail_s: float           # sung after ``last`` in this line
    trusted: bool           # the words come from lyrics_ref


@dataclass(frozen=True)
class Link:
    kind: str               # same_word | chained | rhyme | parallel
    a_line: int
    b_line: int
    a_bar: int
    b_bar: int
    a_end_s: float
    b_start_s: float
    handover_s: float       # negative: B's word starts before A's ends
    trusted: bool
    why: str                # never contains a word
    word_id: str            # hash of the word, so links can be compared without keeping it


def _word_id(*words: str) -> str:
    return hashlib.sha1("|".join(sorted(words)).encode("utf-8")).hexdigest()[:10]


def _bare(text: str) -> str:
    """Combining marks out, before ``structure.tokens.tokenize``, which otherwise splits a vowelled Arabic word at each mark."""
    return "".join(c for c in unicodedata.normalize("NFKC", text) if unicodedata.category(c) != "Mn")


def _is_content(tok: str, lang: str | None) -> bool:
    return len(tok) >= 2 and not tok.startswith("~") and tok not in _BASE_STOP and tok not in _LANG_STOP.get(lang, ())


def _language(t: Track) -> str | None:
    """The language Whisper heard, from the same file ``Track.words`` reads."""
    names = ["asr_mvsep.json", "asr.json"] if t.record.get("stems", {}).get("provider") == "MVSEP" \
        else ["asr.json", "asr_mvsep.json"]
    for n in names:
        p = t.path / n
        if p.exists():
            return json.loads(p.read_text(encoding="utf-8")).get("language")
    return None


def _run(toks: list[str]) -> int:
    """How many times the first token repeats at the start of the list."""
    n = 1
    while n < len(toks) and toks[n] == toks[0]:
        n += 1
    return n


def _word(t: Track, text: str, sung: dict, repeats: int, first: bool) -> Word:
    # Whisper starts a line's first word early; structure.onsets measured and corrects that. Word ends stay as read.
    start = calibrated_onset(sung["start"], sung["end"])[0] if first else float(sung["start"])
    return Word(text, round(start, 3), round(float(sung["end"]), 3), int(bar_index(np.array([start]), t.bars)[0]), repeats)


def _line(t: Track, index: int, content: list[str], span: list[dict], trusted: bool) -> Line:
    """``content``: the line's content tokens. ``span``: its Whisper tokens, for times."""
    sim = TokenSim()
    first = next((s for s in span if content and sim(content[0], s["tok"]) >= MATCH_SIM), None)
    last = next((s for s in reversed(span) if content and sim(content[-1], s["tok"]) >= MATCH_SIM), None)
    return Line(index,
                _word(t, content[0], first, _run(content), True) if first else None,
                _word(t, content[-1], last, _run(content[::-1]), False) if last else None,
                round(float(first["start"]) - float(span[0]["start"]), 3) if first else 0.0,
                round(float(span[-1]["end"]) - float(last["end"]), 3) if last else 0.0,
                trusted)


def _reference_lines(t: Track, words: list[dict], lang: str | None) -> list[Line] | None:
    """Lines of ``lyrics_ref`` (cache only, no network) re-timed on Whisper. None when there is none that fits."""
    ref = fetch_reference(t.path, offline=True)
    rows = reference_lines(ref) if ref else []
    if not rows:
        return None
    lines, info = align_lines([{**r, "text": _bare(r["text"])} for r in rows], words, t.duration)
    if info["coverage"] < MIN_COVERAGE and not (ref.get("synced") and info["matched_lines"] >= MIN_SYNCED_LINES):
        return None
    wtok = clean_words(words)
    out = []
    for ln in lines:
        if ln["source"] == "asr" and not ln.get("suspect"):
            span = wtok[ln["w_first"]:ln["w_last"] + 1]
            out.append(_line(t, len(out), [x for x in ln["tokens"] if _is_content(x, lang)], span, True))
    return out


def _whisper_lines(t: Track, words: list[dict], lang: str | None) -> list[Line]:
    toks = asr_tokens(words)[0]
    out = []
    for ln in pseudo_lines(words):
        span = toks[ln["tok_span"][0]:ln["tok_span"][1]]
        out.append(_line(t, len(out), [s["tok"] for s in span if _is_content(s["tok"], lang)], span, False))
    return out


def _dir(song: str | Path | Track) -> str:
    return str(song.path if isinstance(song, Track) else song)


@lru_cache(maxsize=64)      # lyrics in memory for the life of the process, nowhere else
def _song(path: str) -> tuple[Track, str | None, list[Line]]:
    t = Track.open(path)
    lang, words = _language(t), [{**x, "word": _bare(x["word"])} for x in t.words()]
    lines = _reference_lines(t, words, lang)
    return t, lang, _whisper_lines(t, words, lang) if lines is None else lines


def line_index(song: str | Path | Track) -> list[Line]:
    """Each vocal line's first and last content word, with bar and time, from the saved words. Read at run time; the
    result holds lyric text, so never write it to a file or log."""
    return _song(_dir(song))[2]


def handover(a_end_s: float, b_start_s: float, a: Track, b: Track) -> tuple[float | None, str]:
    """Seconds from A's word end to B's word start, B locked to A's bars at A's tempo. (None, reason) when refused."""
    pa, pb = float(np.median(np.diff(a.beats))), float(np.median(np.diff(b.beats)))
    gap = abs(pa / pb - 1.0)
    if gap > MAX_TEMPO_GAP:
        return None, f"tempo gap {100 * gap:.1f} % is over {100 * MAX_TEMPO_GAP:.0f} %, no shared beat to hand over on"
    if a.beats_per_bar != b.beats_per_bar:
        return None, f"{a.beats_per_bar} beats a bar against {b.beats_per_bar}, bars cannot lock"
    k = int(np.argmin(np.abs(b.beats - b_start_s)))
    off = b_start_s - float(b.beats[k])
    if abs(off) > ON_BEAT_S:
        return None, f"B's word is {abs(off):.2f} s off its beat, limit {ON_BEAT_S} s"
    same_place = a.beats[a.beat_position == b.beat_position[k]]
    if not same_place.size:
        return None, "no beat of A at that place in the bar"
    gaps = same_place + off * pa / pb - a_end_s
    best = float(gaps[np.argmin(np.abs(gaps))])
    if abs(best) > MAX_HANDOVER_S:
        return None, f"nearest locked handover is {abs(best):.2f} s, limit {MAX_HANDOVER_S} s"
    return round(best, 3), f"handover {best:+.2f} s on beat {int(b.beat_position[k]) + 1} of the bar"


# ponytail: spelling, not sound, so rhymes stay untrusted. A pronouncing dictionary (CMUdict) when a rhyme must decide.
def _rime(word: str) -> str | None:
    """Spelling from the last vowel group on, a silent final e kept with it."""
    groups = list(_VOWELS.finditer(word))
    if len(groups) > 1 and groups[-1].group() == "e" and groups[-1].end() == len(word):
        groups.pop()
    return word[groups[-1].start():] if groups else None


def rhymes(a: str, b: str) -> bool:
    """English spelling rhyme, built to refuse. One word inside the other is a repeat, not a rhyme; a spelling that
    doesn't settle the sound is out; a shared ending like -ing counts only when the sounds before it agree."""
    if not (a.isascii() and b.isascii() and a.isalpha() and b.isalpha()) or a.endswith(b) or b.endswith(a):
        return False
    for suffix in _INFLECTIONS:
        if a.endswith(suffix) and b.endswith(suffix):
            stem_a, stem_b = a[:-len(suffix)], b[:-len(suffix)]
            if bool(_VOWELS.search(stem_a)) != bool(_VOWELS.search(stem_b)):
                return False
            if _VOWELS.search(stem_a):
                a, b = stem_a, stem_b
            break
    ra, rb = _rime(a), _rime(b)
    return ra is not None and ra == rb and len(ra) >= 2 and ra not in _AMBIGUOUS_RIMES


def _relations(x: Line, y: Line, english: bool) -> list[tuple[str, bool, str, tuple[str, ...]]]:
    """What ties A's line ``x`` to B's line ``y`` by its words alone: (kind, trusted, why, words)."""
    a, b = x.last, y.first
    both = x.trusted and y.trusted
    source = "both from lyrics_ref" if both else "Whisper only, may be misheard"
    if a.text == b.text:
        return [("same_word", both, f"same word ends A's line and starts B's, {source}", (a.text,))]
    out = []
    partner = next((w.text for w in (b, y.last) if english and w is not None and rhymes(a.text, w.text)), None)
    if partner:
        out.append(("rhyme", False, "A's last word rhymes with B's line by spelling, pronunciation not checked", (a.text, partner)))
    if a.repeats >= MIN_REPEATS and b.repeats >= MIN_REPEATS:
        out.append(("parallel", both, f"A's repeated word answered by B's repeated word, {source}", (a.text, b.text)))
    return out


def edge_words(song: str | Path | Track, exit_bar: int, entry_bar: int) -> tuple[list[str], list[str]]:
    """Hashes of the trusted words this song can hand over on (last 2 bars of its exit) and arrive on (first 2 of its entry).
    ``link_at`` needs the same word on both sides, so pairs with no hash in common need no more: a set of n songs reads each
    song once instead of n squared pairs through the cache."""
    lines = [x for x in line_index(song) if x.trusted]
    return ([_word_id(x.last.text) for x in lines if x.last and exit_bar - 2 <= x.last.bar < exit_bar],
            [_word_id(x.first.text) for x in lines if x.first and entry_bar <= x.first.bar < entry_bar + 2])


def link_at(links: list[Link], exit_bar: int, entry_bar: int) -> Link | None:
    """The trusted link this join can really hand over: A's word in its last 2 bars, B's in its first 2. Rhymes and Whisper-only
    words stay untrusted, so they can't move a decision."""
    here = [k for k in links if k.trusted and k.kind != "parallel" and exit_bar - 2 <= k.a_bar < exit_bar and entry_bar <= k.b_bar < entry_bar + 2]
    return min(here, key=lambda k: abs(k.handover_s), default=None)


def word_links(a: str | Path | Track, b: str | Path | Track, then: str | Path | Track | None = None) -> list[Link]:
    """Every link from a line of A into a line of B that passes the handover. With ``then``, the next song in the set,
    a same-word link whose word also carries from a later line of B into ``then`` is ``chained``."""
    ta, lang_a, lines_a = _song(_dir(a))
    tb, lang_b, lines_b = _song(_dir(b))
    english = lang_a == lang_b == "en"
    links = []
    for x in lines_a:
        if x.last is None or x.tail_s > MAX_HANDOVER_S:      # A goes on singing through the handover
            continue
        for y in lines_b:
            if y.first is None or y.lead_s > MAX_HANDOVER_S:  # B has already started singing
                continue
            found = _relations(x, y, english)
            gap, where = handover(x.last.end_s, y.first.start_s, ta, tb) if found else (None, "")
            if gap is not None:
                links += [Link(kind, x.index, y.index, x.last.bar, y.first.bar, x.last.end_s, y.first.start_s, gap,
                               trusted, f"{why}; {where}", _word_id(*words)) for kind, trusted, why, words in found]
    if then is None:
        return links
    onward = [k for k in word_links(b, then) if k.kind == "same_word"]
    for i, k in enumerate(links):
        carried = [o for o in onward if k.kind == "same_word" and o.word_id == k.word_id and o.a_line >= k.b_line]
        if carried:
            links[i] = replace(k, kind="chained", trusted=k.trusted and any(o.trusted for o in carried),
                               why=f"one word across two consecutive seams; {k.why}")
    return links
