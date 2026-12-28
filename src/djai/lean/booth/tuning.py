"""Songs that stand at different tunings, put to one (DJAI-647; the owner rejected a change between songs 30 to 40 cents apart).

The key wheel cannot see it: two songs named 5A may sit a third of a semitone apart. ``reading`` is the song's tuning against
A = 440 Hz (``mode``: one figure from its whole voice and melody, in steps of 5 cents). ``apply`` gives every play, shot and
scratch of a song the part of a semitone that brings it to the mix's one reference: A = 440, or the song named by
``"tune_to"``. It moves through the same ``key`` as the DJ's, so voice, music, beat and scratches move together. A play may
refuse it with ``"tune_off": "why"``. ``cents`` is where a play then really sounds, with what a record-speed play drifts.

Limits: one reading of a whole song, good to about 5 cents at best; a song that changes its tuning, or whose singer slides
everywhere, is not described by one figure. Where the reading is not sure it says so and nothing is moved. Set on made-up
tones; no correction has been judged by ear.
"""
from __future__ import annotations

import numpy as np

from ..stretch import VARISPEED_MAX
from . import mode
from .song import CONTROLS, DeckSong

APART = 10.0        # cents two pitched songs within reach of each other may stand apart
LEAST = 5.0         # a song this near the reference is left alone: the reading is no finer
NEAR_BARS = 2.0     # "following": the next song begins this soon after the one before ends
NOTES = 3           # different notes a song must use before its tuning is believed


def wrap(c: float) -> float:
    """Cents to the nearest semitone: -50 to 50."""
    return round((c + 50.0) % 100.0 - 50.0, 1)


def reading(song: DeckSong) -> float | None:
    """The song's tuning in cents from A = 440, or None when it cannot be told: too little pitch, pitch too loose,
    fewer than ``NOTES`` different notes (a drone or a test tone is no tuning), or a quarter-tone mode, whose half-way notes
    leave open which semitones it stands on."""
    m = song.mode
    if m.get("kind") not in (mode.MAJOR_MINOR, mode.HIJAZ) or "tuning_cents" not in m or m.get("stands", 0.0) < mode.STANDS:
        return None
    if len({round(c / 100) % 12 for c in m.get("notes", [])}) < NOTES:
        return None
    return float(m["tuning_cents"])


def shown(c: float | None) -> str:
    return "tuning not sure" if c is None else f"tuned {c:+.0f} cents"


def _named(score: dict, songs: dict) -> float | None:
    """The tuning of the song ``tune_to`` names, when there is one and it can be read."""
    song = songs.get(score.get("tune_to"))
    return reading(song) if song is not None else None


def reference(score: dict, songs: dict) -> float:
    """The mix's one tuning in cents from A = 440: that of the song ``tune_to`` names, when it can be read, else 440 itself."""
    c = _named(score, songs)
    return 0.0 if c is None else c


def keyed(play: dict) -> bool:
    """Whether the play is stretched with its pitch held, whatever its speed: it moves a control or has a part of its own."""
    moves = play.get("moves") or {}
    return ("part" in play.get("duck", {}) or any("part" in item for item in (*play.get("fx", []), *play.get("colour", [])))
            or any(c.partition(".")[0] in CONTROLS for c in moves))


def _drift(score: dict, play: dict, song: DeckSong) -> float:
    """Cents the pitch moves because the play goes like a record, at the mix's tempo where it starts."""
    line = [(float(b), float(v)) for b, v in score["tempo"]]
    at = float(play["at"])
    before, after = [p for p in line if p[0] <= at], [p for p in line if p[0] > at]
    bpm = line[0][1] if not before else before[-1][1] if not after else (
        before[-1][1] + (after[0][1] - before[-1][1]) * (at - before[-1][0]) / (after[0][0] - before[-1][0]))
    speed = bpm / song.bpm / float(play.get("time", 1))
    if keyed(play) or play.get("key") or abs(speed - 1) > VARISPEED_MAX:
        return 0.0
    return 1200.0 * float(np.log2(speed))


def cents(score: dict, play: dict, song: DeckSong) -> float | None:
    """Where the play's notes stand against A = 440 as it sounds, to the nearest semitone; None when the song's is not sure."""
    c = reading(song)
    return None if c is None else wrap(c + 100.0 * float(play.get("key") or 0) + _drift(score, play, song))


def apply(score: dict, songs: dict) -> dict:
    """``score`` with every song moved to the mix's reference; the same score when it has been through here already."""
    if "_tuned" in score:
        return score
    ref, done, unsure = reference(score, songs), {}, set()

    def move(no: str) -> float:
        c = reading(songs[no]) if no in songs else None
        if c is None:
            unsure.add(no)
            return 0.0
        by = wrap(ref - c)
        return by if abs(by) > LEAST else 0.0

    plays = []
    for p in score.get("plays", []):
        song = songs.get(p.get("song"))
        if song is None or p.get("tune_off"):
            plays.append(p)
            continue
        by = move(p["song"])
        drift = 0.0 if by else _drift(score, p, song)
        if by or (reading(song) is not None and abs(wrap(reading(song) + drift - ref)) > LEAST):
            done[p.get("id")] = by
            # a record-speed play that drifts off is held at its pitch: any key at all does that
            p = {**p, "key": float(p.get("key") or 0) + by / 100.0 or 1e-4, "_cents": by}
        plays.append(p)
    shots = []
    for s in score.get("shots", []):
        by = move(s.get("song"))
        if by:
            keys = s.get("key", 0)
            keys = [float(k) + by / 100.0 for k in keys] if isinstance(keys, list) else float(keys) + by / 100.0
            s = {**s, "key": keys}
        shots.append(s)
    scratches = [{**s, "_cents": by} if (by := move(s.get("song"))) else s for s in score.get("scratches", [])]
    out = {**score, "_tuned": {"reference": ref, "moved": done, "unsure": sorted(x for x in unsure if x)}}
    for name, new in (("plays", plays), ("shots", shots), ("scratches", scratches)):
        if name in score:
            out[name] = new
    return out


def lines(score: dict, songs: dict) -> list[str]:
    """What he is told: each play's song, its own tuning and what was done about it."""
    ref, out = reference(score, songs), []
    named = f"song {score['tune_to']}" if _named(score, songs) is not None else "A = 440"
    for p in score.get("plays", []):
        song = songs.get(p.get("song"))
        if song is None:
            continue
        c, by = reading(song), float(p.get("_cents") or 0)
        done = (f", left as it is on purpose: {p['tune_off']}" if p.get("tune_off") else
                f", moved {by:+.0f} to the mix's {ref:+.0f} ({named})" if by else "")
        out.append(f"tuning of {p.get('id')} (song {p['song']}): {shown(c)}{done}")
    return out


def pitched_window(a: dict, b: dict) -> tuple[float, float] | None:
    """The mix bars in which two decks of a plan are within reach of each other: where they overlap and ``NEAR_BARS`` each
    side; None when they are further apart."""
    lo, hi = max(a["from_bar"], b["from_bar"]), min(a["to_bar"], b["to_bar"])
    if lo - hi > NEAR_BARS:
        return None
    return min(lo, hi) - NEAR_BARS, max(lo, hi) + NEAR_BARS
