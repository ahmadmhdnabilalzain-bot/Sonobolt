"""Melody and chord sounds on the free synthesizer Surge XT, through ``surge_door`` only (DJAI-683). Left out when Surge is not
installed (``tools/ops/setup_surge.sh``).

Each sound starts from Surge's plain starting patch with our own values (no patch file of anyone's), and is made of layers:
a body, a near-single low-filtered layer under it, a layer an octave up, an attack burst, and its own small effects (``surge_fx``). Harder notes are brighter
and louder; a slow LFO moves what is held. **Nobody has heard any of these sounds.** The words of each sound come from
measurements on one song's melody inside a club beat, against the synth layers of one human remix.
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace

import numpy as np

from . import surge_door as door
from . import surge_fx as fx
from .sound_registry import Event, Param, Sound, register

PEAK = 0.97
TYPE_LP24 = 2.0          # Surge's filter type numbers
VCA_DB = 96.0            # the range of "A VCA Gain", so a modulation depth of x / VCA_DB is x dB (an octave, for keytrack)
SEMITONE_0 = 440.0       # Surge counts a cutoff in semitones from A4


@dataclass(frozen=True)
class Layer:
    """One render of Surge: ``values`` on the starting patch, ``mods`` as the door takes them, ``octave`` added to the notes,
    ``gain`` linear."""
    values: dict
    mods: tuple = ()
    octave: int = 0
    gain: float = 1.0


def _saw(which: int, voices: int, detune: float, volume: float = 1.0, octave: int = 0) -> dict:
    """An oscillator of the starting patch (classic, saw) as a stack of ``voices`` tuned ``detune`` of a semitone apart."""
    o = f"A Osc {which} "
    return {o + "Mute": 0.0, o + "Unison Voices": float(voices), o + "Unison Detune": detune, o + "Volume": volume,
            o + "Octave": float(octave)}


def _filter(cutoff: float, envelope: float, resonance: float = 0.1) -> dict:
    return {"A Filter 1 Type": TYPE_LP24, "A Filter 1 Cutoff": cutoff, "A Filter 1 FEG Mod Amount": envelope,
            "A Filter 1 Resonance": resonance, "A Filter 1 Keytrack": 0.35}


def _envelope(which: str, attack: float, decay: float, sustain: float, release: float) -> dict:
    """``which``: "Amp" or "Filter". Times in Surge's units: the log2 of seconds, -8 to 5."""
    e = f"A {which} EG "
    return {e + "Attack": attack, e + "Decay": decay, e + "Sustain": sustain, e + "Release": release}


def _touch(cutoff_depth: float, gain_db: float = 9.0) -> tuple[dict, tuple]:
    """What velocity does: opens the filter by up to ``cutoff_depth`` of its range, and takes ``gain_db`` off a soft note."""
    return {"A Velocity > VCA Gain": -gain_db}, (("velocity", "A Filter 1 Cutoff", cutoff_depth),)


def _layer(*parts: dict, touch: tuple[dict, tuple] = ({}, ()), lfo: float = 0.0, rate: float = 0.0, octave: int = 0,
           gain: float = 1.0, level: float = 0.0) -> Layer:
    values: dict = {}
    for p in (*parts, touch[0]):
        values |= p
    mods = touch[1]
    if lfo:
        values |= {"A Scene LFO 1 Rate": rate, "A Scene LFO 1 Type": 0.0}          # a sine, in log2 of Hz
        mods += (("slfo1", "A Filter 1 Cutoff", lfo),)
    if level:          # dB an octave added above middle C, to keep low and high notes equally loud
        mods += (("keytrack", "A VCA Gain", level / VCA_DB),)
    return Layer(values, mods, octave, gain)


def _play(layers: Sequence[Layer], events: Sequence[Event], rate: int, brightness: float, release: float,
          glide: float) -> np.ndarray:
    """The layers added together. ``brightness`` 0 to 1 moves every filter two octaves around what the sound was set to;
    ``release`` scales how long a let-go note rings (1 is as set)."""
    out: list[np.ndarray] = []
    for i, layer in enumerate(layers):
        values = dict(layer.values)
        if "A Filter 1 Cutoff" in values:
            values["A Filter 1 Cutoff"] = float(np.clip(values["A Filter 1 Cutoff"] + (brightness - 0.5) * 48, -60, 70))
        if "A Amp EG Release" in values:
            values["A Amp EG Release"] = float(np.clip(values["A Amp EG Release"] + np.log2(release), -8, 5))
        notes = [replace(e, pitch=e.pitch + 12 * layer.octave) for e in events]
        out.append(door.play(notes, rate, None, values, mods=layer.mods, glide=glide, seed=683 + i) * np.float32(layer.gain))
    mix = np.zeros((max(len(y) for y in out), 2), np.float32)
    for y in out:
        mix[:len(y)] += y
    return mix


def _finish(x: np.ndarray, rate: int) -> np.ndarray:
    """Mono under 150 Hz, no DC, never over ``PEAK``, ending where the tail has died."""
    mid, side = (x[:, 0] + x[:, 1]) / 2, (x[:, 0] - x[:, 1]) / 2
    side = fx.highpass(side, rate, 180.0, 6)
    x = fx.highpass(np.stack([mid + side, mid - side], axis=1), rate, 25.0)
    peak = float(np.abs(x).max()) if len(x) else 0.0
    if peak > PEAK:
        x = x * np.float32(PEAK / peak)
    loud = np.flatnonzero(np.abs(x).max(axis=1) >= 2e-4)
    x = x[:(loud[-1] + 1 if len(loud) else 0)].astype(np.float32)
    k = min(int(0.01 * rate), len(x))
    if k:
        x[-k:] *= np.linspace(1.0, 0.0, k, dtype=np.float32)[:, None]
    return x


def _add(name: str, role: str, words: str, build, params: dict, low: float, high: float) -> None:
    def make(events, rate, values):
        full = {k: float(values.get(k, p.default)) for k, p in params.items()}
        events = list(events)
        if not events:
            return np.zeros((0, 2), np.float32)
        return _finish(build(events, rate, full), rate)

    register(Sound(name=name, kind="notes", role=role, words=words, make=make, licence="own synth", low=low, high=high,
                   params=params, ready=door.ready))


def _params(glide: bool = False, **more) -> dict:
    out = {"brightness": Param(0.0, 1.0, 0.5, "darker to brighter"), "width": Param(0.0, 1.0, 0.7, "mono to wide"),
           "release": Param(0.3, 4.0, 1.0, "times as long as usual that a let-go note rings"), **more}
    if glide:
        out["glide"] = Param(0.0, 0.4, 0.0, "seconds to slide where notes overlap; above 0 one note at a time")
    return out


# ---- the sounds -------------------------------------------------------------------------------------------------------

def _club_lead(events, rate, v):
    move = _touch(0.12)
    y = _play([
        _layer(_saw(1, 7, 0.2), _saw(2, 5, 0.14, 0.7, octave=1), _filter(46, 16), _envelope("Amp", -8, -1, 0.85, -3.2),
               _envelope("Filter", -8, -1.6, 0.45, -3), touch=move, lfo=0.025, rate=-2.0, level=-2.0),
        _layer(_saw(1, 3, 0.08), _filter(22, 10), _envelope("Amp", -8, -1, 0.85, -3.4), _envelope("Filter", -8, -2, 0.4, -3),
               touch=move, gain=0.45, level=-2.0),
    ], events, rate, v["brightness"], v["release"], v["glide"])
    y = y + fx.bursts(events, rate, len(y), 2000, 9000, 14, 0.1 * float(np.abs(y).max()))
    y = fx.saturate(y, 4.0)
    y = fx.highpass(y, rate, 130)
    y = fx.bell(y, rate, 400, -2.0, 0.9)
    y = fx.shelf(y, rate, 3500, 4.0)
    y = fx.chorus(y, rate, 0.5 * v["width"])
    y = fx.widen(y, rate, 0.55 * v["width"])
    return fx.reverb(y, rate, 1.4, -17)


def _pop_pluck(events, rate, v):
    move = _touch(0.14)
    y = _play([
        _layer(_saw(1, 3, 0.09), _saw(2, 2, 0.06, 0.45, octave=1), _filter(-4, 58, 0.15), _envelope("Amp", -8, -0.9, 0.0, -2.6),
               _envelope("Filter", -8, -2.6, 0.0, -2.6), touch=move, level=-1.8),
        _layer(_saw(1, 1, 0.0), _filter(8, 24), _envelope("Amp", -8, -1.4, 0.0, -3), _envelope("Filter", -8, -3, 0.0, -3),
               touch=move, gain=0.4, level=-1.8),
    ], events, rate, v["brightness"], v["release"], 0.0)
    y = y + fx.bursts(events, rate, len(y), 3000, 11000, 9, 0.14 * float(np.abs(y).max()))
    y = fx.saturate(y, 2.0)
    y = fx.highpass(y, rate, 140)
    y = fx.shelf(y, rate, 3000, 5.0)
    y = fx.chorus(y, rate, 0.3 * v["width"])
    y = fx.widen(y, rate, 0.3 * v["width"])
    return fx.reverb(y, rate, 1.6, -13, predelay_ms=22)


def _wide_chords(events, rate, v):
    move = _touch(0.08)
    y = _play([
        _layer(_saw(1, 8, 0.24), _saw(2, 5, 0.17, 0.55, octave=1), _filter(40, 14), _envelope("Amp", -5.5, -1, 1.0, -2.2),
               _envelope("Filter", -5, -0.8, 0.6, -2), touch=move, lfo=0.04, rate=-3.0, level=-2.4),
        _layer(_saw(1, 3, 0.1), _filter(18, 8), _envelope("Amp", -6, -1, 1.0, -2.5), _envelope("Filter", -5, -1, 0.6, -2),
               touch=move, gain=0.4, level=-2.4),
    ], events, rate, v["brightness"], v["release"], 0.0)
    y = fx.saturate(y, 2.0)
    y = fx.highpass(y, rate, 150)
    y = fx.bell(y, rate, 300, -4.5, 0.8)
    y = fx.shelf(y, rate, 4000, 5.0)
    y = fx.chorus(y, rate, 0.35 * v["width"])
    y = fx.widen(y, rate, 0.4 * v["width"])
    return fx.reverb(y, rate, 2.0, -15)


_add("lead.club", "lead", "festival lead: two saw stacks an octave apart, a click at the front and a room; harder is brighter. "
     "Measured wide (side as strong as middle), even within 1 dB from MIDI 57 to 99; nobody has heard it", _club_lead,
     _params(glide=True), 55, 100)
_add("pluck.pop", "lead", "bright pop pluck: a short filter snap over a low-filtered body, a click and a room. Measured wide, peaks 21 dB "
     "over its average, even within 2 dB from MIDI 50 to 98; nobody has heard it", _pop_pluck, _params(), 48, 100)
_add("chords.wide", "chords", "wide chord stack of detuned saws for future bass and house, opening a little after each strike. Measured "
     "closest in tone to one remix's synth layers of the three, mono sum 3 dB down at worst; nobody has heard it", _wide_chords,
     _params(), 48, 88)
