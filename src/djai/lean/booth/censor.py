"""The censor, applied by itself (SONOBOLT-VS-PRO: auto censor): the marks stored on a song (``notes``: bar, beats, word),
and every heard word of a song that stands in ``SONGS/censor-words.txt`` (one word a line; the owner's, never in Git).

The voice is taken out of the song's audio as it is read to be played (``guard``, called by ``engine.render``), so no way of
playing it hears the word: a play, a reversed play, a loop, a roll, a shot, a scratch, a rehearsal. What was measured on
the song when its folder was made is not changed. A folder cut from a censored recording would carry no marks, so
``owntime`` and ``bank`` refuse such a recording (``refuse_source``).

Limits: nothing judges a word; only a marked place or a listed word is censored, and a word the song's words do not hold
(or hold misheard) is missed. The mute is as good as the word's time and the separation of the voice: what of the word sits
in the instrumental stays. Marks are on the grid they were made on: a grid put right afterwards moves them with the bars, not
with the music. A copy of the recording that was cut or encoded anew is not known to ``refuse_source``.
"""
from __future__ import annotations

import hashlib
import json
import unicodedata
from dataclasses import replace
from pathlib import Path

from . import notes, sounds
from .song import BEATS, DeckSong

MARGIN = 0.02                       # bars: the mute starts this early and ends this late (about 50 ms at 100 BPM)
WORDS = "censor-words.txt"


def _plain(word: str) -> str:
    """A word as it is compared: no case, marks, vowel signs or punctuation."""
    return "".join(c for c in unicodedata.normalize("NFKD", str(word).casefold()) if c.isalnum())


def _listed(folder: Path) -> list[tuple[float, float, str]]:
    """The heard words of a song that the word list names, as song bars."""
    path = folder.parent / WORDS
    if not path.is_file():
        return []
    wanted = {_plain(line) for line in path.read_text(encoding="utf-8").splitlines()} - {""}
    record = json.loads((folder / "song.json").read_text(encoding="utf-8"))

    def bar(t: float) -> float:
        return 1 + (t - record["beat0"] / 44100) * record["bpm"] / 60.0 / BEATS

    return [(bar(float(w["start"])), bar(float(w["end"])), str(w["word"]).strip())
            for w in sounds.heard_words(folder) if _plain(w["word"]) in wanted]


def marks(folder: Path) -> list[tuple[float, float, str]]:
    """``(first song bar, bar after it, word)`` of every censor mark and listed word of a song folder. A list that cannot
    be read is an error: a song must not be played as if nothing were marked."""
    marked = notes.read(folder).get("censor") or []
    return sorted([(float(m["bar"]), float(m["bar"]) + float(m["beats"]) / BEATS, str(m["name"])) for m in marked]
                  + _listed(folder))


def guard(songs: dict[str, DeckSong]) -> dict[str, DeckSong]:
    """The songs as they may be played: the voice out wherever a word is marked or listed. Guarding twice changes nothing."""
    out = {}
    for no, song in songs.items():
        found = [] if song.folder is None or song.muted else marks(song.folder)
        if found:
            spans = tuple((int(song.at(a - MARGIN)), int(song.at(b + MARGIN)) + 1) for a, b, _ in found)
            trim = song.trim_db                          # the song keeps the loudness it was measured at
            song = replace(song, muted=spans, fixed_trim=trim)
        out[no] = song
    return out


def said(score: dict, songs: dict[str, DeckSong]) -> list[str]:
    """What the score plays of marked places, in words. The muting itself does not depend on this."""
    out = []
    taken = [("play", p.get("id"), p.get("song"), p.get("from"), float(p.get("bars", 0)) / float(p.get("time") or 1))
             for p in score.get("plays") or []]
    taken += [("shot", k, x.get("song"), x.get("from"), float(x.get("beats", 0)) / BEATS)
              for k, x in enumerate(score.get("shots") or [], 1)]
    taken += [("scratch", k, x.get("song"), x.get("cue_bar"), float((x.get("spec") or {}).get("beats", 0)) / BEATS)
              for k, x in enumerate(score.get("scratches") or [], 1)]
    for kind, name, no, start, length in taken:
        song = songs.get(no)
        if song is None or song.folder is None or start is None:
            continue
        for a, b, word in marks(song.folder):
            if float(start) < b and float(start) + length > a:
                out.append(f"censor: \"{word}\" of song {no} (bar {a:.2f}) is muted where {kind} {name} takes it")
    return out


def refuse_source(songs_dir: str | Path, recording: str | Path) -> None:
    """``ValueError`` when ``recording`` is that of a song with censored places: a new folder cut from it would play them."""
    digest = None
    for source in Path(songs_dir).glob("*/source.json"):
        if not marks(source.parent):
            continue
        digest = digest or hashlib.sha256(Path(recording).read_bytes()).hexdigest()
        if json.loads(source.read_text(encoding="utf-8")).get("sha256") == digest:
            raise ValueError(f"this is the recording of song {source.parent.name}, which has censored places: a folder cut "
                             "from it would play them")
