"""Where the sung words land in the bar (DJAI-647): a word sung on beat 2.25 of its song's bar and put on beat 1.25 of the
mix's is heard as wrong, and no check of the audio names it. ``warnings`` says it for every shot of a voice and every play
that brings its voice in off its own place in the bar. A warning, not a fault: it can be meant.

Limits: the words and their times are a speech model's; scratches are not looked at, a scratched word has no place of its own.
"""
from __future__ import annotations

from .song import BEATS
from .sounds import heard_words

OFF_BEATS = 0.25        # a sixteenth: nearer than this is the same place


def _off(song_bar: float, mix_bar: float) -> float:
    """Beats by which something at ``song_bar`` lands off its place in the bar when put at ``mix_bar``: -2 to 2."""
    return round(((mix_bar - song_bar) % 1.0 * BEATS + BEATS / 2) % BEATS - BEATS / 2, 2)


def _beat(bar: float) -> str:
    return f"beat {1 + round(bar % 1.0 * BEATS, 2) % BEATS:.2f}".rstrip("0").rstrip(".")          # a hair before beat 1 is beat 1


def _words(song) -> list[tuple[float, str]]:
    """``(song bar, word)`` from 1."""
    if not song.folder:
        return []
    bar_s = BEATS * 60.0 / song.bpm
    return [(1 + (w["start"] - song.beat0 / song.rate) / bar_s, str(w.get("word", "")).strip(" .,!?\"'"))
            for w in heard_words(song.folder)]


def warnings(score: dict, songs: dict) -> list[str]:
    out = []
    for k, shot in enumerate(score.get("shots", []), 1):
        song = songs.get(shot.get("song"))
        if song is None or shot.get("part") not in ("voice", "mix"):
            continue
        first, beats = float(shot["from"]), float(shot["beats"])
        inside = [(bar, word) for bar, word in _words(song) if first - 0.02 <= bar < first + beats / BEATS]
        if not inside:
            continue
        bar, word = inside[0]
        for at in shot["at"]:
            lands = float(at) + bar - first
            if abs(_off(bar, lands)) > OFF_BEATS:
                out.append(f'shot {k}: the word "{word}" is sung on {_beat(bar)} of its bar and lands on {_beat(lands)}')
                break
    for play in score.get("plays", []):
        song = songs.get(play.get("song"))
        voice = (play.get("moves") or {}).get("voice")
        if song is None or play.get("reverse") or float(play.get("time", 1)) != 1 or (voice and all(p[1] <= -60 for p in voice)):
            continue
        off = _off(float(play["from"]), float(play["at"]))
        first, last = float(play["from"]), float(play["from"]) + float(play.get("loop") or play["bars"])
        if abs(off) > OFF_BEATS and any(first <= bar < last for bar, _ in _words(song)):
            out.append(f"play {play.get('id')}: its words land {off:+g} beats off their place in the bar "
                       f"(song bar {first:g} put on mix bar {float(play['at']):g})")
    return out
