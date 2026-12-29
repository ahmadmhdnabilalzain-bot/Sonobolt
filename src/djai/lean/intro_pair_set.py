"""The made songs and clips of the paired listener trial (``intro_pairs``). Synthetic sound only, no recording (DJAI-037).

Two songs (chords, a lead melody, bass, kick, snare, hat and from ``ENTRY`` on a sung-like voice) are finished by the
engine (``groove_finish.finish``). Of each, the finished file, with or without one planted fault of ``intro_trap``, goes
through MP3 and back; the reference is the plan's own render (``Edit.plan``) of the same bars, brought to the level the
finisher gave the file. Both are turned down by ``HEADROOM`` so that the louder intro does not clip.

Limits: the voice is harmonics through three fixed vowel resonances and the band is sines and noise, so what a listener
makes of them says little about real recordings. The planted level jump turns the intro UP (``intro_trap`` turns it
down), so that the faulted clip is the louder one.
"""
from __future__ import annotations

import tempfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from . import audio_io, ear_audit, groove_finish, intro_trap
from .groove_types import BEATS, Edit, Groove, Song

RATE = 44100
SONG_BARS, ENTRY, LOOP_BAR, LOOP_BARS = 24, 12, 4, 4
INTRO_BARS = 2 * LOOP_BARS
CLIP_BARS = 2
HEADROOM = 0.45
# the first bar (from 1) of each two-bar clip, where the fault of that name is
FIRST_BAR = {"voice_left_in": intro_trap.VOICE_BARS[0], "level_jump": INTRO_BARS - 1, "beat_cut": INTRO_BARS,
             "second_melody": intro_trap.MELODY_BARS[0], "late_beat": 3}
VOWELS = ((730, 1090, 2440), (570, 840, 2410), (390, 1990, 2550), (300, 870, 2240))


@dataclass(frozen=True)
class Style:
    bpm: int
    key: int                                    # pitch class of the tonic, 0 = C
    chords: tuple                               # semitones over the key, one chord a bar
    tune: tuple                                 # the lead melody, a note of the chord each beat
    kicks: tuple
    seed: int


STYLES = (Style(120, 0, ((0, 4, 7), (7, 11, 2), (9, 0, 4), (5, 9, 0)), (0, 1, 2, 1), (0, 1, 2, 3), 1),
          Style(100, 9, ((0, 3, 7), (8, 0, 3), (3, 7, 10), (10, 2, 5)), (2, 0, 1, 2), (0, 2), 2))


def _hz(pitch_class: int, octave_c: float) -> float:
    return octave_c * 2 ** ((pitch_class % 12) / 12)


def _fade(n: int, seconds: float = 0.01) -> np.ndarray:
    edge = np.minimum(np.arange(n), np.arange(n)[::-1])
    return np.minimum(1.0, edge / (seconds * RATE))


def _sung(freq: float, vowel: tuple, n: int) -> np.ndarray:
    """One note: harmonics of a wavering ``freq``, the ones near a vowel's resonances louder."""
    t = np.arange(n) / RATE
    phase = 2 * np.pi * freq * t + 0.015 * freq / 5.5 * np.sin(2 * np.pi * 5.5 * t)
    out = np.zeros(n)
    for h in range(1, int(3500 / freq) + 1):
        weight = sum(1.0 / (1.0 + ((h * freq - f) / 90.0) ** 2) for f in vowel) + 0.03
        out += weight / np.sqrt(h) * np.sin(h * phase)
    return out / (np.abs(out).max() + 1e-9) * _fade(n, 0.03)


def song(style: Style) -> Song:
    """``SONG_BARS`` bars at one tempo; the voice starts at bar ``ENTRY``."""
    rng = np.random.default_rng(style.seed)
    beat = int(round(60 * RATE / style.bpm))
    bar = BEATS * beat
    t = np.arange(beat) / RATE
    attack = np.minimum(np.arange(beat) / (0.005 * RATE), 1.0)
    kick = np.sin(2 * np.pi * (50 * t + 2.0 * (1 - np.exp(-t * 40)))) * np.exp(-t * 25) * 0.4 * attack
    snare = rng.standard_normal(beat) * np.exp(-t * 30) * 0.12 * attack
    half = beat // 2
    hat = np.diff(rng.standard_normal(half + 1)) * np.exp(-t[:half] * 60) * 0.06 * attack[:half]
    drums, bass, other, voice = (np.zeros(SONG_BARS * bar) for _ in range(4))
    for b in range(SONG_BARS):
        chord = style.chords[b % len(style.chords)]
        at = slice(b * bar, (b + 1) * bar)
        long = np.arange(bar) / RATE
        other[at] += _fade(bar) * sum(0.025 * np.sin(2 * np.pi * _hz(style.key + n, 261.63) * long) for n in chord)
        bass[at] += _fade(bar) * 0.09 * np.sin(2 * np.pi * _hz(style.key + chord[0], 65.4) * long)
        for k in range(BEATS):
            here = b * bar + k * beat
            drums[here:here + beat] += kick if k in style.kicks else 0.0
            drums[here:here + beat] += snare if k in (1, 3) else 0.0
            drums[here + half:here + 2 * half] += hat
            note = _hz(style.key + chord[style.tune[k]], 523.25)
            other[here:here + beat] += _fade(beat) * np.exp(-t * 4) * 0.09 * (
                np.sin(2 * np.pi * note * t) + 0.4 * np.sin(4 * np.pi * note * t))
            if b >= ENTRY:
                sung = _hz(style.key + chord[(k + b) % 3], 220.0)
                voice[here:here + beat] += 0.16 * _sung(sung, VOWELS[(k + b) % len(VOWELS)], beat)
    stems = {"drums": drums, "bass": bass, "other": other, "vocals": voice}
    stereo = {k: np.repeat(v[:, None], 2, axis=1).astype(np.float32) for k, v in stems.items()}
    return Song(sum(stereo.values()), stereo, float(style.bpm), 0, SONG_BARS, RATE)


def groove(made: Song) -> Groove:
    """Bars ``LOOP_BAR`` on, twice: no voice in them."""
    held = [LOOP_BAR + i for _ in range(2) for i in range(LOOP_BARS)]

    def laid(x: np.ndarray) -> np.ndarray:
        return np.concatenate([x[made.at(b):made.at(b + 1)] for b in held])

    segments = [[LOOP_BAR, LOOP_BARS, "mix"]] * 2
    return Groove(laid(made.mix), INTRO_BARS, ENTRY, "mix", LOOP_BAR, LOOP_BARS,
                  {k: laid(made.stems[k]) for k in ("drums", "bass", "other")}, {"segments": segments})


def _rms(x: np.ndarray) -> float:
    return float(np.sqrt(np.mean(np.square(x, dtype=np.float64))))


def reference(edit: Edit) -> np.ndarray:
    """The plan's render, mono, from beat 1: the song after the entry at the file's level there, the intro at the level
    the finisher gave it against the song."""
    plan = np.array(edit.plan, np.float32)
    bar = BEATS * 60.0 * edit.rate / edit.bpm
    entry = int(round(edit.intro_bars * bar))
    after = plan[entry:]
    plan *= np.float32(_rms(edit.audio[edit.entry:edit.entry + len(after)].mean(axis=1)) / max(_rms(after), 1e-9))
    db = edit.report["level"]["intro_gain_db"] + edit.report.get("level_nudge_db", 0.0)
    plan[:entry] *= np.float32(10 ** (db / 20))
    return plan


def clip(mono: np.ndarray, beat0: int, bpm: float, rate: int, first_bar: int) -> bytes:
    """``CLIP_BARS`` bars from bar ``first_bar`` (from 1) as a WAV."""
    bar = BEATS * 60.0 * rate / bpm
    start = beat0 + int(round((first_bar - 1) * bar))
    piece = mono[start:start + int(round(CLIP_BARS * bar))]           # counted in frames: every clip as long
    return ear_audit.wav_bytes(piece, rate, 0.0, len(piece) / rate + 1.0)


def _through_mp3(audio: np.ndarray, rate: int) -> np.ndarray:
    with tempfile.TemporaryDirectory() as tmp:
        wav, mp3 = Path(tmp) / "a.wav", Path(tmp) / "a.mp3"
        audio_io.save_wav(wav, audio, rate)
        audio_io.encode_mp3(wav, mp3)
        return audio_io.load(mp3, rate).mean(axis=1)


def _faulted(name: str, mine: dict, other: dict) -> Edit:
    edit = mine["edit"]
    if name == "voice_left_in":
        return intro_trap.voice_left_in(edit, mine["voice"])
    if name == "level_jump":
        return intro_trap.level_jump(edit, -intro_trap.JUMP_DB)
    if name == "beat_cut":
        return intro_trap.beat_cut(edit)
    if name == "late_beat":
        return intro_trap.late_beat(edit)
    return intro_trap.second_melody(edit, mine["tonic"], other["melody"], other["bpm"], other["tonic"])


def build() -> list[dict]:
    """For each song ``{"reference": {fault: WAV}, "untouched": {fault: WAV}, "faulted": {fault: WAV}}``, the clips at
    that fault's bars."""
    mine = []
    for style in STYLES:
        made = song(style)
        loop = groove(made)
        edit = groove_finish.finish(loop, made)
        voice, melody, tonic = intro_trap.materials(made, loop, edit)
        if voice is None or melody is None or tonic is None:
            raise intro_trap.Refused("a made song gave no voice, melody or key")
        mine.append({"edit": edit, "voice": voice, "melody": melody, "tonic": tonic, "bpm": edit.bpm})
    out = []
    for n, one in enumerate(mine):
        edit = one["edit"]

        def finished(version: Edit) -> np.ndarray:
            return _through_mp3(version.audio * np.float32(HEADROOM), version.rate)

        plain, want = finished(edit), reference(edit) * np.float32(HEADROOM)
        clips: dict[str, dict[str, bytes]] = {"reference": {}, "untouched": {}, "faulted": {}}
        for name, first in FIRST_BAR.items():
            clips["reference"][name] = clip(want, 0, edit.bpm, edit.rate, first)
            clips["untouched"][name] = clip(plain, edit.beat0, edit.bpm, edit.rate, first)
            bad = finished(_faulted(name, one, mine[1 - n]))
            clips["faulted"][name] = clip(bad, edit.beat0, edit.bpm, edit.rate, first)
        out.append(clips)
    return out
