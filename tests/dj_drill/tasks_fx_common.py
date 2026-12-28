"""What the effect tasks share (no tasks of its own): starting scores, where an ``fx`` item can be written, and
measuring what an answer added to or took from the start (both rendered, sample by sample on the same made-up songs)."""
from __future__ import annotations

import copy
import json

import numpy as np

from .core import RATE, Heard, Task

TASKS: list = []
_REFS: dict = {}


def solo(song: str = "01", bars: int = 16, mix: int | None = None, **top) -> dict:
    """One song from its bar 1 on mix bar 1, for ``bars`` bars of a mix ``mix`` long."""
    return {"bars": mix or bars, "tempo": [[1, 120]],
            "plays": [{"id": "a", "song": song, "from": 1, "at": 1, "bars": bars}], **top}


def stops() -> dict:
    """Song 01 ends at the end of mix bar 8; the mix goes on to bar 14."""
    return solo(bars=8, mix=14)


def blip(beats: float, at: list) -> dict:
    """Song 01 stops at the end of bar 7; its word, cut to ``beats``, is hit on its own on the bars ``at``."""
    return solo(bars=7, mix=14, shots=[{"song": "01", "part": "voice", "from": 1, "beats": beats, "at": at}])


def item(kind: str, at: float, beats: float, **settings) -> dict:
    return {"kind": kind, "at": at, "beats": beats, **settings}


def on(start: dict, *items: dict, where: str = "a") -> dict:
    """The start with ``fx`` items on the play ``a``, on the ``master`` or on the first ``shot``."""
    s = copy.deepcopy(start)
    target = s["plays"][0] if where == "a" else s.setdefault("master", {}) if where == "master" else s["shots"][0]
    target["fx"] = [copy.deepcopy(i) for i in items]
    return s


def chains(s: dict) -> list:
    """Every ``fx`` item written anywhere."""
    holders = [*s.get("plays", []), *s.get("shots", []), *s.get("scratches", []), s.get("master") or {}]
    return [i for h in holders for i in h.get("fx", [])]


def used_fx(*kinds: str):
    return lambda s: any(i.get("kind") in kinds for i in chains(s))


def ref(h: Heard, start: dict) -> Heard:
    key = json.dumps(start, sort_keys=True)
    if key not in _REFS:
        _REFS[key] = Heard(start, h.songs)
    return _REFS[key]


def diff(h: Heard, start: dict) -> Heard:
    """What the answer does that the start does not."""
    r = ref(h, start)
    d = copy.copy(h)
    n = min(len(h.mono), len(r.mono))
    d.stereo = h.stereo[:n] - r.stereo[:n]
    d.mono = h.mono[:n] - r.mono[:n]
    return d


def same(d: Heard, a: float, b: float, say: str) -> tuple:
    x = np.abs(d.stereo[d.frame(a):d.frame(b)])
    top = float(x.max()) if len(x) else 0.0
    return (say, top < 2e-3, f"largest change {top:.4f}")


def gain(h: Heard, r: Heard, hz: float, a: float, b: float) -> float:
    """How much louder (dB) ``hz`` is than in the start."""
    return h.amp(hz, a, b) - r.amp(hz, a, b)


def span(h: Heard, a: float, b: float) -> np.ndarray:
    return h.mono[h.frame(a):h.frame(b)]


def sides(h: Heard, a: float, b: float) -> float:
    """Level in dB of left minus right."""
    x = h.stereo[h.frame(a):h.frame(b)]
    return float(20 * np.log10(np.sqrt(np.mean((x[:, 0] - x[:, 1]) ** 2)) + 1e-9))


def centroid(h: Heard, a: float, b: float, lo: float = 30.0, hi: float = 16000.0) -> float:
    x = span(h, a, b)
    p = np.abs(np.fft.rfft(x * np.hanning(len(x)))) ** 2
    f = np.fft.rfftfreq(len(x), 1 / RATE)
    keep = (f >= lo) & (f < hi)
    return float((p[keep] * f[keep]).sum() / (p[keep].sum() + 1e-30))


def tonal(h: Heard, a: float, b: float) -> float:
    """Share of the power in the strongest 1 % of the frequencies, averaged over short frames: near 1 for notes,
    low for noise."""
    x, n, got, weight = span(h, a, b), 4096, [], []
    for i in range(0, len(x) - n + 1, n // 2):
        p = np.abs(np.fft.rfft(x[i:i + n] * np.hanning(n))) ** 2
        got.append(np.sort(p)[-len(p) // 100:].sum() / (p.sum() + 1e-30))
        weight.append(p.sum())
    return float(np.average(got, weights=np.array(weight) + 1e-30)) if got else 0.0


def task(tid: str, control: str, text: str, start: dict, solution: dict, wrong: dict, used, check) -> Task:
    return Task(id=tid, control=control, text=text, solution=solution, wrong=wrong, used=used, check=check, start=start)
