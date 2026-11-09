"""The BPM-gap bridge's instrumental beat and its key, made here: drums, bass and chords synthesised in any key.

Why synthesised: the owner wants a separate instrumental beat in the incoming song's key (10 Nov 2026), safe to use
commercially. A beat we make ourselves needs no licence and plays in any key, so key matching is a parameter.

Why it cannot sound random (the 5 Nov bridge did, DJAI-144): every drum voice is rendered once from a fixed seed and the
same hit is reused for every note, the pattern and the gains are fixed tables, and the chords are one 4-bar loop in one key.
Same tempo map and key in, same audio out.

Timing comes from the caller as a tempo map, ``time_of(beats) -> seconds``: every hit is placed in beats and converted
through it, so a beat that speeds up is just a map whose beats get shorter; nothing is time-stretched. Layers come back
separately because the bridge fades them at different bars.

Limits: one groove (boom-bap style kick, clap on 2 and 4, eighth hats) for every genre; plain synth timbres; the balance
in ``LAYER_DB`` is chosen, not measured. Nobody has listened yet: the owner's ear decides.
"""
from __future__ import annotations

from collections.abc import Callable

import numpy as np
from scipy.signal import butter, sosfilt

from .setplan import PITCHES, camelot_code, camelot_distance
from .sounds import _clap, _hat, _kick

KIT_SEED = 20261110       # one fixed kit: the same kick, clap and hat in every bridge
STEPS_PER_BEAT = 4        # the pattern grid is 16ths
# voice -> ((16th step in a 4-beat bar, gain), ...): fixed, no per-hit variation
DRUMS = {
    "kick": ((0, 1.0), (8, 0.9), (10, 0.7)),
    "snare": ((4, 0.8), (12, 0.8)),
    "hats": tuple((s, 0.45 if s % 4 == 0 else 0.3) for s in range(0, 16, 2)),
}
BASS_STEPS = (0, 8, 10)   # the bass follows the kick
CHORD_STEPS = (0, 8)      # keys on beats 1 and 3, held two beats
# a 4-bar loop per mode: (semitones above the tonic, triad); it restarts on the tonic every 4 bars
PROGRESSIONS = {
    "minor": ((0, "min"), (8, "maj"), (3, "maj"), (10, "maj")),     # i - VI - III - VII
    "major": ((0, "maj"), (7, "maj"), (9, "min"), (5, "maj")),      # I - V - vi - IV
}
TRIADS = {"maj": (0, 4, 7), "min": (0, 3, 7)}
CHORD_LOW_MIDI = 55       # chord tones folded into [55, 67): G3 to F#4, under the scratches' band
BASS_LOW_MIDI = 36        # bass roots folded into [36, 48): C2 to B2
CHORDS_LP_HZ = 2500.0     # keys low-passed: the scratches sit above them
LAYER_DB = {"kick": 0.0, "snare": -4.0, "hats": -10.0, "bass": -4.0, "chords": -12.0}    # chosen balance, re the kick
TimeOf = Callable[[np.ndarray], np.ndarray]


def parse_key(key: str) -> tuple[int, str]:
    """``"G major"`` -> (7, "major"): tonic pitch class and mode, as ``setplan.estimate_key`` writes them."""
    tonic, mode = key.split()
    return PITCHES.index(tonic), mode


def camelot(key: str) -> str:
    return camelot_code(*parse_key(key))


def keys_sit_together(a_key: str, b_key: str) -> bool:
    """At most one Camelot step apart (same, relative or +-1): chords in one key can play over music in the other."""
    return camelot_distance(camelot(a_key), camelot(b_key)) <= 1


def midi_hz(m: float) -> float:
    return 440.0 * 2 ** ((m - 69) / 12)


def fold(pc: int, low: int) -> int:
    """The MIDI note of pitch class ``pc`` in the octave [low, low + 12)."""
    return low + (pc - low) % 12


def chord_of_bar(bar: int, tonic: int, mode: str) -> tuple[int, tuple[int, ...]]:
    """(bass MIDI note, chord MIDI notes) of loop bar ``bar`` (0 = the tonic bar)."""
    step, triad = PROGRESSIONS[mode][bar % 4]
    root = (tonic + step) % 12
    return fold(root, BASS_LOW_MIDI), tuple(sorted(fold(root + i, CHORD_LOW_MIDI) for i in TRIADS[triad]))


def step_times(time_of: TimeOf, bar: int, bpb: int, steps) -> np.ndarray:
    """Seconds of the 16th ``steps`` of ``bar`` (steps past the bar's last beat are dropped), through the tempo map."""
    beats = np.asarray([s for s in steps if s < bpb * STEPS_PER_BEAT], float) / STEPS_PER_BEAT
    return time_of(bar * bpb + beats)


def _env(n: int, rate: int, attack_s: float, release_s: float) -> np.ndarray:
    e = np.ones(n)
    a, r = min(n, int(attack_s * rate)), min(n, int(release_s * rate))
    e[:a] = np.linspace(0.0, 1.0, a)
    if r:
        e[n - r:] *= np.linspace(1.0, 0.0, r)
    return e


def tone(freqs, dur_s: float, rate: int, partials, decay_s: float, attack_s: float) -> np.ndarray:
    """A held note (or chord): sine partials with an exponential decay and a click-free end."""
    n = max(1, int(dur_s * rate))
    t = np.arange(n) / rate
    y = sum(g * np.sin(2 * np.pi * f * k * t) for f in freqs for k, g in partials)
    return y * np.exp(-t / decay_s) * _env(n, rate, attack_s, 0.01)


def _add(x: np.ndarray, y: np.ndarray, at_s: float, rate: int, gain: float = 1.0) -> None:
    at = int(round(at_s * rate))
    if 0 <= at < len(x):
        m = min(len(y), len(x) - at)
        x[at:at + m] += gain * y[:m]


def kit(rate: int) -> dict[str, np.ndarray]:
    """The three drum voices, peak 1, mono: rendered once from ``KIT_SEED``."""
    rng = np.random.default_rng(KIT_SEED)
    voices = {"kick": _kick(rate, 140.0, 48.0, 0.035, 0.45, rng=rng),
              "snare": _clap(rate, rng),
              "hats": _hat(rate, rng, 0.08, 0.02)}
    return {k: v / np.abs(v).max() for k, v in voices.items()}


def render_beat(time_of: TimeOf, bars: int, bpb: int, key: str, n_frames: int, rate: int, chord_from_bar: int = 0) -> dict:
    """Mono layers ``kick``, ``snare``, ``hats``, ``bass``, ``chords`` (each ``n_frames``) over ``bars`` bars of the map.

    ``chord_from_bar``: the bar the chord loop counts from, so the bridge's bar 1 (and every 4th bar after it) is the tonic.
    """
    tonic, mode = parse_key(key)
    voices = kit(rate)
    layers = {name: np.zeros(n_frames) for name in LAYER_DB}
    for bar in range(bars):
        for name, hits in DRUMS.items():
            for (_, gain), at in zip(hits, step_times(time_of, bar, bpb, [s for s, _ in hits])):
                _add(layers[name], voices[name], at, rate, gain)
        bass, chord = chord_of_bar(bar - chord_from_bar, tonic, mode)
        end = float(time_of(np.array([(bar + 1) * bpb]))[0])
        _notes(layers["bass"], step_times(time_of, bar, bpb, BASS_STEPS), end, [midi_hz(bass)], rate,
               ((1, 1.0), (2, 0.25)), decay_s=1.2)
        _notes(layers["chords"], step_times(time_of, bar, bpb, CHORD_STEPS), end, [midi_hz(m) for m in chord], rate,
               ((1, 1.0), (2, 0.35), (3, 0.12)), decay_s=0.9)
    layers["bass"] = np.tanh(1.5 * layers["bass"]) / np.tanh(1.5)
    layers["chords"] = sosfilt(butter(2, CHORDS_LP_HZ, "low", fs=rate, output="sos"), layers["chords"])
    return {k: v * 10 ** (LAYER_DB[k] / 20) / max(np.abs(v).max(), 1e-9) for k, v in layers.items()}


def _notes(x: np.ndarray, starts: np.ndarray, bar_end_s: float, freqs, rate: int, partials, decay_s: float) -> None:
    """One note per start, held to the next start (the last to the bar's end)."""
    for start, end in zip(starts, np.append(starts[1:], bar_end_s)):
        _add(x, tone(freqs, end - start, rate, partials, decay_s, attack_s=0.005), start, rate)
