"""Whether a harmony reading may drive a decision (DJAI-154, step 5).

Rules: an untrusted reading can never force a decision, and key distance alone never blocks (``PRODUCER-KNOWLEDGE.md``
section 11, study section 4). A pitch shift of at most 1 semitone is chosen from numbers, only when it clearly lowers a
trusted clash, and it comes after another pairing and a shorter overlap in the engine plan's order.

Why a gate: chord root is right 71 % of the time and key 72 % on GuitarSet's held-out players (``music.validate``), so a
single reading can't be taken at its word. The signals below come from the saved analysis of ``music``.

The four measured floors, through ``reading`` below, per clip on GuitarSet:
                        trusted clips   root    key     untrusted root  key
    players 00-02 (dev)     43 of 90    95.8 %  100 %   81.1 %          83.0 %
    players 03-05 (test)    34 of 90    91.6 %  94.1 %  58.8 %          58.9 %
The floors were picked on dev, but the search printed test beside it, so test is not a clean hold-out.

Limits: GuitarSet is solo guitar with no drums or singing, so these floors are not measured on the set's songs, and no
beat-aligned chord truth exists for those. The scale has no listener behind it. It reads ``music.clash``'s ``rub``, because the
critic's ``clash`` has a floor of about 40 under any two songs (its chord part saturates, see that module), which is why
PITCH_MIN_CLASH separated nothing on it. Passage chords are decoded fresh while the reading comes from the saved whole-song
analysis, so the two can differ.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from ..music import analyze_track
from ..music import chords as ch
from ..music.clash import DEFAULT_STEMS, Passage, clash, passage
from ..music.track import Track

MIN_CHORD_CONFIDENCE = 0.25     # GuitarSet dev players: floor picked on per-clip root recall
# GuitarSet dev: changes on a bar line track root recall (Spearman 0.60). Its leadsheets change about once a bar, so a song
# with two chords a bar can honestly fall under this.
MIN_CHANGE_AGREEMENT = 0.50
MIN_TONAL_FIT = 0.70            # GuitarSet dev: share of chord beats that act as chords of the song's key
MIN_KEY_MARGIN = 0.05           # GuitarSet dev: song key's evidence over its best rival, ``decode_key``
MIN_HARMONIC_SHARE = 0.50       # provisional, my first guess: GuitarSet is all harmonic, so it can't test this
MIN_BEATS_COMPARED = 8          # provisional, my first guess: under 2 bars together is too little to call a rub
PITCH_MIN_CLASH = 40.0          # provisional: first guess from chooser.py, no listener has rated the scale
PITCH_MIN_DROP = 12.0           # provisional: first guess from chooser.py, no listener has rated the scale
MAX_SHIFT = 1                   # semitones, engine plan section 4
BAR_LINE_S = 0.02               # a chord change this close to a bar line is on it: segments and bars share the beat grid
_STATE = {ch.chord_name(s): s for s in range(ch.NO_CHORD + 1)}


@dataclass(frozen=True)
class Reading:
    """How far one passage's harmony numbers can be believed. Heuristics, none a probability."""
    chord_confidence: float     # this passage: chord margin against its best rival, 0-1
    change_agreement: float     # this song: share of chord changes on a bar line
    tonal_fit: float            # this song: share of chord beats that fit its key
    key_margin: float           # this song: key evidence over the best rival key
    harmonic_share: float       # this passage: share of bars holding a chord

    def doubts(self) -> list[str]:
        checks = (("chord confidence", self.chord_confidence, MIN_CHORD_CONFIDENCE),
                  ("chord changes on the bar", self.change_agreement, MIN_CHANGE_AGREEMENT),
                  ("chords fitting the key", self.tonal_fit, MIN_TONAL_FIT),
                  ("key margin", self.key_margin, MIN_KEY_MARGIN),
                  ("harmonic bars", self.harmonic_share, MIN_HARMONIC_SHARE))
        return [f"{name} {value:.2f} under {floor}" for name, value, floor in checks if value < floor]


@dataclass(frozen=True)
class HarmonyPassage:
    audio: Passage | None       # None: nothing measured, so there is no clash to read
    reading: Reading


@dataclass(frozen=True)
class ClashView:
    value: float | None         # music.clash's rub, 0-100, a ranking and not a verdict; None when not measured
    trusted: bool
    why: str

    @property
    def rubs(self) -> bool:
        """The only form of this reading that may push a decision."""
        return self.trusted and self.value >= PITCH_MIN_CLASH


def reading(song: dict, bars: np.ndarray, start_bar: int, end_bar: int) -> Reading:
    """``song``: the result of ``music.analyze_track``. ``bars``: bar start times. Passage is ``[start_bar, end_bar)``."""
    segs = song["chords"]["segments"]
    t0, t1 = float(bars[start_bar]), float(bars[end_bar]) if end_bar < len(bars) else segs[-1]["end_s"]
    held = np.array([max(0.0, min(s["end_s"], t1) - max(s["start_s"], t0)) for s in segs])
    conf = np.array([s["confidence"] for s in segs])
    changes = np.array([s["start_s"] for s in segs[1:]])
    on_bar = np.abs(changes[:, None] - bars[None, :]).min(axis=1) <= BAR_LINE_S if changes.size else np.array([True])
    key = song["key"]["tonic_pc"] + (12 if song["key"]["mode"] == "minor" else 0)
    chord_beats = [(s["beats"], ch._KEY_FIT[key, _STATE[s["chord"]]] > 0) for s in segs if s["chord"] != "N"]
    in_key = sum(n for n, fits in chord_beats if fits) / max(sum(n for n, _ in chord_beats), 1)
    here = song["chords"]["per_bar"][start_bar:end_bar]
    return Reading(chord_confidence=float((conf * held).sum() / max(held.sum(), 1e-9)), change_agreement=float(on_bar.mean()),
                   tonal_fit=float(in_key), key_margin=float(song["key"]["margin"]),
                   harmonic_share=sum(c != "N" for c in here) / max(len(here), 1))


def read_passage(track: str | Path | Track, start_bar: int, end_bar: int, song: dict | None = None,
                 stems: tuple[str, ...] = DEFAULT_STEMS) -> HarmonyPassage:
    """A passage from a track's stems and saved analysis (``out/music_NN.json``), analysed fresh only if none is saved."""
    t = track if isinstance(track, Track) else Track.open(track)
    if song is None:
        saved = t.path.parent.parent / "out" / f"music_{t.path.name}.json"
        song = json.loads(saved.read_text(encoding="utf-8")) if saved.exists() else analyze_track(t.path)
    return HarmonyPassage(passage(t, start_bar, end_bar, stems), reading(song, t.bars, start_bar, end_bar))


def clash_view(passage_a: HarmonyPassage, passage_b: HarmonyPassage) -> ClashView:
    """The measured clash of two passages and whether it may drive a decision. Key distance is never part of it."""
    a, b = passage_a.audio, passage_b.audio
    if a is None or b is None or not a.states.size or not b.states.size:
        return ClashView(None, False, "no measured clash, and key distance alone never blocks")
    report = clash(a, b)
    value = report["rub"]
    doubts = [f"A: {d}" for d in passage_a.reading.doubts()] + [f"B: {d}" for d in passage_b.reading.doubts()]
    if report["beats_compared"] < MIN_BEATS_COMPARED:
        doubts.append(f"only {report['beats_compared']} beats sound together, under {MIN_BEATS_COMPARED}")
    if doubts:
        return ClashView(value, False, f"clash {value} not trusted: {'; '.join(doubts)}")
    key = report.get("camelot_distance_for_comparison")
    return ClashView(value, True, f"clash {value} from readings that pass every floor"
                     + ("" if key is None else f"; key distance {key} not used"))


def shift_decision(a: HarmonyPassage, b: HarmonyPassage) -> tuple[int, str]:
    """B's pitch shift, at most 1 semitone, and why. 0 unless a trusted clash clearly falls. Limits are provisional."""
    view = clash_view(a, b)
    if not view.trusted:
        return 0, f"no shift: {view.why}"
    if not view.rubs:
        return 0, f"no shift: clash {view.value} is under {PITCH_MIN_CLASH}"
    after = {s: clash(a.audio, b.audio, s)["rub"] for s in (-MAX_SHIFT, MAX_SHIFT)}
    best = min(after, key=after.get)
    drop = round(view.value - after[best], 1)
    if drop < PITCH_MIN_DROP:
        return 0, f"no shift: the best semitone lowers clash {view.value} by {drop}, under {PITCH_MIN_DROP}"
    return best, f"shift {best:+d}: clash {view.value} falls to {after[best]}, a drop of {drop}; limits provisional"
