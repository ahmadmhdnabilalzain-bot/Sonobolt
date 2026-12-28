"""Finds a word or a phrase in what was heard sung (SONOBOLT-VS-PRO: lyric search, word play). The words stay on this
machine.

    python -m djai.lean.booth.lyricsearch SONGS "word or phrase"

A word is compared without case, accents, vowel marks, hamza forms or punctuation; a phrase is found where its words
follow one another. The last word may be longer than asked ("love" finds "lovely").

Limits: the words are a speech model's and can be wrong or missing; another spelling of a sung word is missed.
"""
from __future__ import annotations

import json
import unicodedata
from pathlib import Path

from . import sounds
from .song import BEATS

MOST, AROUND = 20, 3                 # places named; words shown each side of what was found
_FOLD = str.maketrans({"ة": "ه", "ى": "ي", "ـ": ""})


def fold(word: str) -> str:
    """A word as it is compared."""
    plain = unicodedata.normalize("NFKD", str(word).casefold().translate(_FOLD))
    return "".join(c for c in plain if c.isalnum())


def found(songs_dir: str | Path, phrase: str) -> list[dict]:
    """``[{song, bar, line}]`` of every place the phrase is sung, song by song."""
    want = [w for w in (fold(x) for x in str(phrase).split()) if w]
    if not want:
        raise ValueError("give a word or a phrase to find")
    out = []
    for folder in sorted(p.parent for p in Path(songs_dir).glob("*/song.json")):
        try:
            words = sounds.heard_words(folder)
            record = json.loads((folder / "song.json").read_text(encoding="utf-8"))
        except (OSError, ValueError, KeyError):
            continue
        said = [fold(w.get("word", w.get("w", ""))) for w in words]
        for i in range(len(said) - len(want) + 1):
            if said[i:i + len(want) - 1] == want[:-1] and said[i + len(want) - 1].startswith(want[-1]):
                bar = 1 + (float(words[i]["start"]) - record["beat0"] / 44100) * record["bpm"] / 60.0 / BEATS
                line = " ".join(str(w.get("word", w.get("w", ""))).strip()
                                for w in words[max(i - AROUND, 0):i + len(want) + AROUND])
                out.append({"song": folder.name, "bar": round(bar, 2), "line": line})
    return out


def text(songs_dir: str | Path, phrase: str) -> str:
    """The places as the DJ reads them; "bar" goes into cue_bar or a shot's "from", part voice."""
    hits = found(songs_dir, phrase)
    if not hits:
        return f"\"{phrase}\" was not heard in any song"
    more = f" (the first {MOST} of {len(hits)})" if len(hits) > MOST else ""
    return f"\"{phrase}\" is sung{more}:\n" + "\n".join(f"  song {h['song']} bar {h['bar']:.2f}: {h['line']}" for h in hits[:MOST])


def main(argv=None) -> None:
    import argparse
    import sys

    ap = argparse.ArgumentParser(prog="djai.lean.booth.lyricsearch")
    ap.add_argument("songs")
    ap.add_argument("phrase")
    a = ap.parse_args(argv)
    sys.stdout.write(text(a.songs, a.phrase) + "\n")


if __name__ == "__main__":
    main()
