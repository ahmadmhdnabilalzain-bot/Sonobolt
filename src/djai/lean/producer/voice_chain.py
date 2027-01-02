"""The singer's chain (DJAI-699, steps 11 to 18 and 41 to 48): what makes the voice sit on a loud new beat.

A voice comes from ``voice.take`` already cleaned (clicks, rumble, what lies between the phrases, s-sounds, level by phrase,
the sides capped). Here it gets the tone, the two gentle compressors, the second de-esser and the space, all with the
devices of ``devices`` and nothing of its own:

``singer``   the chain of a style in the score's notation: ``strip`` and ``sends`` of the voice track, its ``duck`` by the kick
``sing``     the same applied to a take, echo and room included: for hearing and measuring one voice alone
``throws``   the score's ``echo`` move that throws the last word of a phrase into the echo

The echo is the desk's return (on the beat, ping-pong, down under the singer) and the room its short one. The music giving
way to the voice around the middle is the renderer's (``render_mix.ROOM``), not done again here.

Limits: the tone and the evening were set against one human remix of one song (its voice against the original's, both out
of our splitter); the other styles differ from it by judgement. Nobody has listened.
"""
from __future__ import annotations

import numpy as np

from . import devices, voice
from .devices_base import gain

# [hz, dB, q]: tuned so that a cleaned voice through the chain comes near the remixer's tone (docs/handover/20270101-producer-voice.md)
_BODY = [[170, 2.4, 1.0], [500, -2.4, 1.0]]
_AIR = {"high_shelf_hz": 5200, "high_shelf_db": 5.5, "bands": [[2500, 0.6, 1.0], [11000, 2.0, 0.8], [17000, -3.0, 1.0]]}
# per style: dB more or less air than the yardstick, the echo and room sends, the kick's duck of the voice
STYLES = {"club": {"air": 0.5, "echo": -11.0, "room": -13.0, "duck": 2.0},
          "house": {"air": 0.0, "echo": -10.0, "room": -12.0, "duck": 1.5},
          "afro_house": {"air": -0.5, "echo": -8.0, "room": -9.0, "duck": 1.0},
          "amapiano": {"air": -1.0, "echo": -9.0, "room": -8.0, "duck": 0.0},
          "reggaeton": {"air": 0.5, "echo": -13.0, "room": -14.0, "duck": 0.0},
          # long sung parts with no drums over held low notes (the style's builder asked): more space, no kick to duck to
          "future_rave": {"air": 0.5, "echo": -12.0, "room": -12.0, "duck": 0.0}}


def singer(style: str = "house") -> dict:
    """``{"strip", "sends", "duck"}`` of the voice track in a style (an unknown one gets house): ``strip`` and ``sends`` go
    into the score as they are; ``duck`` is None or lacks only ``"by"``, the name of the kick's track."""
    how = STYLES.get(style, STYLES["house"])
    return {"strip": [{"kind": "eq", "highpass": 90, "bands": _BODY},
                      {"kind": "compressor", "ratio": 2.0, "threshold_db": -9, "attack_ms": 15, "release_ms": 160, "knee_db": 10},
                      {"kind": "compressor", "ratio": 2.0, "threshold_db": -4, "attack_ms": 2, "release_ms": 70},
                      {"kind": "eq", **_AIR, "high_shelf_db": _AIR["high_shelf_db"] + how["air"]},
                      {"kind": "deesser", "hz": 5000, "threshold_db": -9, "range_db": 7}],
            "sends": {"echo": how["echo"], "room": how["room"]},
            "duck": {"depth_db": how["duck"], "beats": 0.5} if how["duck"] else None}


def dry(x: np.ndarray, style: str = "house") -> np.ndarray:
    """A take through the style's chain alone, without echo or room."""
    return devices.run(devices.chain_of(singer(style)["strip"]), x)


def sing(x: np.ndarray, bpm: float, style: str = "house") -> np.ndarray:
    """A take through the style's chain with its echo and room, as long as the take. No duck: there is no kick here."""
    how = singer(style)
    y = devices.run(devices.chain_of(how["strip"]), x)
    out = y.copy()
    for name, level in how["sends"].items():
        back = devices.returns(name, bpm)
        out += devices.run(back, y * np.float32(gain(level)))[:len(y)]
    return out


def throws(x: np.ndarray, bpm: float, at: float, style: str = "house", up_db: float = 10.0, rest: float = 1.0) -> list:
    """The ``echo`` move of a voice track whose take ``x`` starts at remix bar ``at``: the send goes ``up_db`` over the
    style's for the last word of every phrase that has ``rest`` beats of quiet after it (the move stands for the send, so
    its level between the throws is the style's). [] when no phrase has that room."""
    base = singer(style)["sends"]["echo"]
    beat = 60.0 * voice.RATE / bpm
    sung, onsets = voice.phrases(x), voice.syllables(x)
    points = []
    for k, (a, b) in enumerate(sung):
        after = sung[k + 1][0] if k + 1 < len(sung) else len(x)
        if after - b < rest * beat:
            continue
        inside = onsets[(onsets > max(a, b - beat)) & (onsets < b - 0.1 * beat)]
        start = int(inside[-1]) if len(inside) else max(a, int(b - beat / 2))
        first, last = at + start / beat / 4, at + min(b + 0.25 * beat, after) / beat / 4
        points += [[round(float(first), 3), base, "hold"], [round(float(first) + 1 / 64, 3), base + up_db],
                   [round(float(last), 3), base + up_db], [round(float(last) + 1 / 64, 3), base]]
    return [[max(1.0, at), base], *points] if points else []
