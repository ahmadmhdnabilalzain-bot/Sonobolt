"""Predict before audio: from saved per-bar numbers, what will sound across a join, and which owner rules that breaks.

``predict(plan, song_a, song_b)`` says bar by bar which bass, drums, vocal and melody sound from each song, then derives
double-bass bars, stacked-voice bars, overlapping words, chord clash, level step, empty bars, whether effects end on the
one and whether a word gets cut. ``reject(prediction)`` names the owner rules a plan breaks. ``compare(prediction,
measured)`` reports each disagreement with the one render as a bug that names the fact or the rule. No score, no retry.

Method: the bar gains are read off ``mix/overlap.py`` and ``mix/seams.py``; "on" is the critic's own layer test (within
``LAYER_ON_DB`` of the part's full level and of the other deck, ``ears/transition_judge``), applied to bar levels of the
stems in ``structure_features.json``. A level is bar power plus a per-song offset to the song's LUFS.

Limits: bar power is not 3 s K-weighted loudness. No fader boost, limiter, EQ, key-rule mid cut or stretch is modelled.
A sweep moves only the bass here, and a fade counts 4 beats to the bar. Clash uses the chord and chroma parts of ``music.clash``: no spectrum is saved, so
roughness is left out, and nothing is rescaled for it: rescaling is what read 29 points over the render, as roughness is about 0
on real joins (0.001-0.07 of 1 on 9). What is left of the gap is that saved chroma is other + bass, where the critic's chroma also
hears the drums and the voice, which flatten it: up to 14 points. A bed without its melody reads as if it had one. A word cut reads
the vocal stem's level at the bar line, per beat, not ASR word edges: those miss a held note or a tail. Stems are HTDemucs readings and no threshold here has been heard. A trust below ``TRUST_MIN`` makes the
answer "unknown", and an unknown never rejects a plan. Chords carry their validated root accuracy, words and the grid only
heuristic numbers (median ASR probability, the grid's bar confidence), which are not probabilities.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import NamedTuple

import numpy as np

from .. import SAMPLE_RATE
from ..mix import effects as mix_effects
from ..mix.deck import Shape
from ..music import chords as ch
from ..music.clash import N_FFT, Passage, clash
from .rules import cuts_voice

UNKNOWN = "unknown"
PARTS = ("bass", "drums", "vocal", "melody")
TRUST_MIN = 0.5            # first guess: under this a fact is not used
CHORD_ROOT = 0.71          # reason.song.CHORD_ROOT: GuitarSet players 03-05, solo guitar. No per-song margin refines it
LAYER_ON_DB = {"melody": 12.0, "drums": 12.0, "bass": 8.0, "vocal": 15.0}    # the critic's, transition_judge.LAYER_ON_DB
FLOOR_DB = {"melody": -55.0, "drums": -55.0, "bass": -55.0, "vocal": -45.0}  # its absolute floors
BED_BASS_DB, BED_BASS_LATE_DB = -12.0, -30.0   # overlap.BASS_KNOB_MIN_DB, BASS_LATE_DB
BASS_HELD_DB = -24.0       # render.BASS_HELD_DB
LANDING_RISE_LU, LANDING_MAX_DB = 3.0, 5.0     # seams.LANDING_RISE_LU, LANDING_MAX_DB
FALL_DB = (0.0, -6.0, -18.0)   # overlap.BIG_GAP_LAST_BAR_DB, BIG_GAP_FALL_DB
SEAM_OUT_S, SEAM_IN_S = 9.5, 11.5   # seams.py: what the ride compares
RIDE_MIN_LU, RIDE_DEEP_LU = 1.0, 3.0
RIDE_UP_MAX_DB, RIDE_DOWN_MAX_DB = 4.0, 8.0
RIDE_HOLD_S, RIDE_BACK_DB_PER_BAR = SEAM_IN_S / 2 + 1.5, 0.5
SWEEP_BASS_SHARE = 0.35    # a 40-1800 Hz sweep passes 150 Hz about this far through
EMPTY_DB = 20.0            # first guess: a bar this far under the loud bars of what is playing reads as empty
LOOK_BARS = 8              # the critic's plain bars each side of a join

BASS_DOUBLE_MAX_BARS = 4   # Study rule 4 and its double_bass_stem row: 66 of 99 zones of 4+ bars within this. Not an owner number, and DJAI-068 asks for none
STEP_P90_LU = 4.8          # docs/TRANSITION-STUDY.md section 7
WORD_DB = -18.0            # vocal at the bar line against its own line: still singing (chooser.EXIT_WORD_DB)
OVERLAP_MIN_S = 0.1        # the 60 ms de-click of a pickup gate is not two voices
SPILL_DB = 6.0             # ears.fxcheck.SPILL_DB
NOTHING_DB = -90.0         # mix minus decks under this: nothing was added (a plain cut reads -120, a limiter in play does not)
TOLERANCE = {"double_bass_bars": 1.25, "stacked_voice_bars": 1, "chord_clash": 10.0, "stacked_clash": 10.0,
             "raw_step_lu": 1.5, "level_step_lu": 1.5, "empty_bars": 1}   # 1.25: the critic's grace; the rest, first guesses
MEASURES = ("double_bass_bars", "stacked_voice_bars", "words_overlap", "chord_clash", "stacked_clash", "raw_step_lu",
            "level_step_lu", "empty_bars", "effects_end_on_one", "word_cut")


class Fact(NamedTuple):
    """Same shape as ``reason.song.Fact``: use that once it is merged."""
    value: object
    confidence: float
    method: str


@dataclass(frozen=True)
class Song:
    name: str
    bars_s: np.ndarray             # bar starts, source seconds (one more than the bars)
    bar_trust: np.ndarray          # the grid's confidence per bar
    mix_db: np.ndarray             # per bar
    stems: Fact                    # {part: dB per bar}
    words: Fact                    # [(start_s, end_s, word, p)]
    chroma: Fact                   # (bars, 12, beats) of other + bass
    lufs_offset: float = 0.0       # bar power to LUFS, from the song's own loudness
    vocal_beats: np.ndarray | None = None    # vocal stem dB per beat
    beat_of_bar: np.ndarray | None = None    # index of each bar's first beat


def _power_mean(db) -> float:
    return float(10 * np.log10(np.mean(10 ** (np.asarray(db, float) / 10))))


def read_song(track_dir: str | Path) -> Song:
    """The saved analysis of one track. Stands in for ``reason.song.understand`` until that is merged."""
    t = Path(track_dir)

    def load(name):
        return json.loads((t / name).read_text(encoding="utf-8"))
    an, sf, asr, en, pr = load("analysis.json"), load("structure_features.json"), load("asr.json"), load("energy.json"), load("profile.json")
    n, db = int(sf["nbars"]), {k: np.asarray(v, float) for k, v in sf["db"].items()}
    stems = {"bass": db["bass"], "drums": db["drums"], "vocal": db["vocals"], "melody": db["other"]}
    sec = pr["section"]
    offset = float(en["features"]["lufs"]) - _power_mean(db["mix"][int(sec["first_bar"]):int(sec["end_bar"])])
    words = [(float(w["start"]), float(w["end"]), w["word"], float(w["p"])) for w in asr["words"]]
    trust_w = float(np.median([w[3] for w in words])) * float(asr.get("language_probability", 1.0)) if words else 0.0
    align = an["stems"]["alignment"]
    return Song(t.name, np.asarray(an["grid"]["bars"][:n + 1], float), np.asarray(an["grid"]["bar_confidence"][:n], float), db["mix"],
                Fact(stems, float(align["corr"]) if align.get("applied") else 0.5, f"bar levels of {an['stems']['model']} stems"),
                Fact(words, trust_w, f"{asr['model']}: median word probability x language probability"),
                Fact(np.asarray(sf["chroma"], float).reshape(n, -1, 12).transpose(0, 2, 1), CHORD_ROOT, "other + bass chroma per beat, chords decoded from it"),
                offset, *((np.asarray(sf["beat_db"]["vocals"], float), np.asarray(sf["downbeat_index"], int)) if "beat_db" in sf else ()))


# --------------------------------------------------------------------------- the plan
@dataclass(frozen=True)
class JoinPlan:
    """One join in saved numbers: the Shape, and which source bars play. A half-time song lists a bar once per global bar."""
    shape: Shape
    a_bars: tuple[int, ...]        # the outgoing song's bars up to the handover, the last one last
    b_bars: tuple[int, ...]        # the incoming song's bars from its line on
    b_under: tuple[int, ...] = ()  # its bars before the line: under the overlap, or its intro after a cut
    bed: dict | None = None        # {part: dB}: b_under is a bed of these parts. None: the song itself, vocal and all
    a_unit: int = 1                # global bars per native bar of the outgoing song
    pickup_s: float = 0.0          # the incoming line starts this early
    a_trim_db: float = 0.0
    b_trim_db: float = 0.0
    step_rule: str | None = None   # a stated rule that accepts a level step over the study's p90


@dataclass
class Row:
    bar: int                       # global bars from the handover
    a: dict[str, str]              # part: on, off or unknown
    b: dict[str, str]
    level_lufs: float | None = None


@dataclass
class Prediction:
    a: str
    b: str
    technique: str
    rows: list[Row]
    double_bass_bars: int | str
    stacked_voice_bars: int | str
    words_overlap: bool | str
    chord_clash: float | str | None      # None: nothing overlaps
    stacked_clash: float | str | None    # None: it overlaps. A cut: how far apart the harmony it must carry is
    raw_step_lu: float | str             # as the seam ride reads it
    level_step_lu: float | str           # after the ride, as the ear compares 8 bars each side
    empty_bars: int | str
    effects_end_on_one: bool
    effects_past_one_beats: float
    word_cut: bool | str
    step_rule: str | None = None
    notes: list[str] = field(default_factory=list)
    pickup_gated: bool = False     # the outgoing voice is faded out for the incoming pickup (``rules.cuts_voice``)


# --------------------------------------------------------------------------- gains
def _unit(x):
    return np.clip(x, 0.0, 1.0)


def _a_gain(s: Shape, t: np.ndarray, unit: int, gate_bars: float) -> dict[str, np.ndarray]:
    """The outgoing deck's linear gain per part at ``t`` bars from the handover (t < 0): ``_outgoing_release``, ``_cut_exit``."""
    n = int(s.overlap or 0)
    f0 = -unit if s.fade_beats is None else -s.fade_beats / 4.0
    fade = np.where(t > f0, 0.5 + 0.5 * np.cos(np.pi * _unit((t - f0) / -f0)), 1.0)
    g = {p: fade.copy() for p in PARTS}
    if n:
        if s.low_out_bars:
            k0, k1 = max(-n, -(s.low_out_bars + 2) * unit), -s.low_out_bars * unit
        else:
            k0, k1 = -n + int(round(4 * n / 8)), -n + int(round(6 * n / 8))
        g["bass"] *= np.cos(0.5 * np.pi * _unit((t - k0) / max(1e-6, k1 - k0)))
    else:
        if s.low_out_bars:
            g["bass"] *= (t < -s.low_out_bars * unit).astype(float)
        if s.sweep_bars:
            a = -s.sweep_bars * unit
            g["bass"] *= np.cos(0.5 * np.pi * _unit((t - a) / (-a * SWEEP_BASS_SHARE)))
        if s.stems_out_bars:
            a, b = -s.stems_out_bars[0] * unit, -s.stems_out_bars[1] * unit
            out = 1.0 - _unit((t - a) / (b - a)) ** 2
            g["drums"] *= out
            g["bass"] *= out
            fall = 10 ** (np.interp(t, (a, -unit, 0.0), FALL_DB) / 20)
            if s.hold != "melody":
                for p in ("drums", "bass", "melody"):
                    g[p] *= fall
            if s.hold != "vocal":
                g["vocal"] *= fall
    if s.stems_out_bars and s.hold and s.hold_lift_db:
        lift = 10 ** (np.interp(t, (-s.stems_out_bars[0] * unit, -unit), (0.0, s.hold_lift_db)) / 20)
        g["vocal" if s.hold == "vocal" else "melody"] *= lift
    if gate_bars:       # _pickup_gate: any singing over the incoming pickup is faded just before it
        g["vocal"] *= (t < -gate_bars).astype(float)
    return g


def _bed_bass_gain(s: Shape, t: np.ndarray) -> np.ndarray:
    """The incoming bass knob over the overlap: ``_intro_fader``."""
    n = int(s.overlap or 0)
    if s.bass_late:
        return np.where(t < -0.125, 10 ** (BED_BASS_LATE_DB / 20), 1.0)
    k0, k1 = -n + int(round(4 * n / 8)), -n + int(round(6 * n / 8))
    return 10 ** (BED_BASS_DB * (1 - _unit((t - k0) / max(1e-6, k1 - k0))) / 20)


def _bar_db(g: np.ndarray) -> float:
    return float(10 * np.log10(np.mean(g ** 2) + 1e-12))


def _sample(bar: int) -> np.ndarray:
    return bar + (np.arange(8) + 0.5) / 8


def _a_levels(p: JoinPlan, a: Song, r: int, gate_bars: float) -> dict[str, float] | None:
    """Part levels (dB, before trim) of the outgoing deck in global bar ``r`` from the handover. None: it isn't playing."""
    if r >= 0 or -r > len(p.a_bars):
        return None
    g = _a_gain(p.shape, _sample(r), p.a_unit, gate_bars)
    return {q: float(a.stems.value[q][p.a_bars[r]]) + _bar_db(g[q]) for q in PARTS}


def _b_source(p: JoinPlan, r: int) -> tuple[int, bool] | None:
    """(source bar, is it the bed) of the incoming deck in global bar ``r``. None: it isn't playing."""
    n, under = int(p.shape.overlap or 0), len(p.b_under)
    start = -n if n else 0          # after a cut its intro runs first, the line follows
    line_at = 0 if n else under
    if r >= line_at:
        i = r - line_at
        return (p.b_bars[i], False) if i < len(p.b_bars) else None
    if r < start or r - start >= under:
        return None
    return p.b_under[r - start], p.bed is not None


def _b_levels(p: JoinPlan, b: Song, r: int) -> dict[str, float] | None:
    src = _b_source(p, r)
    if src is None:
        return None
    bar, bed = src
    lv = {q: float(b.stems.value[q][bar]) for q in PARTS}
    if bed:
        lv = {q: lv[q] + p.bed[q] if q in p.bed else -120.0 for q in PARTS}
    if p.shape.overlap and r < 0:
        lv["bass"] += _bar_db(_bed_bass_gain(p.shape, _sample(r)))
    if not bed and not (r < 0) and r - (0 if p.shape.overlap else len(p.b_under)) < p.shape.bass_in_bars:     # render._bass_held
        lv["bass"] += BASS_HELD_DB
    return lv


def _lufs(song: Song, bar: int, lv: dict[str, float]) -> float:
    """Bar loudness with these part levels. The mix's own bar level keeps what summing the stems doesn't explain."""
    plain = 10 * math.log10(sum(10 ** (float(song.stems.value[q][bar]) / 10) for q in PARTS) + 1e-12)
    now = 10 * math.log10(sum(10 ** (v / 10) for v in lv.values()) + 1e-12)
    return now + (float(song.mix_db[bar]) - plain) + song.lufs_offset


# --------------------------------------------------------------------------- what follows from the bars
def _state(level: float, ref: float, other: float, part: str) -> str:
    on = level > FLOOR_DB[part] and level > ref - LAYER_ON_DB[part] and level > other - LAYER_ON_DB[part]
    return "on" if on else "off"


def _both(x: str, y: str) -> bool | None:
    """Three-valued AND: one side certainly off settles it even when the other is unknown."""
    if x == "off" or y == "off":
        return False
    return True if x == y == "on" else None


def count_both(rows: list[Row], part: str) -> tuple[int, bool]:
    """(bars certainly both on, whether any bar could not be told)."""
    v = [_both(r.a[part], r.b[part]) for r in rows]
    return sum(x is True for x in v), any(x is None for x in v)


def _tally(rows: list[Row], part: str) -> int | str:
    n, doubt = count_both(rows, part)
    return UNKNOWN if doubt else n


def _ride(step: float, bar_s: float) -> list[float]:
    """The seam ride's gain over the 8 bars after the handover: ``seam_ride``. A lift's peak cap isn't modelled."""
    if abs(step) <= RIDE_MIN_LU:
        return [0.0] * LOOK_BARS
    deep = abs(step) > RIDE_DEEP_LU
    gain = float(np.clip(math.copysign(1.0 if deep else 0.7, step) - step, -RIDE_DOWN_MAX_DB, RIDE_UP_MAX_DB))
    if deep:
        return [gain * max(0.0, 1 - i * RIDE_BACK_DB_PER_BAR / abs(gain)) for i in range(LOOK_BARS)]
    hold = int(math.ceil(RIDE_HOLD_S / bar_s)) + 1
    return [gain if i < hold else 0.0 for i in range(LOOK_BARS)]


def _passage(song: Song, bars: tuple[int, ...]) -> Passage:
    """A ``music.clash`` passage from saved chroma."""
    c = song.chroma.value[list(bars)]
    beats = c.shape[2]
    harm = np.concatenate(list(c), axis=1)
    all_h = 10 * np.log10(10 ** (song.stems.value["melody"] / 10) + 10 ** (song.stems.value["bass"] / 10) + 1e-12)
    level = np.repeat(all_h[list(bars)] - np.percentile(all_h, 95), beats)
    treble = np.log1p(ch.LOG_GAMMA * harm / (harm.max() + 1e-12))
    dec = ch.decode_chords({"treble": treble, "bass": harm / (harm.max(axis=0, keepdims=True) + 1e-9), "level_db": level},
                           np.arange(harm.shape[1]) % beats, beats)
    sq = harm ** 2
    return Passage(dec["states"], sq / (sq.sum(axis=0, keepdims=True) + 1e-12), np.zeros((N_FFT // 2 + 1, harm.shape[1])), level,
                   np.arange(harm.shape[1]) // beats)


def _clash(a: Song, ab: tuple[int, ...], b: Song, bb: tuple[int, ...], semitones: int, notes: list[str]) -> float | str:
    n = min(len(ab), len(bb))
    if not n:
        return UNKNOWN
    if min(a.chroma.confidence, b.chroma.confidence) < TRUST_MIN:
        notes.append(f"chord clash unknown: chord trust {a.chroma.confidence:.2f} on {a.name}, {b.chroma.confidence:.2f} on {b.name}")
        return UNKNOWN
    return round(float(clash(_passage(a, ab[-n:]), _passage(b, bb[:n]), semitones)["clash"]), 1)


def _exit_s(p: JoinPlan, a: Song) -> float:
    return float(a.bars_s[min(p.a_bars[-1] + 1, len(a.bars_s) - 1)])


def _word_cut(p: JoinPlan, a: Song, gate_s: float, notes: list[str]) -> bool | str:
    """Is the voice still sounding where the outgoing vocal ends: the handover, or a pickup's gate before it. The stem's level
    on the beat before that point, against its level over the last 2 bars: ASR word edges fall before held notes and tails."""
    if a.vocal_beats is None or a.beat_of_bar is None or a.stems.confidence < TRUST_MIN:
        notes.append(f"word cut unknown: no trusted vocal stem levels on {a.name}")
        return UNKNOWN
    if a.bar_trust[p.a_bars[-1]] < TRUST_MIN:
        notes.append(f"word cut unknown: {a.name}'s grid at bar {p.a_bars[-1]}")
        return UNKNOWN
    bar = p.a_bars[-1]
    b0 = int(a.beat_of_bar[bar])
    b1 = int(a.beat_of_bar[bar + 1]) if bar + 1 < len(a.beat_of_bar) else len(a.vocal_beats)
    bar_s = float(a.bars_s[bar + 1] - a.bars_s[bar])
    beat = max(b0, b1 - 1 - int(gate_s / (bar_s / max(1, b1 - b0))))
    line = a.vocal_beats[int(a.beat_of_bar[max(0, bar - 1)]):b1]
    return bool(a.vocal_beats[beat] > _power_mean(line) + WORD_DB)


def _words_overlap(p: JoinPlan, a: Song, b: Song, gate_s: float, notes: list[str]) -> bool | str:
    """Do sung words sound at once? In seconds around the handover, the two songs already beat-matched."""
    own_under = bool(p.shape.overlap) and p.bed is None and bool(p.b_under)
    if not own_under and (not p.pickup_s or (not p.shape.overlap and p.b_under)):
        return False                    # a bed has no voice; after a cut's intro a pickup is bars away
    if min(a.words.confidence, b.words.confidence) < TRUST_MIN:
        notes.append(f"overlapping words unknown: word trust {a.words.confidence:.2f} on {a.name}, {b.words.confidence:.2f} on {b.name}")
        return UNKNOWN
    exit_s, line_s = _exit_s(p, a), float(b.bars_s[p.b_bars[0]])
    lead = float(line_s - b.bars_s[p.b_under[0]]) if own_under else p.pickup_s
    wa = [(s - exit_s, min(e - exit_s, -gate_s)) for s, e, _, _ in a.words.value if s - exit_s < -gate_s]
    wb = [(s - line_s, min(e - line_s, 0.0)) for s, e, _, _ in b.words.value if s - line_s < 0 and e - line_s > -lead]
    return any(min(x1, y1) - max(x0, y0) >= OVERLAP_MIN_S for x0, x1 in wa for y0, y1 in wb)


def predict(plan: JoinPlan, song_a: Song, song_b: Song) -> Prediction:
    """What will sound across one join, from saved numbers only."""
    s, a, b = plan.shape, song_a, song_b
    n = int(s.overlap or 0)
    notes: list[str] = []
    a_bar_s = float(np.median(np.diff(a.bars_s[max(0, plan.a_bars[-1] - 8):plan.a_bars[-1] + 2]))) / plan.a_unit
    b_bar_s = float(np.median(np.diff(b.bars_s[plan.b_bars[0]:plan.b_bars[0] + 9])))
    # the line lands on the handover (not after a cut's intro): its pickup sounds in the bar before, and gates the outgoing voice
    pickup_on = bool(plan.pickup_s) and bool(n or not plan.b_under)
    gate_s = plan.pickup_s if pickup_on else 0.0
    gate = gate_s / a_bar_s
    ref_a = {q: float(np.percentile(a.stems.value[q], 90)) + plan.a_trim_db for q in PARTS}
    ref_b = {q: float(np.percentile(b.stems.value[q], 90)) + plan.b_trim_db for q in PARTS}
    a_loud = float(np.percentile(a.mix_db, 90)) + a.lufs_offset + plan.a_trim_db
    b_loud = float(np.percentile(b.mix_db, 90)) + b.lufs_offset + plan.b_trim_db
    rows, empties, empty_doubt = [], 0, False
    span = max(LOOK_BARS, n)
    for r in range(-span, span):
        la, lb, src_b = _a_levels(plan, a, r, gate), _b_levels(plan, b, r), _b_source(plan, r)
        a_ok = la is not None and a.bar_trust[plan.a_bars[r]] >= TRUST_MIN and a.stems.confidence >= TRUST_MIN
        b_ok = src_b is None or (b.bar_trust[src_b[0]] >= TRUST_MIN and b.stems.confidence >= TRUST_MIN)
        power = []
        if la is not None:
            power.append(_lufs(a, plan.a_bars[r], la) + plan.a_trim_db)
        if lb is not None:
            power.append(_lufs(b, src_b[0], lb) + plan.b_trim_db)
        if r == -1 and pickup_on:       # the line's pickup: its voice alone
            lb = {**(lb or {q: -120.0 for q in PARTS}), "vocal": float(b.stems.value["vocal"][plan.b_bars[0]])}
        row = Row(r, {}, {}, round(10 * math.log10(sum(10 ** (x / 10) for x in power)), 2) if power else None)
        for q in PARTS:
            va = -120.0 if la is None else la[q] + plan.a_trim_db
            vb = -120.0 if lb is None else lb[q] + plan.b_trim_db
            row.a[q] = "off" if la is None else _state(va, ref_a[q], vb, q) if a_ok else UNKNOWN
            row.b[q] = "off" if lb is None else _state(vb, ref_b[q], va, q) if b_ok else UNKNOWN
        empty_doubt = empty_doubt or not ((a_ok or la is None) and b_ok)
        loud = max(([a_loud] if la is not None else []) + ([b_loud] if src_b is not None else []), default=a_loud)
        empties += row.level_lufs is None or row.level_lufs < loud - EMPTY_DB
        rows.append(row)
    for part in ("bass", "vocal"):
        doubt = [r.bar for r in rows if _both(r.a[part], r.b[part]) is None]
        if doubt:
            notes.append(f"{part} on both sides unknown on bars {doubt}: low-trust grid or stems")

    # the level: what the ride reads, then what the ear compares
    raw, net = UNKNOWN, UNKNOWN
    window = [r for r in range(-n - LOOK_BARS, -n) if -r <= len(plan.a_bars)]
    if n:       # apply_rides: the last seconds before the overlap; after a cut, the 4 bars before the exit shape's first move
        a_ride = [r for r in range(-n - int(math.ceil(SEAM_OUT_S / a_bar_s)), -n) if -r <= len(plan.a_bars)]
    else:
        moves = max(s.sweep_bars, s.low_out_bars, s.stems_out_bars[0] if s.stems_out_bars else 0, 1) * plan.a_unit
        a_ride = [r for r in range(-moves - 4, -moves) if -r <= len(plan.a_bars)]
    if window and all(a.bar_trust[plan.a_bars[r]] >= TRUST_MIN for r in window) and b.bar_trust[list(plan.b_bars[:LOOK_BARS])].min() >= TRUST_MIN:
        def a_lufs(r):
            return _lufs(a, plan.a_bars[r], _a_levels(plan, a, r, gate)) + plan.a_trim_db

        def b_lufs(i):
            return float(b.mix_db[plan.b_bars[i]]) + b.lufs_offset + plan.b_trim_db
        ride_a = float(np.median([a_lufs(r) for r in a_ride]))
        raw = round(float(np.median([b_lufs(i) for i in range(min(len(plan.b_bars), int(math.ceil(SEAM_IN_S / b_bar_s))))])) - ride_a, 2)
        ride = _ride(raw, b_bar_s)
        post = [b_lufs(i) + ride[i] for i in range(min(LOOK_BARS, len(plan.b_bars)))]
        if s.stems_out_bars and post:      # seams.landing_ride: what lands is measured against the fall, and comes back slowly
            cut = min(max(0.0, post[0] - a_lufs(-1) - LANDING_RISE_LU), LANDING_MAX_DB)
            post = [x - max(0.0, cut - i * RIDE_BACK_DB_PER_BAR) for i, x in enumerate(post)]
        if not n and plan.b_under:      # a cut's intro: cut_intro_ride lays the bed at the outgoing level, the body follows
            post = ([ride_a] * len(plan.b_under) + post)[:LOOK_BARS]
        net = round(_power_mean(post) - _power_mean([a_lufs(r) for r in window]), 2)
    else:
        notes.append("level step unknown: low-trust grid on the bars it would read")

    if n:
        chord, stacked = _clash(a, plan.a_bars[-n:], b, plan.b_under[:n], s.semitones, notes), None
        if plan.bed is not None and plan.bed.get("melody", -120.0) <= -12.0:
            notes.append("clash reads the bed's chroma with its melody, though the plan has it down or out")
    else:
        chord, stacked = None, _clash(a, plan.a_bars[-LOOK_BARS:], b, plan.b_bars[:LOOK_BARS], s.semitones, notes)
    past = float(mix_effects.EFFECT_TAIL_BEATS) if s.echo or s.effect or s.sweep_bars else 0.0     # the number the mixer's echo uses
    return Prediction(a.name, b.name, s.technique, rows, _tally(rows, "bass"), _tally(rows, "vocal"), _words_overlap(plan, a, b, gate_s, notes),
                      chord, stacked, raw, net, UNKNOWN if empty_doubt else int(empties), past == 0.0, past,
                      _word_cut(plan, a, gate_s, notes), plan.step_rule, notes, pickup_on)


def summary(p: Prediction) -> dict:
    """The derived measures, for a manifest. No bars, no words."""
    return {**{m: getattr(p, m) for m in MEASURES}, "notes": p.notes}


# --------------------------------------------------------------------------- the owner's rules
def reject(prediction: Prediction) -> list[str]:
    """The owner rules this plan breaks, in words. An unknown breaks nothing: it is in ``prediction.notes``."""
    p, why = prediction, []
    voices, _ = count_both(p.rows, "vocal")
    if p.words_overlap is True or voices >= 2:     # one bar can hold a gated pickup with no word on a word
        why.append(f"DJAI-004: two lead vocals fight, {voices} bars of both voices" + (", words overlapping" if p.words_overlap is True else ""))
    if not p.effects_end_on_one:
        why.append(f"DJAI-058: an effect rings {p.effects_past_one_beats:g} beats past the one")
    if p.word_cut is True and cuts_voice(p.technique, p.pickup_gated):
        why.append(f"DJAI-004: a {p.technique.replace('_', ' ')} would chop the word still sounding at the "
                   + ("pickup" if p.pickup_gated else "bar line"))
    basses, _ = count_both(p.rows, "bass")
    if basses > BASS_DOUBLE_MAX_BARS:
        why.append(f"bass doubled for {basses} bars, over {BASS_DOUBLE_MAX_BARS}")
    if isinstance(p.level_step_lu, float) and abs(p.level_step_lu) > STEP_P90_LU and not p.step_rule:
        why.append(f"level step {p.level_step_lu:+.1f} LU is over the study's p90 of {STEP_P90_LU} LU, and no stated rule accepts it")
    return why


# --------------------------------------------------------------------------- after the one render
@dataclass(frozen=True)
class Difference:
    measure: str
    predicted: object
    measured: object
    suspect: str         # "fact" or "rule"
    why: str


SUSPECT = {"double_bass_bars": ("rule", "the knob timing read off the Shape, or the mixer's real bed levels"),
           "stacked_voice_bars": ("fact", "the vocal stem's bar levels or the pickup"),
           "words_overlap": ("fact", "the ASR word timing"),
           "chord_clash": ("fact", "chords and chroma from saved numbers, no roughness, the bed read with its melody"),
           "stacked_clash": ("fact", "chords and chroma from saved numbers, no roughness"),
           "raw_step_lu": ("fact", "bar levels and the per-song LUFS offset"),
           "empty_bars": ("rule", "the gains that fall or fade the bars"),
           "effects_end_on_one": ("rule", "the Shape's tail or the mixer's effect placement"),
           "word_cut": ("fact", "the vocal stem's per-beat level against the exit")}


def compare(prediction: Prediction, measured: dict) -> list[Difference]:
    """One ``Difference`` per measure where the two disagree. An unknown or an unmeasured value claims nothing."""
    out = []
    for name in MEASURES:
        pred, got = getattr(prediction, name), measured.get(name)
        if pred in (UNKNOWN, None) or got is None:
            continue
        if not (pred != got if isinstance(pred, bool) else abs(float(pred) - float(got)) > TOLERANCE[name]):
            continue
        if name == "level_step_lu":   # the ride's own reading agrees: then what moved it after that reading is the model's rule
            ride_ok = isinstance(prediction.raw_step_lu, float) and measured.get("raw_step_lu") is not None \
                and abs(prediction.raw_step_lu - measured["raw_step_lu"]) <= TOLERANCE["raw_step_lu"]
            suspect, why = ("rule", "the raw step agrees, so the ride or the exit shape's model") if ride_ok else ("fact", "the raw step is off as well: bar levels")
        else:
            suspect, why = SUSPECT[name]
        out.append(Difference(name, pred, got, suspect, why))
    return out


# --------------------------------------------------------------------------- one saved render: its report and critique
def _source_bar(track: dict, prepared: int) -> int | None:
    for seg in track["djedit"]["plan"]["segments"]:
        if seg.get("src_start_bar") is not None and seg["out_start_bar"] <= prepared < seg["out_end_bar"]:
            return int(seg["src_start_bar"]) + prepared - int(seg["out_start_bar"])
    return None


def plan_from_report(report: dict, k: int) -> JoinPlan:
    """Join ``k`` of a saved mix report as a plan: the Shape from the chooser's saved facts through today's chooser code."""
    from .. import chooser as C
    row = report["manifest"]["transition_chooser"]["joins"][k]
    if row["chosen"] in C.SHAPES:
        facts = {**row["facts"], "clash_shift": tuple(row["facts"]["clash_shift"]) if row["facts"].get("clash_shift") else None}
        shape = C.SHAPES[row["chosen"]](C.JoinFacts(**facts))
    else:
        shape = C.TEMPO_CUT
    shape = replace(shape, semitones=int(row.get("semitones") or 0), bass_in_bars=int(row.get("bass_in_bars") or 0))
    ta, tb, h = report["tracks"][k], report["tracks"][k + 1], report["handovers"][k]
    n = int(shape.overlap or 0)
    a_unit = int(h["overlap_fast_bars"] // h["overlap_native_bars_out"]) if n else 1
    b_unit = int(h["overlap_fast_bars"] // h["overlap_native_bars_in"]) if n else 1
    return plan_of(shape, ta, tb, a_unit, b_unit, float(ta["trim_db"]), float(tb["trim_db"]), key_rule_out=bool((tb.get("key_rule") or {}).get("other_applied")))


def plan_of(shape: Shape, ta: dict, tb: dict, a_unit: int, b_unit: int, a_trim: float, b_trim: float, *, key_rule_out: bool = False) -> JoinPlan:
    """One join as saved numbers, from the two decks' ``info`` (the same keys the report carries): before audio, or from a report."""
    n = int(shape.overlap or 0)
    exit_bar = int(ta["exit"]["prepared_bar"])
    a_native = [_source_bar(ta, p) for p in range(max(0, exit_bar - 24), exit_bar)]
    a_bars = tuple(x for x in a_native if x is not None for _ in range(a_unit))
    first = next(s for s in tb["djedit"]["plan"]["segments"] if s.get("src_start_bar") is not None)["out_start_bar"]
    b_native = [_source_bar(tb, p) for p in range(first, first + 2 * LOOK_BARS)]
    b_bars = tuple(x for x in b_native if x is not None for _ in range(b_unit))
    policy = {"full": 0.0, "other_down": -12.0, "drums_bass": None}[tb["bed_policy"]]
    other = -20.0 if key_rule_out or shape.bed_harmony_out else policy
    bed = {"drums": 0.0, "bass": 0.0, **({} if other is None else {"melody": other})}
    native_under = n // b_unit if n else int(shape.intro_bars)
    under = tuple(int(tb["donor_bar"]) + (8 - native_under + i) % 4 for i in range(native_under) for _ in range(b_unit))
    return JoinPlan(shape, a_bars, b_bars, under, bed, a_unit, float(tb.get("pickup_frames", 0) or 0) / SAMPLE_RATE, a_trim, b_trim)


def _empty_bars(env, report: dict, seam: dict, spans: dict) -> int:
    """Bars within 8 of the handover whose decks together sit ``EMPTY_DB`` under the loud bars of what plays."""
    bounds = np.asarray(report["bar_bounds_s"])
    g = int(np.searchsorted(bounds, float(seam["handover_s"]) - 1e-3))
    span = max(LOOK_BARS, int(seam["overlap_bars"]))
    count = 0
    for bar in range(max(0, g - span), min(len(bounds) - 1, g + span)):
        power, refs = [], []
        for k in (seam["out_index"], seam["in_index"]):
            full, off = env[f"deck{k}_full_db"], spans["decks"][k]["offset_frames"] / spans["rate"]
            i0, i1 = int(max(0.0, bounds[bar] - off) / 0.05), int(max(0.0, bounds[bar + 1] - off) / 0.05)
            seg = full[i0:i1]
            seg = seg[seg > -100]       # a deck past its end, or before its start, isn't playing
            if len(seg):
                power.append(_power_mean(seg))
                refs.append(float(np.percentile(full[full > -100], 90)))
        count += not power or 10 * math.log10(sum(10 ** (x / 10) for x in power)) < max(refs) - EMPTY_DB
    return count


def _tail_past_one(out_dir: Path, spans: dict, seam: dict, beat_s: float) -> dict:
    """Mix minus decks over 1.5 beats after the handover: an echo that rings on lives only there (``_big_gap_tail``), so the
    critic's deck signals can't hear it. In dB, with the same difference just before the handover beside it."""
    import soundfile as sf
    rate, ho = spans["rate"], float(seam["handover_s"])
    n = int(1.5 * beat_s * rate)
    out = {}
    for name, a in (("before", int(ho * rate) - 2 * n), ("after", int(ho * rate) + 1000)):
        mix = sf.read(str(out_dir / "mix.wav"), start=a, stop=a + n, dtype="float32", always_2d=True)[0].mean(axis=1)
        decks = np.zeros(n, np.float64)
        for d in spans["decks"]:
            i = a - d["offset_frames"]
            if i + n > 0 and i < d["frames"]:
                x = np.load(out_dir / d["track"], mmap_mode="r")
                lo, hi = max(0, i), min(d["frames"], i + n)
                decks[lo - i:hi - i] += np.asarray(x[lo:hi], np.float64)
        gain = float(mix @ decks / (decks @ decks + 1e-12))
        out[name] = round(10 * math.log10(np.mean((mix - gain * decks) ** 2) + 1e-12), 1)
    return out


def measured_from_saved(out_dir: str | Path, report: dict, critique: dict, k: int) -> dict:
    """What the one render measured at join ``k``. A missing value: nobody measured it."""
    d = Path(out_dir)
    j, seam = critique["transitions"]["joins"][k], critique["seams"][k]
    dims, m = j["dimensions"], seam.get("measures") or {}
    spans = json.loads((d / "deck_spans.json").read_text(encoding="utf-8"))
    ho = float(seam["handover_s"])
    fx = [f for f in critique["measures"]["fx"] if abs(float(f["end_s"]) - ho) < 0.5 and f.get("effect_added_db") is not None]
    bounds = np.asarray(report["bar_bounds_s"])
    beat_s = float(np.diff(bounds)[int(np.searchsorted(bounds, ho)) - 1]) / 4
    tail = _tail_past_one(d, spans, seam, beat_s)
    if seam["overlap_bars"]:         # a blend's rides and limiter leave a difference of their own: the critic's spill row decides
        on_one = not any(float(f["effect_added_db"]) > SPILL_DB for f in fx)
    else:                            # already a difference before the handover: a limiter is in play, and this can't tell
        on_one = None if tail["before"] > NOTHING_DB else tail["after"] <= NOTHING_DB
    cut_finding = any(f["code"] == "outgoing_word_cut_for_pickup" and (f.get("where") or {}).get("deck") == seam["out"]
                      and abs(float(f["time_s"]) - ho) < 4 for f in critique["findings"] + critique["advisory"])
    return {"double_bass_bars": m.get("double_bass_bars"),
            "stacked_voice_bars": dims["density"]["evidence"].get("two_vocal_bars"),
            "words_overlap": None if m.get("vocal_overlap_s") is None else float(m["vocal_overlap_s"]) >= OVERLAP_MIN_S,
            "chord_clash": dims["harmony"]["evidence"].get("clash"), "stacked_clash": dims["harmony"]["evidence"].get("stacked_clash"),
            "raw_step_lu": report["seam_ride"][k].get("step_lu"), "level_step_lu": dims["energy"]["evidence"].get("net_step_lu"),
            "empty_bars": _empty_bars(np.load(d / "deck_envelopes.npz"), report, seam, spans),
            "effects_end_on_one": on_one, "tail_db": tail,
            "word_cut": cut_finding or not report["manifest"]["transition_chooser"]["joins"][k]["facts"]["exit_line_clean"]}


def run_saved(out_dir: str | Path, tracks_dir: str | Path) -> list[dict]:
    """Predict and compare every join of one saved render. Reads only; renders nothing."""
    d = Path(out_dir)
    report = json.loads((d / "mix_report.json").read_text(encoding="utf-8"))
    critique = json.loads((d / "critique.json").read_text(encoding="utf-8"))
    rows = []
    for k, h in enumerate(report["handovers"]):
        p = predict(plan_from_report(report, k), read_song(Path(tracks_dir) / h["from"]), read_song(Path(tracks_dir) / h["to"]))
        got = measured_from_saved(d, report, critique, k)
        rows.append({"join": f"{h['from']} -> {h['to']}", "technique": p.technique, "prediction": p, "measured": got,
                     "differences": compare(p, got), "rejected": reject(p)})
    return rows


def main(out_dir: str, tracks_dir: str) -> None:
    rows = run_saved(out_dir, tracks_dir)
    tally = {m: [0, 0, 0] for m in MEASURES}        # agreed, disagreed, no claim or no measure
    for r in rows:
        p, bad = r["prediction"], {x.measure: x for x in r["differences"]}
        print(f"\n{r['join']} ({r['technique']})")
        for m in MEASURES:
            pv, gv = getattr(p, m), r["measured"].get(m)
            state = "MISS" if m in bad else "ok" if pv not in (UNKNOWN, None) and gv is not None else "--"
            tally[m][0 if state == "ok" else 1 if state == "MISS" else 2] += 1
            print(f"  {m:20} predicted {pv!s:8} measured {gv!s:8} {state}" + (f"  [{bad[m].suspect}: {bad[m].why}]" if m in bad else ""))
        print("  tail, mix minus decks dB:", r["measured"]["tail_db"])
        print("  rejected:", r["rejected"] or "no")
        for part in ("bass", "vocal"):
            print(f"  {part} a/b: " + " ".join(f"{x.bar}:{x.a[part][:2]}/{x.b[part][:2]}" for x in p.rows))
        for note in p.notes:
            print("  note:", note)
    print("\nmeasure                agreed/compared  (no claim or no measure)")
    for m, (ok, miss, none) in tally.items():
        print(f"  {m:20} {ok}/{ok + miss}  ({none})")


if __name__ == "__main__":
    import sys
    main(*sys.argv[1:3])
