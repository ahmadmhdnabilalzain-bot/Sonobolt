"""Rule-based parser: a client's free-text request -> ``setplan`` options.

Understood:

* energy shape (the customer picks one of two, ``setplan`` shapes ``build`` and ``descend``):
  ``build`` (default): low energy to high, the mix ends on a peak ("build up", "low to high",
  "end with a peak", "warm up"); ``descend``: high energy to low, it starts strong and ends calm
  ("high to low", "start high", "end calm", "descending"), also in Arabic (the page's own labels).
  Songs are ordered by energy and BPM together (``setplan.plan_order``); the tempo is Sonobolt's, so
  tempo words ("fast", "slow", "bpm") set nothing and are declined with a warning;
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

SHAPE_TEXT = {
    "build": "low to high: the energy builds and the mix ends on a peak",
    "descend": "high to low: the mix starts strong and ends calm",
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
    "climax", "bangin", "banging", "high-energy", "wind", "winding", "cool", "cooling", "it",
}

_HIGH = r"(?:high(?:[ -]energy)?|hard|strong|big|loud|energetic|intense|hype|banger|bang(?:ing|in)?|upbeat|powerful)"
_LOW = r"(?:low|calm|chill|chilled|soft|quiet|mellow|relaxed|relaxing|gentle|low-?key|down)"
_ART = r"(?:a |an |the |something |very |really )?"
_END = r"(?:end|ending|finish|finishing|close|closing|wrap(?:ping)? up)(?:s)?"
_START = r"(?:start(?:ing|s)?|open(?:ing|s)?|begin(?:ning|s)?|kick(?: it)? off)"

# a steady fall over the whole set
_DESCEND = (
    r"\bdescend(?:ing)?\b", r"\bdecreasing energy\b", r"\bgo(?:ing)? down in energy\b",
    r"\bhigh (?:energy )?to (?:low|calm|chill)\b", r"\b(?:energetic|hard|loud) to (?:calm|chill|soft|quiet)\b",
    r"\b(?:get|getting|keep|keeps) (?:calmer|softer|quieter)\b", r"\ball the way down\b",
    r"من ال[أا]على إلى ال[أا]دنى", r"من العالي إلى (?:المنخفض|الهادئ)",
    r"\bstrongest (?:songs? )?first\b",
)
_START_HIGH = (
    r"ابد[أا][\u064B-\u0652]*\s+بقوة",
    rf"\b{_START} (?:off |out )?(?:with |on |at )?{_ART}{_HIGH}\b",
    rf"\b{_HIGH} (?:start|opening|opener|intro)\b", r"\bstart[ _]high\b", r"\bopen with a bang\b",
)
_START_LOW = (
    rf"\b{_START} (?:off |out )?(?:with |on |at )?{_ART}{_LOW}\b",
    r"\b(?:calm|chill|soft|quiet|mellow|gentle) (?:start|opening|opener)\b",
)
_END_LOW = (
    r"انته[\u064B-\u0652]*\s+هادئ",
    rf"\b{_END} (?:with |on |at )?{_ART}{_LOW}\b",
    r"\b(?:calm|chill|chilled|soft|quiet|mellow|relaxed|gentle) (?:ending|end|finish|outro|close)\b",
    r"\bwind(?:s|ing)? (?:it )?down\b", r"\bcool(?:s|ing)? (?:it )?down\b", r"\bcalm(?:s|ing)? (?:it )?down\b",
    r"\bbring (?:it|the energy) down\b", r"\bcome down at the end\b", r"\blow[ _]end\b",
)
_END_PEAK = (
    r"انته[\u064B-\u0652]*\s+بذروة",
    rf"\b{_END} (?:with |on |at )?{_ART}(?:peak|climax)\b",
    r"\bpeak(?:s|ing)? (?:at|near|towards?|before|by) the end\b", r"\bclimax (?:at|near|towards?) the end\b",
    r"\bpeak[ _]end\b",
)
_END_HIGH = (
    rf"\b{_END} (?:with |on |at )?{_ART}{_HIGH}\b", r"\bbig finish\b", r"\bstrong finish\b",
    r"\bhighest (?:energy )?(?:songs? )?last\b",
)
_BUILD = (
    r"من ال[أا]دنى إلى ال[أا]على", r"من (?:المنخفض|الهادئ) إلى العالي", r"\bتصاعد",
    r"\bbuild(?:s|ing)?(?: (?:it )?up)?\b", r"\bwarm(?:s|ing)?(?: it)? up\b", r"\bcrescendo\b", r"\bramp(?:s|ing)? up\b",
    r"\blow (?:energy )?to high\b", r"\b(?:calm|chill|soft) to (?:energetic|hard|loud|high)\b",
    r"\bincreasing energy\b", r"\bgo(?:ing)? up in energy\b",
)

# Tempo is ours: these words never pick a direction, and the page is told so
_TEMPO = r"\b(?:tempo|bpm|speed|fast(?:er)?|slow(?:er)?)\b"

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
    # quoted titles after the keyword first: start with "Song Title"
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


def _shape(t: str, warnings: list[str]) -> tuple[str | None, str | None]:
    """(shape, the phrase it came from) for the energy part of a request.

    Two directions only. High to low (``descend``): "high to low", "descending", a high-energy
    start, a calm ending. Low to high (``build``): "low to high", "build up", "warm up", a calm
    start, an ending on a peak or high energy. Words for both directions at once keep the
    default (``build``) and say so; no direction word is the default too."""
    down = _any(_DESCEND, t) + _any(_START_HIGH, t) + _any(_END_LOW, t)
    up = _any(_BUILD, t) + _any(_START_LOW, t) + _any(_END_PEAK, t) + _any(_END_HIGH, t)
    if down and up:
        warnings.append("The request asks for both low-to-high and high-to-low; kept the default, low to high.")
        return "build", up[0]
    if down:
        return "descend", down[0]
    if up:
        return "build", up[0]
    return None, None


def parse_request(text: str | None, titles: dict[str, str] | None = None) -> dict:
    """Map free text to ``{"shape", "start", "end", "minutes", "understood", "warnings"}``.

    ``titles`` maps song id -> display title in upload order. ``start``/``end`` are
    song ids (or None). ``understood`` holds human-readable lines for the page."""
    titles = dict(titles or {})
    raw = (text or "").strip()
    t = re.sub(r"\s+", " ", raw)
    res = {"text": raw, "shape": "build", "shape_text": SHAPE_TEXT["build"], "shape_source": "default",
           "tempo_ours": False, "start": None, "end": None, "start_title": None, "end_title": None,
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
    if re.search(_TEMPO, t_energy, flags=re.I):
        res["tempo_ours"] = True
        res["warnings"].append("Sonobolt sets the tempo and the running order of the mix; "
                               "only the energy direction is yours to choose.")
    shape, why = _shape(t_energy, res["warnings"])
    if shape is not None:
        text = SHAPE_TEXT[shape]
        res.update(shape=shape, shape_text=text, shape_source=why)
        res["understood"].insert(0, f"Energy: {text} (from “{why}”).")
    else:
        res["understood"].insert(0, f"Energy: {SHAPE_TEXT['build']} (default).")

    mins = _minutes(t)
    if mins is not None and 1 <= mins <= 600:
        res["minutes"] = round(mins, 1)
        res["understood"].append(f"Duration about {res['minutes']:g} minutes (used if the duration field is empty).")
    return res
