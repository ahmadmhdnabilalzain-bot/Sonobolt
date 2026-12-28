"""The booth mixes of ``BOOTH-CHECKS.md``: the score, which blocks it moves the tone in, and the reference from the songs.

The reference is what the score says should be heard, made from the song folders alone: each bar of each sounding play,
moved to the mix's bar length and key by ffmpeg's Rubber Band, at its fader level. No EQ, filter or effect is in it.

Needs ``djai.lean.booth`` on the path and ``ffmpeg`` with ``rubberband``.
"""
from __future__ import annotations

import subprocess

import numpy as np

from djai.lean.booth import score as sc

BARS, BLOCK, RATE, PADDING = 32, 4, 44100, 0.25
SILENT_DB = -50.0


def best_window(song, bars: int = 20) -> int:
    """The song bar (from 1) where ``bars`` bars hold the most voice."""
    power = []
    for b in range(1, song.bars + 1):
        x = song.read("vocals", int(song.at(b)), int(song.at(b + 1)))
        power.append(float(np.mean(x.astype(np.float64) ** 2)) if len(x) else 0.0)
    if len(power) < bars:
        raise ValueError("the song is shorter than the mix needs")
    return int(np.argmax(np.convolve(power, np.ones(bars), "valid"))) + 1


def score_of(a, b, key: int) -> dict:
    """Two songs, 32 bars: a tempo ramp, a key move on the second, a bass-swap blend and two tone moves outside it."""
    plays = [
        {"id": "a", "song": a.no, "from": best_window(a), "at": 1, "bars": 20,
         "moves": {"lp": [[5, 20000], [7, 800], [9, 800], [9, 20000]], "low": [[17, 0], [17, -60]],
                   "hp": [[17, 20], [21, 1500]], "level": [[17, 0], [21, -60]]}},
        {"id": "b", "song": b.no, "from": best_window(b), "at": 13, "bars": 20, "key": key,
         "moves": {"low": [[17, -60], [17, 0]], "level": [[13, -12], [17, 0]],
                   "mid": [[25, 0], [25, 4], [29, 4], [29, 0]]}},
    ]
    time = min((0.5, 1, 2), key=lambda m: abs(np.log(b.bpm * m / a.bpm)))     # half or double time, as a DJ would
    end = b.bpm * time
    if time != 1:
        plays[1]["time"] = time
    if not 0.86 <= a.bpm / end <= 1.14:
        for play in plays:
            play["wide"] = True
    return {"bars": BARS, "tempo": [[1, a.bpm], [13, a.bpm], [21, end], [BARS, end]], "plays": plays}


def _value(play: dict, control: str, bar: float, default: float) -> float:
    points = play.get("moves", {}).get(control)
    return sc._line(points, bar) if points else default


def sounding(score: dict, bar: int) -> list[dict]:
    return [p for p in score["plays"] if p["at"] <= bar < p["at"] + p["bars"]
            and max(_value(p, "level", bar + t, 0.0) for t in (0.0, 0.5, 0.99)) > SILENT_DB]


def tone_moved(score: dict, bar: int) -> bool:
    """Does the score move low, mid, high, hp or lp of anything that sounds in this mix bar?"""
    return any(abs(_value(p, c, bar + t, 0.0)) > 0.01 for p in sounding(score, bar) for c in ("low", "mid", "high")
               for t in (0.0, 0.5, 0.99)) or any(
        _value(p, "hp", bar + t, 20.0) > 25.0 or _value(p, "lp", bar + t, 20000.0) < 19000.0
        for p in sounding(score, bar) for t in (0.0, 0.5, 0.99))


def moved(x: np.ndarray, tempo: float, key: int) -> np.ndarray:
    """``x`` at ``tempo`` times its speed, ``key`` semitones up."""
    args = ["ffmpeg", "-nostdin", "-v", "error", "-f", "f32le", "-ar", str(RATE), "-ac", "2", "-i", "pipe:0", "-af",
            f"rubberband=tempo={tempo:.8f}:pitch={2 ** (key / 12):.8f}", "-f", "f32le", "pipe:1"]
    out = subprocess.run(args, input=x.astype(np.float32).tobytes(), capture_output=True, check=True).stdout
    return np.frombuffer(out, np.float32).reshape(-1, 2)


def reference_bar(score: dict, songs: dict, frames: list[int], bar: int, part: str) -> list[np.ndarray]:
    """One array per sounding play: that play's ``part`` in mix bar ``bar``, at its fader level."""
    length = frames[bar] - frames[bar - 1]
    out = []
    for play in sounding(score, bar):
        song = songs[play["song"]]
        span = 1 / play.get("time", 1)                       # song bars in one mix bar
        first = play["from"] + (bar - play["at"]) * span
        a, b = int(round(song.at(first))), int(round(song.at(first + span)))
        pad = int((b - a) * PADDING)
        ratio = (b - a) / length
        y = moved(song.read(part, a - pad, b + pad), ratio, play.get("key", 0))
        y = y[int(round(pad / ratio)):][:length]
        y = np.pad(y, ((0, length - len(y)), (0, 0)))
        gain = 10 ** ((song.trim_db + _value(play, "level", bar + 0.5, 0.0)) / 20)
        out.append(y * np.float32(gain))
    return out
