"""The drill's frame: a task, what a check can measure, and the marking.

A task names one control of the DJ (``control``, never shown to him), says in plain words what a working DJ would ask
for (``text``), gives a correct answer (``solution``) and a planted wrong one (``wrong``). An answer is a whole score.
``used(score)`` says whether the asked control was the one written; ``check(heard)`` measures the rendered audio and
returns ``[(what, passed, detail)]``. A check reads the audio wherever it can: a score field alone proves nothing sounded.

Limits: made-up sounds; a pass says the asked thing happened in the audio, not that it sounds good."""
from __future__ import annotations

import copy
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from djai.lean.booth import engine, score as booth_score

from .songs import PITCH, RATE

BASE = {"bars": 24, "tempo": [[1, 120]], "plays": [
    {"id": "a", "song": "01", "from": 1, "at": 1, "bars": 24},
    {"id": "b", "song": "02", "from": 1, "at": 17, "bars": 8}]}
CACHE = Path(tempfile.gettempdir()) / "dj_drill_cache"


def base(**changes) -> dict:
    """A fresh copy of the starting score, with top fields replaced."""
    return {**copy.deepcopy(BASE), **changes}


def play(score: dict, pid: str) -> dict:
    return next(p for p in score["plays"] if p["id"] == pid)


def with_play(pid: str, start: dict | None = None, **fields) -> dict:
    """The starting score (or ``start``) with fields set on one play."""
    s = copy.deepcopy(start) if start else base()
    play(s, pid).update(fields)
    return s


class Heard:
    """A rendered score, asked about in mix bars (from 1; ``a`` to ``b``, ``b`` not included). No master limiter, so
    that a level read is the level written."""

    def __init__(self, score: dict, songs: dict):
        self.score, self.songs = score, songs
        got = engine.render(copy.deepcopy(score), songs, cache=CACHE, limit=False)
        self.stereo = np.asarray(got.audio, np.float64)
        self.mono = self.stereo.mean(axis=1)
        self.tempo = booth_score.tempo_map(score, RATE)

    def frame(self, bar: float) -> int:
        return max(0, min(len(self.mono), booth_score.frame(self.tempo, bar)))

    def cut(self, a: float, b: float, side: str = "mono") -> np.ndarray:
        x = self.mono if side == "mono" else self.stereo[:, 0 if side == "left" else 1]
        return x[self.frame(a):self.frame(b)]

    def db(self, a: float, b: float, side: str = "mono") -> float:
        """RMS level in dB."""
        x = self.cut(a, b, side)
        return float(20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-9)) if len(x) else -180.0

    def amp(self, hz: float, a: float, b: float, side: str = "mono") -> float:
        """Level in dB of what sounds within a hair of ``hz`` over those bars."""
        x = self.cut(a, b, side)
        if len(x) < 64:
            return -180.0
        w = np.hanning(len(x))
        phase = np.exp(-2j * np.pi * hz * np.arange(len(x)) / RATE)
        return float(20 * np.log10(2 * np.abs(np.sum(x * w * phase)) / w.sum() + 1e-9))

    def part(self, no: str, part: str, a: float, b: float) -> float:
        """Level in dB of one part of a made-up song: "kick", "tick", "bass", "music", "voice"."""
        _, kick, tick, bass, chord, voice = PITCH["01" if no == "05" else no]
        hz = {"kick": (kick,), "tick": (tick,), "bass": (bass,), "music": chord, "voice": (voice,)}[part]
        return max(self.amp(f, a, b) for f in hz)

    def band(self, lo: float, hi: float, a: float, b: float) -> float:
        """Level in dB of everything from ``lo`` to ``hi`` Hz."""
        x = self.cut(a, b)
        if len(x) < 64:
            return -180.0
        s = np.fft.rfft(x)
        f = np.fft.rfftfreq(len(x), 1 / RATE)
        e = np.sum(np.abs(s[(f >= lo) & (f < hi)]) ** 2) * 2 / len(x) ** 2
        return float(10 * np.log10(e + 1e-18))

    def peak_hz(self, lo: float, hi: float, a: float, b: float) -> float:
        """The strongest frequency between ``lo`` and ``hi``."""
        x = self.cut(a, b)
        x = x * np.hanning(len(x))
        n = max(len(x), 1 << 18)
        s = np.abs(np.fft.rfft(x, n))
        f = np.fft.rfftfreq(n, 1 / RATE)
        keep = (f >= lo) & (f < hi)
        return float(f[keep][np.argmax(s[keep])])

    def onsets(self, a: float, b: float, gate_db: float = -36.0) -> list[float]:
        """Mix bars at which the sound comes on after at least 30 ms under ``gate_db`` (peak)."""
        x = np.abs(self.cut(a, b))
        if not len(x):
            return []
        hop = RATE // 1000
        env = np.array([x[i:i + 5 * hop].max() for i in range(0, max(len(x) - 5 * hop, 1), hop)])
        on = env > 10 ** (gate_db / 20)
        out, quiet = [], 30
        for i, v in enumerate(on):
            if v and quiet >= 30:
                seconds = (self.frame(a) + i * hop + 4 * hop) / RATE
                out.append(1 + float(self.tempo.seconds_to_beat(seconds)) / 4)
            quiet = 0 if v else quiet + 1
        return out


@dataclass(frozen=True)
class Task:
    id: str
    control: str
    text: str
    solution: dict
    wrong: dict
    used: Callable[[dict], bool]
    check: Callable[[Heard], list]
    start: dict | None = None      # what he is given to start from; None: ``BASE``


def mark(task: Task, answer: dict, songs: dict) -> dict:
    """``{"control": right control, "plays": the booth takes it, "measured": all checks passed, "findings": [...]}``."""
    try:
        used = bool(task.used(answer))
    except (KeyError, TypeError, ValueError, StopIteration, IndexError, AttributeError):
        used = False
    try:
        refused, _ = booth_score.check(booth_score.own_tempo(answer), songs, RATE)
        if refused:
            return {"control": used, "plays": False, "measured": False, "findings": [["refused", False, "; ".join(refused)]]}
        findings = [list(f) for f in task.check(Heard(answer, songs))]
    except Exception as exc:       # an answer can break anything; it is marked, never raised
        return {"control": used, "plays": False, "measured": False, "findings": [["render", False, f"{type(exc).__name__}: {exc}"]]}
    return {"control": used, "plays": True, "measured": bool(findings) and all(f[1] for f in findings), "findings": findings}
