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
from . import synth_dsp
from . import surge_fx as fx
from .sound_registry import Event, Param, Sound, register

PEAK = 0.97
TYPE_LP12, TYPE_LP24 = 1.0, 2.0          # Surge's filter type numbers
OSC_SINE, OSC_STRING = 1.0, 9.0          # Surge's oscillator type numbers
QUICK = -7.0             # 8 ms: Surge takes the lowest attack, -8, as none at all, and a strike from silence then clicks
BEND_OF_PITCH = 14.0     # semitones "A Pitch" spans, so a modulation depth of x / BEND_OF_PITCH is x semitones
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


def _vibrato(semitones: float, hz: float = 5.6, delay: float = 0.3, grow: float = 0.5) -> tuple[dict, tuple]:
    """A player's vibrato: comes in ``delay`` seconds after the strike and grows over ``grow``."""
    return ({"A LFO 1 Rate": float(np.log2(hz)), "A LFO 1 Delay": float(np.log2(delay)), "A LFO 1 Attack": float(np.log2(grow))},
            (("lfo1", "A Pitch", semitones / BEND_OF_PITCH),))


def _with(layer: Layer, extra: tuple[dict, tuple]) -> Layer:
    return replace(layer, values=layer.values | extra[0], mods=layer.mods + extra[1])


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


def _tune(y: np.ndarray, rate: int) -> np.ndarray:
    """A lead that carries the tune stays near the middle: nowhere, in any third octave, does a mono speaker lose more than
    1 dB of it. Last in its chain, so that the room is held too."""
    return fx.mono_safe(y, rate, 1.0)


def _add(name: str, role: str, words: str, build, params: dict, low: float, high: float) -> None:
    def make(events, rate, values):
        full = {k: float(values.get(k, p.default)) for k, p in params.items()}
        events = list(events)
        if not events:
            return np.zeros((0, 2), np.float32)
        return _finish(build(events, rate, full), rate)

    register(Sound(name=name, kind="notes", role=role, words=words, make=make, licence="own synth", low=low, high=high,
                   params=params, ready=door.ready, needs="surge"))


def _params(glide: bool = False, **more) -> dict:
    out = {"brightness": Param(0.0, 1.0, 0.5, "darker to brighter"), "width": Param(0.0, 1.0, 0.7, "mono to wide"),
           "release": Param(0.3, 4.0, 1.0, "times as long as usual that a let-go note rings"), **more}
    if glide:
        out["glide"] = Param(0.0, 0.4, 0.0, "seconds to slide where notes overlap; above 0 one note at a time")
    return out


# ---- the sounds -------------------------------------------------------------------------------------------------------

def _club_lead(events, rate, v):
    events = synth_dsp.played(events)
    move = _touch(0.12)
    y = _play([
        _layer(_saw(1, 7, 0.2), _saw(2, 5, 0.14, 0.7, octave=1), _filter(46, 16), _envelope("Amp", QUICK, -1, 0.85, -3.2),
               _envelope("Filter", -8, -1.6, 0.45, -3), touch=move, lfo=0.025, rate=-2.0, level=-2.0),
        _layer(_saw(1, 3, 0.08), _filter(22, 10), _envelope("Amp", QUICK, -1, 0.85, -3.4), _envelope("Filter", -8, -2, 0.4, -3),
               touch=move, gain=0.45, level=-2.0),
    ], events, rate, v["brightness"], v["release"], v["glide"])
    y = y + fx.bursts(events, rate, len(y), 1800, 7000, 14, 0.07 * float(np.abs(y).max()))
    y = fx.saturate(y, 4.0)
    y = fx.highpass(y, rate, 130)
    y = fx.bell(y, rate, 400, -2.0, 0.9)
    y = fx.shelf(y, rate, 3500, 4.0)
    y = fx.chorus(y, rate, 0.5 * v["width"])
    y = fx.widen(y, rate, 0.55 * v["width"])
    return _tune(fx.reverb(y, rate, 1.4, -17), rate)


def _pop_pluck(events, rate, v):
    events = synth_dsp.played(events)
    move = _touch(0.3)
    y = _play([
        _layer(_saw(1, 3, 0.09), _saw(2, 2, 0.06, 0.45, octave=1), _filter(-21, 58, 0.15), _envelope("Amp", QUICK, -0.9, 0.0, -2.6),
               _envelope("Filter", -8, -2.6, 0.0, -2.6), touch=move, level=-1.8),
        _layer(_saw(1, 1, 0.0), _filter(-9, 24), _envelope("Amp", QUICK, -1.4, 0.0, -3), _envelope("Filter", -8, -3, 0.0, -3),
               touch=move, gain=0.4, level=-1.8),
    ], events, rate, v["brightness"], v["release"], 0.0)
    y = y + fx.bursts(events, rate, len(y), 2500, 8000, 10, 0.07 * float(np.abs(y).max()))
    y = fx.saturate(y, 2.0)
    y = fx.highpass(y, rate, 140)
    y = fx.shelf(y, rate, 3000, 5.0)
    y = fx.chorus(y, rate, 0.25 * v["width"])
    y = fx.widen(y, rate, 0.3 * v["width"])
    return _tune(fx.reverb(y, rate, 1.6, -13, predelay_ms=22), rate)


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


def _khaleeji_lead(events, rate, v):
    move = _touch(0.12)
    nasal = {"A Osc 2 Width 1": 0.24}
    sing = _vibrato(0.28, 5.8, 0.25, 0.4)
    y = _play([
        _with(_layer(_saw(1, 2, 0.08), _saw(2, 2, 0.06, 0.7), nasal, _filter(30, 16, 0.25), _envelope("Amp", -7, -1, 0.9, -3),
                     _envelope("Filter", -6, -1.5, 0.6, -3), touch=move, level=-1.6), sing),
        _with(_layer(_saw(1, 2, 0.1), _filter(44, 8), _envelope("Amp", -6, -1, 0.9, -3), _envelope("Filter", -6, -1.5, 0.6, -3),
                     touch=move, octave=1, gain=0.22, level=-1.6), sing),
    ], events, rate, v["brightness"], v["release"], v["glide"])
    y = y + fx.bursts(events, rate, len(y), 1500, 6000, 25, 0.05 * float(np.abs(y).max()))
    y = fx.saturate(y, 4.0)
    y = fx.highpass(y, rate, 180)
    y = fx.bell(y, rate, 1800, 3.0, 1.1)
    y = fx.shelf(y, rate, 4500, 3.0)
    y = fx.chorus(y, rate, 0.25 * v["width"], hz=0.9)
    return _tune(fx.reverb(y, rate, 1.8, -14, predelay_ms=30), rate)


def _khaleeji_strings(events, rate, v):
    move = _touch(0.07)
    bow = _vibrato(0.14, 5.4, 0.35, 0.8)
    y = _play([
        _with(_layer(_saw(1, 8, 0.2), _saw(2, 4, 0.16, 0.45, octave=1), _filter(46, 10, 0.05), _envelope("Amp", -3.2, -1, 1.0, -1.6),
                     _envelope("Filter", -2, -1, 0.8, -1.5), touch=move, level=-2.0), bow),
        _layer(_saw(1, 3, 0.12), _filter(12, 4), _envelope("Amp", -3, -1, 1.0, -1.8), _envelope("Filter", -2, -1, 0.8, -1.5),
               touch=move, gain=0.4, level=-2.0),
    ], events, rate, v["brightness"], v["release"], 0.0)
    y = y + fx.bursts(events, rate, len(y), 1500, 6000, 90, 0.025 * float(np.abs(y).max()))
    y = fx.highpass(y, rate, 160)
    y = fx.bell(y, rate, 400, -2.5, 0.8)
    y = fx.bell(y, rate, 3000, 2.5, 0.8)
    y = fx.shelf(y, rate, 5500, 6.0)
    y = fx.chorus(y, rate, 0.4 * v["width"], hz=0.7)
    y = fx.chorus(y, rate, 0.25 * v["width"], hz=1.3, ms=17.0, sweep_ms=3.0)
    return fx.reverb(y, rate, 2.4, -12, predelay_ms=25)


def _sine(which: int, volume: float = 1.0, octave: int = 0, pitch: float = 0.0, mute: bool = False) -> dict:
    o = f"A Osc {which} "
    return {o + "Type": OSC_SINE, o + "Mute": float(mute), o + "Volume": volume, o + "Octave": float(octave), o + "Pitch": pitch}


def _dark_bell(events, rate, v):
    # the bending eases off up the keyboard, or its partials would pass half the rate and fold back
    struck = ({"A FM Routing": 1.0, "A FM Depth": -40.0}, (("velocity", "A FM Depth", 0.14), ("filtereg", "A FM Depth", 0.17)))
    y = _play([
        # the note itself, a plain sine: without it the metal partials hide which note was struck
        _layer(_sine(1), _envelope("Amp", QUICK, 0.6, 0.0, -2.6), touch=_touch(0.0), gain=1.0, level=-0.6),
        # a sine bent by another 3.7 times its pitch: the partials of metal, not of a string
        _with(_layer(_sine(1), _sine(2, octave=2, pitch=-1.35, mute=True), _filter(34, 12, 0.0), _envelope("Amp", QUICK, 0.6, 0.0, -2.6),
                     _envelope("Filter", -8, -1.6, 0.0, -1), touch=_touch(0.06), gain=0.4, level=-0.6), struck),
        _layer(_sine(1), _envelope("Amp", QUICK, 0.4, 0.0, -0.5), {"A Osc 1 Pitch": 0.018}, touch=_touch(0.0), octave=1,
               gain=0.08, level=0.0),
    ], events, rate, v["brightness"], v["release"], 0.0)
    y = y + fx.bursts(events, rate, len(y), 900, 3500, 12, 0.05 * float(np.abs(y).max()))
    y = fx.highpass(y, rate, 150)          # no saturation here: it made a low tone under high notes
    y = fx.shelf(y, rate, 5000, 2.0)
    y = fx.chorus(y, rate, 0.15 * v["width"], hz=0.35, ms=14.0, sweep_ms=4.0)
    y = fx.widen(y, rate, 0.35 * v["width"])
    return _tune(fx.reverb(y, rate, 2.6, -14, predelay_ms=35, low_hz=250.0, high_hz=6000.0), rate)


def _atmos_pad(events, rate, v):
    move = _touch(0.05, 6.0)
    y = _play([
        _layer(_saw(1, 5, 0.3), _filter(26, 8, 0.2), _envelope("Amp", -0.8, -1, 1.0, 0.2), _envelope("Filter", 0.5, 0, 0.7, 0),
               touch=move, lfo=0.1, rate=-3.6, level=-2.0),
        _layer(_saw(1, 3, 0.12), _filter(44, 6, 0.15), _envelope("Amp", 0.0, -1, 1.0, 0.3), _envelope("Filter", 0.5, 0, 0.7, 0),
               touch=move, lfo=0.14, rate=-2.7, octave=1, gain=0.25, level=-2.0),
        # breath: noise through a low-pass that follows the note
        _layer({"A Osc 1 Mute": 1.0, "A Noise Mute": 0.0, "A Noise Volume": 0.6}, _filter(24, 0, 0.55),
               {"A Filter 1 Keytrack": 1.0}, _envelope("Amp", 0.3, -1, 1.0, 0.3), touch=move, lfo=0.12, rate=-3.0, gain=0.18),
    ], events, rate, v["brightness"], v["release"], 0.0)
    y = fx.highpass(y, rate, 100)
    y = fx.bell(y, rate, 350, -3.0, 0.8)
    y = fx.shelf(y, rate, 4500, 6.0)
    y = fx.chorus(y, rate, 0.4 * v["width"], hz=0.25, ms=16.0, sweep_ms=5.0)
    y = fx.widen(y, rate, 0.3 * v["width"])
    return fx.reverb(y, rate, 4.5, -10, predelay_ms=40)


def _sharp_string(events, rate, v):
    string = {"A Osc 1 Type": OSC_STRING, "A Osc 1 Exciter": 4.0, "A Osc 1 String 1 Decay": 0.93, "A Osc 1 String 2 Decay": 0.9,
              "A Osc 1 String 2 Detune": 0.03}
    pick = ({"A Velocity > VCA Gain": -10.0}, (("velocity", "A Filter 1 Cutoff", 0.16),))
    y = _play([
        _layer(string, _filter(38, 14, 0.1), _envelope("Amp", QUICK, 1, 1.0, -2), _envelope("Filter", -8, -2, 0.4, -2), touch=pick,
               level=1.85),
    ], events, rate, v["brightness"], v["release"], 0.0)
    y = y + fx.bursts(events, rate, len(y), 2200, 7500, 9, 0.08 * float(np.abs(y).max()))
    y = fx.saturate(y, 2.0)
    y = fx.highpass(y, rate, 60)
    y = fx.shelf(y, rate, 260, 2.0, high=False)
    y = fx.bell(y, rate, 2600, 3.0, 1.0)
    y = fx.shelf(y, rate, 5000, 7.0)
    y = fx.chorus(y, rate, 0.45 * v["width"])
    y = fx.widen(y, rate, 0.75 * v["width"])
    return _tune(fx.reverb(y, rate, 2.2, -14, predelay_ms=25), rate)


_add("lead.club", "lead", "a style choice for club and future rave, never the default for a song with an oriental tune. Festival lead: "
     "two saw stacks an octave apart, a click at the front and a room; harder is brighter. "
     "Measured wide (side as strong as middle), even within 1 dB from MIDI 57 to 99; nobody has heard it", _club_lead,
     _params(glide=True), 55, 100)
_add("pluck.pop", "lead", "bright pop pluck: a short filter snap over a low-filtered body, a click and a room. Measured wide, peaks 21 dB "
     "over its average, even within 2 dB from MIDI 50 to 98; nobody has heard it", _pop_pluck, _params(), 48, 100)
_add("chords.wide", "chords", "wide chord stack of detuned saws for future bass and house, opening a little after each strike. Measured "
     "closest in tone to one remix's synth layers of the three, mono sum 3 dB down at worst; nobody has heard it", _wide_chords,
     _params(), 48, 88)
_add("lead.khaleeji", "lead", "synth, in the Gulf style: keyboard reed lead with a late vibrato and a slide: two saws and a narrow pulse, nasal at 1.8 kHz. "
     "Takes quarter tones. Measured wide and even within 1 dB from MIDI 57 to 93; nobody has heard it", _khaleeji_lead,
     _params(glide=True), 55, 96)
_add("strings.khaleeji", "chords", "synth, in the Gulf style: keyboard string section: slow-bowed saw stacks, two choruses, a long room. Takes "
     "quarter tones. Measured bright to 12 kHz, even within 2 dB from MIDI 50 to 92; nobody has heard it", _khaleeji_strings,
     _params(), 48, 96)
_add("bell.dark", "lead", "dark bell: a plain sine under metal partials that die first, a soft strike and a long dim room. Measured "
     "little above 5 kHz, even within 3 dB from MIDI 54 to 90; nobody has heard it", _dark_bell, _params(), 52, 96)
_add("pad.atmos", "texture", "slow moving atmosphere: saw stacks whose filters drift over seconds, a breath of noise and a very long "
     "room; takes a second to arrive. Measured wide, mono sum 2.5 dB down at worst; nobody has heard it", _atmos_pad, _params(), 40, 84)
_add("pluck.sharp_string", "lead", "sharp plucked string: a string model struck hard, a pick click and a room, in the direction of a Japanese koto. Takes "
     "quarter tones. Measured even within 1.5 dB from MIDI 50 to 92; nobody has heard it", _sharp_string, _params(), 48, 96)
