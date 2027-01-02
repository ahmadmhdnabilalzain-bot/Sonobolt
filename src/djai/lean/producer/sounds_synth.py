"""The producer's melody and chord sounds, made by our own synthesis (DJAI-683): leads, plucks, pads, keys, stabs, mallets,
bells, plucked strings (oud, qanun, buzuq and guitar likenesses), flute, nay, mizmar and a voice-like lead. All "notes" sounds, any pitch between the semitones (quarter tones too). The
engine and why it cannot alias: ``synth_dsp``.

What each is built of follows what sound designers and makers' manuals teach (the sources: the handover page
docs/handover/20270101-producer-synth.md); the numbers here are our own. Nothing is a copy of a preset or a sample.

Every sound takes a few parameters. "bright" and "width" go 0 to 1; "movement" is vibrato, a filter's slow swing or an
index's wobble, whichever the sound's words say; "glide" above 0 makes it a one-voice lead that slides between notes.

Limits: these are models, not recordings; an oud, a ney or a piano here only says which family it is closer to. Nobody has
heard them: the words for each are made from measurement.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np
from scipy.special import jv

from . import synth_dsp as dsp
from .sound_registry import Event, Param, Sound, register
from .synth_dsp import LEVEL_T, Bank, Note, Reader, cut_row, fall, harmonics, rise

LEAD_DB, CHORD_DB, PAD_DB = -20.0, -23.0, -24.0          # K-weighted level of one note at velocity 1
PICK_DB = -22.0          # plucked sounds: their sharp starts need more room above them


def _bright(default: float = 0.5) -> Param:
    return Param(0.0, 1.0, default, "darker to brighter")


def _attack(default: float) -> Param:
    return Param(0.002, 2.0, default, "seconds")


def _release(default: float) -> Param:
    return Param(0.01, 4.0, default, "seconds")


def _movement(default: float, what: str) -> Param:
    return Param(0.0, 1.0, default, what)


def _width(default: float) -> Param:
    return Param(0.0, 1.0, default, "mono to wide")


def _glide(default: float = 0.0) -> Param:
    return Param(0.0, 0.4, default, "seconds to slide where notes overlap; above 0 one note at a time")


def _tremolo(default: float = 0.0) -> Param:
    return Param(0.0, 16.0, default, "plectrum strokes a second on held notes; 0 is one stroke")


def _strokes(events, per_second: float) -> list:
    """A held note as the plectrum plays it: stroke after stroke, down harder than up."""
    out, step = [], 1.0 / per_second
    for e in events:
        count = max(1, int(round(e.length / step))) if e.length >= 1.5 * step else 1
        for i in range(count):
            length = step if i < count - 1 else e.length - i * step
            out.append(Event(e.start + i * step, length, e.pitch, e.velocity * (0.9 if i % 2 == 0 else 0.75), e.nth * 512 + i))          # strokes pile up: each softer
    return out


def _decay(default: float, low: float = 0.08, high: float = 4.0) -> Param:
    return Param(low, high, default, "seconds to die 40 dB")


PLAYED = {"synth.pluck_wood", "synth.pluck_bright", "lead.rave"}          # their strength is a player's, not the written one flat


def _add(name: str, role: str, words: str, voice, params: dict, low: float, high: float) -> None:
    def make(events, rate, values):
        full = {k: float(values.get(k, p.default)) for k, p in params.items()}
        if name in PLAYED:
            events = dsp.played(events)
        if full.get("tremolo", 0.0) >= 1.0:
            events = _strokes(events, full["tremolo"])
        return dsp.part(events, rate, full, voice, name)

    register(Sound(name=name, kind="notes", role=role, words=words, make=make, licence="own synth", low=low, high=high, params=params))


# ---- waves: the first k harmonics, as sizes of sines ---------------------------------------------------------------------

def _n(k: int) -> np.ndarray:
    return np.arange(1.0, k + 1)


def _saw(k):
    return 1.0 / _n(k)


def _saw_oct(k):
    """A saw with half as much again of a saw an octave up."""
    a = _saw(k)
    a[1::2] *= 2.0
    return a


def _square(k):
    a = _saw(k)
    a[1::2] = 0.0
    return a


def _saw_square(k):
    return _saw(k) + 0.6 * _square(k)


def _soft(k):
    return _n(k) ** -1.6


def _touch(note: Note) -> float:
    """Harder notes are brighter: an octave of cutoff from velocity 0.3 to 1.3."""
    return 2.0 ** (note.velocity - 0.8)


def _spread(cents: float, places: tuple, pans: tuple, width: float, side: float = 0.75) -> list:
    return [(p * cents, q * width, 1.0 if p == 0 else side) for p, q in zip(places, pans)]


SEVEN = ((-1.0, -0.64, -0.22, 0.0, 0.2, 0.6, 0.96), (-1.0, 0.7, -0.4, 0.0, 0.4, -0.7, 1.0))
FIVE = ((-1.0, -0.47, 0.0, 0.45, 0.97), (-1.0, 0.55, 0.0, -0.55, 1.0))
THREE = ((-1.0, 0.0, 0.96), (-1.0, 0.0, 1.0))


def _subtractive(note: Note, wave, cut, voices, env: np.ndarray, level_db: float, *, q=0.8, poles=4, vibrato=None,
                 cut_still=None, level_env=None, vib_cents=0.0, extra: np.ndarray | None = None, held=False) -> np.ndarray:
    """Table voices through a moving low-pass. ``cut(t)`` in Hz; ``cut_still`` the same without its slow swing, for the
    level; ``env`` the loudness over the note; ``extra`` a noise layer in the same units as one voice; ``held`` as in
    ``synth_dsp.table_gain``."""
    detune = max(abs(c) for c, _, _ in voices)
    k = harmonics(note.top_hz(vib_cents, detune), note.rate)
    b = dsp.filtered(wave, k, round(note.f0, 3), q, poles)
    phases = note.rng.random(len(voices))
    y = dsp.unison(Reader(b, cut_row(cut(note.t) * _touch(note))), note.cycles(vibrato), voices, phases)
    if extra is not None:
        y += extra
    gain = dsp.table_gain(level_db, [(b, cut_row((cut_still or cut)(LEVEL_T) * _touch(note)), 1.0)], note.f0, voices, phases, level_env, held)
    y *= (env * gain * note.loud() * note.gate()).astype(np.float32)[:, None]
    return y


# ---- leads ---------------------------------------------------------------------------------------------------------------

def _supersaw(level_db: float, low_hz: float):
    def voice(note: Note, v: dict):
        cents = 6.0 + 40.0 * v["detune"]
        voices = _spread(cents, *SEVEN, v["width"])
        open_hz = low_hz * 2.0 ** (3.5 * v["bright"])
        air = dsp.noise(note, 6000, 16000) * np.float32(0.05 * v["bright"])
        vib = note.vibrato(30.0 * v["movement"], 5.6)
        return _subtractive(note, _saw_oct, lambda t: open_hz * (1.0 + 0.8 * fall(t, 0.35)), voices,
                            rise(note.t, v["attack"]), level_db, poles=2, vibrato=vib, vib_cents=30.0 * v["movement"], extra=air)
    return voice


def _rave_coef() -> np.ndarray:
    """One period of a two-modulator FM through a soft clipper, at 13 strengths of the modulation (0 to 6)."""
    p = 2 * np.pi * np.arange(dsp.N) / dsp.N
    index = np.linspace(0.0, 6.0, 13)[:, None]
    y = np.tanh(2.0 * np.sin(p + index * np.sin(3 * p) + 0.3 * index * np.sin(7 * p)))
    return 2j * np.fft.rfft(y, axis=1)[:, 1:dsp.N // 4] / dsp.N


_RAVE = _rave_coef()


@lru_cache(maxsize=160)
def _rave_bank(k: int) -> Bank:
    return dsp.bank(_RAVE[:, :k])


def _rave(note: Note, v: dict):
    voices = _spread(13.0, *THREE, v["width"], 0.7)
    vib = note.vibrato(20.0 * v["movement"], 5.8)
    k = harmonics(note.top_hz(20.0 * v["movement"], 13.0), note.rate)
    b = _rave_bank(min(k, _RAVE.shape[1]))
    base = 0.8 + 2.6 * v["bright"]

    hand = note.rng.uniform(-1.0, 1.0, 2)          # a little of each note's own: its edge and how loud

    def index(t, swing=0.0):
        return (base + 2.2 * fall(t, 0.3) + swing + 0.3 * hand[0]) * 2.0 ** (1.5 * (note.velocity - 0.8))

    swing = 1.2 * v["movement"] * np.sin(2 * np.pi * 4.2 * (note.start + note.t))
    phases = note.rng.random(len(voices))
    y = dsp.unison(Reader(b, np.clip(index(note.t, swing), 0, 6) * 2.0), note.cycles(vib), voices, phases)
    gain = dsp.table_gain(LEAD_DB, [(b, np.clip(index(LEVEL_T), 0, 6) * 2.0, 1.0)], note.f0, voices, phases) * 10 ** (0.6 * hand[1] / 20)
    y *= (rise(note.t, v["attack"]) * note.gate() * gain * note.loud()).astype(np.float32)[:, None]
    return y


# ---- plucks and stabs ----------------------------------------------------------------------------------------------------

def _pluck(level_db, wave, places, cents, q, shut_hz, open_hz, octaves, default_decay, share=0.6):
    """A filter that snaps shut and a loudness that dies: ``decay`` sets both."""
    def voice(note: Note, v: dict):
        voices = _spread(cents, *places, v["width"])
        shut = shut_hz * (1.0 + v["bright"])
        peak = open_hz * 2.0 ** (octaves * v["bright"])

        def cut(t):
            return shut + peak * fall(t, share * v["decay"])

        return _subtractive(note, wave, cut, voices, rise(note.t, v["attack"]) * fall(note.t, v["decay"]), level_db,
                            q=q, level_env=fall(LEVEL_T, default_decay))
    return voice


def _brass(note: Note, v: dict):
    voices = _spread(9.0, *THREE, v["width"], 0.75)
    peak = 1500.0 * 2.0 ** (2.2 * v["bright"])

    def cut(t):          # the "blat": the filter opens a little after the sound, then falls back
        return 250.0 + peak * rise(t, 0.045) * fall(t, 0.5, 0.45, 0.045)

    vib = note.vibrato(18.0 * v["movement"], 5.2, 0.35)
    return _subtractive(note, _saw, cut, voices, rise(note.t, v["attack"]) * fall(note.t, 0.8, 0.8), CHORD_DB, q=1.1,
                        vibrato=vib, vib_cents=18.0 * v["movement"], level_env=fall(LEVEL_T, 0.8, 0.8))


def _noise_stab(note: Note, v: dict):
    voices = _spread(18.0, *FIVE, v["width"])
    peak = 2200.0 * 2.0 ** (2.5 * v["bright"])
    hiss = dsp.noise(note, 1500, 9000) * (1.8 * v["noise"] * fall(note.t, 0.7 * v["decay"])).astype(np.float32)[:, None]
    return _subtractive(note, _saw_square, lambda t: 500.0 + peak * fall(t, 0.7 * v["decay"]), voices,
                        rise(note.t, v["attack"]) * fall(note.t, v["decay"]), CHORD_DB - 2.5, q=1.2, extra=hiss,
                        level_env=fall(LEVEL_T, 0.35))


# ---- pads ----------------------------------------------------------------------------------------------------------------

def _pad(wave, places, cents, base_hz, octaves, lfo_hz, swing_octaves, q=0.8):
    def voice(note: Note, v: dict):
        voices = _spread(cents, *places, v["width"])
        mid = base_hz * 2.0 ** (octaves * v["bright"])
        depth = swing_octaves * v["movement"]

        def cut(t):          # the swing runs on the part's clock, so the notes of a chord move together
            return mid * 2.0 ** (depth * np.sin(2 * np.pi * lfo_hz * (note.start + t) - 0.5))

        return _subtractive(note, wave, cut, voices, rise(note.t, v["attack"]), PAD_DB, q=q,
                            cut_still=lambda t: np.full(len(t), mid), held=True)
    return voice


# ---- keys ----------------------------------------------------------------------------------------------------------------

@lru_cache(maxsize=160)
def _organ_bank(k: int, bright: float) -> Bank:
    still = np.zeros(8)
    for h, a in ((1, 1.0), (2, 0.8), (3, 0.15), (4, 0.55), (6, 0.12), (8, 0.3)):
        still[h - 1] = a * (4.0 ** (bright - 0.5) if h >= 3 else 1.0)
    struck = still.copy()
    struck[2] += 0.9          # the percussive third harmonic of a tonewheel organ
    return dsp.bank(np.stack([still, struck])[:, :k])


def _organ(note: Note, v: dict):
    voices = [(-3.5, -0.8 * v["width"], 0.7), (3.5, 0.8 * v["width"], 0.7)]
    vib = note.vibrato(14.0 * v["movement"], 6.7, 0.0)
    b = _organ_bank(harmonics(note.top_hz(14.0 * v["movement"], 3.5), note.rate), round(v["bright"], 3))
    phases = np.array([0.0, 0.03])
    y = dsp.unison(Reader(b, fall(note.t, 0.18)), note.cycles(vib), voices, phases)
    y += dsp.noise(note, 2000, 6000) * (0.25 * fall(note.t, 0.015)).astype(np.float32)[:, None]          # key click
    gain = dsp.table_gain(CHORD_DB, [(b, fall(LEVEL_T, 0.18), 1.0)], note.f0, voices, phases)
    y *= (rise(note.t, v["attack"]) * note.gate() * gain * note.loud()).astype(np.float32)[:, None]
    return y


PIANO_T = np.array([0.0, 0.015, 0.05, 0.12, 0.25, 0.45, 0.75, 1.2, 1.9, 3.0, 4.5])


@lru_cache(maxsize=160)
def _piano_bank(k: int, f0: float, bright: float) -> Bank:
    n = _n(k)
    struck = n ** -(1.35 - 0.6 * bright) * (0.15 + np.abs(np.sin(np.pi * n * 0.118)))
    struck *= 1.0 + 2.0 * bright * np.exp(-np.log2(n * f0 / 2800.0) ** 2)          # the hard, glassy top of a dance piano
    tau = 1.3 * (261.6 / f0) ** 0.35 / (1.0 + 0.25 * (n - 1))
    return dsp.bank(struck * np.exp(-PIANO_T[:, None] / tau[None, :]))


def _piano_row(t):
    return np.interp(t, PIANO_T, np.arange(len(PIANO_T)))


def _piano(note: Note, v: dict):
    voices = [(-0.9, -0.6 * v["width"], 0.75), (0.9, 0.6 * v["width"], 0.75)]
    k = min(harmonics(note.top_hz(0.0, 0.9), note.rate), 60)
    b = _piano_bank(k, round(note.f0, 3), round(min(1.0, v["bright"] * _touch(note)) * 20) / 20)
    phases = np.array([0.0, 0.02])
    y = dsp.unison(Reader(b, _piano_row(note.t)), note.cycles(), voices, phases)
    y += dsp.noise(note, 1000, 5000) * (0.3 * fall(note.t, 0.02)).astype(np.float32)[:, None]          # the hammer
    gain = dsp.table_gain(CHORD_DB, [(b, _piano_row(LEVEL_T), 1.0)], note.f0, voices, phases)
    y *= (rise(note.t, 0.002) * note.gate() * fall(note.t, 2.0, after=4.5) * gain * note.loud()).astype(np.float32)[:, None]
    return y


def _fm_coef(ratio: int, strengths: np.ndarray, most: int) -> np.ndarray:
    p = 2 * np.pi * np.arange(dsp.N) / dsp.N
    y = np.sin(p + strengths[:, None] * np.sin(ratio * p))
    return 2j * np.fft.rfft(y, axis=1)[:, 1:most + 1] / dsp.N


_EP = _fm_coef(1, np.linspace(0.0, 3.0, 13), 24)


@lru_cache(maxsize=160)
def _ep_bank(k: int) -> Bank:
    return dsp.bank(_EP[:, :k])


def _epiano(note: Note, v: dict):
    voices = [(-3.0, -0.6 * v["width"], 0.7), (3.0, 0.6 * v["width"], 0.7)]
    k = harmonics(note.top_hz(0.0, 3.0), note.rate)
    b = _ep_bank(min(k, _EP.shape[1]))
    hard = (0.5 + 2.6 * v["bright"]) * note.velocity ** 1.5

    def row(t):
        return np.clip(0.35 + hard * fall(t, 1.4), 0, 3) * 4.0

    phases = np.array([0.0, 0.02])
    cycles = note.cycles()
    y = dsp.unison(Reader(b, row(note.t)), cycles, voices, phases)
    if 14.0 * note.f0 < dsp.TOP_HZ:          # the tine: one high ringing partial, gone in a tenth of a second
        tine = 0.35 * v["bright"] * note.velocity * np.sin(2 * np.pi * 14.0 * cycles) * fall(note.t, 0.12)
        y += tine.astype(np.float32)[:, None]
    decay = 5.0 * (261.6 / note.f0) ** 0.3
    gain = dsp.table_gain(CHORD_DB, [(b, row(LEVEL_T), 1.0)], note.f0, voices, phases, fall(LEVEL_T, decay))
    y *= (rise(note.t, v["attack"]) * fall(note.t, decay) * note.gate() * gain * note.loud()).astype(np.float32)[:, None]
    turn = 0.45 * v["movement"] * np.sin(2 * np.pi * 4.8 * (note.start + note.t))          # the suitcase's swaying speakers
    y[:, 0] *= (1.0 - turn).astype(np.float32)
    y[:, 1] *= (1.0 + turn).astype(np.float32)
    return y


# ---- bells and mallets ---------------------------------------------------------------------------------------------------

def _partials(note: Note, ratios, amps, level_amps, level_db, width: float) -> np.ndarray:
    """A sum of sines at ``ratios`` of the note; ``amps(t)`` and ``level_amps`` are (times, partials). Partials pan left and
    right of the first one in turn."""
    ratios = np.asarray(ratios, np.float64)
    keep = np.flatnonzero(np.abs(ratios) * note.f0 < min(dsp.TOP_HZ, 0.45 * note.rate))
    y = np.zeros((note.n, 2), np.float32)
    cycles, a = note.cycles(), amps(note.t)
    for place, i in enumerate(keep):
        pan = 0.0 if abs(ratios[i] - 1.0) < 1e-9 else width * (0.7 if place % 2 else -0.7)
        left, right = dsp.pan_gains(pan)
        turns = cycles * ratios[i]
        turns -= np.floor(turns)          # then single precision is exact enough, and several times as fast
        wave = np.sin(np.float32(2 * np.pi) * turns.astype(np.float32))
        wave *= a[:, i].astype(np.float32, copy=False)
        y[:, 0] += np.float32(left) * wave
        y[:, 1] += np.float32(right) * wave
    gain = dsp.partial_gain(level_db, np.abs(ratios[keep]) * note.f0, level_amps[:, keep])
    y *= np.float32(gain * note.loud())
    return y


BELL_N = np.arange(-4, 6)          # carrier : modulator = 1 : 3.5, sidebands at 1 + 3.5 n
_BELL_KNOTS = np.concatenate([[0.0], np.geomspace(0.01, 12.0, 60)])


def _bell(note: Note, v: dict):
    index = 0.25 + (0.8 + 2.4 * v["bright"]) * note.velocity * np.exp(-_BELL_KNOTS / (0.18 * v["decay"]))
    table = jv(BELL_N[None, :], index[:, None]).astype(np.float32)

    def amps(t, decay=v["decay"]):          # all partials between two knots at once
        place = np.interp(t, _BELL_KNOTS, np.arange(len(_BELL_KNOTS)))
        j = np.minimum(place.astype(np.int64), len(_BELL_KNOTS) - 2)
        a = table.take(j + 1, axis=0) - table.take(j, axis=0)
        a *= (place - j).astype(np.float32)[:, None]
        a += table.take(j, axis=0)
        a *= fall(t, decay).astype(np.float32)[:, None]
        return a

    def struck(t):
        a = amps(t)
        a *= (rise(t, v["attack"]) * note.gate()).astype(np.float32)[:, None]
        return a

    return _partials(note, 1.0 + 3.5 * BELL_N, struck, amps(LEVEL_T, 2.5), LEAD_DB, v["width"])


def _mallet(ratios, sizes, lasts, tick: float, default_decay: float):
    """Struck bars and tines: a few partials, each dying in its own share of ``decay``, and the knock of the mallet."""
    ratios, sizes, lasts = map(np.array, (ratios, sizes, lasts))

    def voice(note: Note, v: dict):
        track = (261.6 / note.f0) ** 0.35          # high bars die sooner
        upper = np.where(ratios > 1, 4.0 ** (v["bright"] - 0.5), 1.0)

        def amps(t, decay=v["decay"]):
            return sizes * upper * np.stack([fall(t, decay * track * s) for s in lasts], axis=1)

        def struck(t):
            return amps(t) * (rise(t, v["attack"]) * note.gate())[:, None]

        y = _partials(note, ratios, struck, amps(LEVEL_T, default_decay), LEAD_DB, v["width"])
        knock = dsp.noise(note, 900, 5000) * (tick * fall(note.t, 0.012) * rise(note.t, 0.0015) * note.gate()).astype(np.float32)[:, None]
        first = dsp.partial_gain(LEAD_DB, ratios * note.f0, amps(LEVEL_T, default_decay))
        y += knock * np.float32(first * note.loud())
        return y
    return voice


# ---- plucked strings -----------------------------------------------------------------------------------------------------

STRING_T = np.array([0.0, 0.008, 0.025, 0.06, 0.12, 0.22, 0.38, 0.6, 0.9, 1.4, 2.1, 3.1, 4.5])


@lru_cache(maxsize=128)
def _string_bank(k: int, f0: float, pick: float, slope: float, damp_hz: float, body: tuple, decay: float) -> Bank:
    """A plucked string as its harmonics over time: plucked at ``pick`` of its length (which takes out every harmonic with a
    node there), the high ones dying first, and the body of the instrument lifting its own frequencies."""
    n = _n(k)
    f = n * f0
    sizes = (0.05 + np.abs(np.sin(np.pi * n * pick))) * n ** -slope
    for centre, wide, lift in body:
        sizes *= 1.0 + lift / (1.0 + ((f - centre) / wide) ** 2)
    tau = decay / 4.6 * (220.0 / f0) ** 0.3 / (1.0 + (f / damp_hz) ** 2)
    return dsp.bank(sizes * np.exp(-STRING_T[:, None] / tau[None, :]))


def _string_row(t):
    return np.interp(t, STRING_T, np.arange(len(STRING_T)))


STRUCK_OCT = 2.0          # octaves the top of a struck string moves for one whole step of velocity
STRUCK_SLOPE = 0.4        # and how much less steeply its harmonics fall off


def _string(strings: tuple, pick, slope, damp_hz, body, click: float, default_decay: float):
    def voice(note: Note, v: dict):
        voices = [(cents, pan * v["width"], gain) for cents, pan, gain in strings]
        detune = max(abs(c) for c, _, _ in voices)
        k = min(harmonics(note.top_hz(0.0, detune), note.rate), 160)
        hand = note.rng.uniform(-1.0, 1.0, 3)          # no two strokes alike: how loud, how sharp, where on the string
        damp = damp_hz * 2.0 ** (2.0 * (v["bright"] - 0.5) + STRUCK_OCT * (note.velocity - 0.8) + 0.25 * hand[1])
        damp = float(round(damp / 50.0) * 50.0)          # steps of 50 Hz: a humanised line reuses its tables
        where = round(pick + 0.02 * float(hand[2]), 2)
        steep = round(slope - STRUCK_SLOPE * (note.velocity - 0.8), 2)          # a hard stroke lifts the high harmonics
        b = _string_bank(k, round(note.f0, 3), where, steep, damp, body, round(v["decay"], 3))
        phases = note.rng.random() + np.linspace(0.0, 0.015, len(voices))          # a chord's notes do not start in step
        y = dsp.unison(Reader(b, _string_row(note.t)), note.cycles(), voices, phases)
        tail = fall(note.t, 2.0, after=4.5)
        snap = click * (note.velocity / 0.8) ** 2          # the plectrum, harder on a hard stroke
        y += dsp.noise(note, 1500, 7000) * (snap * fall(note.t, 0.014)).astype(np.float32)[:, None]
        level = _string_bank(k, round(note.f0, 3), where, steep, damp, body, default_decay)
        gain = dsp.table_gain(PICK_DB, [(level, _string_row(LEVEL_T), 1.0)], note.f0, voices, phases) * 10 ** (0.7 * hand[0] / 20)
        y *= (rise(note.t, v["attack"]) * note.gate() * tail * gain * note.loud()).astype(np.float32)[:, None]
        return y
    return voice


# ---- breath and voice ----------------------------------------------------------------------------------------------------

def _wind(partials: tuple, breath_tone: float, hiss: float, vib_hz: float, vib_cents: float):
    """Harmonics of a blown pipe, breath that rings at the note's own pitch (turbulence) and a little plain hiss. The vibrato
    is the player's breath: mostly a pulse of loudness and brightness, little of pitch."""
    def voice(note: Note, v: dict):
        sizes = np.array(partials) * np.where(np.arange(len(partials)) > 0, 4.0 ** (v["bright"] - 0.5), 1.0)
        vib = note.vibrato(vib_cents * v["movement"], vib_hz, 0.22)
        k = harmonics(note.top_hz(vib_cents * v["movement"]), note.rate)
        upper = np.arange(len(sizes)) > 0
        b = dsp.bank(np.stack([sizes * np.where(upper, 0.6, 1.0), sizes, sizes * np.where(upper, 1.5, 1.0)])[:, :k])
        voices, phases = [(0.0, 0.0, 1.0)], np.zeros(1)
        pulse = 0.0 if vib is None else vib / vib_cents          # -movement to movement
        y = dsp.unison(Reader(b, 1.0 + pulse), note.cycles(vib), voices, phases)
        f = note.f0
        tube = dsp.noise(note, 0.94 * f, 1.06 * f, 1) + 0.6 * dsp.noise(note, 1.9 * f, 2.1 * f, 1)
        air = dsp.noise(note, 2500, 9000)
        chiff = dsp.noise(note, 2.0 * f, min(6.0 * f, 12000.0), 1) * (0.3 * fall(note.t - v["attack"] * 0.4, 0.07)).astype(np.float32)[:, None]
        breath = v["breath"]
        y += np.float32(breath) * (np.float32(breath_tone) * tube + np.float32(hiss) * air + np.float32(0.25) * chiff)
        gain = dsp.table_gain(LEAD_DB, [(b, 1.0, 1.0)], f, voices, phases)
        swell = 1.0 + 0.2 * pulse
        y *= (rise(note.t, v["attack"]) * swell * note.gate() * gain * note.loud()).astype(np.float32)[:, None]
        return y
    return voice


@lru_cache(maxsize=160)
def _reed_bank(k: int, f0: float, bright: float) -> Bank:
    """A double reed: a narrow pulse (the two blades snapping shut) through the two fixed resonances of a short wide bore."""
    n = _n(k)
    f = n * f0
    sizes = (0.08 + np.abs(np.sin(np.pi * n * 0.17))) * n ** -(0.95 - 0.6 * bright)
    sizes *= 0.15 + 1.0 / np.sqrt(1 + ((f - 1300.0) / 350.0) ** 2) + 0.8 / np.sqrt(1 + ((f - 2900.0) / 600.0) ** 2)
    return dsp.bank(sizes / (1 + (f / 9000.0) ** 4))


def _reed(note: Note, v: dict):
    voices = [(0.0, 0.0, 0.95), (1.5, 0.9 * v["width"], 0.2)]
    vib = note.vibrato(35.0 * v["movement"], 5.8, 0.15)
    k = harmonics(note.top_hz(35.0 * v["movement"], 4.0), note.rate)
    b = _reed_bank(k, round(note.f0, 3), round(v["bright"], 3))
    phases = np.array([0.0, 0.04])
    y = dsp.unison(Reader(b), note.cycles(vib), voices, phases)
    y += dsp.noise(note, 1800, 7000) * np.float32(0.015 * v["breath"])
    gain = dsp.table_gain(LEAD_DB, [(b, 0.0, 1.0)], note.f0, voices, phases)
    y *= (rise(note.t, v["attack"]) * note.gate() * gain * note.loud()).astype(np.float32)[:, None]
    return y


VOWELS = ((300, 870, 2240), (450, 800, 2830), (730, 1090, 2440), (530, 1840, 2480), (280, 2290, 3010))          # oo oh ah eh ee


@lru_cache(maxsize=160)
def _vowel_bank(k: int, f0: float, bright: float) -> Bank:
    f = _n(k) * f0
    rows = []
    for formants in VOWELS:
        h = 0.015 + sum(g / np.sqrt(1.0 + ((f - c) / w) ** 2) for c, g, w in zip(formants, (1.0, 0.7, 0.4), (80.0, 100.0, 160.0)))
        rows.append(h * _n(k) ** -(1.1 - bright))
    return dsp.bank(np.array(rows))


def _vocal(note: Note, v: dict):
    voices = _spread(9.0, *THREE, v["width"], 0.6)
    vib = note.vibrato(35.0 * v["movement"], 5.4, 0.18)
    k = harmonics(note.top_hz(35.0 * v["movement"], 9.0), note.rate)
    b = _vowel_bank(k, round(note.f0, 3), round(v["bright"], 3))

    def still(t):          # every note opens from "oo" towards its vowel
        return np.clip(4.0 * v["vowel"] - 1.5 * (1.0 - rise(t, 0.12)), 0.0, 4.0)

    row = np.clip(still(note.t) + 0.9 * v["movement"] * np.sin(2 * np.pi * 2.3 * (note.start + note.t)), 0.0, 4.0)
    phases = note.rng.random(len(voices)) * 0.15
    y = dsp.unison(Reader(b, row), note.cycles(vib), voices, phases)
    gain = dsp.table_gain(LEAD_DB, [(b, still(LEVEL_T), 1.0)], note.f0, voices, phases)
    y *= (rise(note.t, v["attack"]) * note.gate() * gain * note.loud()).astype(np.float32)[:, None]
    return y


# ---- the sounds ------------------------------------------------------------------------------------------------------------
# Each line ends in what was measured on one C4 (or the nearest note of its range), held 1 s (pads 3 s), at the usual values:
# attack = the time to half its level; spectrum = the centroid of the magnitudes of the first half second; mono, narrow,
# wide = side under -30, under -12, or above that, against mid; gone = 20 dB under its loudest. test_..._words_... holds it.

_SAW_PARAMS = {"bright": _bright(0.55), "attack": _attack(0.005), "release": _release(0.14), "detune": Param(0.0, 1.0, 0.45, "thin to thick"),
               "width": _width(0.8), "movement": _movement(0.2, "vibrato"), "glide": _glide()}

_add("lead.supersaw", "lead", "older sound, for a machine without Surge XT. the big trance and festival hook: a wide supersaw lead; attack 5 ms, spectrum about 3.6 kHz, wide, holds", _supersaw(LEAD_DB, 1500.0),
     _SAW_PARAMS, 48, 96)
_add("chords.supersaw", "chords", "older sound, for a machine without Surge XT. the drop's wall of chords: stacked supersaws; attack 8 ms, spectrum about 3.2 kHz, wide, holds", _supersaw(CHORD_DB, 1100.0),
     {**_SAW_PARAMS, "attack": _attack(0.01), "release": _release(0.3), "width": _width(1.0), "movement": _movement(0.0, "vibrato")}, 40, 88)
_add("lead.rave", "lead", "metallic future-rave lead, FM and soft clipping, hard and nasal, slides where notes overlap; attack 5 ms, spectrum about 3.1 kHz, wide, holds", _rave,
     {"bright": _bright(), "attack": _attack(0.004), "release": _release(0.1), "width": _width(0.5),
      "movement": _movement(0.3, "wobble of the metal and vibrato"), "glide": _glide(0.05)}, 41, 84)
_add("pluck.festival", "lead", "older sound, for a machine without Surge XT. short festival pluck for hooks and arps; attack 2 ms, spectrum about 1.2 kHz, wide, gone in 0.27 s",
     _pluck(PICK_DB - 0.8, _saw_oct, FIVE, 15.0, 1.6, 500.0, 3500.0, 2.5, 0.5, 0.85),
     {"bright": _bright(), "attack": _attack(0.002), "release": _release(0.12), "decay": _decay(0.5), "width": _width(0.7)}, 48, 96)
_add("pluck.deep", "chords", "older sound, for a machine without Surge XT. soft round deep-house pluck for chords and gentle riffs; attack 3 ms, spectrum about 460 Hz, narrow, gone in 0.21 s",
     _pluck(CHORD_DB, _saw_square, THREE, 7.0, 2.2, 220.0, 1100.0, 2.2, 0.6),
     {"bright": _bright(), "attack": _attack(0.004), "release": _release(0.18), "decay": _decay(0.6), "width": _width(0.4)}, 40, 88)
_add("lead.pluck", "lead", "older sound, for a machine without Surge XT. plain clean pluck for tunes, riffs and plucked chords; attack 2 ms, spectrum about 690 Hz, narrow, gone in 0.21 s",
     _pluck(PICK_DB - 1.0, _saw_square, THREE, 11.0, 1.3, 400.0, 2400.0, 2.4, 0.45, 0.8),
     {"bright": _bright(), "attack": _attack(0.002), "release": _release(0.12), "decay": _decay(0.45), "width": _width(0.5)}, 40, 96)
_add("stab.saw", "chords", "plain short saw chord stab; attack 3 ms, spectrum about 1.1 kHz, wide, gone in 0.17 s",
     _pluck(CHORD_DB - 1.5, _saw, FIVE, 16.0, 1.0, 900.0, 3000.0, 2.0, 0.35, 1.0),
     {"bright": _bright(), "attack": _attack(0.003), "release": _release(0.1), "decay": _decay(0.35), "width": _width(0.8)}, 40, 88)
_add("stab.brass", "chords", "brass-like stab that opens and closes; attack 9 ms, spectrum about 1.1 kHz, wide, holds", _brass,
     {"bright": _bright(), "attack": _attack(0.015), "release": _release(0.1), "width": _width(0.5),
      "movement": _movement(0.2, "vibrato on long notes")}, 40, 84)
_add("stab.noise", "chords", "a chord hit with a burst of air; attack 2 ms, spectrum about 1.4 kHz, wide, gone in 0.22 s", _noise_stab,
     {"bright": _bright(), "attack": _attack(0.002), "release": _release(0.1), "decay": _decay(0.35), "width": _width(0.8),
      "noise": Param(0.0, 1.0, 0.5, "how much air in the hit")}, 40, 84)

_add("pad.warm", "chords", "warm slow pad under verses; attack 390 ms, spectrum about 630 Hz, wide, holds", _pad(_saw_square, FIVE, 14.0, 450.0, 3.0, 0.13, 0.7),
     {"bright": _bright(0.45), "attack": _attack(0.6), "release": _release(1.2), "movement": _movement(0.4, "slow filter swing"),
      "width": _width(0.7)}, 36, 84)
_add("pad.moving", "chords", "bright restless pad, its filter swinging; attack 100 ms, spectrum about 1.8 kHz, wide, holds", _pad(_saw_oct, SEVEN, 22.0, 1100.0, 3.0, 0.45, 1.3, 1.4),
     {"bright": _bright(0.55), "attack": _attack(0.15), "release": _release(0.7), "movement": _movement(0.7, "filter swing"),
      "width": _width(1.0)}, 45, 88)
_add("pad.dark", "texture", "dark low bed under a break; attack 1400 ms, spectrum about 300 Hz, wide, holds", _pad(_soft, FIVE, 10.0, 160.0, 2.8, 0.07, 0.8),
     {"bright": _bright(0.4), "attack": _attack(1.0), "release": _release(2.0), "movement": _movement(0.4, "slow filter swing"),
      "width": _width(0.6)}, 31, 72)

_add("keys.organ", "chords", "house organ with a knock, for off-beat chords and organ bass; attack 3 ms, spectrum about 870 Hz, narrow, holds", _organ,
     {"bright": _bright(), "attack": _attack(0.004), "release": _release(0.06), "movement": _movement(0.0, "rotary vibrato"),
      "width": _width(0.4)}, 36, 84)
_add("keys.piano", "chords", "hard bright house piano (made, not sampled); attack 4 ms, spectrum about 2.1 kHz, narrow, dies slowly while held", _piano,
     {"bright": _bright(), "release": _release(0.12), "width": _width(0.5)}, 40, 96)
_add("keys.epiano", "chords", "mellow FM electric piano with a tine, harder notes bite; attack 3 ms, spectrum about 400 Hz, wide, dies slowly while held", _epiano,
     {"bright": _bright(), "attack": _attack(0.003), "release": _release(0.18), "movement": _movement(0.3, "left-right sway"),
      "width": _width(0.5)}, 36, 96)
_add("bell.fm", "lead", "FM bell that rings on after the key; attack 2 ms, spectrum about 970 Hz, narrow, 40 dB down in 2.5 s", _bell,
     {"bright": _bright(), "attack": _attack(0.002), "release": _release(1.2), "decay": _decay(2.5, 0.3, 8.0), "width": _width(0.5)}, 60, 100)
_add("mallet.made_marimba", "lead", "marimba-like wooden mallet, round and dry; attack 3 ms, spectrum about 390 Hz, narrow, gone in 0.43 s",
     _mallet((1.0, 3.99, 9.9), (1.0, 0.8, 0.25), (1.0, 0.45, 0.12), 0.06, 0.9),
     {"bright": _bright(), "attack": _attack(0.002), "release": _release(0.25), "decay": _decay(0.9), "width": _width(0.3)}, 45, 96)
_add("mallet.made_kalimba", "lead", "kalimba-like thumb piano, a clear tone with a small ping; attack 3 ms, spectrum about 310 Hz, narrow, gone in 0.69 s",
     _mallet((1.0, 2.0, 6.27, 17.55), (1.0, 0.12, 0.5, 0.15), (1.0, 0.5, 0.2, 0.08), 0.12, 1.4),
     {"bright": _bright(), "attack": _attack(0.002), "release": _release(0.3), "decay": _decay(1.4), "width": _width(0.3)}, 55, 96)

_STRING_PARAMS = {"bright": _bright(), "attack": _attack(0.002), "release": _release(0.1), "width": _width(0.4)}
def _slid(glide: float) -> dict:
    return {**_STRING_PARAMS, "glide": _glide(glide), "tremolo": _tremolo()}

_add("synth.pluck_wood", "lead", "synthesizer pluck, woody double strings with a hard pick attack, fretless slides where notes overlap, tremolo; in the direction of an oud, not one and not judged by ear; attack 3 ms, spectrum about 670 Hz, narrow, gone in 0.74 s; soft up high (about 1 % of its power over 2.5 kHz), not a drop's lead on its own",
     _string(((-1.0, -0.4, 0.9), (1.0, 0.6, 0.4)), 0.18, 1.0, 1500.0, ((110.0, 40.0, 1.0), (220.0, 60.0, 0.9), (480.0, 180.0, 0.8)), 0.25, 1.8),
     {**_slid(0.05), "decay": _decay(1.8, 0.2, 6.0)}, 38, 81)
_add("synth.pluck_bright", "lead", "synthesizer pluck, bright ringing triple strings, fast tremolo with tremolo 10 to 14; in the direction of a qanun and not judged by ear (zither.qanun is the recording); attack 4 ms, spectrum about 1.6 kHz, narrow, gone in 0.87 s",
     _string(((-0.5, -1.0, 0.35), (0.0, 0.0, 0.9), (0.5, 1.0, 0.35)), 0.09, 0.6, 2600.0, ((550.0, 200.0, 0.5), (1500.0, 600.0, 0.8), (3000.0, 900.0, 0.7)),
             0.3, 2.6),
     {**_STRING_PARAMS, "tremolo": _tremolo(), "decay": _decay(2.6, 0.2, 6.0)}, 50, 96)
_add("string.guitar", "lead", "plucked nylon-guitar-like string for riffs; attack 4 ms, spectrum about 560 Hz, narrow, gone in 0.84 s",
     _string(((-0.8, -0.5, 0.9), (0.8, 1.0, 0.4)), 0.2, 1.0, 1700.0, ((105.0, 40.0, 1.2), (215.0, 70.0, 0.8), (420.0, 150.0, 0.6)), 0.12, 2.0),
     {**_STRING_PARAMS, "decay": _decay(2.0, 0.2, 6.0)}, 40, 88)

_add("synth.pluck_metal", "lead", "synthesizer pluck, bright metal double strings with a hard pick attack, slides and tremolo; in the direction of a buzuq and not judged by ear, and an audio tagger hears keys in it more than strings; attack 4 ms, spectrum about 1.5 kHz, narrow, gone in 0.88 s",
     _string(((-1.0, -0.4, 0.9), (1.0, 0.7, 0.4)), 0.14, 0.7, 3200.0, ((200.0, 60.0, 0.8), (850.0, 300.0, 0.7), (2200.0, 700.0, 0.6)), 0.3, 2.2),
     {**_slid(0.04), "decay": _decay(2.2, 0.2, 6.0)}, 45, 91)
_add("synth.reed_loud", "lead", "synthesizer reed, loud nasal double reed, slides where notes overlap; in the direction of a mizmar and not judged by ear (reed.chanter is a recorded reed pipe); attack 12 ms, spectrum about 3 kHz, narrow, holds", _reed,
     {"bright": _bright(), "attack": _attack(0.02), "release": _release(0.08), "movement": _movement(0.5, "vibrato"),
      "breath": Param(0.0, 1.0, 0.25, "clean to rough with air"), "width": _width(0.3), "glide": _glide(0.04)}, 55, 91)

_add("lead.flute", "lead", "soft flute-like synth lead with breath; it does not pass for a real flute (use wind.flute for that); attack 16 ms, spectrum about 860 Hz, mono, holds", _wind((1.0, 0.15, 0.12, 0.07, 0.05, 0.03, 0.022, 0.016, 0.012, 0.008, 0.006), 0.08, 0.006, 5.2, 10.0),
     {"bright": _bright(), "attack": _attack(0.025), "release": _release(0.12), "movement": _movement(0.5, "vibrato"),
      "breath": Param(0.0, 1.0, 0.4, "pure tone to airy"), "glide": _glide()}, 60, 96)
_add("synth.pipe_airy", "lead", "synthesizer pipe, airy and breathy, slides where notes overlap, for maqam lines; in the direction of a nay and not judged by ear; attack 23 ms, spectrum about 1.5 kHz, mono, holds",
     _wind((1.0, 0.6, 0.45, 0.25, 0.15, 0.09, 0.06, 0.04), 0.2, 0.025, 4.6, 25.0),
     {"bright": _bright(), "attack": _attack(0.035), "release": _release(0.15), "movement": _movement(0.6, "vibrato"),
      "breath": Param(0.0, 1.0, 0.6, "pure tone to airy"), "glide": _glide(0.06)}, 55, 91)
_add("lead.vocal", "lead", "voice-like formant lead, oo to ee, not a singer, slides where notes overlap; attack 11 ms, spectrum about 3.2 kHz, narrow, holds", _vocal,
     {"bright": _bright(), "attack": _attack(0.02), "release": _release(0.12), "movement": _movement(0.4, "vibrato and vowel wobble"),
      "vowel": Param(0.0, 1.0, 0.5, "oo, oh, ah (middle), eh, ee"), "width": _width(0.4), "glide": _glide(0.07)}, 45, 84)
