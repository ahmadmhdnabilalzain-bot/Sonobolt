"""Played Latin percussion, plugged in as ``latin.<stroke>`` "drum" sounds: one sound a stroke, so a pattern writes a stroke.

    python -m djai.lean.producer.packs fetch latin-virtuosity latin-vcsl

Recordings (``pack_latin_*.json``, CC0): Virtuosity Drums (timbales, guiro scrapes, mambo bell, congas, bongos, claves) and
VCSL (muted bongos, the low bell). A hit picks the velocity layer and takes the takes of it in turn (round robin), so two hits
in a row are never the same recording where there is more than one. Each layer gets one gain, not each take, so a player's
unevenness stays. A file is trimmed of the silence before it and folded to the middle under 150 Hz; a guiro scrape, whose
first ridges are very quiet, starts 12 ms before its steepest rise, so that it is on the beat. The timbale **shell** (the cascara stroke) and **rim** have no free recording we found: they are made here by
modal synthesis (damped partials and a click, a published method; the partials are our judgement, measured against nothing).

Hits that only one recording exists of (the low bell) differ a little in level and pitch. ``tune`` in semitones, ``decay``
shortens the ring. ``length`` and ``pitch`` of an event are ignored. Nobody has listened to any of it.
"""
from __future__ import annotations

import re
from collections.abc import Sequence
from functools import lru_cache, partial
from pathlib import Path

import numpy as np
import soundfile as sf

from . import packs, sound_registry, sounds_hits
from .sound_registry import Event, Param, Sound

PEAK = 10 ** (-1 / 20)
PARAMS = {"tune": Param(-7, 7, 0), "decay": Param(0.05, 1, 1)}
_FILE = re.compile(r"^(?P<set>[^/]+)/v(?P<layer>\d+)_r(?P<take>\d+)\.wav$")

# name: (pack, set, words). The words say what was measured: the note is the strongest partial under 1.2 kHz.
RECORDED = {
    "latin.timbale_high": ("latin-virtuosity", "timbale13", "timbale, the higher drum, open stick stroke, 214 Hz, rings 0.5 s, 4 takes"),
    "latin.timbale_low": ("latin-virtuosity", "timbale14", "timbale, the lower drum, open stick stroke, 176 Hz, rings 0.6 s, 4 takes"),
    "latin.bell": ("latin-virtuosity", "bell", "mambo bell (cowbell) struck open, 695 Hz, rings 0.25 s, 7 takes"),
    "latin.bell_low": ("latin-vcsl", "cowbell2_normal", "low bell on the mouth, 459 Hz, rings 0.45 s: the bongo bell's open stroke"),
    "latin.bell_low_muted": ("latin-vcsl", "cowbell2_muted", "low bell damped, short and clanky: the bongo bell's closed stroke"),
    "latin.guiro_long": ("latin-virtuosity", "guiro_med", "guiro long scrape, about 0.6 s, 8 takes"),
    "latin.guiro_short": ("latin-virtuosity", "guiro_fast", "guiro short scrape, about 0.2 s, 8 takes"),
    "latin.conga_open": ("latin-virtuosity", "conga_open", "conga open tone, 164 Hz, rings 0.5 s, 8 takes"),
    "latin.conga_muted": ("latin-virtuosity", "conga_muted", "conga muted low stroke (heel, toe, bass), 80 Hz, short, 8 takes"),
    "latin.bongo_high": ("latin-virtuosity", "bongo_high", "high bongo, open, 8 takes"),
    "latin.bongo_low": ("latin-virtuosity", "bongo_low", "low bongo, open, 8 takes"),
    "latin.bongo_high_muted": ("latin-vcsl", "bongo_high_muted", "high bongo muted (the martillo's tip strokes), 462 Hz, 2 takes"),
    "latin.bongo_low_muted": ("latin-vcsl", "bongo_low_muted", "low bongo muted, 2 takes"),
    "latin.clave": ("latin-virtuosity", "clave", "claves, 8 takes"),
}
MADE = {
    "latin.timbale_shell": "stick on the side of a timbale (the cascara stroke), a short metal tick, made, 8 takes",
    "latin.timbale_rim": "timbale rim shot: the recorded high drum and a made shell stroke together",
}
# partials of the struck shell (Hz), level and time to fall 60 dB (s): our judgement for a small metal cylinder hit with a stick
SHELL = ((780, 0.55, 0.075), (1190, 1.0, 0.060), (1735, 0.8, 0.055), (2540, 0.7, 0.040), (3420, 0.45, 0.030), (4630, 0.3, 0.022))


def files_of(name: str) -> dict[int, list[str]]:
    """``{layer: [files, takes in order]}`` of a recorded sound."""
    pack, part, _ = RECORDED[name]
    found: dict[int, list[tuple[int, str]]] = {}
    for file in packs.packs()[pack].files:
        if (m := _FILE.match(file)) and m["set"] == part:
            found.setdefault(int(m["layer"]), []).append((int(m["take"]), file))
    return {layer: [f for _, f in sorted(v)] for layer, v in sorted(found.items())}


@lru_cache(maxsize=256)
def _load(path: str, rate: int, cents: int, scrape: bool = False) -> np.ndarray:
    """A file as ``(frames, 2)`` at ``rate``, moved by ``cents``, narrow under 150 Hz, cut of the silence before it (-34 dB
    under its peak). A ``scrape`` is cut as the one-shots are, to 12 ms before its steepest rise: its first ridges are so
    quiet that the stroke would be heard, and timed, after the beat."""
    x, sr = sf.read(path, dtype="float64", always_2d=True)
    x = np.repeat(x, 2, axis=1) if x.shape[1] == 1 else x[:, :2]
    ratio = 2 ** (cents / 1200)
    if sr != rate or cents:
        import soxr      # deferred: only resampling needs it

        x = soxr.resample(x, sr * ratio, rate, quality="VHQ")
    side = sounds_hits._highpass((x[:, 0] - x[:, 1]) / 2, 150, rate, order=6)
    mid = x.mean(axis=1)
    x = np.stack((mid + side, mid - side), axis=1)
    level = np.abs(x).max(axis=1)
    loud = np.flatnonzero(level > level.max() * 0.02)
    start = max(0, int(loud[0]) - rate // 2000) if len(loud) else 0
    if scrape and len(loud):
        rise = sounds_hits._steepest(mid[loud[0]:loud[0] + rate // 4], rate)
        start = max(start, int(loud[0]) + rise - int(sounds_hits.LEAD_S * rate))
    x = x[start:].copy()
    into, out = min(len(x), rate // 2000), min(len(x), rate // 50)
    x[:into] *= np.linspace(0.0, 1.0, into)[:, None]
    x[len(x) - out:] *= np.linspace(1.0, 0.0, out)[:, None]
    return x.astype(np.float32)


@lru_cache(maxsize=64)
def _layer_gain(paths: tuple[str, ...], scrape: bool) -> float:
    """One gain for a velocity layer: its middle take is brought to -1 dBFS peak."""
    return float(PEAK / max(np.median([np.abs(_load(p, 44100, 0, scrape)).max() for p in paths]), 1e-6))


def shell(take: int, rate: int, cents: int = 0) -> np.ndarray:
    """The stick on the shell: damped partials and a 2 ms click, each take a little different. Peak -1 dBFS."""
    rng = np.random.default_rng([4630, take % 8])
    t = np.arange(int(0.12 * rate)) / rate
    x = np.zeros(len(t))
    for hz, level, fall in SHELL:
        f = hz * 2 ** (cents / 1200) * (1 + rng.uniform(-0.012, 0.012))
        x += level * 10 ** (rng.uniform(-1.5, 1.5) / 20) * np.sin(2 * np.pi * f * t + rng.uniform(0, 0.4)) * 10 ** (-3 * t / fall)
    n = int(0.002 * rate)
    click = np.diff(rng.standard_normal(n + 1)) * np.linspace(1, 0, n) ** 2      # the difference takes the lows out
    x[:n] += 1.4 * click
    x[:int(0.0003 * rate)] *= np.linspace(0, 1, int(0.0003 * rate))
    x *= PEAK / np.abs(x).max()
    side = np.roll(x, int(0.0002 * rate))                                        # a hair wide, as a stick off centre
    side[:int(0.0002 * rate)] = 0
    return np.stack((x, 0.85 * x + 0.15 * side), axis=1).astype(np.float32)


def _decayed(x: np.ndarray, decay: float, rate: int) -> np.ndarray:
    if decay >= 1:
        return x
    keep = max(int(len(x) * decay), min(len(x), rate // 50))
    out = x[:keep].copy()
    fade = max(1, int(keep * 0.4))
    out[-fade:] *= (0.5 + 0.5 * np.cos(np.linspace(0, np.pi, fade)))[:, None].astype(np.float32)
    return out


def _recording(name: str, velocity: float, nth: int, rate: int, cents: int, folder) -> tuple[np.ndarray, float]:
    layers = list(files_of(name).values())
    i = min(int(max(velocity, 0.0) * len(layers)), len(layers) - 1)
    pack = packs.packs()[RECORDED[name][0]]
    paths = tuple(str(pack.path(f, folder)) for f in layers[i])
    scrape = name.startswith("latin.guiro")
    return _load(paths[nth % len(paths)], rate, cents, scrape), _layer_gain(paths, scrape)


def make(events: Sequence[Event], rate: int, values: dict, *, name: str, folder: str | Path | None = None) -> np.ndarray:
    """The whole part of one stroke, frame 0 at time 0."""
    parts = []
    tune = int(round(100 * values.get("tune", 0.0)))
    for ev in events:
        vary = np.random.default_rng([ev.nth, len(name)])
        single = name in RECORDED and max(len(v) for v in files_of(name).values()) == 1
        cents = tune + (int(vary.integers(-3, 4)) * 5 if single else 0)
        gain = max(ev.velocity, 0.0) ** 1.5 * 10 ** (float(vary.uniform(-1, 1)) * (0.7 if single else 0.35) / 20)
        if name == "latin.timbale_shell":
            x, level = shell(ev.nth, rate, tune), 1.0
        elif name == "latin.timbale_rim":
            head, level = _recording("latin.timbale_high", ev.velocity, ev.nth, rate, tune, folder)
            tick = shell(ev.nth, rate, tune)
            x = np.zeros((max(len(head), len(tick)), 2), np.float32)
            x[:len(head)] += head * np.float32(level * 0.85)
            x[:len(tick)] += tick * np.float32(0.75)
            level = 1.0
        else:
            x, level = _recording(name, ev.velocity, ev.nth, rate, cents, folder)
        parts.append((max(0, int(round(ev.start * rate))), _decayed(x, values.get("decay", 1.0), rate), gain * level))
    out = np.zeros((max((at + len(x) for at, x, _ in parts), default=0), 2), np.float32)
    for at, x, gain in parts:
        out[at:at + len(x)] += x * np.float32(gain)
    return out


def _here(name: str) -> bool:
    if name == "latin.timbale_shell":
        return True
    name = "latin.timbale_high" if name == "latin.timbale_rim" else name
    every = packs.packs()
    pack = every.get(RECORDED[name][0])
    return pack is not None and bool(files_of(name)) and all(pack.here(f) for v in files_of(name).values() for f in v)


def _register() -> None:
    for name, (pack, _, words) in RECORDED.items():
        sound_registry.register(Sound(name=name, kind="drum", role="percussion", words=f"{words} (recorded)",
                                      make=partial(make, name=name), licence=f"CC0-1.0 ({pack})", params=PARAMS,
                                      ready=partial(_here, name)))
    for name, words in MADE.items():
        licence = "own synth" if name == "latin.timbale_shell" else "own synth with CC0-1.0 (latin-virtuosity)"
        sound_registry.register(Sound(name=name, kind="drum", role="percussion", words=words, make=partial(make, name=name),
                                      licence=licence, params=PARAMS, ready=partial(_here, name)))


_register()
