"""A lead sheet: melody, chords and drums on one tempo-free 16th-note grid. What a later generator is told, and what a person can correct.

Lessons read in DJAI-299: MuLaCover turns a reference song into melody, chord and drum "conditions" on a shared sixteenth-note
grid and drops the tempo (it is only a note on the file); it lets any of the three be missing; and it can save the exact condition
as three MIDI files so a human can listen to it and fix it before generating. MusicGen's chord remixer takes a chord list as text,
one chord or a few per bar, and turns it into a chroma strip. We built the same ideas on what the engine already measures
(``music.analyze_track``: chords per beat, vocal contour on 4 steps per beat) and on our own small MIDI reader and writer. No model is
involved; nothing here generates audio from the sheet except a plain audition tone render, which is for checking, not for sale.

Method. A step is one sixteenth note of the song's own beat grid, so a song with a drifting tempo still has an exact sheet. Melody
notes are runs of steps whose pitch stays within half a semitone (rounded to a MIDI number). Chords are the engine's chord segments
(root and five qualities, plus sus2, sus4, dim, aug and power chords when typed or read from MIDI). Drums are the kick, snare and hat
hits of a drum stem, each quantised to the nearest step and told apart by where their energy sits (below 150 Hz, 150 Hz-2 kHz,
above 5 kHz).

Limits. The melody is the lead vocal contour, so a rapped or doubled vocal gives a wobbly sheet and octave errors stay (compare pitch
classes). Chord quality beyond root and major or minor is weak (see ``music/chords.py``). Drum classes are three crude bands, not a
transcription. Nothing here has been listened to against a real song; tests use synthetic tones. A sheet from MIDI gets chord names
back only when the notes match one of the known shapes, else the chord is dropped.
"""
from __future__ import annotations

import json
import struct
from dataclasses import dataclass, field, replace

import numpy as np

from ..music.chords import QUALITIES as CORE_QUALITIES
from ..music.chords import ROOTS

STEPS_PER_BEAT = 4
QUALITY_INTERVALS = {**CORE_QUALITIES, "sus2": (0, 2, 7), "sus4": (0, 5, 7), "dim": (0, 3, 6), "aug": (0, 4, 8), "5": (0, 7)}
_ALIASES = {"min": "m", "-": "m", "maj": "", "M": "", "M7": "maj7", "min7": "m7", "-7": "m7", "dom7": "7"}
_SHARP_ROOT = {"C#": "Db", "D#": "Eb", "E#": "F", "Gb": "F#", "G#": "Ab", "A#": "Bb", "B#": "C", "Cb": "B", "Fb": "E"}
DRUM_KINDS = ("kick", "snare", "hat")
GM_DRUM = {"kick": 36, "snare": 38, "hat": 42}
KICK_MAX_HZ, SNARE_MAX_HZ, HAT_MIN_HZ = 150.0, 2000.0, 5000.0
PPQ = 480
MAX_MIDI_BYTES = 4_000_000


def chord_pitch_classes(name: str) -> tuple[int, ...]:
    """Pitch classes of a chord name ("Am7", "F#", "Bbmaj7", "Csus4"); empty for "N" or an unknown name."""
    root, quality = _split_chord(name)
    if root is None:
        return ()
    return tuple((ROOTS.index(root) + i) % 12 for i in QUALITY_INTERVALS[quality])


def _split_chord(name: str) -> tuple[str | None, str]:
    s = name.strip()
    if not s or s == "N" or s[0] not in "ABCDEFG":
        return None, ""
    root = s[0] + (s[1] if len(s) > 1 and s[1] in "#b" else "")
    quality = s[len(root):]
    root = _SHARP_ROOT.get(root, root)
    quality = _ALIASES.get(quality, quality)
    if root not in ROOTS or quality not in QUALITY_INTERVALS:
        return None, ""
    return root, quality


def normal_chord(name: str) -> str:
    """The engine's spelling of a chord ("A#m" becomes "Bbm"), "N" when it is not a chord we know."""
    root, quality = _split_chord(name)
    return "N" if root is None else root + quality


def name_from_pitch_classes(pcs: set[int], bass: int | None = None) -> str:
    """The chord whose pitch-class set is exactly ``pcs``, or "N". Csus4 and Fsus2 share notes: the lowest note ``bass`` decides,
    else the simplest quality first."""
    found = [(ROOTS[r], q) for q in QUALITY_INTERVALS for r in range(12)
             if {(r + i) % 12 for i in QUALITY_INTERVALS[q]} == pcs]
    if not found:
        return "N"
    pick = next((f for f in found if bass is not None and ROOTS.index(f[0]) == bass), found[0])
    return pick[0] + pick[1]


@dataclass
class LeadSheet:
    """Notes are tuples in steps. ``melody``: (onset, midi, length). ``chords``: (onset, length, name). ``drums``: (onset, kind).
    ``bpm`` is a label for listening and for the MIDI tempo; it never moves a note."""
    n_steps: int
    beats_per_bar: int = 4
    bpm: float | None = None
    melody: list[tuple[int, int, int]] = field(default_factory=list)
    chords: list[tuple[int, int, str]] = field(default_factory=list)
    drums: list[tuple[int, str]] = field(default_factory=list)

    @property
    def steps_per_bar(self) -> int:
        return STEPS_PER_BEAT * self.beats_per_bar

    # ---- views ------------------------------------------------------------------------------------------------
    def chord_chroma(self) -> np.ndarray:
        """(steps, 12) multi-hot of the sounding chord's pitch classes; zeros where there is no chord."""
        out = np.zeros((self.n_steps, 12), np.float32)
        for onset, length, name in self.chords:
            for pc in chord_pitch_classes(name):
                out[onset:onset + length, pc] = 1
        return out

    def melody_roll(self, pitch_class: bool = False) -> np.ndarray:
        """(steps, 128 or 12, 2): channel 0 marks a note start, channel 1 its sustained steps (MuLaCover's onset/sustain roll)."""
        out = np.zeros((self.n_steps, 12 if pitch_class else 128, 2), np.float32)
        for onset, midi, length in self.melody:
            p = midi % 12 if pitch_class else midi
            out[onset, p, 0] = 1
            out[onset + 1:onset + length, p, 1] = 1
        return out

    def melody_contour(self) -> np.ndarray:
        """MIDI number per step, NaN where no note sounds."""
        out = np.full(self.n_steps, np.nan)
        for onset, midi, length in self.melody:
            out[onset:onset + length] = midi
        return out

    def drum_grid(self) -> np.ndarray:
        """(steps, 3) hits for kick, snare, hat."""
        out = np.zeros((self.n_steps, 3), np.float32)
        for onset, kind in self.drums:
            out[onset, DRUM_KINDS.index(kind)] = 1
        return out

    # ---- edits ------------------------------------------------------------------------------------------------
    def only(self, *parts: str) -> "LeadSheet":
        """Keep some of "melody", "chords", "drums" and empty the rest: a partial condition, as MuLaCover allows."""
        bad = set(parts) - {"melody", "chords", "drums"}
        if bad:
            raise ValueError(f"unknown parts {sorted(bad)}")
        return replace(self, melody=list(self.melody) if "melody" in parts else [],
                       chords=list(self.chords) if "chords" in parts else [],
                       drums=list(self.drums) if "drums" in parts else [])

    def transposed(self, semitones: int) -> "LeadSheet":
        """Every pitch moved by ``semitones`` (melody notes stay in MIDI range 0-127; chord names are respelled)."""
        def chord(name: str) -> str:
            root, quality = _split_chord(name)
            return "N" if root is None else ROOTS[(ROOTS.index(root) + semitones) % 12] + quality
        return replace(self, melody=[(o, min(127, max(0, m + semitones)), n) for o, m, n in self.melody],
                       chords=[(o, n, chord(c)) for o, n, c in self.chords], drums=list(self.drums))

    def cropped(self, start_bar: int, end_bar: int) -> "LeadSheet":
        """Bars [start_bar, end_bar) re-based to step 0; notes that cross an edge are cut to it."""
        a, b = start_bar * self.steps_per_bar, min(end_bar * self.steps_per_bar, self.n_steps)
        if not 0 <= a < b:
            raise ValueError("empty crop")

        def cut(onset: int, length: int):
            s, e = max(onset, a), min(onset + length, b)
            return (s - a, e - s) if e > s else None
        mel = [(c[0], m, c[1]) for o, m, n in self.melody if (c := cut(o, n))]
        chd = [(c[0], c[1], name) for o, n, name in self.chords if (c := cut(o, n))]
        return replace(self, n_steps=b - a, melody=mel, chords=chd,
                       drums=[(o - a, k) for o, k in self.drums if a <= o < b])

    # ---- files ------------------------------------------------------------------------------------------------
    def to_dict(self) -> dict:
        return {"version": 1, "n_steps": self.n_steps, "beats_per_bar": self.beats_per_bar, "bpm": self.bpm,
                "steps_per_beat": STEPS_PER_BEAT, "melody": [list(n) for n in self.melody],
                "chords": [list(c) for c in self.chords], "drums": [list(d) for d in self.drums]}

    @classmethod
    def from_dict(cls, d: dict) -> "LeadSheet":
        if d.get("version") != 1 or d.get("steps_per_beat") != STEPS_PER_BEAT:
            raise ValueError("not a version 1 lead sheet")
        sheet = cls(int(d["n_steps"]), int(d["beats_per_bar"]), d.get("bpm"),
                    [(int(o), int(m), int(n)) for o, m, n in d["melody"]],
                    [(int(o), int(n), normal_chord(c)) for o, n, c in d["chords"]],
                    [(int(o), str(k)) for o, k in d["drums"]])
        sheet.check()
        return sheet

    def dumps(self) -> str:
        return json.dumps(self.to_dict())

    def check(self) -> None:
        """Raise ValueError for notes outside the sheet, bad pitches or unknown drum kinds."""
        for o, m, n in self.melody:
            if not (0 <= o and n >= 1 and o + n <= self.n_steps and 0 <= m <= 127):
                raise ValueError(f"bad melody note {(o, m, n)}")
        for o, n, c in self.chords:
            if not (0 <= o and n >= 1 and o + n <= self.n_steps and c == normal_chord(c)):
                raise ValueError(f"bad chord {(o, n, c)}")
        for o, k in self.drums:
            if not (0 <= o < self.n_steps and k in DRUM_KINDS):
                raise ValueError(f"bad drum hit {(o, k)}")

    def to_midi(self) -> bytes:
        """A type-1 MIDI file: tempo track, melody (channel 1), chords (channel 2, voiced above C3), drums (channel 10)."""
        bpm = self.bpm or 120.0
        tempo = int(round(60_000_000 / bpm))
        if not 0 < tempo < 1 << 24:
            raise ValueError("bpm cannot be written to a MIDI tempo")
        ts_den = 2   # quarter-note beats
        meta = _track([(0, bytes([0xFF, 0x51, 3]) + tempo.to_bytes(3, "big")),
                       (0, bytes([0xFF, 0x58, 4, self.beats_per_bar, ts_den, 24, 8])),
                       (self.n_steps * PPQ // STEPS_PER_BEAT, bytes([0xFF, 0x2F, 0]))])
        tracks = [meta, _notes_track("melody", [(o, n, m, 0) for o, m, n in self.melody], self.n_steps),
                  _notes_track("chords", [(o, n, 48 + i, 1) for o, n, c in self.chords for i in _voicing(c)], self.n_steps),
                  _notes_track("drums", [(o, 1, GM_DRUM[k], 9) for o, k in self.drums], self.n_steps)]
        return b"MThd" + struct.pack(">IHHH", 6, 1, len(tracks), PPQ) + b"".join(tracks)

    @classmethod
    def from_midi(cls, data: bytes, beats_per_bar: int | None = None) -> "LeadSheet":
        """Read what ``to_midi`` writes (and ordinary files shaped like it): channel 10 is drums, the lowest-numbered other
        channel is the melody, the next is chords. Tempo changes are ignored: a note's place is its beats, never its seconds."""
        if len(data) > MAX_MIDI_BYTES:
            raise ValueError("MIDI file too large")
        try:
            notes, tempo, bpb, last_end = _read_midi(data)
        except (IndexError, struct.error) as e:
            raise ValueError("MIDI file is cut short or damaged") from e
        named = {nm for nm, *_ in notes} & {"melody", "chords", "drums"}
        if named:        # our own files say which track is which
            part = {nm: [(c, o, n, p) for t, c, o, n, p in notes if t == nm] for nm in ("melody", "chords", "drums")}
        else:            # any other file: channel 10 is drums, then the lowest channel is the melody, the next the chords
            chans = sorted({c for _, c, *_ in notes if c != 9})
            part = {"melody": [(c, o, n, p) for _, c, o, n, p in notes if chans and c == chans[0]],
                    "chords": [(c, o, n, p) for _, c, o, n, p in notes if len(chans) > 1 and c == chans[1]],
                    "drums": [(c, o, n, p) for _, c, o, n, p in notes if c == 9]}
        melody = [(o, p, n) for _, o, n, p in part["melody"]]
        by_onset: dict[tuple[int, int], list[int]] = {}
        for _, o, n, p in part["chords"]:
            by_onset.setdefault((o, n), []).append(p)
        chords = [(o, n, name) for (o, n), ps in sorted(by_onset.items())
                  if (name := name_from_pitch_classes({p % 12 for p in ps}, min(ps) % 12)) != "N"]
        kind_of = {v: k for k, v in GM_DRUM.items()}
        drums = [(o, kind_of[p]) for _, o, n, p in part["drums"] if p in kind_of]
        end = max([o + n for _, _, o, n, _ in notes] + [last_end, 1])
        sheet = cls(end, beats_per_bar or bpb or 4, round(60_000_000 / tempo, 3) if tempo else None,
                    sorted(melody), sorted(chords), sorted(drums))
        sheet.check()
        return sheet

    # ---- audition ---------------------------------------------------------------------------------------------
    def render(self, rate: int = 44100, bpm: float | None = None) -> np.ndarray:
        """A plain tone render (mono-compatible stereo, peak about -6 dBFS) so a person can hear the sheet. Not a product sound."""
        bpm = bpm or self.bpm or 120.0
        step = 60.0 / bpm / STEPS_PER_BEAT
        n = int((self.n_steps * step + 0.5) * rate)
        out = np.zeros(n, np.float64)

        def put(start_step: int, seconds: float, sig: np.ndarray) -> None:
            a = int(start_step * step * rate)
            b = min(n, a + len(sig))
            if a < n:
                out[a:b] += sig[:b - a]

        def tone(freq: float, seconds: float, harm: tuple[float, ...], attack: float = 0.01, release: float = 0.05) -> np.ndarray:
            t = np.arange(int(seconds * rate)) / rate
            y = sum(h * np.sin(2 * np.pi * freq * (i + 1) * t) for i, h in enumerate(harm))
            env = np.minimum(1.0, t / attack) * np.minimum(1.0, np.maximum(0.0, (seconds - t) / release))
            return y * env
        for o, midi, ln in self.melody:
            put(o, ln * step, 0.25 * tone(440 * 2 ** ((midi - 69) / 12), ln * step, (1.0, 0.3, 0.1)))
        for o, ln, name in self.chords:
            for i in _voicing(name):
                put(o, ln * step, 0.06 * tone(440 * 2 ** ((48 + i - 69) / 12), ln * step, (1.0, 0.4), 0.03, 0.08))
        for o, kind in self.drums:
            t = np.arange(int(0.12 * rate)) / rate
            if kind == "kick":
                y = 0.5 * np.sin(2 * np.pi * (45 + 90 * np.exp(-t * 35)) * t) * np.exp(-t * 20)
            else:
                noise = np.random.default_rng(o).standard_normal(len(t))
                y = (0.25 if kind == "snare" else 0.12) * noise * np.exp(-t * (25 if kind == "snare" else 70))
            put(o, 0.12, y)
        peak = float(np.max(np.abs(out))) if out.size else 0.0
        if peak > 0:
            out *= 0.5 / peak
        return np.repeat(out[:, None], 2, axis=1).astype(np.float32)


def _voicing(chord: str) -> list[int]:
    """Semitones above C3 for a chord: root in the octave C3-B3, the rest stacked upwards."""
    root, quality = _split_chord(chord)
    if root is None:
        return []
    r = ROOTS.index(root)
    return [r + i for i in QUALITY_INTERVALS[quality]]


# ---- builders ----------------------------------------------------------------------------------------------------------


def from_text_chords(text: str, beats_per_bar: int = 4, bpm: float | None = None) -> LeadSheet:
    """A chord sheet from typed text. Bars are separated by spaces or "|"; chords inside a bar by commas and share it equally.
    "Am F C,G" is three bars: Am; F; C then G for half a bar each. "N" is a bar with no chord. Raises ValueError for a
    name it cannot read (no silent guess)."""
    bars = [b for b in text.replace("|", " ").split() if b]
    if not bars:
        raise ValueError("no chords in the text")
    spb = STEPS_PER_BEAT * beats_per_bar
    chords: list[tuple[int, int, str]] = []
    for i, bar in enumerate(bars):
        names = bar.split(",")
        if spb % len(names):
            raise ValueError(f"{len(names)} chords do not divide a {spb}-step bar evenly: {bar!r}")
        each = spb // len(names)
        for j, raw in enumerate(names):
            name = normal_chord(raw)
            if name == "N" and raw.strip() != "N":
                raise ValueError(f"unknown chord {raw!r}")
            if name != "N":
                chords.append((i * spb + j * each, each, name))
    merged: list[tuple[int, int, str]] = []
    for c in chords:                                   # the same chord twice in a row is one chord
        if merged and merged[-1][2] == c[2] and merged[-1][0] + merged[-1][1] == c[0]:
            merged[-1] = (merged[-1][0], merged[-1][1] + c[1], c[2])
        else:
            merged.append(c)
    return LeadSheet(len(bars) * spb, beats_per_bar, bpm, [], merged, [])


def melody_from_contour(steps: np.ndarray, min_len: int = 1) -> list[tuple[int, int, int]]:
    """Notes from a per-step MIDI contour (NaN or None = no pitch): a run keeps going while the pitch stays within half a semitone
    of the run's first pitch, and its note is the median rounded."""
    x = np.array([np.nan if v is None else v for v in steps], float)
    notes, i, n = [], 0, len(x)
    while i < n:
        if not np.isfinite(x[i]):
            i += 1
            continue
        j = i + 1
        while j < n and np.isfinite(x[j]) and abs(x[j] - x[i]) < 0.75:
            j += 1
        if j - i >= min_len:
            notes.append((i, int(np.clip(round(float(np.median(x[i:j]))), 0, 127)), j - i))
        i = j
    return notes


def from_music_analysis(music: dict, beats_per_bar: int | None = None, bpm: float | None = None,
                        min_melody_steps: int = 2, min_chord_confidence: float = 0.0) -> LeadSheet:
    """A sheet from ``music.analyze_track``'s result (its saved ``music.json`` holds no lyrics). Chords come from its segments in
    beat order, melody from the vocal contour. Drums are added with ``drums_from_stem``."""
    bpb = beats_per_bar or int(music.get("beats_per_bar", 4))
    contour = music["melody"]["vocal_midi_per_step"]
    segs = music["chords"]["segments"]
    n_steps = max(len(contour), STEPS_PER_BEAT * sum(int(s["beats"]) for s in segs))
    chords, beat = [], 0
    for s in segs:
        o, ln = beat * STEPS_PER_BEAT, int(s["beats"]) * STEPS_PER_BEAT
        beat += int(s["beats"])
        name = normal_chord(s["chord"])
        if name != "N" and s.get("confidence", 1.0) >= min_chord_confidence:
            chords.append((o, ln, name))
    melody = [n for n in melody_from_contour(contour, min_melody_steps)]
    return LeadSheet(n_steps, bpb, bpm, melody, chords, [])


def drums_from_stem(pcm: np.ndarray, rate: int, beats: np.ndarray, n_steps: int | None = None) -> list[tuple[int, str]]:
    """Kick, snare and hat hits of a drum stem on the 16th grid of ``beats`` (seconds). Each onset goes to the nearest step and is
    named by its dominant band in the 60 ms after it. Two hits of one kind on one step count once."""
    from ..grid import drum_onsets            # deferred: keeps this module light for the pure-sheet uses
    x = np.asarray(pcm, np.float64)
    mono = x.mean(axis=1) if x.ndim == 2 else x
    times, _ = drum_onsets(mono, rate)
    beats = np.asarray(beats, float)
    if len(beats) < 2 or len(times) == 0:
        return []
    edges = np.append(beats, beats[-1] + float(np.median(np.diff(beats))))
    step_t = np.concatenate([np.linspace(a, b, STEPS_PER_BEAT, endpoint=False) for a, b in zip(edges[:-1], edges[1:])])
    limit = n_steps or len(step_t)
    hits: dict[tuple[int, str], None] = {}
    win = int(0.06 * rate)
    freqs = np.fft.rfftfreq(win, 1.0 / rate)
    for t in times:
        a = int(t * rate)
        seg = mono[a:a + win]
        if len(seg) < win // 2:
            continue
        mag = np.abs(np.fft.rfft(seg * np.hanning(len(seg)), win)) ** 2
        low, mid, high = (float(mag[(freqs >= lo) & (freqs < hi)].sum()) for lo, hi in
                          ((20, KICK_MAX_HZ), (KICK_MAX_HZ, SNARE_MAX_HZ), (HAT_MIN_HZ, rate / 2)))
        kind = "kick" if low >= max(mid, high) else ("hat" if high >= mid else "snare")
        s = int(np.argmin(np.abs(step_t - t)))
        if s < min(limit, len(step_t)) and abs(step_t[s] - t) < 0.5 * float(np.median(np.diff(step_t))):
            hits[(s, kind)] = None
    return sorted(hits)


# ---- MIDI bytes --------------------------------------------------------------------------------------------------------


def _vlq(v: int) -> bytes:
    out = [v & 0x7F]
    while v >> 7:
        v >>= 7
        out.append((v & 0x7F) | 0x80)
    return bytes(reversed(out))


def _track(events: list[tuple[int, bytes]]) -> bytes:
    """``events``: (absolute tick, raw event bytes) in any order; written in time order with the end-of-track last."""
    body, last = b"", 0
    for tick, raw in sorted(events, key=lambda e: (e[0], e[1][:2] == bytes([0xFF, 0x2F]))):
        body += _vlq(tick - last) + raw
        last = tick
    return b"MTrk" + struct.pack(">I", len(body)) + body


def _notes_track(name: str, notes: list[tuple[int, int, int, int]], n_steps: int) -> bytes:
    """``notes``: (onset step, length steps, pitch, channel)."""
    k = PPQ // STEPS_PER_BEAT
    ev: list[tuple[int, bytes]] = [(0, bytes([0xFF, 0x03, len(name)]) + name.encode("ascii"))]
    for o, ln, p, ch in notes:
        ev.append((o * k, bytes([0x90 | ch, p, 90])))
        ev.append(((o + ln) * k - (0 if ch == 9 else 1), bytes([0x80 | ch, p, 0])))
    ev.append((n_steps * k, bytes([0xFF, 0x2F, 0])))
    return _track(ev)


def _read_midi(data: bytes) -> tuple[list[tuple[str, int, int, int, int]], int | None, int | None, int]:
    """(notes as (track name, channel, onset step, length steps, pitch), first tempo in microseconds per beat, beats per bar,
    the last end-of-track step)."""
    if data[:4] != b"MThd" or len(data) < 14:
        raise ValueError("not a MIDI file")
    _, fmt, ntracks, division = struct.unpack(">IHHH", data[4:14])
    if fmt not in (0, 1) or division & 0x8000 or division == 0 or ntracks > 64:
        raise ValueError("unsupported MIDI timing or format")
    pos, notes, tempo, bpb, last_end = 14, [], None, None, 0
    for _ in range(ntracks):
        if data[pos:pos + 4] != b"MTrk" or pos + 8 > len(data):
            raise ValueError("bad MIDI track")
        size = struct.unpack(">I", data[pos + 4:pos + 8])[0]
        end = pos + 8 + size
        if end > len(data):
            raise ValueError("MIDI track runs past the file")
        i, tick, running, active, name = pos + 8, 0, 0, {}, ""
        while i < end:
            delta = 0
            for _b in range(4):
                if i >= end:
                    raise ValueError("MIDI track ends inside an event")
                c = data[i]
                i += 1
                delta = (delta << 7) | (c & 0x7F)
                if not c & 0x80:
                    break
            tick += delta
            if i >= end:
                break
            status = data[i]
            if status == 0xFF:
                kind, ln = data[i + 1], data[i + 2]
                payload = data[i + 3:i + 3 + ln]
                if kind == 0x51 and ln == 3 and tempo is None:
                    tempo = int.from_bytes(payload, "big")
                if kind == 0x58 and ln >= 2 and bpb is None:
                    bpb = payload[0]
                if kind == 0x03:
                    name = payload.decode("ascii", "replace")
                if kind == 0x2F:
                    last_end = max(last_end, (tick * STEPS_PER_BEAT * 2 + division) // (2 * division))
                i += 3 + ln
                continue
            if status in (0xF0, 0xF7):
                ln = data[i + 1]
                i += 2 + ln
                continue
            if status & 0x80:
                running = status
                i += 1
            elif not running:
                raise ValueError("MIDI data without a status byte")
            hi, ch = running & 0xF0, running & 0x0F
            width = 1 if hi in (0xC0, 0xD0) else 2
            args = data[i:i + width]
            i += width
            if len(args) < width:
                raise ValueError("MIDI event cut short")
            if hi == 0x90 and args[1] > 0:
                active.setdefault((ch, args[0]), []).append(tick)
            elif hi == 0x80 or (hi == 0x90 and args[1] == 0):
                starts = active.get((ch, args[0]))
                if starts:
                    a = starts.pop(0)
                    s0 = (a * STEPS_PER_BEAT * 2 + division) // (2 * division)
                    s1 = (tick * STEPS_PER_BEAT * 2 + division) // (2 * division)
                    notes.append((name, ch, s0, max(1, s1 - s0), args[0]))
        pos = end
    return notes, tempo, bpb, last_end
