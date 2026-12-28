"""The whole set at a glance, after a run: how long it is, which songs sound in each stretch and how loud, and how many are
really heard.

Every play is rendered alone, as it is played (its EQ, filters, faders and duck; no master, no effects of the mix, no
limiter), and read bar by bar. A song is heard on a bar when it is over ``SOUNDS_DB`` and no more than ``UNDER_DB`` under the
loudest song of that bar; "really heard" is ``HEARD_BARS`` such bars or more. These three are choices, not measurements of
what a listener notices. Scratches and shots are named where they are thrown in, not measured.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

from . import engine
from .song import BEATS

SOUNDS_DB, UNDER_DB, HEARD_BARS = -45.0, 20.0, 4


def _clock(seconds: float) -> str:
    return f"{int(seconds) // 60}:{int(seconds) % 60:02d}"


def _db(power: float) -> int:
    return round(float(10 * np.log10(power + 1e-12)))


def look(score: dict, songs: dict, rendered, *, cache: Path | None = None) -> dict:
    """``{minutes, stretches: [{bars, seconds, mix_db, songs: {no: dB}, thrown}], heard: {no: bars}, text}``."""
    frames, rate, total = rendered.frames, next(iter(songs.values())).rate, int(np.ceil(score["bars"]))
    count = len(frames) - 1
    power: dict[str, np.ndarray] = {}                        # song -> mean square of each mix bar
    for play in score.get("plays", []):
        first = int(play["at"])
        last = min(int(np.ceil(play["at"] + play["bars"])), total + 1)
        done = engine.render(score, songs, first, last, only={play["id"]}, cache=cache, limit=False)
        audio = done.audio.mean(axis=1).astype(np.float64)
        mine = power.setdefault(play["song"], np.zeros(count))
        for k, (a, b) in enumerate(zip(done.frames, done.frames[1:])):
            if first + k <= count and b > a and len(audio[a:b]):
                mine[first + k - 1] += np.mean(audio[a:b] ** 2)
    heard = {no: 0 for no in power}
    bars = []
    for k in range(count):
        levels = {no: _db(mine[k]) for no, mine in power.items()}
        top = max(levels.values(), default=-120)
        here = {no for no, db in levels.items() if db > SOUNDS_DB and db >= top - UNDER_DB}
        for no in here:
            heard[no] += 1
        thrown = [f"{kind} {i + 1} (song {item['song']})"
                  for kind, listed in (("shot", "shots"), ("scratch", "scratches"))
                  for i, item in enumerate(score.get(listed, []))
                  if any(int(at) == k + 1 for at in np.atleast_1d(item["at"]))]
        bars.append((frozenset(here), thrown))
    stretches, start = [], 0
    for k in range(1, count + 1):
        if k < count and bars[k][0] == bars[start][0]:
            continue
        a, b = frames[start], frames[k]
        mix = rendered.audio[a:b].mean(axis=1).astype(np.float64)
        stretches.append({"bars": [start + 1, k], "seconds": [a / rate, b / rate],
                          "mix_db": _db(np.mean(mix ** 2) if len(mix) else 0.0),
                          "songs": {no: _db(np.mean(power[no][start:k])) for no in sorted(bars[start][0])},
                          "thrown": [name for _, names in bars[start:k] for name in names]})
        start = k
    seconds = len(rendered.audio) / rate
    real = sorted(no for no, n in heard.items() if n >= HEARD_BARS)
    barely = [f"{no} ({n} bar{'' if n == 1 else 's'})" for no, n in sorted(heard.items()) if n < HEARD_BARS]
    lines = ["YOUR SET AT A GLANCE (measured, not heard)",
             f"{_clock(seconds)} long, {count} bars of {BEATS} beats. Songs really heard ({HEARD_BARS} bars or more, within "
             f"{UNDER_DB:g} dB of the loudest): {len(real)} of {len(heard)} played."
             + (f" Barely or not heard: {', '.join(barely)}." if barely else ""),
             "bars | time | mix dB | songs heard, dB"]
    for s in stretches:
        a, b = s["bars"]
        lines.append(f"{a}-{b} | {_clock(s['seconds'][0])}-{_clock(s['seconds'][1])} | {s['mix_db']} | "
                     + (", ".join(f"{no} {db}" for no, db in s["songs"].items()) or "no song")
                     + (f" | thrown in: {', '.join(s['thrown'])}" if s["thrown"] else ""))
    return {"minutes": round(seconds / 60, 2), "stretches": stretches, "heard": heard, "text": "\n".join(lines)}
