"""Sounds for Afro house and amapiano made here (DJAI-695, DJAI-696). Numbers only stand behind them: nobody's ear has
passed one, and the owner refused the sounds of 1 January (DJAI-694), so none is called good.

**Log drums.** Phase modulation after J. Chowning, "The synthesis of complex audio spectra by means of frequency modulation"
(1973), with a pitch that falls onto the written note and is on it within 0.2 s, so that the long tail is in tune. The one-voice
lines, the slides and the drive are the bass sounds' own (``bass_dsp``, ``sounds_bass``). Three characters:

* ``bass.log_deep``: a round "dooo": slow fall of an octave, little modulation, long tail.
* ``bass.log_wood``: a wooden knock: a quick fall of two octaves, an inharmonic modulator gone in a few cycles and a short click.
* ``bass.log_dirt``: a growl: modulation that stays through the tail and a hard drive ahead of the envelope, so that small
  speakers still hear it late in the note.
"""
from __future__ import annotations

import numpy as np
from scipy.signal import butter, sosfilt

from .bass_dsp import drive, sine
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
