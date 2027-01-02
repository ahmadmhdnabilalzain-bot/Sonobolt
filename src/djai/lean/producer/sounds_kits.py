"""The kits as sounds (DJAI-683): ``kit.<style>_kick``, ``_clap``, ``_hat``, ``_openhat``, ``_shaker``, ``_ride``, ``_perc``; what each is made
of is in ``drum_kits``, how in ``drum_maker``. A kit sound whose recordings are not fetched is not ready.

Every strike begins on its event. Velocity becomes gain as velocity^1.5. A kick ends the one before it, a hat the stroke
before it on its own track. ``Event.nth`` picks the take and seeds the small differences; the same events give the same
samples.
"""
from __future__ import annotations

import os
import zlib
from concurrent.futures import ThreadPoolExecutor
from collections.abc import Sequence
from functools import partial

import numpy as np

from . import drum_kits as K
from . import drum_maker as M
from . import packs, sounds_hits
from .sound_registry import Event, Param, Sound, register

LEVEL = {"hat": 10 ** (-7 / 20), "openhat": 10 ** (-7 / 20), "shaker": 10 ** (-8 / 20),      # kick and clap peak at drum_maker.PEAK
         "ride": 10 ** (-9 / 20), "perc": 10 ** (-5 / 20)}
CHOKED = ("hat", "openhat")                 # a stroke of these ends the one before it
VARIANTS = 8                # of a made hit: its noise, and which take of each recording lies in it


def _files(spec) -> list[tuple[str, str]]:
    return sounds_hits.files_of(sounds_hits.table()[spec]) if isinstance(spec, str) else [spec]


def _take(spec, nth: int, velocity: float, rate: int, centred: bool) -> np.ndarray:
    """A recording of ``spec``: the strength by velocity, the takes in turn."""
    if isinstance(spec, str):
        layers = sounds_hits.table()[spec]["layers"]
        takes = layers[min(int(max(velocity, 0.0) * len(layers)), len(layers) - 1)]
        spec = takes[nth % len(takes)]
    pack, file = spec
    return sounds_hits._load(str(packs.packs()[pack].path(file)), rate, 0, centred, safe=False)


SIDE = os.cpu_count() or 1        # hats, shakers and rides: every hit is its own


def _place(events, rate: int, hit_of, choke: bool, side: int = 1) -> np.ndarray:
    """``side``: hits made side by side, for a ``hit_of`` that makes each one from itself alone."""
    if side > 1:
        events = list(events)
        with ThreadPoolExecutor(side) as pool:           # the filters let go of the interpreter lock
            made = dict(zip(map(id, events), pool.map(lambda e: hit_of(e) if e.velocity > 0 else None, events)))
        hit_of = lambda e: made[id(e)]                    # noqa: E731
    placed, after, start = [], None, None
    for e in sorted(events, key=lambda e: e.start, reverse=True):       # from the end: `after` is where the next hit falls
        if e.velocity <= 0:
            continue
        at = max(0, int(round(e.start * rate)))
        if at != start:
            start, after = at, start
        hit = hit_of(e) * min(float(e.velocity), 1.0) ** 1.5
        if choke and after is not None and after - at < len(hit):
            hit = np.array(hit[: after - at])                           # silent where the next one starts
            n = min(len(hit), int(0.006 * rate))
            hit[len(hit) - n:] *= np.linspace(1.0, 0.0, n)[:, None]
        placed.append((at, hit))
    out = np.zeros((max((at + len(x) for at, x in placed), default=0), 2), np.float32)
    for at, x in placed:
        out[at:at + len(x)] += x
    return out


def _seed(*parts) -> np.random.Generator:
    return np.random.default_rng(zlib.crc32("|".join(map(str, parts)).encode()))


def _kick(events: Sequence[Event], rate: int, values: dict, *, style: str) -> np.ndarray:
    spec, made = K.KICKS[style][2], {}

    def hit(e):
        n = e.nth % (VARIANTS * len(K.ROUNDS) if style in K.VARIED else VARIANTS)
        if n not in made:
            own, gain = {**values, "knock_below": K.KNOCK_BELOW.get(style, 0.0)}, 1.0
            if style in K.VARIED:                                  # a player's kick: no two alike, none far off
                long_, click, quieter = K.ROUNDS[e.nth % len(K.ROUNDS)]
                own["length"] *= long_
                own["click"] = max(0.0, own["click"] + click)
                gain = 10 ** (quieter / 20)
            x = M.kick(own, rate, _seed(style, "kick", n), _take(spec, n, 1.0, rate, True)) * gain
            made[n] = np.repeat(x[:, None], 2, axis=1)
        return made[n]

    return _place(events, rate, hit, choke=True)


def _clap(events: Sequence[Event], rate: int, values: dict, *, style: str) -> np.ndarray:
    specs, made = K.CLAPS[style][2], {}

    def hit(e):
        n = e.nth % VARIANTS
        if n not in made:
            recorded = [_take(s, n, 0.99, rate, False) for s in specs]
            x = M.tame(M.mono_safe(M.clap(values, rate, _seed(style, "clap", n), recorded), rate), rate)
            made[n] = M.set_loud(x, rate)
        return made[n]

    return _place(events, rate, hit, choke=False)


def _top(events: Sequence[Event], rate: int, values: dict, *, piece: str, spec: str) -> np.ndarray:
    struck: dict = {}           # a recording put on its strike: where it strikes is the same for every hit that plays it

    def stroke(e, nth):
        take = _take(spec, nth, e.velocity, rate, False)
        if (held := struck.get(id(take))) is None:          # the take is held with it, so that its id stays its own
            held = struck[id(take)] = (take, M.onto_beat(np.asarray(take, np.float64), rate, 0.004))
        return M.vary(held[1], values, rate, _seed(spec, nth))

    def hit(e):
        x = stroke(e, e.nth)
        y = M.widen(x, stroke(e, e.nth + 1), values["width"], rate)
        if values.get("air", 0.0):                      # lifted tops stand as spikes: round their tips
            y = M.saturate(y, 0.5 * values["air"])
        return M.mono_safe(y, rate) * LEVEL[piece]

    return _place(events, rate, hit, choke=piece in CHOKED, side=SIDE)


def _recordings(style: str) -> dict[str, list]:
    tops = dict(zip(("hat", "openhat", "shaker", "ride", "perc"), ([spec] for spec in K.TOPS[style])))
    return {"kick": [K.KICKS[style][2]], "clap": list(K.CLAPS[style][2]), **tops}


def files(name: str) -> list[tuple[str, str]]:
    """The recordings in one kit sound, as ``kit.club_kick``."""
    style, piece = name.removeprefix("kit.").rsplit("_", 1)
    return [f for spec in _recordings(style)[piece] for f in _files(spec)]


def needed() -> list[tuple[str, str]]:
    """Every file any kit is made of."""
    return sorted({f for style in K.KICKS for specs in _recordings(style).values() for spec in specs for f in _files(spec)})


def _ready(specs: list) -> bool:
    every = packs.packs()
    return all(pack in every and every[pack].here(file) for spec in specs for pack, file in _files(spec))


def _add(style: str, piece: str, role: str, words: str, make, params: dict) -> None:
    specs = _recordings(style)[piece]
    if level := K.levels(style)[piece]:
        words += f"; write \"level\": {level} with it"
    register(Sound(f"kit.{style}_{piece}", "drum", role, words, make, "own synth with CC0 recordings", params=params,
                   ready=partial(_ready, specs)))


def _knob(low, high, default, words=""):
    return Param(low, high, default, words)


for _style, (_words, _v, _rec) in K.KICKS.items():
    _add(_style, "kick", "kick", _words, partial(_kick, style=_style), {
        "tune": _knob(30, 90, _v["tune"], "Hz of the fundamental: the key's root or fifth"),
        "length": _knob(0.12, 1.5, K.usual_length(_style) if _style in K.HELD_ALWAYS else _v["length"], "seconds"),
        "punch": _knob(0, 1, _v["punch"]), "click": _knob(0, 1, _v["click"]), "drive": _knob(0, 1, _v["drive"], "density"),
        "sustain": _knob(0, 1, K.SUSTAIN[_style] if _style in K.HELD_ALWAYS else 0, "the body held level before it falls"),
        "harmonics": _knob(0, 1, _v["harmonics"], "body above the note, 100 to 300 Hz"),
        "dip_db": _knob(0, 9, K.DIP_DB.get(_style, 0.0), "taken from 150 to 500 Hz, where the kick crowds a tune"),
        "late_ms": _knob(0, 12, 0, "set late, to line up with the bass (kick_choice says)"),
        "flip": _knob(0, 1, 0, "1 turns it over, to line up with the bass")})
for _style, (_words, _v, _recs) in K.CLAPS.items():
    _add(_style, "clap", "snare", _words, partial(_clap, style=_style), {
        "tune": _knob(-12, 12, _v["tune"], "semitones"), "length": _knob(0.3, 2.5, _v["length"], "times its usual length"),
        "snap": _knob(0, 1, _v["snap"]), "width": _knob(0, 1, _v["width"]), "room": _knob(0, 1, _v["room"]),
        "drive": _knob(0, 1, _v["drive"]), "body": _knob(0, 1, _v["body"], "a snare's shell tone"),
        "air": _knob(0, 1, _v["air"], "more top, less hard upper middle")})
for _style, _tops in K.TOPS.items():
    for _piece, _spec, _role, _what in zip(("hat", "openhat", "shaker", "ride", "perc"), _tops,
                                           ("hats", "hats", "percussion", "hats", "percussion"),
                                           ("closed hat", "open hat", "shaker", "ride", "percussion")):
        _add(_style, _piece, _role, f"{_style} kit {_what}, recorded, take by take",
             partial(_top, piece=_piece, spec=_spec),
             {"tune": _knob(-12, 12, 0, "semitones"), "decay": _knob(0.05, 1, 1, "how much of its ring"),
              "width": _knob(0, 1, 0.9, "the top differs from side to side"),
              "air": _knob(0, 1, K.HAT_AIR.get(_style, 0.0), "lift over 6 kHz")})
