"""An instrument laid quietly under the song's own recorded tune, on the recording's own strokes (DJAI-683, board row 20).

A score plays it as ``{"under": "melody", "song": [41, 57], "from": 49, "to": 65}`` on a track with a sound: the strokes of
the song's instrumental part between those song bars are read (where each begins, its pitch with its quarter tones, how
strong) and given to the sound at the same places of the bar, so that it moves with a take of the same bars. The renderer
sets the track ``UNDER_DB`` under the take it lies under; the score's ``level`` comes on top.

Never under the singer: a sung line copied onto an instrument was refused by the owner (DJAI-702).

Limits: strokes and pitches are estimates from a separated part. What the separator left of other instruments reads as
strokes too, a chord gives one pitch, and a soft or tied note is missed. Nothing here was judged by ear.
"""
from __future__ import annotations

from functools import lru_cache
from statistics import median

import numpy as np

UNDER_DB = 7.5                 # under the recording it doubles (the owner's producer asks 6 to 9)
PARTS = ("melody",)
_HOP = 256
_LOW, _HIGH, _FINE = 48, 96, 0.1          # MIDI read, and the step between two candidates


def pitch_of(segment: np.ndarray, rate: int) -> float | None:
    """The pitch (MIDI, with its cents) that has the most in its first six overtones; None for what has none."""
    size = 1 << 16
    if len(segment) < rate // 50:
        return None
    spec = np.abs(np.fft.rfft(segment * np.hanning(len(segment)), size))
    if spec.max() <= 1e-6:
        return None
    midis = np.arange(_LOW, _HIGH + _FINE, _FINE)
    first = 440.0 * 2.0 ** ((midis - 69) / 12) * size / rate
    at = np.arange(len(spec))
    score = sum(np.interp(k * first, at, spec) / k ** 0.5 for k in range(1, 7))
    # a candidate an octave below the right one collects the same overtones as its even ones: ask its odd ones to be there
    odd = sum(np.interp(k * first, at, spec) for k in (1, 3, 5))
    even = sum(np.interp(k * first, at, spec) for k in (2, 4, 6))
    score = score * np.where(odd < 0.15 * even, 0.5, 1.0)
    return float(midis[int(np.argmax(score))])


def strokes(mono: np.ndarray, rate: int) -> list[tuple[float, float, float, float]]:
    """``(start s, length s, MIDI, level dB)`` of every stroke of an instrument's part."""
    import librosa

    mono = np.asarray(mono, np.float32)
    lead = rate // 10                      # a little silence in front, or a stroke on the first sample is not seen as one
    found = librosa.onset.onset_detect(y=np.concatenate([np.zeros(lead, np.float32), mono]), sr=rate, hop_length=_HOP,
                                       units="samples", backtrack=False) - lead
    starts = []
    for s in found:
        near = np.abs(mono[max(s - int(0.04 * rate), 0):max(s + int(0.03 * rate), 0)])
        if len(near) and near.max() > 1e-4:         # where it is first a third of the way up: the stroke itself
            starts.append(max(s - int(0.04 * rate), 0) + int(np.argmax(near > 0.33 * near.max())))
    out = []
    for i, s in enumerate(starts):
        end = starts[i + 1] if i + 1 < len(starts) else len(mono)
        end = min(end, s + 2 * rate)
        if end - s < int(0.04 * rate):
            continue
        heard = mono[s + int(0.01 * rate):min(end, s + int(0.2 * rate))]
        level = float(10 * np.log10(np.mean(np.square(heard, dtype=np.float64)) + 1e-12))
        midi = pitch_of(heard, rate)
        if midi is not None:
            out.append((s / rate, (end - s) / rate, midi, level))
    if not out:
        return out
    loudest = max(x[3] for x in out)
    return [x for x in out if x[3] > loudest - 24.0]


@lru_cache(maxsize=16)
def _read(data: bytes, rate: int) -> list:
    return strokes(np.frombuffer(data, np.float32), rate)


def rows(material, a: float, b: float) -> list[tuple[float, float, float, float, float, float]]:
    """The strokes of the instrumental part in song bars ``a`` to ``b`` as rows of a clip: (bar from 1, step from 1 in
    sixteenths, length in sixteenths, MIDI, velocity, 0)."""
    from .material import STEMS
    from .score import midi as midi_of      # deferred: the score names this module

    song = material.song
    mono = song.read(STEMS["melody"], int(round(song.at(a))), int(round(song.at(b)))).mean(axis=1).astype(np.float32)
    found = _read(mono.tobytes(), song.rate)
    if not found:
        return []
    bar_s = 4 * 60.0 / song.bpm
    strong = float(np.percentile([x[3] for x in found], 90))
    figure = getattr(material, "figure", None)
    agreed = [((n[0] - 1) * 16 + n[1] - 1, midi_of(n[3])) for n in figure["raw"]] if figure else []
    middle = float(np.median([p for _, p in agreed] or [x[2] for x in found]))
    out = []
    for start, length, midi, level in found:
        bar = int(start / bar_s + 1e-9)
        pitch = _agreed(agreed, figure, (a - 1) * 16 + start / bar_s * 16) if agreed else None
        if pitch is None:                   # read here alone: an octave that strays from the tune is folded back to it
            pitch = midi - 12 * np.floor((midi - middle + 6) / 12)
            near = min((p for _, p in agreed), key=lambda p: abs(p - pitch), default=pitch)
            if abs(near - pitch) <= 0.6:    # a note of the figure read a little off: its quarter tone is the agreed one
                pitch = near
        out.append((bar + 1, (start / bar_s - bar) * 16 + 1, length / bar_s * 16, float(pitch),
                    float(np.clip(0.8 + (level - strong) / 30, 0.4, 0.95)), 0.0))
    return out


def _agreed(notes: list, figure: dict, at: float) -> float | None:
    """The pitch the song's figure has here: ``at`` in sixteenths from the song's bar 1. Where the stroke lies in a pass of the
    figure and within a sixteenth of one of its notes, that note, which all the passes agreed on; else None."""
    for first in figure["where"]:
        phase = at - (first - 1) * 16
        if -0.5 <= phase < figure["bars"] * 16 - 0.5:
            step, pitch = min(notes, key=lambda n: abs(n[0] - phase))
            return pitch if abs(step - phase) <= 1.0 else None
    return None


# ---- a recorded hook that stands under the drums -------------------------------------------------------------------------
#
# Turning it up is not the cure: it is doubled, so that it gets weight and width of its own. Two ways, chosen by what is
# known of the notes. Sure notes (``material.figure["state"] == "sure"``): a lead of the style on the recording's strokes, the
# ``under`` play above, an octave up. Unsure notes: no instrument may guess them, so the recording is its own double
# (``band`` below). Nothing here was judged by ear.

BAND_HZ = 500.0          # the band the double lives in: where a recorded hook is lost under the drums
BAND_STRIP = [{"kind": "eq", "highpass": BAND_HZ, "highpass_slope": 24},
              {"kind": "compressor", "ratio": 2},
              {"kind": "width", "width": 1.5, "mono_below": 200}]
BAND_DB = 4.5            # as loud above 500 Hz as the saturated layer both measured drops passed with (store songs 66, 99)
PAD = "pad.warm"
PAD_VALUES = {"attack": 0.05, "release": 0.2}      # pad.warm's own 0.6 s and 1.2 s left a drop's first beat 9 dB low and rang past it


def band(score: dict, take: str, level: float = BAND_DB, pad_level: float = -6.0, pad: str = PAD) -> dict:
    """``score`` with the take track ``take`` doubled without a note: a second take of the same bars, above ``BAND_HZ``,
    lightly compressed and wide (EQ and compression only: it is the recording), at ``level`` dB beside the usual for a lead, and a pad on the score's chords under it (none where the
    score names no chords). A new score;
    the two tracks are ordinary ones and may be changed."""
    from .pattern_tools import voice_chord          # deferred: it reads the score

    track = next((t for t in score["tracks"] if t["name"] == take), None)
    if track is None or "part" not in track or track["part"] == "voice":
        raise ValueError(f"{take!r} is no take of an instrument's part: the singer is never doubled")
    spans = [(float(p["at"]), float(p["at"]) + (p["take"][1] - p["take"][0]) * p.get("stretch", 1)) for p in track["play"]]
    chords = sorted((float(bar), name) for bar, name in score.get("chords") or [])
    plays = []
    for a, b in spans if chords else []:          # a score that names no chords gets the double alone
        here = [name for bar, name in chords if bar <= a][-1:] or [chords[0][1]]
        marks = [(a, here[0]), *[(bar, name) for bar, name in chords if a < bar < b], (b, None)]
        for (start, name), (end, _) in zip(marks, marks[1:]):
            bar = int(start)
            notes = [[1, (start - bar) * 16 + 1, (end - start) * 16, pitch, 0.7] for pitch in voice_chord(name, "spread")]
            plays.append({"notes": notes, "bars": max(int(end - bar + 0.999), 1), "from": bar, "to": int(end + 0.999)})
    double = {"name": f"{take} band", "part": track["part"], "role": "lead", "level": level, "strip": [dict(d) for d in BAND_STRIP],
              "play": [dict(p) for p in track["play"]], **{k: track[k] for k in ("duck", "sends", "pan") if k in track},
              "why": "the recording doubled by its own upper band: its notes are not sure enough for an instrument"}
    from . import sound_registry

    has = getattr(sound_registry.sounds().get(pad), "params", {})
    under = {"name": f"{take} pad", "sound": pad, "role": "chords", "level": pad_level, "play": plays,
             "values": {k: v for k, v in PAD_VALUES.items() if k in has},
             **{k: track[k] for k in ("duck",) if k in track}, "why": "the chord held under the doubled hook"}
    return {**score, "tracks": [*score["tracks"], double, *([under] if plays else [])]}


def expand(score: dict) -> dict:
    """``score`` with every ``"double": "band"`` of a track written out as its two tracks (``band``); the score itself when
    none asks. Call it before the score is checked, rendered or kept, so that every reader sees ordinary tracks."""
    asked = [(t["name"], t["double"]) for t in score.get("tracks") or [] if "double" in t]
    if not asked:
        return score
    out = {**score, "tracks": [{k: v for k, v in t.items() if k != "double"} for t in score["tracks"]]}
    for name, preset in asked:
        if preset != "band":
            raise ValueError(f"track {name!r}: a take is doubled as \"band\" (an instrument doubles it with an \"under\" play); not {preset!r}")
        out = band(out, name)
    return out


# ---- a made double for a lead that is thin or short over the drums ------------------------------------------------------
#
# A second track with the lead's own notes (``lead_level``'s partner; only where the notes are sure). Chosen for a sound that
# fills 1 to 4 kHz by itself, measured on a made-up hook: of each one's power, that band holds -1 to -4.5 dB for the three
# below, at median MIDI 55 to 80; the airy pipe and the metal pluck reach that only high up. All three lose under 1 dB in
# mono in any third octave. What it does not tell: how any of it sounds beside a recording. How loud is the caller's to set.

MADE_PLUCKED = {"sound": "synth.pluck_bright", "values": {"bright": 0.7}}
MADE_HELD = {"sound": "synth.reed_loud", "values": {"bright": 0.8, "movement": 0.2, "breath": 0.1}}   # little pitch movement
MADE_RAVE = {"sound": "lead.rave", "values": {"movement": 0.2}}
HELD_SIXTEENTHS = 3.0        # a hook whose middle note is this long or longer is held, not plucked
UP_BELOW = 67                # a hook whose middle pitch is under this is doubled an octave up


def made(style: str, notes: list[tuple[float, float]]) -> list[dict]:
    """The made doubles for a lead with these ``(MIDI, length in sixteenths)`` notes, the first to try first: each
    ``{"sound", "octave", "values"}``, the octave against the lead's own notes (``raised`` writes it). [] for no notes."""
    from . import sound_registry

    if not notes:
        return []
    pitches = [p for p, _ in notes]
    held = median(n for _, n in notes) >= HELD_SIXTEENTHS
    first, second = (MADE_HELD, MADE_PLUCKED) if held else (MADE_PLUCKED, MADE_HELD)
    out = []
    for choice in (MADE_RAVE, first) if style == "future_rave" else (first, second):
        sound = sound_registry.sounds()[choice["sound"]]
        up = (median(pitches) < UP_BELOW and max(pitches) + 12 <= sound.high) or min(pitches) < sound.low
        out.append({"sound": sound.name, "octave": int(up), "values": dict(choice["values"])})
    return out


def raised(play: dict, octaves: int) -> dict:
    """A copy of ``play`` that sounds ``octaves`` higher: written notes are moved, a tune of the song (``tune``, ``hook``,
    ``under``) takes it as its "octave"."""
    from .score import midi as midi_of      # deferred: the score names this module

    if not octaves:
        return dict(play)
    if "notes" in play:
        return play | {"notes": [[*n[:3], midi_of(n[3]) + 12 * octaves, *n[4:]] for n in play["notes"]]}
    return play | {"octave": int(np.clip(play.get("octave", 0) + octaves, -2, 2))}
