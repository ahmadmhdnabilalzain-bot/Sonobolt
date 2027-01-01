"""Twelve basses of today's club records, all our own synthesis (no samples, presets or wavetables of others).

How each is built follows what sound designers and manuals say in public about these basses; the pages are listed in
docs/handover/20270101-producer-bass.md. Their numbers are starting points, and nobody has heard these sounds yet.

Where a sine and a filtered wave are layered, the wave comes without its fundamental ("saw-"): the sine alone is the note,
so the filter's phase can never cancel it and it starts alike on every note.

Every sound is one voice (a ``voice(line, values) -> (mid, side or None)``): overlapping notes glide where the sound has
``glide``, otherwise a new note cuts the one before. The fundamental starts at phase 0 on every struck note. Stereo is
only ever added above ``SIDE_HZ``. Loudness is set note by note: a reference note at that pitch is made first and scaled
to one K-weighted level, so that the instrument is even over its range.
"""
from __future__ import annotations

from functools import partial

import numpy as np

from ..loudness import k_weight
from . import bass_gen
from .bass_dsp import Line, drive, high_pass, hz, lines, osc, sine
from .sound_registry import Param, Sound, register

SIDE_HZ = 200.0
LEVEL_DB = -18.0                 # K-weighted level of a held note at velocity 0.8
REFERENCE_S = 0.4
_LEVELS: dict[tuple, float] = {}


def _freq(line: Line, values: dict, offset=0.0) -> np.ndarray:
    return hz(line.pitch(values.get("glide", 0.0)) + offset)


def _slide_of(values: dict) -> float:
    return values.get("glide", values.get("slide", 0.0))


def _tracked(cut_hz, freq: np.ndarray) -> np.ndarray:
    """A cutoff in Hz, as given for a 55 Hz note, following the note half way: the harmonic number the oscillator takes."""
    return cut_hz * np.sqrt(freq / 55.0) / freq


def _fall(line: Line, seconds: float, floor: float = 0.0) -> np.ndarray:
    return floor + (1 - floor) * np.exp(-line.t / seconds)


def _wide(line: Line, left: np.ndarray, right: np.ndarray):
    """Two layers to (mid, side); the side only above ``SIDE_HZ``."""
    return (left + right) / 2, high_pass((left - right) / 2, SIDE_HZ, line.rate, 8)


# ---- the sounds -------------------------------------------------------------------------------------------------------

def _sub(line, v):
    freq = _freq(line, v)
    y = sine(line.phase(freq)) * line.gate(0.004, 0.03)
    return drive(y, 0.6 * v["drive"], line.rate, bias=0.3, push=4.0) * line.level(), None


def _house(line, v):
    freq = _freq(line, v)
    phase = line.phase(freq)
    cut = _tracked((140 + 700 * v["brightness"] ** 2) * (1 + 3 * np.exp(-line.t / 0.07)), freq)
    body = sine(phase) + 0.7 * osc(phase, cut, "saw-", freq.max(), line.rate, q=0.9)
    y = body * _fall(line, v["decay"], 0.45) * line.gate(0.004, 0.04)
    return drive(y, 0.5 * v["drive"], line.rate, bias=0.15) * line.level(), None


def _pluck(line, v):
    freq = _freq(line, v)
    phase = line.phase(freq)
    cut = _tracked(110 + (300 + 4500 * v["brightness"] ** 2) * np.exp(-line.t / (0.35 * v["decay"])), freq)
    body = (sine(phase) + 0.65 * osc(phase, cut, "saw-", freq.max(), line.rate, q=1.6)
            + 0.35 * osc(phase, cut, "square-", freq.max(), line.rate, q=1.6))
    y = body * _fall(line, v["decay"]) * line.gate(0.003, 0.02)
    return drive(y, 0.5 * v["drive"], line.rate) * line.level(), None


def _rolling(line, v):
    freq = _freq(line, v)
    phase = line.phase(freq)
    b = v["brightness"]
    cut = _tracked(150 + 350 * b + (200 + 2200 * b ** 2) * np.exp(-line.t / 0.045), freq)
    body = sine(phase) + 0.9 * osc(phase, cut, "saw-", freq.max(), line.rate, q=1.4)
    y = body * _fall(line, v["decay"], 0.2) * line.gate(0.003, 0.012)
    return drive(y, 0.7 * v["drive"], line.rate, bias=0.1) * line.level(), None


def _slap(line, v):
    freq = _freq(line, v)
    b = v["brightness"]
    falling = freq * 2.0 ** (9 / 12 * np.exp(-line.t / 0.012))                   # the slap: both layers fall into the note
    phase = line.phase(falling)
    cut = _tracked(200 + 900 * b + (900 + 6000 * b ** 2) * np.exp(-line.t / 0.022), freq)
    body = 0.8 * sine(phase) + 1.1 * osc(phase, cut, "saw-", falling.max(), line.rate, q=2.2)
    y = body * _fall(line, v["decay"], 0.3) * line.gate(0.002, 0.025)
    return drive(y, v["drive"], line.rate, bias=0.2, push=5.0) * line.level(), None


def _fm(line, v):
    freq = _freq(line, v)
    phase = line.phase(freq)
    index = (0.4 + 6.0 * v["brightness"]) * (0.2 + 0.8 * np.exp(-line.t / (0.6 * v["decay"])))
    metal = v["metal"]
    mod = index * ((1 - metal) * sine(phase) + 0.8 * metal * sine(3.5 * phase))
    y = 0.55 * sine(phase) + 0.6 * np.sin(2 * np.pi * (phase % 1.0) + mod)
    y = y * _fall(line, v["decay"], 0.4) * line.gate(0.004, 0.03)
    return drive(y, 0.6 * v["drive"], line.rate, bias=0.15, push=5.0) * line.level(), None


def _reese(line, v):
    freq = _freq(line, v)
    phase = line.phase(freq)
    up = 2.0 ** (v["detune"] / 2400)
    cut = _tracked(220 + 2600 * v["brightness"] ** 2, freq)
    saws = [osc(phase * r + offset, cut / r, "saw-", freq.max() * r, line.rate, q=1.0) for r, offset in ((up, 0.0), (1 / up, 0.37))]
    gate = line.gate(0.006, 0.04)
    near, far = 1.0, 1.0 - v["width"]
    sides = [drive(gate * (near * a + far * b) / (near + far), v["drive"], line.rate, push=5.0) for a, b in (saws, saws[::-1])]
    mid, side = _wide(line, *sides)
    level = line.level()
    return (0.7 * sine(phase) * gate + 0.9 * mid) * level, 0.9 * side * level


def _festival(line, v):
    freq = _freq(line, v)
    phase = line.phase(freq)
    b = v["brightness"]
    gate = line.gate(0.005, 0.06)
    cut = _tracked((300 + 2200 * b ** 2) * (1 + 1.5 * np.exp(-line.t / 0.09)), freq)
    up = 2.0 ** (14 / 1200)
    saw = {r: osc(phase * r + o, cut / r, "saw-", freq.max() * r, line.rate, q=1.2) for r, o in ((1.0, 0.0), (up, 0.31), (1 / up, 0.67))}
    mid_layer = drive(gate * (saw[1.0] + 0.6 * (saw[up] + saw[1 / up])) / 2, v["drive"], line.rate, bias=0.15, push=8.0)
    high = _tracked(1500 + 9000 * b ** 2, freq)
    tops = [gate * high_pass(osc(2 * phase * r + o, high / (2 * r), "saw", 2 * freq.max() * r, line.rate, poles=2, q=0.8), 500, line.rate)
            for r, o in ((up * up, 0.13), (1 / (up * up), 0.58))]
    near, far = 1.0, 1.0 - v["width"]
    mid, side = _wide(line, *[(near * a + far * b_) / (near + far) for a, b_ in (tops, tops[::-1])])
    level, top = line.level(), 0.2 + 0.5 * b
    return (0.65 * sine(phase) * gate + 0.75 * mid_layer + top * mid) * level, top * side * level


def _acid(line, v):
    freq = _freq(line, v)                                   # a slid note is not struck again, as on the 303
    phase = line.phase(freq)
    accent = line.notes[0][3] >= 0.9
    seconds = 0.2 if accent else v["decay"]
    env = line.attack(0.003) * np.exp(-line.t * np.log(10) / seconds)
    sweep = (1 - np.exp(-line.t / 0.035)) * np.exp(-line.t / 0.12) * (2.0 if accent else 0.0)      # the accent's "wow"
    cut = (90 + 700 * v["brightness"] ** 2) * 2.0 ** (v["envmod"] * (4 * env + sweep))
    y = osc(phase, np.minimum(cut, 12000) / freq, "saw", freq.max(), line.rate, poles=3, q=0.8 + 9 * v["resonance"] ** 1.5)
    y = y / (1 + 1.2 * v["resonance"]) * np.exp(-line.t / 1.2) * line.gate(0.003, 0.012)
    return drive(y, v["drive"], line.rate, bias=0.1, push=5.0) * line.level(v["glide"]), None


def _808(line, v):
    freq = _freq(line, v, v["drop"] * np.exp(-line.t / 0.018))
    y = sine(line.phase(freq)) * np.exp(-line.t * np.log(10) / v["decay"]) * line.gate(0.002, 0.06)
    return drive(y, 0.8 * v["drive"], line.rate, bias=0.2, push=4.0) * line.level(v["glide"]), None


def _log(line, v):
    since, knock = line.since_strike(), v["knock"]
    freq = _freq(line, v, 11 * knock * np.exp(-since / 0.014))
    phase = line.phase(freq)
    index = 0.45 + 3.0 * knock * line.struck(lambda t: np.exp(-t / 0.022))   # the wooden "pock"; eased back in on a slid strike
    y = np.sin(2 * np.pi * (phase % 1.0) + index * sine(2 * phase))
    y = y * line.struck(lambda t: np.exp(-t * np.log(10) / v["decay"])) * line.gate(0.002, 0.09)
    return drive(y, 0.8 * v["drive"], line.rate, bias=0.25, push=5.0) * line.level(), None


def _wobble(line, v):
    freq = _freq(line, v)
    phase = line.phase(freq)
    lfo = 0.5 - 0.5 * np.cos(2 * np.pi * v["speed"] * line.t)          # restarts with the note: on the grid if the notes are
    top = 150 * 2.0 ** (1 + 4.5 * v["brightness"])
    cut = _tracked(top * 2.0 ** (-4.0 * v["depth"] * (1 - lfo)), freq)
    gate = line.gate(0.005, 0.03)
    body = (0.7 * osc(phase, cut, "saw-", freq.max(), line.rate, q=2.5)
            + 0.5 * osc(phase + 0.25, cut, "square-", freq.max(), line.rate, q=2.5))
    mid = drive(body * gate, v["drive"], line.rate, bias=0.1, push=7.0)
    return (0.7 * sine(phase) * gate + 0.65 * mid) * line.level(), None


# ---- from notes to audio ----------------------------------------------------------------------------------------------

def _level(name: str, voice, pitch: float, values: dict, rate: int) -> float:
    """The gain that brings a held note of this pitch and these settings to ``LEVEL_DB``."""
    pitch = round(pitch, 3)
    key = (name, pitch, tuple(sorted(values.items())), rate)
    if key not in _LEVELS:
        n = int(REFERENCE_S * rate)
        mid, _ = voice(Line(rate, 0, n + int(0.1 * rate), ((0, n, pitch, 0.8),)), values)
        power = float(np.mean(k_weight(mid[:n], rate) ** 2))
        _LEVELS[key] = 10 ** (LEVEL_DB / 20) / np.sqrt(power + 1e-20)
    return _LEVELS[key]


def _make(name: str, voice, tail: float, glides: bool, trim: float = 0.0):
    def make(events, rate: int, values: dict) -> np.ndarray:
        parts = lines(events, rate, tail, glides)
        out = np.zeros((max((p.at + p.n for p in parts), default=0), 2), np.float32)
        done: dict[tuple, np.ndarray] = {}                     # a bass part repeats itself: each figure is made once
        for line in parts:
            key = (line.notes, line.n, line.close)
            if key not in done:
                mid, side = voice(line, values)
                off = 10 ** (trim / 20)                 # a very short sound stands under the others, or it passes full scale
                gain = line.slide([_level(name, voice, n[2], values, rate) * off for n in line.notes], _slide_of(values))
                fade = min(int(line.close * rate), line.n)             # to exactly 0: a cut note, or what the filters hold
                gain[line.n - fade:] *= 0.5 + 0.5 * np.cos(np.pi * np.arange(1, fade + 1) / fade)
                side = 0.0 if side is None else side
                done[key] = np.stack([(mid + side) * gain, (mid - side) * gain], axis=1).astype(np.float32)
            out[line.at:line.at + line.n] += done[key]
        return out
    return make


BRIGHT = "how far the filter opens"
DRIVE = "soft clipping: more harmonics, heard on small speakers"
GLIDE = "seconds a note takes to slide to an overlapping one"


def _p(low, high, default, words):
    return Param(low, high, default, words)


def _add(name: str, voice, words: str, low: float, high: float, tail: float, params: dict, trim: float = 0.0) -> None:
    register(Sound(f"bass.{name}", "notes", "bass", words, _make(name, voice, tail, "glide" in params or "slide" in params, trim), "own synth", low, high, params))


_add("sub", _sub, "Clean deep sub, a sine on the note (33 to 196 Hz): 90 to 93 % of the energy in the fundamental, 0 to 1 % above 200 Hz; steady while held; the floor under a busy drop or a second bass.",
     24, 55, 0.03, {"drive": _p(0, 1, 0.25, DRIVE), "glide": _p(0, 0.3, 0.06, GLIDE)})
_add("house", _house, "Round house bass, warm, soft top that closes in 0.1 s (41 to 262 Hz): 86 to 88 % of the energy in the fundamental, 1 to 3 % above 200 Hz; held at about half its start; bouncing or held lines.",
     28, 60, 0.04, {"brightness": _p(0, 1, 0.35, BRIGHT), "drive": _p(0, 1, 0.2, DRIVE), "decay": _p(0.05, 1.5, 0.35, "seconds of the fall to its held level")})
_add("pluck", _pluck, "Plucked off-beat bass, a bright snap over the note (41 to 262 Hz): 66 to 76 % of the energy in the fundamental, 5 to 12 % above 200 Hz; 20 dB down in 0.4 s; for the 'and' of each beat.",
     28, 60, 0.02, {"brightness": _p(0, 1, 0.5, BRIGHT), "decay": _p(0.05, 0.6, 0.16, "seconds to die away"), "drive": _p(0, 1, 0.15, DRIVE)})
_add("rolling", _rolling, "Rolling tech house bass, quick filter tick, firm low end (41 to 196 Hz): 77 to 83 % of the energy in the fundamental, 2 to 5 % above 200 Hz; stops the moment the key is up; tight sixteenths.",
     28, 55, 0.012, {"brightness": _p(0, 1, 0.35, BRIGHT), "decay": _p(0.03, 0.4, 0.11, "seconds of the fall inside a note"), "drive": _p(0, 1, 0.35, DRIVE)})
_add("slap", _slap, "Slap house bass, falls into the note with a clack, hard driven (41 to 196 Hz): 76 to 78 % of the energy in the fundamental, 6 to 11 % above 200 Hz; upper partials to 2.5 kHz; short bouncy hooks.",
     28, 55, 0.025, {"brightness": _p(0, 1, 0.5, BRIGHT), "drive": _p(0, 1, 0.6, DRIVE), "decay": _p(0.05, 0.6, 0.18, "seconds of the fall inside a note")})
_add("fm", _fm, "FM bass, hollow to metallic growl, brightest at the start (41 to 262 Hz): 69 to 73 % of the energy in the fundamental, 3 to 13 % above 200 Hz; settles and holds; bass house stabs and answers.",
     28, 60, 0.03, {"brightness": _p(0, 1, 0.45, "how much modulation"), "metal": _p(0, 1, 0.3, "clanging upper partials"),
                    "decay": _p(0.05, 1.2, 0.3, "seconds for the edge to settle"), "drive": _p(0, 1, 0.3, DRIVE)})
_add("reese", _reese, "Reese, two detuned saws beating slowly over a clean sub, wide above 200 Hz (41 to 196 Hz): 58 to 61 % of the energy in the fundamental, 7 to 26 % above 200 Hz; level while held; long dark notes under a build or break.",
     28, 55, 0.04, {"detune": _p(4, 40, 18, "cents between the saws: how fast it moves"), "brightness": _p(0, 1, 0.4, BRIGHT), "drive": _p(0, 1, 0.35, DRIVE),
                    "width": _p(0, 1, 0.5, "stereo spread of the upper part"), "glide": _p(0, 0.3, 0.08, GLIDE)})
_add("festival", _festival, "Festival bass, clean sub, driven saw mid and wide bright top (41 to 165 Hz): 37 to 38 % of the energy in the fundamental, 13 to 28 % above 200 Hz; partials to 4 kHz, level while held; the full bass of a main drop.",
     28, 52, 0.06, {"drive": _p(0, 1, 0.6, DRIVE), "brightness": _p(0, 1, 0.55, BRIGHT), "width": _p(0, 1, 0.7, "stereo spread of the top"),
                    "glide": _p(0, 0.3, 0.05, GLIDE)})
_add("acid", _acid, "Acid bass, one saw through a squelching resonant filter, slides without a new attack, velocity 0.9 up accents (41 to 330 Hz): 49 to 58 % of the energy in the fundamental, 17 to 39 % above 200 Hz; dies away over about 3 s.",
     28, 64, 0.012, {"brightness": _p(0, 1, 0.45, "where the filter rests"), "resonance": _p(0, 1, 0.65, "how it squeals"),
                     "envmod": _p(0, 1, 0.55, "how far each note throws the filter open"), "decay": _p(0.2, 2.0, 0.4, "seconds the filter takes to close"),
                     "drive": _p(0, 1, 0.3, DRIVE), "glide": _p(0.02, 0.3, 0.06, GLIDE)})
_add("808", _808, "808, a long booming sine that falls onto the note, overlapping notes slide while it rings (33 to 196 Hz): 70 to 76 % of the energy in the fundamental, 0 to 3 % above 200 Hz; 20 dB down in 2.4 s; trap and reggaeton.",
     24, 55, 0.06, {"drive": _p(0, 1, 0.35, DRIVE), "decay": _p(0.3, 6, 2.0, "seconds to fall 20 dB"), "drop": _p(0, 36, 14, "semitones it falls from at the start"),
                    "glide": _p(0, 0.4, 0.1, GLIDE)})
_add("log", _log, "Amapiano log drum, a hollow wooden knock that falls onto a deep note; overlapping notes strike again and slide (41 to 262 Hz): 83 to 84 % of the energy in the fundamental, 3 to 10 % above 200 Hz; 20 dB down in 1.1 s.",
     28, 60, 0.09, {"knock": _p(0, 1, 0.6, "how hard and woody the strike is"), "decay": _p(0.15, 2.5, 0.8, "seconds to fall 20 dB"),
                    "drive": _p(0, 1, 0.5, DRIVE), "glide": _p(0, 0.3, 0.07, GLIDE)})
_add("wobble", _wobble, "Wobble, a resonant filter opening and closing on a driven bass over a clean sub, begun afresh each note (41 to 196 Hz): 47 to 50 % of the energy in the fundamental, 12 to 33 % above 200 Hz; level while held; half-time drops.",
     28, 55, 0.03, {"speed": _p(0.5, 16, 4.2, "wobbles a second: eighth notes are bpm/30, quarters bpm/60"), "depth": _p(0, 1, 0.85, "how far it closes"),
                    "brightness": _p(0, 1, 0.55, BRIGHT), "drive": _p(0, 1, 0.45, DRIVE), "glide": _p(0, 0.3, 0.08, GLIDE)})


# ---- the generator's families (``bass_gen``) --------------------------------------------------------------------------

for _f in bass_gen.FAMILIES:
    _add(_f.name, partial(bass_gen.voice, _f), _f.words, _f.low, _f.high, _f.release, {
        "weight": _p(0, 1, _f.weight, "how much clean sub against the rest"), "grit": _p(0, 1, _f.grit, "drive and upper harmonics, heard on a phone"),
        "punch": _p(0, 1, _f.punch, "pitch fall, snap and click at the start"), "length": _p(0.1, 8, _f.length, "seconds to fall 20 dB"),
        "slide": _p(0, 0.5, _f.slide, "seconds into an overlapping note; one step at 128 bpm is 0.117"), "width": _p(0, 1, _f.width, "stereo above 200 Hz"),
        "hollow": _p(0, 1, 0.0, "1: only octaves and fifths above the note, no third or seventh on a singer (the driven part)")}, _f.trim)
