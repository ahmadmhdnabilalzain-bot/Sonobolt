"""A ready sound called by name (DJAI-632, the DJ's own format): ``{"sound": "kick_soft", "at": [47], "level": -6}``, where
``at`` is where the hit is HEARD. ``expand`` turns each into an ordinary shot of a one-hit song made in memory from the sound
box (``soundbox``, the folder ``DJAI_SOUND_BOX``), started early by the sound's attack, so the engine and every check read it
like any shot. ``"note"``: the pitch wanted, for a sound that has one.

Limits: the box's own measurements; nobody has listened to it.
"""
from __future__ import annotations

import os

import numpy as np

from . import soundbox
from .song import BEATS, DeckSong

ENV = "DJAI_SOUND_BOX"
BPM = 120.0
KEYS = {"sound", "at", "level", "note", "why", "hp", "lp", "echo", "echo_beats", "echo_feedback", "fade_in_ms", "fade_out_ms",
        "fx"}
NOTES = ("C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B")


def midi(note: str) -> float:
    """``"A2"`` or ``"A2 +12 cents"`` as a MIDI number."""
    head, *cents = str(note).split()
    name = head.rstrip("0123456789-")
    name = {"Db": "C#", "D#": "Eb", "Gb": "F#", "G#": "Ab", "A#": "Bb"}.get(name, name)
    return NOTES.index(name) + 12 * (int(head[len(head.rstrip("0123456789-")):]) + 1) + (int(cents[0]) / 100 if cents else 0)


def manual() -> str:
    """What he is told when the box is there: nothing without it."""
    box = os.environ.get(ENV)
    if not box:
        return ""
    return ('A READY SOUND is a shot with a name in place of a song: {"sound": name, "at": [mix bars where the hit is heard], '
            '"level": dB}; "note": "A2" repitches one that has a note; hp, lp, echo and fx as on any shot.\n'
            + soundbox.text(soundbox.read(box)))


def _song(name: str, x: np.ndarray) -> DeckSong:
    bars = max(1, int(np.ceil(len(x) / (BEATS * 60.0 / BPM * soundbox.RATE))))
    x = np.asarray(x, np.float32)
    quiet = np.zeros_like(x)
    audio = {"mix": x, "instrumental": x, "beat_bass": x, "drums": x, "bass": quiet, "vocals": quiet, "other": quiet}
    return DeckSong(f"sound:{name}", BPM, 0, bars, audio, rate=soundbox.RATE, fixed_trim=0.0)


def _shot(item: dict, box: str, songs: dict, bar_s) -> dict:
    name = item["sound"]
    if extra := set(item) - KEYS:
        raise ValueError(f"a sound shot takes {', '.join(sorted(KEYS))}; unknown {sorted(extra)}")
    x, facts = soundbox.load(box, name)
    key = 0.0
    if "note" in item:
        if facts["note"] == "no pitch":
            raise ValueError(f"{name} has no pitch: no note can be given to it")
        key = midi(item["note"]) - midi(facts["note"])
    songs.setdefault(f"sound:{name}", _song(name, x))
    early = facts["attack_ms"] / 1000.0
    rest = {k: v for k, v in item.items() if k not in ("sound", "note")}
    at = [float(a) - early / bar_s(float(a)) for a in np.atleast_1d(item["at"])]
    return {**rest, "song": f"sound:{name}", "part": "beat", "from": 1, "at": [max(a, 1.0) for a in at],
            "beats": min(max(len(x) / soundbox.RATE * BPM / 60.0, 0.125), 16.0), **({"key": key} if key else {})}


def expand(score: dict, songs: dict) -> tuple[dict, dict]:
    """``(score, songs)`` with every sound shot written as a shot of its one-hit song; ``ValueError`` when one cannot be."""
    shots = score.get("shots") or []
    if not any(isinstance(s, dict) and "sound" in s for s in shots):
        return score, songs
    box = os.environ.get(ENV)
    if not box:
        raise ValueError(f"a shot names a sound and no sound box is set ({ENV})")
    line = [(float(b), float(v)) for b, v in score["tempo"]]

    def bar_s(at: float) -> float:
        return BEATS * 60.0 / float(np.interp(at, [b for b, _ in line], [v for _, v in line]))

    songs = dict(songs)
    return {**score, "shots": [_shot(s, box, songs, bar_s) if isinstance(s, dict) and "sound" in s else s
                               for s in shots]}, songs
