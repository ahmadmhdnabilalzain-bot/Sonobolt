"""Words two songs share, for a change on a word (the DJ's need, 28 December 2026). Only songs of the SAME language are
paired (owner's rule, DJAI-645: a translation is not a word link), and only words whose start was measured on the voice
(``wordtimes``) are offered, with where to cue them.

``found(songs_dir)`` gives ``{links, not_known}``; ``text(songs_dir)`` is what goes into the DJ's brief. A word is "clean"
when the voice stands ``CLEAR_DB`` over the rest of its song and no other word is within ``APART_S``.

Limits: the words and the language are a speech model's and can be wrong; a word is matched as it is written (accents and
Arabic letter forms folded), so a sung variant or another spelling is missed; that a word is in both songs says nothing
about whether the change works.
"""
from __future__ import annotations

import unicodedata
from pathlib import Path

import numpy as np

from .preflight import language
from .song import BEATS, load
from .sounds import note_name, pitch
from .wordtimes import measured

CLEAR_DB, APART_S = 6.0, 0.25
MIN_LETTERS, LINES = 3, 30
_FOLD = str.maketrans({"ة": "ه", "ى": "ي", "ـ": ""})
# words every song of a language holds: a change on one of them is no change on a word
_COMMON = frozenset("the and you for that this with your are was all but not can from have what when just like "
                    "que los las una por con para como pero more".split()) | frozenset(
    "في من على يا ما لا انا انت انتي هو هي مع كل عن الي لما بس مش".split())


def fold(word: str) -> str:
    """A word as it is compared: lower case, without accents, vowel marks, hamza forms or punctuation."""
    plain = unicodedata.normalize("NFKD", str(word).casefold().translate(_FOLD))
    return "".join(c for c in plain if c.isalnum())


def _uses(folder: Path) -> list[dict]:
    """Every measured word of a song with its place and how clear it stands."""
    words = measured(folder)
    if not words:
        return []
    song = load(folder)
    bar_s = BEATS * 60.0 / song.bpm
    out = []
    for i, w in enumerate(words):
        key = fold(w.get("word", w.get("w", "")))
        if not w.get("measured") or len(key) < MIN_LETTERS or key in _COMMON:
            continue
        a, b = int(w["start"] * song.rate), int(w["end"] * song.rate)
        bar = 1 + (w["start"] - song.beat0 / song.rate) / bar_s
        if b - a < int(0.05 * song.rate) or bar < 1 or bar >= song.bars + 1:
            continue
        voice = song.read("vocals", a, b).mean(axis=1)
        rest = song.read("mix", a, b).mean(axis=1) - voice
        over = 10 * np.log10((np.mean(voice ** 2) + 1e-12) / (np.mean(rest ** 2) + 1e-12))
        near = any(abs(w["start"] - x["end"]) < APART_S for x in words[max(i - 1, 0):i]) or any(
            abs(x["start"] - w["end"]) < APART_S for x in words[i + 1:i + 2])
        out.append({"key": key, "word": str(w.get("word", w.get("w", ""))).strip(" .,!?\"'"), "bar": round(float(bar), 3),
                    "beats": round((w["end"] - w["start"]) * song.bpm / 60.0, 2), "over_db": int(np.clip(round(float(over)), -40, 40)),
                    "clean": bool(over >= CLEAR_DB and not near),
                    "note": note_name(pitch(voice[int(0.01 * song.rate):], song.rate))})
    return out


def found(songs_dir: str | Path) -> dict:
    """``{links: [{word, language, uses: {song: use}}], not_known: [song]}``; the best use of the word in each song."""
    links: dict = {}
    not_known = []
    for folder in sorted(p.parent for p in Path(songs_dir).glob("*/song.json")):
        if not (folder / "words.json").is_file():
            continue
        spoken = language(folder)[0]
        if not spoken:
            not_known.append(folder.name)
            continue
        for use in _uses(folder):
            at = links.setdefault((spoken.casefold(), use["key"]), {"word": use["word"], "language": spoken, "uses": {}})
            best = at["uses"].get(folder.name)
            if best is None or (use["clean"], use["over_db"]) > (best["clean"], best["over_db"]):
                at["uses"][folder.name] = use
    shared = [x for x in links.values() if len(x["uses"]) >= 2]
    shared.sort(key=lambda x: (-sum(u["clean"] for u in x["uses"].values()), -len(x["uses"]), x["word"]))
    return {"links": shared, "not_known": not_known}


def text(songs_dir: str | Path) -> str:
    """The shared words as he reads them; "" when no song has words."""
    got = found(songs_dir)
    if not got["links"] and not got["not_known"]:
        return ""
    out = ["WORDS TWO SONGS SHARE (same language only; the start is measured on the voice; \"bar\" goes into cue_bar or a shot's "
           "from, part voice)"]
    for link in got["links"][:LINES]:
        uses = "; ".join(f"song {no} bar {u['bar']:.3f}, {u['beats']:g} beats, {'clean' if u['clean'] else 'under the music'} "
                         f"({u['over_db']:+d} dB)" + (f", sung {u['note']}" if u["note"] else "")
                         for no, u in sorted(link["uses"].items()))
        out.append(f"  \"{link['word']}\" ({link['language']}): {uses}")
    if not got["links"]:
        out.append("  none found")
    if got["not_known"]:
        out.append(f"  language not known, so not paired: song {', '.join(got['not_known'])}")
    return "\n".join(out)
