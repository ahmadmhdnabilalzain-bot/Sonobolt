"""Sounds for Afro house and amapiano made here (DJAI-695, DJAI-696). Numbers only stand behind them: nobody's ear has
passed one, and the owner refused the sounds of 1 January (DJAI-694), so none is called good.

**Log drums.** Phase modulation after J. Chowning, "The synthesis of complex audio spectra by means of frequency modulation"
(1973), with a pitch that falls onto the written note and is on it within 0.2 s, so that the long tail is in tune. The one-voice
lines, the slides and the drive are the bass sounds' own (``bass_dsp``, ``sounds_bass``). Three characters:

* ``bass.log_deep``: a round "dooo": slow fall of an octave, little modulation, long tail.
* ``bass.log_wood``: a wooden knock: a quick fall of two octaves, an inharmonic modulator gone in a few cycles and a short click.
* ``bass.log_dirt``: a growl: modulation that stays through the tail and a hard drive ahead of the envelope, so that small
  speakers still hear it late in the note.

**Shekere** (``shaker.shekere``, ``perc.shekere_slap``): beads as random collisions whose energy rises and dies with the swing,
after P. R. Cook, "Physically informed sonic modeling (PhISM): synthesis of percussive sounds" (Computer Music Journal, 1997).
**Talking drum** (``perc.talk_open``, ``_up``, ``_down``): the modes of a struck round skin (Rayleigh, The Theory of Sound)
whose pitch is squeezed and lands on the written note, so it plays in the song's key. **Organ and stab**: harmonics added one
by one, so nothing folds back.

**Djembe** (``djembe.bass``, ``djembe.tone``, ``djembe.slap``): the CC0 recordings of one drum (Karoryfer Swirly Drums), which
are sorted there by loudness and not by stroke. Which takes are which stroke was read off their spectrum (bass: the 71 Hz of
the skin; tone: 190 and 350 Hz with little above 2 kHz; slap: a third or more above 2 kHz), not heard. Two takes whose
steepest rise comes 20 ms or more late are left out. The hits builder's
player plays them.
"""
from __future__ import annotations

from functools import partial

import numpy as np
from scipy.signal import butter, lfilter, sosfilt

from . import sounds_hits
from .bass_dsp import drive, high_pass, hz, sine
from .sound_registry import Sound, register
from .sounds_bass import _add, _freq, _p

KNOCK = "how hard the strike is"
DECAY = "seconds to fall 20 dB"
DRIVE = "soft clipping: more harmonics, heard on small speakers"
GLIDE = "seconds a note takes to slide to an overlapping one"


def _env(line, seconds: float) -> np.ndarray:
    return line.struck(lambda t: np.exp(-t * np.log(10) / seconds))


def _strike(line, seconds: float) -> np.ndarray:
    """The modulation of a strike, 1 and falling. At a slid note it climbs back over 3 ms: a jump of it is a jump of the wave."""
    return line.struck(lambda t: np.exp(-t / seconds))


def _click(line, since: np.ndarray, level: float) -> np.ndarray:
    """A few milliseconds of band noise at every strike: the beater. The same line gives the same click."""
    if level <= 0:
        return np.zeros(line.n)
    noise = np.random.default_rng(line.n).standard_normal(line.n)
    band = sosfilt(butter(2, (900, 3500), "band", fs=line.rate, output="sos"), noise)
    return level * band * np.exp(-since / 0.0025) * np.clip(since / 0.0005, 0, 1)


def _deep(line, v):
    since, knock = line.since_strike(), v["knock"]
    phase = line.phase(_freq(line, v, 12 * np.exp(-since / 0.028)))
    index = 0.12 + 1.4 * knock * _strike(line, 0.045)
    y = np.sin(2 * np.pi * (phase % 1.0) + index * sine(phase))
    y = y * _env(line, v["decay"]) * line.gate(0.002, 0.09)
    return drive(y, 0.5 * v["drive"], line.rate, bias=0.2, push=4.0) * line.level(), None


def _wood(line, v):
    since, knock = line.since_strike(), v["knock"]
    phase = line.phase(_freq(line, v, 24 * np.exp(-since / 0.009)))
    index = 5.0 * knock * _strike(line, 0.012)
    y = np.sin(2 * np.pi * (phase % 1.0) + index * sine(1.41 * phase))
    y = y * _env(line, v["decay"])
    y = drive(y * line.gate(0.002, 0.09), 0.7 * v["drive"], line.rate, bias=0.25, push=5.0)
    return (y + _click(line, since, 0.5 * knock) * line.release(0.09)) * line.level(), None


def _dirt(line, v):
    since, knock = line.since_strike(), v["knock"]
    phase = line.phase(_freq(line, v, 12 * np.exp(-since / 0.022)))
    index = 0.6 + 2.2 * knock * _strike(line, 0.035)
    y = np.sin(2 * np.pi * (phase % 1.0) + index * sine(phase))
    y = drive(y, v["drive"], line.rate, bias=0.2, push=9.0)
    return y * _env(line, v["decay"]) * line.gate(0.002, 0.09) * line.level(), None


def _log(name: str, voice, words: str, decay: float, driven: float, knock: float) -> None:
    _add(name, voice, words, 28, 60, 0.09, {"knock": _p(0, 1, knock, KNOCK), "decay": _p(0.3, 3, decay, DECAY),
                                            "drive": _p(0, 1, driven, DRIVE), "glide": _p(0, 0.3, 0.07, GLIDE)})


_log("log_deep", _deep, "Deep log drum, a round falling 'dooo' with a long tail in tune; overlapping notes strike again and slide; amapiano and Afro bass lines.", 1.4, 0.45, 0.6)
_log("log_wood", _wood, "Wooden log drum, a hard knock and click that drops onto the note; shorter; busy amapiano patterns where each hit must be heard.", 0.8, 0.45, 0.7)
_log("log_dirt", _dirt, "Dirty log drum, a growl that stays through the tail, heard on small speakers; club and Afro tech drops.", 1.1, 0.6, 0.55)


# ---- hand percussion, organ, stab -------------------------------------------------------------------------------------

def _sum(events, rate: int, one) -> np.ndarray:
    """Each event made by ``one(event) -> (frames,) or (frames, 2)`` and laid at its start; the same event is made once."""
    made, placed = {}, []
    for e in events:
        key = (round(e.length, 6), e.pitch, e.velocity, e.nth if one.by_nth else 0)
        if key not in made:
            x = one(e)
            made[key] = (x if x.ndim == 2 else np.stack([x, x], axis=1)).astype(np.float32)
        placed.append((int(round(e.start * rate)), made[key]))
    out = np.zeros((max((a + len(x) for a, x in placed), default=0), 2), np.float32)
    for a, x in placed:
        out[a:a + len(x)] += x
    return out


def _fade(x: np.ndarray, rate: int, seconds: float = 0.008) -> np.ndarray:
    n = min(int(seconds * rate), len(x))
    ramp = 0.5 + 0.5 * np.cos(np.pi * np.arange(1, n + 1) / n)
    x[len(x) - n:] *= ramp if x.ndim == 1 else ramp[:, None]
    return x


def _band(x: np.ndarray, low: float, high: float, rate: int, order: int = 2) -> np.ndarray:
    return sosfilt(butter(order, (low, min(high, 0.45 * rate)), "band", fs=rate, output="sos"), x)


def _beads(rng, t: np.ndarray, rate: int, decay: float, catch: float) -> np.ndarray:
    """The net of beads on the gourd: each collision a short grain of noise, as many and as loud as the swing has energy; they
    come off at the start and fall back (``catch``) a moment later."""
    thrown = np.exp(-(((t - 0.004) / 0.003) ** 2))
    energy = (1 - np.exp(-t / 0.0008)) * np.exp(-t / decay) + 1.5 * thrown + catch * np.exp(-(((t - 0.055) / 0.016) ** 2))
    struck = (rng.random(len(t)) < np.minimum(11000 * energy / rate, 1)) * energy * rng.uniform(0.3, 1.0, len(t))
    grains = lfilter([1.0], [1.0, -np.exp(-1.0 / (0.0008 * rate))], struck)
    noise = grains * rng.standard_normal(len(t))
    return _band(noise, 3500, 10000, rate) + 0.9 * _band(noise, 4800, 6400, rate)


def _level_to(x: np.ndarray, velocity: float, peak: float = 0.5) -> np.ndarray:
    return x * (peak * (velocity / 0.8) ** 1.5 / max(float(np.abs(x).max()), 1e-9))


def _shekere(rate: int, values: dict, slap: bool):
    def one(e):
        rng = np.random.default_rng((7 if slap else 11, e.nth))
        t = np.arange(int(0.45 * rate)) / rate
        if slap:
            beads = _beads(rng, t, rate, 0.6 * values["decay"], 0.15)
            gourd = (np.sin(2 * np.pi * 215 * t) * np.exp(-t / 0.035) + 0.6 * np.sin(2 * np.pi * 352 * t) * np.exp(-t / 0.022))
            skin = _band(rng.standard_normal(len(t)), 900, 2800, rate) * np.exp(-t / 0.004)
            x = beads / max(np.abs(beads).max(), 1e-9) + 1.3 * gourd * (1 - np.exp(-t / 0.0008)) + 0.8 * skin
        else:
            down = e.nth % 2 == 0                                    # the hand goes down, then up: the up stroke is the lighter
            beads = _beads(rng, t, rate, values["decay"] * (1.0 if down else 0.75), 0.22 if down else 0.1)
            body = _band(rng.standard_normal(len(t)), 700, 1200, rate) * np.exp(-t / 0.03)
            x = beads / max(np.abs(beads).max(), 1e-9) + 0.06 * body
        x = np.tanh(x / (2.5 * np.sqrt(np.mean(x[: int(0.08 * rate)] ** 2))))    # the net stops a bead: no lone spike
        return _fade(_level_to(x, e.velocity), rate)
    one.by_nth = True
    return one


def _talk(rate: int, values: dict):
    modes = ((1.0, 1.0, 0.45), (1.594, 0.8, 0.2), (2.136, 0.8, 0.16), (2.296, 0.6, 0.13), (2.653, 0.5, 0.1), (3.156, 0.35, 0.07),
             (3.5, 0.25, 0.06))

    def one(e):
        t = np.arange(int(1.2 * rate)) / rate
        f = hz(e.pitch + values["bend"] * np.exp(-t / values["settle"]))
        phase = np.concatenate(([0.0], np.cumsum((f[1:] + f[:-1]) / (2 * rate))))
        x = np.zeros(len(t))
        for k, (ratio, level, decay) in enumerate(modes):
            bright = 1.0 if k == 0 else 0.4 + 0.6 * e.velocity       # a harder stroke wakes the higher modes
            x += level * bright * sine(ratio * phase) * np.exp(-t * np.log(10) / decay)
        stick = _band(np.random.default_rng(3).standard_normal(len(t)), 1500, 4200, rate) * np.exp(-t / 0.005)
        x = x * (0.5 - 0.5 * np.cos(np.pi * np.clip(t / 0.0015, 0, 1))) + 0.6 * e.velocity * stick
        return _fade(_level_to(x, e.velocity), rate)
    one.by_nth = False
    return one


def _gate(n: int, rate: int, held: float, attack: float, release: float) -> np.ndarray:
    t = np.arange(n) / rate
    up = 0.5 - 0.5 * np.cos(np.pi * np.clip(t / attack, 0, 1))
    return up * (0.5 + 0.5 * np.cos(np.pi * np.clip((t - held) / release, 0, 1)))


def _organ(rate: int, values: dict):
    drawbars = ((1, 1.0), (2, 0.65), (3, 0.4), (4, 0.22), (6, 0.09), (8, 0.07))

    def one(e):
        n = int((e.length + 0.04) * rate)
        t = np.arange(n) / rate
        f = float(hz(e.pitch))
        sides = []
        for lean in (1.0, -1.0):                                     # the upper bars a few cents apart left and right
            y = np.zeros(n)
            for k, level in drawbars:
                tuned = k * f * (1.0 if k == 1 else 2 ** (lean * values["width"] * 6 / 1200))
                level *= 1.0 if k == 1 else (0.4 + 1.2 * values["brightness"]) / (1 + (tuned / 3000) ** 4)
                if k == 3:
                    level = level + values["knock"] * np.exp(-t / 0.06)          # the organ's percussion tab
                y += level * np.sin(2 * np.pi * tuned * t)
            sides.append(np.tanh(0.55 * y) / np.tanh(0.55 * 1.8))
        click = _band(np.random.default_rng(5).standard_normal(n), 2000, 5000, rate) * np.exp(-t / 0.002)
        mid, side = (sides[0] + sides[1]) / 2, (sides[0] - sides[1]) / 2
        side = high_pass(side, 200.0, rate, 4)             # the saturation beats the leaned bars against the others very low
        x = np.stack([mid + side, mid - side], axis=1) + 0.2 * values["knock"] * click[:, None]
        return 0.2 * x * _gate(n, rate, e.length, 0.003, 0.03)[:, None] * (e.velocity / 0.8) ** 1.5
    one.by_nth = False
    return one


def _stab(rate: int, values: dict):
    def one(e):
        n = int((e.length + 0.06) * rate)
        t = np.arange(n) / rate
        f = float(hz(e.pitch))
        top = values["brightness"] * (1500 + 5000 * e.velocity)
        cut = 420 + top * np.exp(-t / 0.07)
        spread = 2 ** (values["width"] * 14 / 1200)
        mid, left, right = np.zeros(n), np.zeros(n), np.zeros(n)
        for k in range(1, int(min(48, 16000 / f)) + 1):
            open_ = (1 / k) / np.sqrt(1 + (k * f / cut) ** 8)
            mid += open_ * np.sin(2 * np.pi * k * f * t)
            if k > 1:                                                # the lowest harmonic stays in the middle
                left += open_ * np.sin(2 * np.pi * k * f * spread * t + k)
                right += open_ * np.sin(2 * np.pi * k * f / spread * t + 2 * k)
        x = np.stack([mid + 0.6 * left, mid + 0.6 * right], axis=1)
        env = np.exp(-t * np.log(10) / values["decay"]) * _gate(n, rate, e.length, 0.002, 0.05)
        return _fade(0.18 * x * env[:, None] * (e.velocity / 0.8) ** 1.5, rate)
    one.by_nth = False
    return one


def _hand(name: str, kind: str, maker, words: str, params: dict, low: float = 0.0, high: float = 127.0, role: str = "percussion") -> None:
    register(Sound(name, kind, role, words, lambda events, rate, values: _sum(events, rate, maker(rate, values)), "own synth", low, high, params))


_DECAY = {"decay": _p(0.02, 0.2, 0.065, "seconds for the beads to settle")}
_hand("shaker.shekere", "drum", lambda rate, v: _shekere(rate, v, False),
      "Shekere, a gourd in a net of beads, down and up strokes by turns; West African and Afro house grooves.", _DECAY)
_hand("perc.shekere_slap", "drum", lambda rate, v: _shekere(rate, v, True),
      "Shekere slapped: the hollow gourd and a burst of beads; accents at the turn of a bar.", _DECAY)
for _name, _bend, _words in (("talk_open", 0.0, "one steady tone"), ("talk_up", -4.0, "squeezed upward onto the note"), ("talk_down", 4.0, "falling onto the note")):
    _hand(f"perc.{_name}", "notes", _talk, f"Talking drum, {_words}; answers to the singer, played in the song's key.",
          {"bend": _p(-7, 7, _bend, "semitones from which it starts"), "settle": _p(0.01, 0.06, 0.03, "seconds of the squeeze")}, 43, 67)
_hand("keys.organ_deep", "notes", _organ, "Deep house organ, round and held, a knock on each key; off-beat chords and organ bass lines.",
      {"brightness": _p(0, 1, 0.4, "how much of the upper drawbars"), "knock": _p(0, 1, 0.35, "the percussion tab and key click"),
       "width": _p(0, 1, 0.6, "how far left and right lean apart")}, 41, 79, "chords")
_hand("stab.deep", "notes", _stab, "Deep house chord stab, detuned saws that open and close in a moment; write the chord's notes.",
      {"brightness": _p(0, 1, 0.5, "how far it opens"), "decay": _p(0.08, 1.2, 0.3, "seconds to fall 20 dB"),
       "width": _p(0, 1, 0.6, "stereo spread above the lowest harmonic")}, 41, 76, "chords")


# ---- djembe strokes -----------------------------------------------------------------------------------------------------

_TAKES = {"bass": ("vl12_rr2", "vl12_rr3", "vl12_rr4", "vl10_rr4", "vl8_rr3"),
          "tone": ("vl6_rr2", "vl6_rr4", "vl8_rr4", "vl4_rr3", "vl10_rr1"),
          "slap": ("vl2_rr2", "vl2_rr1", "vl4_rr1", "vl4_rr4")}
_DJEMBE = {f"djembe.{stroke}": {"role": "percussion", "layers": [[["hits-swirly", f"Samples/djembe/djembe_{take}.wav"] for take in takes]]}
           for stroke, takes in _TAKES.items()}


def files_of(name: str) -> list[tuple[str, str]] | None:
    """``(pack, file)`` of a recorded sound of this module, for the credits; None when it is none."""
    return sounds_hits.files_of(_DJEMBE[name]) if name in _DJEMBE else None


def _play(events, rate: int, values: dict, *, entry: dict) -> np.ndarray:
    """The hits builder's player, from here: the credits ask the module of a sound's player for its files."""
    return sounds_hits.make(events, rate, values, entry=entry)


def _djembe(name: str, words: str) -> None:
    entry = _DJEMBE[name]
    register(Sound(name, "drum", "percussion", words, partial(_play, entry=entry), "CC0-1.0 (hits-swirly)",
                   params={"tune": _p(-7, 7, 0, "semitones"), "decay": _p(0.1, 1, 1, "share of the ring that is kept")},
                   ready=partial(sounds_hits._here, entry)))


_djembe("djembe.bass", "Djembe bass stroke, the flat hand in the middle: a deep 71 Hz boom; the one of a hand-drum figure (recorded).")
_djembe("djembe.tone", "Djembe tone, the fingers at the edge: a round middle note; the body of a hand-drum figure (recorded).")
_djembe("djembe.slap", "Djembe slap: a sharp crack for accents and answers (recorded).")
