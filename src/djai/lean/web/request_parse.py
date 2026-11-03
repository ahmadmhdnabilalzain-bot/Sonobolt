"""Rule-based parser: a client's free-text request -> ``setplan`` options.

Understood:

* energy shape (``setplan.SHAPES``): ``build`` (default, low -> high),
  ``descend`` ("start high", "end calm", "wind down"), ``peak_middle``
  ("peak in the middle"), ``as_given`` ("keep my order");
* a fixed first / last song: "start with <title>", "end with <title>",
  "<title> last", "song 3 first" -- matched fuzzily against the uploaded titles;
* an optional duration ("45 minutes", "1 hour") used only when the form leaves
  the duration empty.

The result lists, in plain words, what was understood so the page can show it.
Nothing here is language-model based; unknown phrases are simply ignored.
"""
from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher

SHAPES = ("build", "descend", "peak_middle", "as_given")
SHAPE_TEXT = {
    "build": "energy builds up (calm start, strongest songs last)",
    "descend": "start high energy, end calm",
    "peak_middle": "energy peaks in the middle",
    "as_given": "keep the upload order",
}
MATCH_THRESHOLD = 0.6

# words that describe energy, not a song (so "start with high energy" is a shape)
_ENERGY_WORDS = {
    "high", "higher", "low", "lower", "energy", "energetic", "calm", "calmer", "chill", "chilled",
    "slow", "slower", "fast", "faster", "hard", "harder", "soft", "softer", "strong", "stronger",
    "loud", "louder", "quiet", "quieter", "big", "bang", "banger", "bangers", "relaxed", "relaxing",
    "mellow", "intense", "peak", "hype", "hyped", "party", "a", "an", "the", "some", "very", "really",
    "vibe", "vibes", "mood", "note", "level", "tempo", "power", "powerful", "upbeat", "down", "up",
    "gentle", "light", "heavy", "something", "and", "with", "of", "on", "low-key", "lowkey",
}

_AS_GIVEN = (
    r"\bkeep (?:my|the|this|our)? ?(?:upload(?:ed)? )?order\b", r"\bin (?:my|the) (?:upload(?:ed)? )?order\b",
    r"\bsame order\b", r"\bas (?:i )?uploaded\b", r"\b(?:don'?t|do not|no) (?:re-?order|shuffle|change the order)\b",
    r"\border (?:i|as i) (?:uploaded|gave|added)\b", r"\bas given\b", r"\bfixed order\b",
    r"\bplay (?:them|the songs|songs) in order\b",
)
_PEAK = (
    r"\bpeak(?:s|ing)? (?:in|at|around) the middle\b", r"\bpeak middle\b", r"\bmiddle peak\b",
    r"\bclimax (?:in|at) the middle\b", r"\bhighest (?:energy )?in the middle\b",
    r"\bhigh(?: energy)? in the middle\b", r"\bup (?:and|then) down\b",
    r"\bbuild (?:up )?(?:and|then) (?:cool|calm|wind|come) down\b", r"\bpeak_middle\b",
)
_DESCEND = (
    r"\bstart(?:ing|s)? (?:off |out )?(?:with |on |at )?(?:a |an |the |very |really )?(?:high|hard|strong|big|loud|energetic|intense|hype|fast|banger|bang|upbeat|powerful)\b",
    r"\b(?:end|ending|finish|finishing|close|closing)(?:s)? (?:with |on |at )?(?:a |an |the |something |very |really )?(?:low|calm|chill|chilled|slow|soft|quiet|mellow|relaxed|relaxing|gentle|low-?key|down)\b",
    r"\b(?:calm|chill|chilled|slow|soft|quiet|mellow|relaxed|gentle) (?:ending|end|finish|outro|close)\b",
    r"\bwind(?:s|ing)? down\b", r"\bcool(?:s|ing)? down\b", r"\bcalm(?:s|ing)? down\b",
    r"\bhigh (?:energy )?to (?:low|calm|chill)\b", r"\b(?:energetic|hard|fast|loud) to (?:calm|chill|slow|soft|quiet)\b",
    r"\bdescend(?:ing)?\b", r"\bdecreasing energy\b", r"\bgo(?:ing)? down in energy\b",
)
_BUILD = (
    r"\bbuild(?:s|ing)?(?: up)?\b", r"\bwarm(?:s|ing)? up\b", r"\bcrescendo\b", r"\bramp(?:s|ing)? up\b",
    r"\bstart(?:ing|s)? (?:off |out )?(?:with |on |at )?(?:a |an |the |very |really )?(?:low|calm|chill|chilled|slow|soft|quiet|mellow|relaxed|gentle)\b",
    r"\b(?:end|ending|finish|finishing|close|closing)(?:s)? (?:with |on |at )?(?:a |an |the |very |really )?(?:high|hard|strong|big|loud|bang|banger|energetic|intense|hype|peak)\b",
    r"\blow (?:energy )?to high\b", r"\b(?:calm|chill|slow|soft) to (?:energetic|hard|fast|loud|high)\b",
    r"\bincreasing energy\b", r"\bgo(?:ing)? up in energy\b", r"\bbig finish\b", r"\bstrong finish\b",
)

_START_KW = r"(?:start(?:ing)?|open(?:ing)?|begin(?:ning)?|kick(?: it)? off) (?:the (?:mix|set) )?(?:with|on|by playing|using)"
_END_KW = r"(?:end(?:ing)?|finish(?:ing)?|close(?:ing)?|clos(?:e|ing)|wrap(?: it)? up) (?:the (?:mix|set) )?(?:with|on|by playing|using)"
_STOP = r"(?=\s*(?:[,.;!?\n]|\band\b|\bthen\b|\bbut\b|\bplease\b|\bend(?:ing)? with\b|\bstart(?:ing)? with\b|$))"


def normalize(text: str) -> str:
    """Lower-case, accent-free, punctuation-free form used for matching."""
    t = unicodedata.normalize("NFKD", text or "")
    t = "".join(c for c in t if not unicodedata.combining(c)).lower()
    t = re.sub(r"\.(mp3|wav|m4a|flac)\b", " ", t)
    t = re.sub(r"[\(\[][^)\]]*(official|video|audio|lyric|lyrics|visualizer|hd|hq|remaster(ed)?)[^)\]]*[\)\]]",
               " ", t)
    t = re.sub(r"[_\-–—]+", " ", t)
    t = re.sub(r"[^\w\s']", " ", t)
    t = t.replace("'", "")
    t = re.sub(r"^\s*\d{1,3}\s+", "", t)          # leading track number
    return re.sub(r"\s+", " ", t).strip()


def _score(phrase: str, title: str) -> float:
    p, t = normalize(phrase), normalize(title)
    if not p or not t:
        return 0.0
    if p == t:
        return 1.0
    ratio = SequenceMatcher(None, p, t).ratio()
    pt, tt = set(p.split()), set(t.split())
    contain = 0.0
    if len(p) >= 3 and (p in t or (len(t) >= 3 and t in p)):
        contain = 0.9 if p in t else 0.75
    overlap = len(pt & tt) / max(1, len(pt)) if pt else 0.0
    # artist - title: the phrase may only name the title part
    parts = re.split(r"\s+(?:by|ft|feat)\s+", t)
    best_part = max((SequenceMatcher(None, p, s).ratio() for s in parts), default=0.0)
    return max(ratio, contain, 0.85 * overlap if len(pt) >= 1 and overlap == 1.0 else 0.6 * overlap,
               best_part)


def match_title(phrase: str, titles: dict[str, str]) -> tuple[str | None, float]:
    """Best (song id, score) for ``phrase`` among ``titles`` {id: display title}.

    Also accepts "song 3" / "track 3" / "#3" (1-based upload position)."""
    m = re.fullmatch(r"\s*(?:song|track|number|no\.?|#)\s*(\d{1,3})\s*", phrase.lower())
    if m:
        ids = list(titles)
        k = int(m.group(1)) - 1
        return (ids[k], 1.0) if 0 <= k < len(ids) else (None, 0.0)
    best, best_s = None, 0.0
    for sid, title in titles.items():
        s = _score(phrase, title)
        if s > best_s:
            best, best_s = sid, s
    return (best, best_s) if best_s >= MATCH_THRESHOLD else (None, best_s)


def _energy_only(phrase: str) -> bool:
    words = normalize(phrase).split()
    return bool(words) and all(w in _ENERGY_WORDS for w in words)


def _clean_phrase(p: str) -> str:
    p = p.strip().strip("\"'“”‘’«»").strip()
    p = re.sub(r"^(?:the )?(?:song|track|tune)\s+(?=\D)", "", p, flags=re.I)
    return re.sub(r"\s+(?:song|track)$", "", p, flags=re.I).strip()


def _song_phrases(text: str, which: str) -> list[str]:
    kw = _START_KW if which == "start" else _END_KW
    out = []
    # quoted titles after the keyword first: start with "Say It Right"
    for m in re.finditer(kw + r"\s+[\"“'‘«]([^\"”'’»]+)[\"”'’»]", text, flags=re.I):
        out.append(m.group(1))
    for m in re.finditer(kw + r"\s+(.+?)" + _STOP, text, flags=re.I):
        out.append(m.group(1))
    pos = r"(?:first|opener|opening song|1st)" if which == "start" else r"(?:last|closer|closing song|at the end|final song)"
    for m in re.finditer(r"(?:^|[,.;!?\n]|\band\b|\bthen\b)\s*(?:play\s+)?([^,.;!?\n]+?)\s+(?:as (?:the )?)?" + pos + r"\b",
                         text, flags=re.I):
        out.append(m.group(1))
    lead = r"(?:first|opening) (?:song|track)" if which == "start" else r"(?:last|final|closing) (?:song|track)"
    for m in re.finditer(lead + r"\s*(?:should be|is|=|:)?\s+(.+?)" + _STOP, text, flags=re.I):
        out.append(m.group(1))
    return [_clean_phrase(p) for p in out if _clean_phrase(p)]


def _minutes(text: str) -> float | None:
    t = text.lower()
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*(?:h|hr|hrs|hour|hours)\b(?:\s*(?:and\s*)?(\d+)\s*(?:m|min|mins|minutes)\b)?", t)
    if m:
        return float(m.group(1).replace(",", ".")) * 60 + (float(m.group(2)) if m.group(2) else 0.0)
    if re.search(r"\b(?:an|one) hour\b", t):
        return 60.0
    if re.search(r"\bhalf an hour\b", t):
        return 30.0
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*(?:m|min|mins|minute|minutes)\b", t)
    return float(m.group(1).replace(",", ".")) if m else None


def _any(patterns, text) -> list[str]:
    hits = []
    for p in patterns:
        m = re.search(p, text, flags=re.I)
        if m:
            hits.append(m.group(0))
    return hits


def parse_request(text: str | None, titles: dict[str, str] | None = None) -> dict:
    """Map free text to ``{"shape", "start", "end", "minutes", "understood", "warnings"}``.

    ``titles`` maps song id -> display title in upload order. ``start``/``end`` are
    song ids (or None). ``understood`` holds human-readable lines for the page."""
    titles = dict(titles or {})
    raw = (text or "").strip()
    t = re.sub(r"\s+", " ", raw)
    res = {"text": raw, "shape": "build", "shape_text": SHAPE_TEXT["build"], "shape_source": "default",
           "start": None, "end": None, "start_title": None, "end_title": None,
           "minutes": None, "understood": [], "warnings": []}
    if not t:
        res["understood"].append(f"Default: {SHAPE_TEXT['build']}.")
        return res

    # ---- fixed songs (before shape, so "start with <song>" is not read as energy)
    picked = {}
    for which in ("start", "end"):
        for phrase in _song_phrases(t, which):
            if _energy_only(phrase):
                continue
            sid, score = match_title(phrase, titles)
            if sid is not None:
                picked[which] = (sid, phrase, score)
                break
            res["warnings"].append(f"No uploaded song matches “{phrase}” (wanted as the "
                                   f"{'first' if which == 'start' else 'last'} song).")
    if "start" in picked and "end" in picked and picked["start"][0] == picked["end"][0]:
        res["warnings"].append("The same song was asked to open and close the mix; keeping it as the opener.")
        picked.pop("end")
    for which, (sid, phrase, score) in picked.items():
        res[which] = sid
        res[f"{which}_title"] = titles.get(sid)
        res["understood"].append(f"{'Start' if which == 'start' else 'End'} with “{titles.get(sid)}”"
                                 + (f" (matched “{phrase}”)" if score < 0.999 else "") + ".")
    # remove the song phrases so their words do not trigger energy rules
    t_energy = t
    for which, (sid, phrase, _) in picked.items():
        t_energy = t_energy.replace(phrase, " ")

    # ---- energy shape
    shape, why = None, None
    as_given = _any(_AS_GIVEN, t_energy)
    peak = _any(_PEAK, t_energy)
    desc = _any(_DESCEND, t_energy)
    build = [h for h in _any(_BUILD, t_energy) if not re.match(r"build(?:s|ing)?(?: up)? (?:and|then)", h)]
    if as_given:
        shape, why = "as_given", as_given[0]
    elif peak:
        shape, why = "peak_middle", peak[0]
    elif desc and len(desc) >= len(build):
        shape, why = "descend", desc[0]
    elif build:
        shape, why = "build", build[0]
    for name in SHAPES:          # explicit option names also work: "shape: descend"
        if shape is None and re.search(rf"\b{name}\b", t_energy, flags=re.I):
            shape, why = name, name
    if shape is not None:
        res.update(shape=shape, shape_text=SHAPE_TEXT[shape], shape_source=why)
        res["understood"].insert(0, f"Energy: {SHAPE_TEXT[shape]} (from “{why}”).")
    else:
        res["understood"].insert(0, f"Energy: {SHAPE_TEXT['build']} (default).")
    if desc and build and shape == "descend" and len(build) == len(desc):
        res["warnings"].append("The request mentions both building up and calming down; chose a calm ending.")

    mins = _minutes(t)
    if mins is not None and 1 <= mins <= 600:
        res["minutes"] = round(mins, 1)
        res["understood"].append(f"Duration about {res['minutes']:g} minutes (used if the duration field is empty).")
    return res
