"""Synthetic benchmark songs for the intro work (INTROS-V2 plan 8.4, PR-0). Built in code with numpy, no recordings (DJAI-037).

``intro_case(kind, seed=0)`` returns one of five edge cases with its **exact labels** and the separate layers
(drums, bass, vocal, pad), so a test never has to estimate the truth it is checking against:

* ``house``    clean 4/4 house at 124 BPM: kick, clap, hat, bass; a noise-band "vocal" in the second section;
* ``pickup``   the same song with the "vocal" starting 1 beat (a quarter bar, clearly inside the pickup class) before bar 1;
* ``skit``     8 bars (about 15 s) of beatless pad plus noise "speech", then the groove;
* ``drift``    a live funk groove at 100 BPM: beat jitter sigma 8 ms and a 1.5 % tempo ramp;
* ``dj_intro`` 16 bars of drums + bass only, then the song.

``melody=`` (PR-3, the melody tease) adds one more layer, ``layers["melody"]``, the stand-in for the melody ("other") stem:
``stabs`` (a plucked chord on beat 1 of bars 1-5, vocal-free), ``pad`` (a constant chord everywhere), ``artefact``
(high-frequency noise bursts on beat 1 of bars 1-5), ``riff`` (stabs from bar 0), ``riff_open`` (the same riff over a bare 4-bar opening: no drums, no bass) and ``vocal_overlap`` (stabs only under
the vocal, bars 6-11). With ``melody=None`` (the default) the output is byte-identical to PR-0/PR-2.

Limits: these are engineering fixtures. A noise band is not a voice, a sine bass is not a bass guitar, and nothing here
says how real songs behave (that is the real-track runner, ``intro_bench``). Levels and the section layout are
fixed choices, not measurements.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.signal import butter, sosfilt

from . import SAMPLE_RATE

KINDS = ("house", "pickup", "skit", "drift", "dj_intro")
DRIFT_JITTER_S = 0.008          # beat jitter sigma of the drift fixture (the plan's 8 ms)
DRIFT_RAMP = 0.015              # tempo ramp of the drift fixture (the plan's 1.5 %)
MELODIES = ("stabs", "pad", "artefact", "riff", "vocal_overlap", "riff_open")
STAB_HZ = (440.0, 554.4, 659.3)  # the plucked chord of the ``stabs`` melody
_BASE = {"house": 124.0, "pickup": 124.0, "skit": 124.0, "drift": 100.0, "dj_intro": 124.0}


@dataclass
class Case:
    """One fixture. ``beats`` and ``downbeats`` are the exact hit times (s); ``truth`` holds the other labels."""
    kind: str
    rate: int
    bpm: float
    audio: np.ndarray                       # (frames, 2) float32, the mix of ``layers``
    layers: dict[str, np.ndarray]           # drums, bass, vocal, pad (each (frames, 2))
    beats: np.ndarray                       # every beat of the groove, s
    downbeats: np.ndarray                   # every bar-1 beat of the groove, s
    truth: dict = field(default_factory=dict)

    @property
    def bar_s(self) -> float:
        return 4 * 60.0 / self.bpm


# --- voices ---------------------------------------------------------------------------

def _env(n: int, rate: int, attack_s: float, decay_s: float) -> np.ndarray:
    t = np.arange(n) / rate
    return (1.0 - np.exp(-t / attack_s)) * np.exp(-t / decay_s)


def _kick(rate: int) -> np.ndarray:
    n = int(0.30 * rate)
    t = np.arange(n) / rate
    phase = 2 * np.pi * (50.0 * t + 100.0 * 0.025 * (1 - np.exp(-t / 0.025)))     # 150 Hz falling to 50 Hz
    return (np.cos(phase) * _env(n, rate, 0.0002, 0.10)).astype(np.float32)      # cosine phase: full level at the hit


def _noise_burst(rng: np.random.Generator, rate: int, lo: float, hi: float, dur: float, decay: float) -> np.ndarray:
    n = int(dur * rate)
    sos = butter(4, [lo, min(hi, 0.45 * rate)], btype="band", fs=rate, output="sos")
    return (sosfilt(sos, rng.standard_normal(n)) * _env(n, rate, 0.0003, decay)).astype(np.float32)


def _add(buf: np.ndarray, voice: np.ndarray, t: float, rate: int, gain: float, pan: float = 0.0) -> None:
    i = int(round(t * rate))
    if i >= len(buf):
        return
    j = min(len(buf), i + len(voice))
    seg = voice[:j - i] * gain
    buf[i:j, 0] += seg * (1.0 - max(pan, 0.0))
    buf[i:j, 1] += seg * (1.0 + min(pan, 0.0))


def _band_noise(rng: np.random.Generator, rate: int, n: int, lo: float, hi: float) -> np.ndarray:
    sos = butter(4, [lo, hi], btype="band", fs=rate, output="sos")
    return sosfilt(sos, rng.standard_normal(n)).astype(np.float32)


def _speech(rng: np.random.Generator, rate: int, n: int, lo: float = 300.0, hi: float = 3000.0) -> np.ndarray:
    """A noise band with a syllable-rate (4 Hz) amplitude wobble: the stand-in for a voice. Mono-centred, stereo array."""
    t = np.arange(n) / rate
    am = 0.55 + 0.45 * np.sin(2 * np.pi * 4.0 * t + rng.uniform(0, 6.28))
    x = _band_noise(rng, rate, n, lo, hi) * am.astype(np.float32)
    return np.repeat(x[:, None], 2, axis=1) * 0.5


def _pad(rng: np.random.Generator, rate: int, n: int) -> np.ndarray:
    t = np.arange(n) / rate
    x = sum(np.sin(2 * np.pi * f * t + rng.uniform(0, 6.28)) for f in (110.0, 164.8, 220.0, 329.6, 440.0)) / 5.0
    return np.repeat(x[:, None].astype(np.float32), 2, axis=1) * 0.25


# --- groove ---------------------------------------------------------------------------

def _beat_times(kind: str, bpm: float, n_beats: int, start_s: float, rng: np.random.Generator) -> np.ndarray:
    period = 60.0 / bpm
    if kind != "drift":
        return start_s + period * np.arange(n_beats)
    ramp = 1.0 - DRIFT_RAMP * np.arange(n_beats) / max(n_beats - 1, 1)       # period shrinks by 1.5 % over the song
    t = start_s + np.concatenate([[0.0], np.cumsum(period * ramp[:-1])])
    jitter = rng.normal(0.0, DRIFT_JITTER_S, n_beats)
    jitter[0] = 0.0                                   # beat 1 is the label B_groove, exact
    return t + jitter


def _groove(kind: str, rate: int, n: int, beats: np.ndarray, bpm: float, rng: np.random.Generator,
            bass_note_hz: float = 55.0) -> tuple[np.ndarray, np.ndarray]:
    """(drums, bass) stereo arrays for ``beats`` (4 beats a bar). House: four on the floor + clap on 2 and 4 + off-beat hat."""
    drums = np.zeros((n, 2), np.float32)
    bass = np.zeros((n, 2), np.float32)
    kick = _kick(rate)
    clap = _noise_burst(rng, rate, 600.0, 4000.0, 0.12, 0.03)
    hat = _noise_burst(rng, rate, 6000.0, 10000.0, 0.05, 0.012)
    funk = kind == "drift"
    for i, b in enumerate(beats):
        k = i % 4
        period = 60.0 / bpm
        if not funk or k in (0, 2):
            _add(drums, kick, b, rate, 0.85 if k == 0 else 0.7)
        if funk and k == 2:
            _add(drums, kick, b + 0.5 * period, rate, 0.55)                       # syncopated second kick
        if k in (1, 3):
            _add(drums, clap, b, rate, 0.45)
        _add(drums, hat, b + 0.5 * period, rate, 0.30, pan=0.3 if i % 2 else -0.3)
        # one bass note per beat, a sine that stops before the next beat (so seams are not inside a held note)
        dur = int(0.8 * period * rate)
        tt = np.arange(dur) / rate
        note = np.sin(2 * np.pi * bass_note_hz * (1.0 if k != 3 else 1.5) * tt) * _env(dur, rate, 0.004, 0.25)
        _add(bass, note.astype(np.float32), b, rate, 0.55)
    return drums, bass


def _stab(rate: int) -> np.ndarray:
    """A plucked chord: 3 sines (``STAB_HZ``), 1 ms attack, 90 ms decay, 0.4 s long."""
    n = int(0.4 * rate)
    t = np.arange(n) / rate
    return (sum(np.sin(2 * np.pi * f * t) for f in STAB_HZ) / 3.0 * _env(n, rate, 0.001, 0.09)).astype(np.float32)


def _melody(kind: str, rng: np.random.Generator, rate: int, n: int, groove_start: float, bar: float,
            n_bars: int) -> tuple[np.ndarray, list[int]]:
    """``(layer, bars)``: the melody-stem stand-in and the groove bars (from B_groove) that carry a hit."""
    m = np.zeros((n, 2), np.float32)
    if kind == "pad":
        return _pad(rng, rate, n), list(range(n_bars))
    bars = {"stabs": range(1, 6), "artefact": range(1, 6), "riff": range(0, 6), "riff_open": range(0, 6),
                                                      "vocal_overlap": range(6, 12)}[kind]
    hit = _stab(rate) if kind != "artefact" else _noise_burst(rng, rate, 2000.0, 16000.0, 0.4, 0.06)
    for b in bars:
        _add(m, hit, groove_start + b * bar, rate, 0.5)
    return m, list(bars)


def intro_case(kind: str, seed: int = 0, rate: int = SAMPLE_RATE, melody: str | None = None) -> Case:
    """One benchmark song of ``KINDS`` with its labels. Same ``(kind, seed, rate, melody)`` gives the same samples.
    ``melody`` (one of ``MELODIES`` or None) adds ``layers["melody"]`` and puts it in the mix."""
    if kind not in KINDS:
        raise ValueError(f"unknown kind {kind!r}; choose from {KINDS}")
    if melody is not None and melody not in MELODIES:
        raise ValueError(f"unknown melody {melody!r}; choose from {MELODIES}")
    rng = np.random.default_rng([KINDS.index(kind), seed])
    bpm = _BASE[kind]
    bar = 4 * 60.0 / bpm
    truth: dict = {"kind": kind}
    # layout in bars of groove: a (drums + bass) and b (the same plus the vocal)
    n_a, n_b = (16, 8) if kind == "dj_intro" else (10, 8) if melody == "riff_open" else (6, 6)
    lead_s = {"house": 0.0, "pickup": 60.0 / bpm, "skit": 0.0, "drift": 0.0, "dj_intro": 0.0}[kind]
    skit_bars = 8 if kind == "skit" else 0
    groove_start = lead_s + skit_bars * bar            # time of the first groove downbeat (B_groove)
    n_bars = n_a + n_b
    dur = groove_start + n_bars * bar + 1.0
    n = int(dur * rate)
    beats = _beat_times(kind, bpm, n_bars * 4, groove_start, rng)
    drums, bass = _groove(kind, rate, n, beats, bpm, rng)
    if melody == "riff_open":                        # the song opens on its riff alone: no drums, no bass for 4 bars
        cut = int((groove_start + 4 * bar) * rate)
        drums[:cut] = 0.0
        bass[:cut] = 0.0
    vocal = np.zeros((n, 2), np.float32)
    pad = np.zeros((n, 2), np.float32)

    b_start = groove_start + n_a * bar                 # the second section: where the vocal lives
    vocal_spans: list[tuple[float, float]] = []
    if kind in ("house", "drift", "pickup"):
        if kind == "pickup":
            vocal_spans.append((0.0, lead_s))          # a vocal starts 1 beat before bar 1 and runs into it
            truth["pickup_s"] = lead_s
        vocal_spans.append((b_start, groove_start + n_bars * bar))
    elif kind == "dj_intro":
        vocal_spans.append((groove_start + 16 * bar + 4 * bar, groove_start + n_bars * bar))
    if kind == "skit":
        pad[:int(groove_start * rate)] = _pad(rng, rate, int(groove_start * rate))
        sp = _speech(rng, rate, int(groove_start * rate))
        vocal[:len(sp)] = sp
        truth["skit_s"] = groove_start
        vocal_spans.append((0.0, groove_start))
        vocal_spans.append((b_start, groove_start + n_bars * bar))
    for v0, v1 in vocal_spans:
        i0, i1 = int(v0 * rate), min(n, int(v1 * rate))
        if i1 > i0 and not (kind == "skit" and v0 == 0.0):
            vocal[i0:i1] = _speech(rng, rate, i1 - i0)
    if kind == "dj_intro":
        # the song proper after the DJ intro carries a pad (chords) as well
        i0 = int((groove_start + 16 * bar) * rate)
        pad[i0:] = _pad(rng, rate, n - i0)
        truth["dj_intro_bars"] = 16
        truth["song_entry_s"] = groove_start + 16 * bar
    layers = {"drums": drums, "bass": bass, "vocal": vocal, "pad": pad}
    if melody is not None:
        layers["melody"], melody_bars = _melody(melody, np.random.default_rng([KINDS.index(kind), seed, 7]), rate, n,
                                                groove_start, bar, n_bars)
        truth["melody"] = {"kind": melody, "bars": melody_bars}
    audio = sum(layers.values()).astype(np.float32)
    peak = float(np.abs(audio).max())
    scale = 0.7 / peak if peak > 0 else 1.0           # the mix peaks at 0.7 (about -3 dBFS); layers scale with it
    audio *= scale
    layers = {k: (v * scale).astype(np.float32) for k, v in layers.items()}
    truth.update({"b_groove_s": groove_start, "groove_bars": n_bars, "section_b_start_s": b_start,
                  "vocal_spans": [(float(a), float(b)) for a, b in vocal_spans], "has_drift": kind == "drift",
                  "section_a_bars": n_a, "section_b_bars": n_b})
    return Case(kind=kind, rate=rate, bpm=bpm, audio=audio, layers=layers, beats=beats,
                downbeats=beats[::4].copy(), truth=truth)
