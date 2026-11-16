"""The arrangement: a MIDI-like event list on the 16th-note step grid, and its conversions (LeadSheet, MIDI, JSON).

An ``Arrangement`` is what the composer returns and what the renderer reads. It carries no audio. A later stage (a learned
model's data factory, a person in a DAW) can read, edit and re-render it. Steps are sixteenth notes from the start of bar 0.
Swing and humanising are not baked into the steps; ``Arrangement.swing`` is a render-time delay of the off 16ths, so the grid
stays exact.
"""
from __future__ import annotations

import json
import struct
from dataclasses import dataclass, field

from ..leadsheet import PPQ, STEPS_PER_BEAT, LeadSheet, _notes_track, _track

TRACKS = ("drums", "bass", "chords", "arp", "lead", "fx")
# General-MIDI drum numbers for the voices we write.
DRUM_GM = {"kick": 36, "snare": 38, "clap": 39, "rim": 37, "hat": 42, "ohat": 46, "shaker": 70, "tom_lo": 45, "tom_hi": 50,
           "crash": 49, "dum": 64, "tak": 63, "ka": 62, "log": 60, "perc_hi": 76, "perc_lo": 77}
_LS_KIND = {"kick": "kick", "dum": "kick", "log": "kick", "snare": "snare", "clap": "snare", "rim": "snare", "tak": "snare",
            "hat": "hat", "ohat": "hat", "shaker": "hat", "ka": "hat"}
FX_VOICES = ("riser", "impact", "downlifter", "crash")
CHANNEL = {"bass": 0, "chords": 1, "arp": 2, "lead": 3, "fx": 4, "drums": 9}


@dataclass(frozen=True)
class Note:
    """One event. ``voice`` names the sound: a drum voice (``DRUM_GM``), a pitched voice ("sub", "pluck", "pad", ...) or an fx
    voice. ``pitch`` is a MIDI number (drums: the GM number). ``vel`` 0-1."""
    track: str
    step: int
    length: int
    pitch: int
    vel: float
    voice: str

    def as_list(self) -> list:
        return [self.track, self.step, self.length, self.pitch, round(self.vel, 4), self.voice]


@dataclass
class Arrangement:
    n_steps: int
    bpm: float
    beats_per_bar: int = 4
    key_pc: int = 0
    mode: str = "minor"
    style: str = ""
    swing: float = 0.0                       # fraction of a step the odd 16ths are late (render time only)
    chords: list[tuple[int, int, str]] = field(default_factory=list)   # (onset step, length, chord name): the harmony written
    energy: list[float] = field(default_factory=list)                  # per bar, 0-1
    sections: list[tuple[int, int, str]] = field(default_factory=list)  # (first bar, bars, label)
    notes: list[Note] = field(default_factory=list)
    seed: int = 0

    @property
    def steps_per_bar(self) -> int:
        return STEPS_PER_BEAT * self.beats_per_bar

    @property
    def bars(self) -> int:
        return self.n_steps // self.steps_per_bar

    def track(self, name: str) -> list[Note]:
        return [n for n in self.notes if n.track == name]

    def tracks(self) -> list[str]:
        have = {n.track for n in self.notes}
        return [t for t in TRACKS if t in have]

    def bar_notes(self, track: str, bar: int) -> list[Note]:
        a, b = bar * self.steps_per_bar, (bar + 1) * self.steps_per_bar
        return [n for n in self.notes if n.track == track and a <= n.step < b]

    def check(self) -> None:
        for n in self.notes:
            if n.track not in TRACKS or not (0 <= n.step < self.n_steps) or n.length < 1 or not (0 <= n.pitch <= 127):
                raise ValueError(f"bad event {n}")
            if not 0.0 <= n.vel <= 1.0:
                raise ValueError(f"bad velocity {n}")

    # ---- conversions ---------------------------------------------------------------------------------------------
    def to_leadsheet(self) -> LeadSheet:
        """The harmony, the lead line and the drums folded to kick/snare/hat, as the generative stage's condition format."""
        lead = sorted({(n.step, n.pitch, n.length) for n in self.track("lead")})
        melody: list[tuple[int, int, int]] = []
        for o, p, ln in lead:
            if melody and melody[-1][0] == o:
                continue
            if melody:                         # the sheet's melody is monophonic: cut a note at the next onset
                po, pp, pl = melody[-1]
                melody[-1] = (po, pp, max(1, min(pl, o - po)))
            melody.append((o, p, min(ln, self.n_steps - o)))
        drums = sorted({(n.step, _LS_KIND[n.voice]) for n in self.track("drums") if n.voice in _LS_KIND})
        sheet = LeadSheet(self.n_steps, self.beats_per_bar, self.bpm, melody, list(self.chords), drums)
        sheet.check()
        return sheet

    def to_midi(self) -> bytes:
        """Type-1 MIDI file: a tempo track and one track per part (drums on channel 10). Swing is not written."""
        tempo = int(round(60_000_000 / self.bpm))
        meta = _track([(0, bytes([0xFF, 0x51, 3]) + tempo.to_bytes(3, "big")),
                       (0, bytes([0xFF, 0x58, 4, self.beats_per_bar, 2, 24, 8])),
                       (self.n_steps * PPQ // STEPS_PER_BEAT, bytes([0xFF, 0x2F, 0]))])
        tracks = [meta]
        for name in self.tracks():
            ch = CHANNEL[name]
            tracks.append(_notes_track(name, [(n.step, n.length, n.pitch, ch) for n in self.track(name)], self.n_steps))
        return b"MThd" + struct.pack(">IHHH", 6, 1, len(tracks), PPQ) + b"".join(tracks)

    def to_dict(self) -> dict:
        return {"version": 1, "n_steps": self.n_steps, "bpm": self.bpm, "beats_per_bar": self.beats_per_bar,
                "key_pc": self.key_pc, "mode": self.mode, "style": self.style, "swing": self.swing, "seed": self.seed,
                "chords": [list(c) for c in self.chords], "energy": [round(e, 4) for e in self.energy],
                "sections": [list(s) for s in self.sections], "notes": [n.as_list() for n in self.notes]}

    @classmethod
    def from_dict(cls, d: dict) -> "Arrangement":
        if d.get("version") != 1:
            raise ValueError("not a version 1 arrangement")
        arr = cls(int(d["n_steps"]), float(d["bpm"]), int(d["beats_per_bar"]), int(d["key_pc"]), d["mode"], d["style"],
                  float(d["swing"]), [(int(o), int(n), str(c)) for o, n, c in d["chords"]], [float(e) for e in d["energy"]],
                  [(int(a), int(b), str(c)) for a, b, c in d["sections"]],
                  [Note(t, int(s), int(ln), int(p), float(v), vo) for t, s, ln, p, v, vo in d["notes"]], int(d["seed"]))
        arr.check()
        return arr

    def dumps(self) -> str:
        return json.dumps(self.to_dict())
