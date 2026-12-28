"""The censor, applied by itself (SONOBOLT-VS-PRO: auto censor): the marks stored on a song (``notes``: bar, beats, word),
and every heard word of a song that stands in ``SONGS/censor-words.txt`` (one word a line; the owner's, never in Git).

``apply(score, songs_dir)`` gives the score with the ``voice`` control taken out wherever a play passes a marked place,
every pass of a loop and a roll that repeats it included, and says what it did. It runs before the score is checked and
rendered, like ``crossfader.expand``, so the checks judge what is heard.

Limits: nothing judges a word; only a marked place or a listed word is censored, and a word the song's words do not hold
(or hold misheard) is missed. The mute is as good as the word's time and the
separation of the voice: what of the word sits in the instrumental stays. A reversed play, a shot and a scratch are not
muted (they are chosen by hand); a shot or a scratch that takes a marked place with its voice is said. Times are written
on the grid the mark was made on: a grid put right afterwards moves the marks with the bars, not with the music.
"""
from __future__ import annotations

import json
import unicodedata
from pathlib import Path

from . import notes, sounds
from .song import BEATS

VOICED = ("voice", "mix")           # what a shot or a scratch can take that carries the word
MARGIN = 0.02                       # bars: the mute starts this early and ends this late (about 50 ms at 100 BPM)
OFF = -60.0
WORDS = "censor-words.txt"


def _plain(word: str) -> str:
    """A word as it is compared: no case, marks, vowel signs or punctuation."""
    return "".join(c for c in unicodedata.normalize("NFKD", str(word).casefold()) if c.isalnum())


def _listed(songs_dir: Path, folder: Path) -> list[tuple[float, float, str]]:
    """The heard words of a song that the word list names, as song bars."""
    path = songs_dir / WORDS
    if not path.is_file():
        return []
    wanted = {_plain(line) for line in path.read_text(encoding="utf-8").splitlines()} - {""}
    record = json.loads((folder / "song.json").read_text(encoding="utf-8"))

    def bar(t: float) -> float:
        return 1 + (t - record["beat0"] / 44100) * record["bpm"] / 60.0 / BEATS

    return [(bar(float(w["start"])), bar(float(w["end"])), str(w["word"]).strip())
            for w in sounds.heard_words(folder) if _plain(w["word"]) in wanted]


def _marks(songs_dir: Path, song: str) -> list[tuple[float, float, str]]:
    """``(first song bar, bar after it, word)`` of every censor mark and listed word of a song."""
    try:
        found = notes.read(songs_dir / song).get("censor") or []
        marked = [(float(m["bar"]), float(m["bar"]) + float(m["beats"]) / BEATS, str(m["name"])) for m in found]
        return marked + _listed(songs_dir, songs_dir / song)
    except (OSError, ValueError, KeyError, TypeError):
        return []


def _spans(play: dict, first: float, last: float) -> list[tuple[float, float]]:
    """The mix bars in which a play sounds the song bars ``[first, last)``."""
    time, start, at, bars = float(play.get("time") or 1), float(play["from"]), float(play["at"]), float(play["bars"])
    loop = float(play.get("loop") or 0) or bars
    out = []
    k = 0
    while k * loop < bars - 1e-9:
        length = min(loop, bars - k * loop)
        a, b = max(first, start), min(last, start + length / time)
        if b > a + 1e-9:
            out.append((at + k * loop + (a - start) * time, at + k * loop + (b - start) * time))
        k += 1
    roll = play.get("roll")
    if roll:                                        # the slice taken at roll.at comes again and again
        slice_bars = float(roll["slice"]) / BEATS
        here = (float(roll["at"]) - at) % loop
        source = start + here / time
        if source < last - 1e-9 and source + slice_bars / time > first + 1e-9:
            out.append((float(roll["at"]), float(roll["at"]) + float(roll["beats"]) / BEATS))
    return out


def _at(points: list, bar: float) -> float:
    """A control's value at a mix bar: straight between points, "hold" stays, held before the first and after the last."""
    before = [p for p in points if p[0] <= bar + 1e-9]
    after = [p for p in points if p[0] > bar + 1e-9]
    if not before:
        return float(points[0][1])
    a = before[-1]
    if not after or (len(a) > 2 and a[2] == "hold"):
        return float(a[1])
    b = after[0]
    return a[1] + (b[1] - a[1]) * (bar - a[0]) / (b[0] - a[0])


def _muted(points: list, spans: list[tuple[float, float]]) -> list:
    """``points`` with the control off in every span (rising, apart)."""
    points = points or [[1, 0]]
    for a, b in spans:
        before, after = _at(points, a), _at(points, b)
        points = ([p for p in points if p[0] < a - 1e-9] + [[a, before], [a, OFF, "hold"], [b, OFF], [b, after]]
                  + [p for p in points if p[0] > b + 1e-9])
    return points


def _joined(spans: list[tuple[float, float]]) -> list[tuple[float, float]]:
    out: list[list[float]] = []
    for a, b in sorted(spans):
        if out and a <= out[-1][1] + 1e-9:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return [(a, b) for a, b in out]


def apply(score: dict, songs_dir: str | Path) -> tuple[dict, list[str]]:
    """``(score, said)``; the same score and nothing said when no played place is marked. A score too broken to read is
    given back as it is: the score check says what is wrong with it."""
    songs_dir, said, plays = Path(songs_dir), [], []
    try:
        for play in score.get("plays") or []:
            found = []
            for first, last, word in _marks(songs_dir, str(play["song"])):
                spans = _spans(play, first, last)
                if not spans:
                    continue
                if play.get("reverse"):
                    said.append(f"censor: play {play.get('id')} runs backwards over a marked place of song {play['song']}: not muted")
                    continue
                found += [(max(a - MARGIN, float(play["at"])), min(b + MARGIN, float(play["at"]) + float(play["bars"])))
                          for a, b in spans]
                said.append(f"censor: \"{word}\" of song {play['song']} is muted in play {play.get('id')} at mix bar "
                            + ", ".join(f"{a:.2f}" for a, _ in spans))
            if found:
                moves = dict(play.get("moves") or {})
                moves["voice"] = _muted(moves.get("voice") or [], _joined(found))
                play = {**play, "moves": moves}
            plays.append(play)
        for kind, key in (("shot", "shots"), ("scratch", "scratches")):
            for k, item in enumerate(score.get(key) or [], 1):
                if item.get("part") not in VOICED:
                    continue
                start = float(item["from"] if kind == "shot" else item["cue_bar"])
                length = float(item["beats"] if kind == "shot" else item["spec"].get("beats", 1)) / BEATS
                for first, last, word in _marks(songs_dir, str(item.get("song"))):
                    if start < last and start + length > first:
                        said.append(f"censor: {kind} {k} takes \"{word}\" of song {item['song']} with its voice: NOT muted")
    except (KeyError, TypeError, ValueError, AttributeError):
        return score, []
    return ({**score, "plays": plays} if said else score), said
