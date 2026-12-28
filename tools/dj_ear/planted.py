"""Intros with a fault planted in them, for testing an ear (DJAI-537). Code only: the audio never goes in Git.

A file is an intro (4 or 8 bars of drums, bass and chords) followed by 16 bars of the same groove with a voice. Every
file is built twice from the same seed, with the fault and without it (its twin), so the truth is known by construction
and can be measured back from the two signals (``verify``).

Limits: a synthetic groove and one reading voice (LibriSpeech, CC BY 4.0). It is far barer than a song, so a fault is
easier to hear here than in one; nothing found here says it would be found in real music, and nothing is about taste.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.signal import resample_poly

from djai.lean import SAMPLE_RATE as RATE
from djai.lean import intro_fixtures as fx

FAULTS = ("off_beat", "wrong_bar", "key_clash", "double_bass", "cut_word")
STRENGTHS = ("clear", "subtle")
OFF_BEAT_S = {"clear": 0.080, "subtle": 0.025}
LATE_BEATS = {"clear": 2, "subtle": 4}                  # the song starts half a bar, or a whole bar, late
KEY_DB = {"clear": 0.0, "subtle": -12.0}                # the clashing chord against the real one
BASS_DB = {"clear": 0.0, "subtle": -9.0}
BODY_BARS, STRETCH_BARS = 16, 4
LEAD_S = 0.010                                          # the engine puts beat 1 at 10 ms
CUT_S = 0.100                                           # the subtle cut takes the last 100 ms of speech
KICK_ATTACK_S = 0.004
END_VOICED = 0.18                                        # the last 100 ms of a phrase against its own level
PAUSE_S = 0.120                                         # silence kept after a phrase, so a whole one ends naturally
PROGRESSION = (0, 8, 3, 10)                             # minor: i VI III VII, one chord a bar


@dataclass(frozen=True)
class Spec:
    name: str
    seed: int
    fault: str | None
    strength: str | None
    bpm: int
    intro_bars: int


def specs(seed: int = 537, per_cell: int = 8, clean: int = 40, subtle_cut: int | None = None) -> list[Spec]:
    """The whole set, shuffled, under names that say nothing: ``per_cell`` files for every fault at each strength and
    ``clean`` without any. ``subtle_cut``: another number of subtle cut words, so that one file weighs less there."""
    rng = np.random.default_rng(seed)
    size = lambda f, s: subtle_cut if (f, s) == ("cut_word", "subtle") and subtle_cut else per_cell
    kinds = [(f, s) for f in FAULTS for s in STRENGTHS for _ in range(size(f, s))] + [(None, None)] * clean
    order = rng.permutation(len(kinds))
    return [Spec(f"E{n + 1:03d}", int(rng.integers(1 << 30)), *kinds[k], int(rng.integers(112, 129)),
                 int(rng.choice((4, 8)))) for n, k in enumerate(order)]


def phrases(utterances: list[tuple[np.ndarray, int]]) -> list[np.ndarray]:
    """Short whole phrases out of read speech: from the first sound to the first pause after 0.8 s, then ``PAUSE_S`` of
    silence. An utterance without such a pause within 3 s is left out."""
    out = []
    for x, rate in utterances:
        x = resample_poly(np.asarray(x, np.float64), RATE, rate)
        step = int(0.01 * RATE)
        level = np.array([np.sqrt(np.mean(x[i:i + step] ** 2)) for i in range(0, len(x) - step, step)])
        loud = level > 0.05 * np.percentile(level, 95)
        if not loud.any():
            continue
        first = int(np.argmax(loud))
        for end in range(first + 80, min(len(loud) - 15, first + 300)):
            if loud[end - 1] and not loud[end:end + 15].any():
                part = x[first * step:end * step].copy()
                edge = int(0.005 * RATE)
                part[:edge] *= np.linspace(0, 1, edge)
                if np.sqrt(np.mean(part[-int(CUT_S * RATE):] ** 2) / np.mean(part ** 2)) < END_VOICED:
                    break                                 # it trails off: cutting its end would remove nothing
                part = np.concatenate((part, np.zeros(int(PAUSE_S * RATE))))
                out.append((part / np.sqrt(np.mean(part ** 2))).astype(np.float32))
                break
    return out


def _tone(freqs, seconds: float, attack: float = 0.01, release: float = 0.03) -> np.ndarray:
    n = int(seconds * RATE)
    t = np.arange(n) / RATE
    x = sum(np.sin(2 * np.pi * f * t) for f in freqs) / len(freqs)
    return (x * np.clip(t / attack, 0, 1) * np.clip((seconds - t) / release, 0, 1)).astype(np.float32)


def _put(buf: np.ndarray, voice: np.ndarray, at_s: float, gain: float) -> None:
    i = int(round(at_s * RATE))
    j = min(len(buf), i + len(voice))
    if j > i:
        buf[i:j] += voice[:j - i] * gain


def render(spec: Spec, voice: list[np.ndarray], faulty: bool = True) -> dict:
    """``{"layers": {name: mono}, "switch_s", "bar_s", "fault_bar", "phrase"}``. ``faulty=False`` gives the twin.
    ``fault_bar`` counts from 1 at the first beat of the file; None for a clean spec."""
    rng = np.random.default_rng(spec.seed)
    fault = spec.fault if faulty else None
    beat, bar = 60.0 / spec.bpm, 240.0 / spec.bpm
    root = 55.0 * 2 ** (int(rng.integers(0, 6)) / 12)
    kick = fx._kick(RATE).copy()
    ramp = int(KICK_ATTACK_S * RATE)                      # the fixture's kick starts at full level, which clicks
    kick[:ramp] *= 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, ramp))
    clap = fx._noise_burst(rng, RATE, 600.0, 4000.0, 0.12, 0.03)
    hat = fx._noise_burst(rng, RATE, 6000.0, 10000.0, 0.05, 0.012)
    shaker = fx._noise_burst(rng, RATE, 3000.0, 8000.0, 0.04, 0.01)
    stretch_at = int(rng.integers(0, BODY_BARS - STRETCH_BARS + 1))          # body bar the added layer starts on
    said = [voice[int(i)] for i in rng.choice(len(voice), size=BODY_BARS // 2, replace=False)]
    cut_at = int(rng.integers(1, len(said) - 1))

    late = LATE_BEATS[spec.strength] * beat if fault == "wrong_bar" else 0.0
    shift = OFF_BEAT_S[spec.strength] if fault == "off_beat" else 0.0
    intro_end = LEAD_S + spec.intro_bars * bar
    switch = intro_end + late + shift
    total = int((switch + BODY_BARS * bar + 1.0) * RATE)
    layers = {k: np.zeros(total, np.float32) for k in ("drums", "bass", "chords", "voice", "extra")}

    def groove(start_s: float, n_beats: int, body: bool) -> None:
        for i in range(n_beats):
            t, k, chord = start_s + i * beat, i % 4, PROGRESSION[(i // 4) % 4]
            _put(layers["drums"], kick, t, 0.85 if k == 0 else 0.7)
            if k in (1, 3):
                _put(layers["drums"], clap, t, 0.45)
            _put(layers["drums"], hat, t + 0.5 * beat, 0.30)
            if body:
                _put(layers["drums"], shaker, t + 0.75 * beat, 0.22)
            _put(layers["bass"], _tone([root * 2 ** (chord / 12)], 0.8 * beat, 0.004), t, 0.5)
            if k == 0:
                base = root * 4 * 2 ** (chord / 12)
                notes = [base, base * 2 ** (3 / 12 if chord in (0,) else 4 / 12), base * 2 ** (7 / 12)]
                _put(layers["chords"], _tone(notes, min(bar, (n_beats - i) * beat)), t, 0.22)

    groove(LEAD_S, spec.intro_bars * 4 + (LATE_BEATS[spec.strength] if late else 0), False)
    if shift:                                            # hold the last chord over the slip, so it is a slip, not a hole
        base = root * 4 * 2 ** (PROGRESSION[(spec.intro_bars - 1) % 4] / 12)
        _put(layers["chords"], _tone([base, base * 2 ** (4 / 12), base * 2 ** (7 / 12)], shift, 0.003, 0.003),
             intro_end, 0.22)
    groove(switch, BODY_BARS * 4, True)

    phrase = None
    for n, words in enumerate(said):
        at = switch + 2 * n * bar + 0.5 * beat
        part = words[:int((2 * bar - beat) * RATE)].copy()
        if fault == "cut_word" and n == cut_at:
            speech = len(part) - int(PAUSE_S * RATE)
            if spec.strength == "subtle":
                end = speech - int(CUT_S * RATE)
            else:                                        # the loudest instant in the middle of the phrase
                lo, hi = int(0.4 * speech), int(0.7 * speech)
                power = np.convolve(part[lo:hi] ** 2, np.ones(441) / 441, "same")
                end = lo + int(np.argmax(power))
            part = part[:end].copy()
            fade = int(0.005 * RATE)
            part[-fade:] *= np.linspace(1, 0, fade)
        if n == cut_at:
            phrase = (at, len(part) / RATE)
        _put(layers["voice"], part, at, 0.11)

    at_body = switch + stretch_at * bar
    if fault == "key_clash":
        for n in range(STRETCH_BARS):
            base = root * 4 * 2 ** ((PROGRESSION[(stretch_at + n) % 4] + 1) / 12)
            notes = [base, base * 2 ** (4 / 12), base * 2 ** (7 / 12)]
            _put(layers["extra"], _tone(notes, bar), at_body + n * bar, 0.22 * 10 ** (KEY_DB[spec.strength] / 20))
    if fault == "double_bass":
        for i in range(STRETCH_BARS * 4):
            chord = PROGRESSION[(stretch_at + i // 4) % 4]
            _put(layers["extra"], _tone([root * 2 ** ((chord + 7) / 12)], 0.4 * beat, 0.004),
                 at_body + (i + 0.5) * beat, 0.5 * 10 ** (BASS_DB[spec.strength] / 20))

    switch_bar = spec.intro_bars + 1
    fault_bar = {"off_beat": switch_bar, "wrong_bar": switch_bar, "key_clash": switch_bar + stretch_at,
                 "double_bass": switch_bar + stretch_at, "cut_word": switch_bar + 2 * cut_at, None: None}[spec.fault]
    return {"layers": layers, "switch_s": switch, "bar_s": bar, "fault_bar": fault_bar, "phrase": phrase}


def mix(render_: dict) -> np.ndarray:
    return sum(render_["layers"].values()).astype(np.float32)


def song_of(render_: dict) -> np.ndarray:
    """The song alone, from its first beat: what the engine is given as the untouched source."""
    return mix(render_)[int(round(render_["switch_s"] * RATE)):]
