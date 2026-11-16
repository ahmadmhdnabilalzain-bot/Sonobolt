"""The composer: conditioning in, an ``Arrangement`` (event list) out. Rules and seeded randomness, no model, no audio.

Method. The harmony is fixed first (given, or a style loop in the key). Energy per bar (given, or a section curve) decides which
layers play and how dense they are. Then each layer is written bar by bar from the preset's pattern tables:

* drums: one pattern variant per bar (bar 1 of a phrase is always the anchor variant, the last bar the turnaround variant, the
  bars between are picked by the seed), ghost notes at high energy, a fill in the last bar of most phrases, a crash and an
  impact where energy jumps, a riser over the build into a higher-energy phrase, a downlifter where it falls;
* bass: root, fifth and octave from the chord, pattern variants as for drums, a chromatic approach note into a chord change;
* chords: voicings chosen for the smallest movement from the last chord, rhythm variants per bar;
* arp: chord tones in a rotating direction, an octave higher in the last bar of a phrase;
* lead: a two-bar motif (rhythm plus contour in scale steps) realised on the chords, answered with a changed ending, and a
  second motif on alternate phrases; a lead melody in a given lead sheet is used as it is.

Every random choice comes from a generator seeded by (seed, layer name), so a layer does not change when another is switched
off, and the same seed gives the same arrangement.

Limits. 4/4 only. Harmony is triads and sevenths; the lead is a plain motif engine with no musical memory beyond two bars.
Rule-based music like this is correct on the grid and in key; whether it is pleasant is a listening question nobody has
answered yet.
"""
from __future__ import annotations

import zlib
from dataclasses import dataclass
from typing import Sequence

import numpy as np

from ...music.chords import ROOTS
from ..leadsheet import STEPS_PER_BEAT, LeadSheet, chord_pitch_classes, from_text_chords, normal_chord
from .events import DRUM_GM, TRACKS, Arrangement, Note
from .presets import BALADI, MODE_SCALE, SCALES, VEL, Preset, preset_for

BEATS_PER_BAR = 4
SPB = STEPS_PER_BEAT * BEATS_PER_BAR
MODES = ("minor", "major", "dorian", "phrygian_dominant")
SECTION_CYCLE = (0.35, 0.6, 0.8, 0.95, 0.9, 0.5, 0.8, 1.0, 0.95, 0.4)
BASS_LOW = 28                      # E1: the bass sits in the octave from here
LEAD_LOW, LEAD_HIGH = 64, 86


@dataclass(frozen=True)
class Conditioning:
    """What the composer is told. Everything but ``style`` has a default.

    ``key``: "A", "F#", "Bb", "A minor", "Am"; None takes it from the first chord of ``progression``, else A. ``mode``: one of
    ``MODES``; None takes it from ``key`` ("Am"), else the preset's. ``progression``: text as ``leadsheet.from_text_chords``
    reads it ("Am F C G", "C,G Am F"), a ``LeadSheet`` (its chords, and its melody as the lead line), or a list of chord names
    (one per bar); it loops to fill ``bars``. ``energy``: per-bar values 0-1 (any length: resampled to ``bars``) or None for the
    style's section curve. ``target_grid``: downbeat times in seconds of a song to sit under; sets the tempo and the bar times of
    the render. ``rhythm``: Arabic preset only, "maqsum" (default), "baladi" or "mixed". ``tracks``: parts to write.
    """
    style: str = "house"
    bpm: float | None = None
    key: str | None = None
    mode: str | None = None
    bars: int = 16
    progression: str | LeadSheet | Sequence[str] | None = None
    energy: Sequence[float] | None = None
    target_grid: Sequence[float] | None = None
    rhythm: str | None = None
    tracks: tuple[str, ...] = TRACKS
    seed: int = 0


def parse_key(key: str | None, mode: str | None) -> tuple[int | None, str | None]:
    """(tonic pitch class, mode) from "A", "F# minor", "Bbm", "C major"; Nones where the text says nothing."""
    if not key:
        return None, mode
    s = key.strip()
    root = s[0].upper() + (s[1] if len(s) > 1 and s[1] in "#b" else "")
    rest = s[len(root):].strip().lower()
    root = {"C#": "Db", "D#": "Eb", "G#": "Ab", "A#": "Bb", "Gb": "F#"}.get(root, root)
    if root not in ROOTS:
        raise ValueError(f"unknown key {key!r}")
    parsed = None
    if rest in ("m", "min", "minor"):
        parsed = "minor"
    elif rest in ("", "maj", "major"):
        parsed = "major" if rest else None
    elif rest in MODES:
        parsed = rest
    else:
        raise ValueError(f"unknown mode in key {key!r}")
    return ROOTS.index(root), mode or parsed


def _rng(seed: int, name: str) -> np.random.Generator:
    return np.random.default_rng([int(seed) & 0xFFFFFFFF, zlib.crc32(name.encode())])


# ---- harmony ---------------------------------------------------------------------------------------------------------

def _harmony(cond: Conditioning, pre: Preset, key_pc: int, mode: str, bars: int) -> list[tuple[int, int, str]]:
    """Chord events (step, length, name) covering every bar."""
    prog = cond.progression
    if isinstance(prog, str):
        prog = from_text_chords(prog)
    if isinstance(prog, LeadSheet):
        sheet = prog
        if not sheet.chords:
            raise ValueError("the lead sheet has no chords")
        return _loop_chords(sorted(sheet.chords), sheet.n_steps, bars * SPB)
    if prog is not None:
        names = [normal_chord(c) for c in prog]
        if not names or "N" in names:
            raise ValueError("progression needs chord names the engine knows")
        return _merge([(b * SPB, SPB, names[b % len(names)]) for b in range(bars)])
    rng = _rng(cond.seed, "harmony")
    loops = pre.progressions[mode]
    loop = loops[int(rng.integers(len(loops)))]
    out = []
    for b in range(bars):
        bar = loop[b % len(loop)]
        names = [ROOTS[(key_pc + off) % 12] + q for off, q in bar]
        if (b // len(loop)) % 2 == 1 and b % len(loop) == len(loop) - 1 and len(names) == 1 and rng.random() < 0.5:
            names = [ROOTS[(key_pc + 7) % 12] + ("7" if mode != "major" else "")]    # second time round: end on the dominant
        each = SPB // len(names)
        out += [(b * SPB + i * each, each, n) for i, n in enumerate(names)]
    return _merge(out)


def _loop_chords(chords: list[tuple[int, int, str]], src_steps: int, n_steps: int) -> list[tuple[int, int, str]]:
    out = []
    for rep in range(-(-n_steps // src_steps)):
        for o, ln, name in chords:
            a, b = o + rep * src_steps, min(o + ln + rep * src_steps, n_steps)
            if a < n_steps:
                out.append((a, b - a, name))
    if out and out[0][0] > 0:                         # a sheet that starts late: its first chord covers the gap
        out[0] = (0, out[0][1] + out[0][0], out[0][2])
    filled, pos = [], 0
    for o, ln, name in out:                           # holes after a chord are held by it
        if o > pos and filled:
            po, pl, pn = filled[-1]
            filled[-1] = (po, pl + o - pos, pn)
        filled.append((o, ln, name))
        pos = o + ln
    if filled and pos < n_steps:
        po, pl, pn = filled[-1]
        filled[-1] = (po, pl + n_steps - pos, pn)
    return _merge(filled)


def _merge(chords: list[tuple[int, int, str]]) -> list[tuple[int, int, str]]:
    out: list[tuple[int, int, str]] = []
    for c in chords:
        if out and out[-1][2] == c[2] and out[-1][0] + out[-1][1] == c[0]:
            out[-1] = (out[-1][0], out[-1][1] + c[1], c[2])
        else:
            out.append(c)
    return out


def _chord_at(chords: list[tuple[int, int, str]], step: int) -> str:
    for o, ln, name in chords:
        if o <= step < o + ln:
            return name
    return chords[-1][2]


def _root_pc(name: str) -> int:
    return chord_pitch_classes(name)[0]


# ---- energy and sections -----------------------------------------------------------------------------------------------

def energy_curve(bars: int, phrase_bars: int, given: Sequence[float] | None) -> list[float]:
    if given is not None and len(given):
        g = np.clip(np.asarray(given, float), 0.0, 1.0)
        if len(g) == 1:
            return [float(g[0])] * bars
        return [float(v) for v in np.interp(np.linspace(0, len(g) - 1, bars), np.arange(len(g)), g)]
    n_phr = -(-bars // phrase_bars)
    if n_phr == 1:
        base = [0.7]
    elif n_phr == 2:
        base = [0.5, 0.85]
    elif n_phr == 3:
        base = [0.4, 0.7, 0.95]
    else:
        base = [SECTION_CYCLE[i % len(SECTION_CYCLE)] for i in range(n_phr)]
        if n_phr >= 6:
            base[-1] = 0.45                              # a long piece ends on an outro
    out = []
    for b in range(bars):
        p, i = divmod(b, phrase_bars)
        out.append(float(np.clip(base[p] + 0.06 * (i / max(1, phrase_bars - 1) - 0.5), 0.0, 1.0)))
    return out


def _sections(energy: list[float], phrase_bars: int) -> list[tuple[int, int, str]]:
    out, bars = [], len(energy)
    for p in range(-(-bars // phrase_bars)):
        a, ln = p * phrase_bars, min(phrase_bars, bars - p * phrase_bars)
        e = float(np.mean(energy[a:a + ln]))
        prev = float(np.mean(energy[a - phrase_bars:a])) if p else None
        if p == 0:
            label = "intro" if e < 0.6 else "main"
        elif e >= 0.85:
            label = "drop"
        elif prev is not None and e < prev - 0.2:
            label = "breakdown"
        elif p == -(-bars // phrase_bars) - 1 and e < 0.5:
            label = "outro"
        else:
            label = "groove" if e < 0.75 else "build"
        out.append((a, ln, label))
    return out


# ---- helpers for layers ------------------------------------------------------------------------------------------------

def _pick_variant(rng: np.random.Generator, n: int, bar_in_phrase: int, pb: int) -> int:
    if n == 1 or bar_in_phrase == 0:
        return 0
    if bar_in_phrase == pb - 1:
        return n - 1
    return int(rng.integers(n))


def _bass_pitch(pc: int, add: int = 0) -> int:
    p = BASS_LOW + ((pc - BASS_LOW) % 12)
    return p + add


def _voicing(pcs: Sequence[int], prev: list[int] | None) -> list[int]:
    cands = []
    for rot in range(len(pcs)):
        order = list(pcs[rot:]) + list(pcs[:rot])
        cur, notes = 52, []
        for pc in order:
            p = cur + ((pc - cur) % 12)
            notes.append(p)
            cur = p + 1
        for shift in (-12, 0, 12):
            v = [n + shift for n in notes]
            if 48 <= v[0] and v[-1] <= 79:
                cands.append(v)
    ref = prev if prev else [60 + i * 4 for i in range(len(pcs))]

    def cost(v: list[int]) -> float:
        a, b = sorted(v), sorted(ref)
        m = min(len(a), len(b))
        move = sum(abs(a[-m + i] - b[-m + i]) for i in range(m)) / m
        return move + 0.15 * abs(np.mean(v) - 62)
    return min(cands, key=cost)


# ---- drums -------------------------------------------------------------------------------------------------------------

def _drums(pre: Preset, cond: Conditioning, energy: list[float], bars: int) -> list[Note]:
    rng = _rng(cond.seed, "drums")
    notes: list[Note] = []
    pb = pre.phrase_bars
    for bar in range(bars):
        e = energy[bar]
        phrase, bip = divmod(bar, pb)
        last_bar_of_phrase = bip == pb - 1 and bar + 1 < bars + 1
        nxt = energy[bar + 1] if bar + 1 < bars else e
        fill = last_bar_of_phrase and (nxt >= e or rng.random() < 0.55) and e >= 0.3
        fill_from = SPB
        fill_kind = ""
        if fill:
            fill_kind = ("roll", "run", "gap")[int(rng.integers(3))]
            fill_from = {"roll": 8, "run": 12, "gap": 8}[fill_kind]
        tables = dict(pre.drums)
        if pre.name == "arabic_pop":
            mode = cond.rhythm or "maqsum"
            if mode == "baladi" or (mode == "mixed" and phrase % 2 == 1):
                tables.update(BALADI)
        for voice, variants in tables.items():
            if e < pre.drum_min_energy.get(voice, 0.0):
                continue
            pat = variants[_pick_variant(rng, len(variants), bip, pb)]
            for s, ch in enumerate(pat):
                if ch == ".":
                    continue
                if s >= fill_from and (voice not in ("kick", "dum") or fill_kind == "gap"):
                    continue
                vel = VEL[ch] * (0.72 + 0.28 * e) * (1.0 + float(rng.uniform(-0.06, 0.06)))
                notes.append(Note("drums", bar * SPB + s, 1, DRUM_GM[voice], float(np.clip(vel, 0.05, 1.0)), voice))
        # extra ghost 16ths on the closed hat when the energy is high
        hv = "hat" if "hat" in tables else ("ka" if "ka" in tables else None)
        if hv and e >= 0.6:
            taken = {n.step for n in notes if n.voice == hv and n.step // SPB == bar}
            for s in range(1, SPB, 2):
                if s < fill_from and bar * SPB + s not in taken and rng.random() < 0.16:
                    notes.append(Note("drums", bar * SPB + s, 1, DRUM_GM[hv], 0.3 * (0.8 + 0.2 * e), hv))
        if fill:
            notes += _fill(pre, rng, bar, fill_kind, fill_from, e)
        if bip == 0 and bar > 0 and energy[bar] - energy[bar - 1] >= 0.12:
            notes.append(Note("drums", bar * SPB, 4, DRUM_GM["crash"], 0.85, "crash"))
    return notes


def _fill(pre: Preset, rng: np.random.Generator, bar: int, kind: str, start: int, e: float) -> list[Note]:
    v = pre.fill_voices
    base = bar * SPB
    out: list[Note] = []
    if kind == "roll":
        steps = list(range(start, SPB, 2)) + [s for s in range(SPB - 4, SPB) if s % 2 == 1]
        for i, s in enumerate(steps):
            out.append(Note("drums", base + s, 1, DRUM_GM[v[0]], float(0.4 + 0.55 * (i + 1) / len(steps)) * (0.8 + 0.2 * e), v[0]))
    elif kind == "run":
        for i, s in enumerate(range(start, SPB)):
            voice = v[1] if i % 3 != 2 else v[2 % len(v)]
            out.append(Note("drums", base + s, 1, DRUM_GM[voice], 0.55 + 0.4 * i / max(1, SPB - start), voice))
    else:                                                # "gap": air, then one hit just before the downbeat
        out.append(Note("drums", base + SPB - 2, 1, DRUM_GM[v[0]], 0.8, v[0]))
        out.append(Note("drums", base + SPB - 1, 1, DRUM_GM[v[-1]], 0.6, v[-1]))
    return out


# ---- fx ----------------------------------------------------------------------------------------------------------------

def _fx(pre: Preset, energy: list[float], bars: int) -> list[Note]:
    out: list[Note] = []
    pb = pre.phrase_bars
    for bar in range(0, bars, pb):
        end = min(bar + pb, bars)
        if end >= bars:
            break
        cur, nxt = float(np.mean(energy[bar:end])), energy[end]
        if nxt - cur >= 0.12:
            n = 2 if pb >= 4 else 1
            out.append(Note("fx", (end - n) * SPB, n * SPB, 60, 0.8, "riser"))
            out.append(Note("fx", end * SPB, 2 * SPB, 36, 0.9, "impact"))
        elif cur - nxt >= 0.25:
            out.append(Note("fx", end * SPB, SPB, 60, 0.7, "downlifter"))
    return out


# ---- bass, chords, arp -------------------------------------------------------------------------------------------------

def _bass(pre: Preset, cond: Conditioning, chords, energy: list[float], bars: int) -> list[Note]:
    rng = _rng(cond.seed, "bass")
    out: list[Note] = []
    pb = pre.phrase_bars
    for bar in range(bars):
        if energy[bar] < pre.layer_energy.get("bass", 0.0):
            continue
        bip = bar % pb
        pat = pre.bass[_pick_variant(rng, len(pre.bass), bip, pb)]
        hits = [(s, ch) for s, ch in enumerate(pat) if ch != "."]
        for i, (s, ch) in enumerate(hits):
            step = bar * SPB + s
            pc = _root_pc(_chord_at(chords, step))
            pcs = chord_pitch_classes(_chord_at(chords, step))
            pitch = _bass_pitch(pc)
            if ch == "5" and len(pcs) > 2:
                pitch = _bass_pitch(pc, 7)
            elif ch == "8":
                pitch = _bass_pitch(pc, 12)
            end = hits[i + 1][0] if i + 1 < len(hits) else SPB
            ln = max(1, end - s - (1 if pre.bass_voice == "sub" and end - s > 1 else 0))
            if pre.bass_voice == "sub808":
                ln = max(1, end - s)
            vel = (1.0 if ch in "x58" else VEL.get(ch, 0.8)) * (0.8 + 0.2 * energy[bar])
            if pre.bass_voice == "sub" and bar % pb == 0 and s == 0:
                vel = min(1.0, vel + 0.05)
            # a chord change inside the bar cuts the note and re-roots the rest
            out.append(Note("bass", step, ln, pitch, float(np.clip(vel, 0.1, 1.0)), pre.bass_voice))
        # approach note into the next chord's root when the harmony changes at the bar line
        if bar + 1 < bars:
            here, there = _chord_at(chords, (bar + 1) * SPB - 1), _chord_at(chords, (bar + 1) * SPB)
            free = all(n.step != (bar + 1) * SPB - 1 for n in out if n.track == "bass")
            if here != there and free and rng.random() < 0.4 and energy[bar] >= 0.5:
                tgt = _bass_pitch(_root_pc(there))
                out.append(Note("bass", (bar + 1) * SPB - 1, 1, tgt + (1 if rng.random() < 0.5 else -1), 0.7, pre.bass_voice))
                # the preceding note must end before the approach
                out = [Note(n.track, n.step, min(n.length, (bar + 1) * SPB - 1 - n.step), n.pitch, n.vel, n.voice)
                       if n.track == "bass" and n.step < (bar + 1) * SPB - 1 < n.step + n.length else n for n in out]
    return out


def _chords(pre: Preset, cond: Conditioning, chords, energy: list[float], bars: int) -> list[Note]:
    rng = _rng(cond.seed, "chords")
    out: list[Note] = []
    prev: list[int] | None = None
    pb = pre.phrase_bars
    for bar in range(bars):
        if energy[bar] < pre.layer_energy.get("chords", 0.0):
            continue
        pat = pre.chord_rhythm[_pick_variant(rng, len(pre.chord_rhythm), bar % pb, pb)]
        base = bar * SPB
        marks = sorted({s for s, ch in enumerate(pat) if ch != "."} | {o - base for o, _, _ in chords if base < o < base + SPB}
                       | ({0} if all(base != o for o, _, _ in chords) and "x" not in pat[:1] and pre.chord_voice == "pad" else set()))
        if not marks:
            continue
        for i, s in enumerate(marks):
            end = marks[i + 1] if i + 1 < len(marks) else SPB
            name = _chord_at(chords, base + s)
            pcs = list(chord_pitch_classes(name))
            if energy[bar] >= 0.8 and len(pcs) == 4:
                pcs.append((pcs[0] + 2) % 12)                          # the ninth over a seventh chord at high energy
            v = _voicing(pcs, prev)
            prev = v
            ln = end - s
            if pre.chord_voice in ("stab", "piano", "ep") and ln > 4:
                ln = max(2, ln // 2)
            vel = (0.7 + 0.15 * float(rng.random())) * (0.75 + 0.25 * energy[bar])
            for p in v:
                out.append(Note("chords", base + s, ln, p, float(np.clip(vel, 0.1, 1.0)), pre.chord_voice))
    return out


def _arp(pre: Preset, cond: Conditioning, chords, energy: list[float], bars: int) -> list[Note]:
    if pre.arp_voice is None:
        return []
    rng = _rng(cond.seed, "arp")
    out: list[Note] = []
    pb = pre.phrase_bars
    direction = 0
    for bar in range(bars):
        if energy[bar] < pre.layer_energy.get("arp", 0.5):
            continue
        bip = bar % pb
        if bip == 0:
            direction = int(rng.integers(3))                  # 0 up, 1 up-down, 2 skipping
        for s in range(0, SPB, pre.arp_step):
            step = bar * SPB + s
            pcs = chord_pitch_classes(_chord_at(chords, step))
            tones = sorted(60 + ((pc - 60) % 12) + 12 * o for o in (0, 1) for pc in pcs)
            i = s // pre.arp_step
            if direction == 0:
                k = i % len(tones)
            elif direction == 1:
                cyc = tones + tones[-2:0:-1]
                k = i % len(cyc)
                p = cyc[k]
                out.append(Note("arp", step, pre.arp_step, p + (12 if bip == pb - 1 else 0), 0.55 + 0.25 * (s % 8 == 0), pre.arp_voice))
                continue
            else:
                k = (i * 2 + (i // 4)) % len(tones)
            p = tones[k] + (12 if bip == pb - 1 else 0)
            out.append(Note("arp", step, pre.arp_step, p, 0.55 + 0.25 * (s % 8 == 0), pre.arp_voice))
    return out


# ---- lead --------------------------------------------------------------------------------------------------------------

def _motif(rng: np.random.Generator, pre: Preset) -> tuple[list[tuple[int, int]], list[int]]:
    """(rhythm as (onset, length) over two bars, contour as scale-step moves between notes)."""
    cand = [0, 2, 4, 6, 8, 10, 12, 14, 16, 18, 20, 22, 24, 26, 28, 30]
    if pre.name == "boom_bap" or pre.name == "amapiano":
        cand = [0, 3, 6, 8, 11, 14, 16, 19, 22, 24, 27, 30]
    n = int(rng.integers(5, 8))
    onsets = sorted({0, *[int(c) for c in rng.choice(cand[1:], size=n, replace=False)]})
    rhythm = []
    for i, o in enumerate(onsets):
        nxt = onsets[i + 1] if i + 1 < len(onsets) else 32
        gap = nxt - o
        rhythm.append((o, int(min(max(1, gap - (1 if gap > 2 else 0)), 6 if pre.lead_scale == "hijaz" else 4) if i + 1 < len(onsets) else min(gap, 8))))
    moves = [int(m) for m in rng.choice([-2, -1, -1, 0, 1, 1, 2, 3], size=len(rhythm) - 1)]
    return rhythm, moves


def _lead(pre: Preset, cond: Conditioning, chords, energy: list[float], bars: int, key_pc: int, mode: str,
          given: LeadSheet | None) -> list[Note]:
    if given is not None and given.melody:
        n_src = given.n_steps
        out = []
        for rep in range(-(-bars * SPB // n_src)):
            for o, p, ln in given.melody:
                a = o + rep * n_src
                if a < bars * SPB:
                    out.append(Note("lead", a, min(ln, bars * SPB - a), p, 0.8, pre.lead_voice))
        return out
    rng = _rng(cond.seed, "lead")
    scale_name = pre.lead_scale if pre.lead_scale in SCALES else MODE_SCALE[mode]
    if mode == "major" and scale_name == "minor_pent":
        scale_name = "major_pent"
    if mode == "minor" and scale_name == "major_pent":
        scale_name = "minor_pent"
    scale = [p for p in range(LEAD_LOW, LEAD_HIGH + 1) if (p - key_pc) % 12 in SCALES[scale_name]]
    motifs = [_motif(rng, pre), _motif(rng, pre)]
    out: list[Note] = []
    pb = pre.phrase_bars
    last = scale[len(scale) // 2]
    for bar in range(0, bars, 2):
        if energy[bar] < pre.layer_energy.get("lead", 0.7):
            continue
        phrase, bip = divmod(bar, pb)
        rhythm, moves = motifs[phrase % 2 if len(motifs) > 1 else 0]
        answer = bip >= 2                                          # the second half of the phrase answers the first
        mv = list(moves)
        if answer and len(mv) >= 2:
            mv[-2:] = [-m if m else 1 for m in mv[-2:]]
        idx = min(range(len(scale)), key=lambda i: abs(scale[i] - last))
        for k, (o, ln) in enumerate(rhythm):
            if bar * SPB + o >= bars * SPB:
                break
            if k:
                idx = int(np.clip(idx + mv[k - 1], 0, len(scale) - 1))
            step = bar * SPB + o
            pcs = set(chord_pitch_classes(_chord_at(chords, step)))
            if o % 4 == 0 or k == len(rhythm) - 1:                  # strong beats and the last note land on chord tones
                near = [j for j in range(max(0, idx - 2), min(len(scale), idx + 3)) if scale[j] % 12 in pcs]
                if near:
                    idx = min(near, key=lambda j: abs(j - idx))
            out.append(Note("lead", step, ln, scale[idx], float(0.7 + 0.2 * (o % 8 == 0)) * (0.8 + 0.2 * energy[bar]), pre.lead_voice))
        last = scale[idx]
    return out


# ---- the entry point -----------------------------------------------------------------------------------------------------

def compose(cond: Conditioning) -> Arrangement:
    """Write an arrangement. Raises ValueError for an unknown style, a bad key or progression, or ``bars`` < 1."""
    pre = preset_for(cond.style)
    if cond.bars < 1:
        raise ValueError("bars must be at least 1")
    bars = int(cond.bars)
    bad = set(cond.tracks) - set(TRACKS)
    if bad:
        raise ValueError(f"unknown tracks {sorted(bad)}")
    key_pc, mode = parse_key(cond.key, cond.mode)
    prog = cond.progression
    if isinstance(prog, str):
        prog = from_text_chords(prog)
    first = None
    if isinstance(prog, LeadSheet) and prog.chords:
        first = min(prog.chords)[2]
    elif prog is not None and not isinstance(prog, LeadSheet) and len(prog):
        first = normal_chord(prog[0])
    if key_pc is None:
        if first and first != "N":
            key_pc = _root_pc(first)
            mode = mode or ("minor" if chord_pitch_classes(first)[1:2] == ((key_pc + 3) % 12,) else "major")
        else:
            key_pc = ROOTS.index("A")
    mode = mode or pre.mode
    if mode not in MODES:
        raise ValueError(f"unknown mode {mode!r}; known: {MODES}")
    bpm = cond.bpm if cond.bpm else pre.bpm
    if cond.target_grid is not None:
        g = np.asarray(cond.target_grid, float)
        if len(g) < 2 or np.any(np.diff(g) <= 0):
            raise ValueError("target_grid needs at least two increasing downbeat times")
        bpm = round(240.0 / float(np.median(np.diff(g))), 3)
    if not 40.0 <= bpm <= 240.0:
        raise ValueError("bpm out of range")
    chords = _harmony(cond, pre, key_pc, mode, bars)
    energy = energy_curve(bars, pre.phrase_bars, cond.energy)
    arr = Arrangement(bars * SPB, float(bpm), BEATS_PER_BAR, key_pc, mode, pre.name, pre.swing, chords, energy,
                      _sections(energy, pre.phrase_bars), [], int(cond.seed))
    want = set(cond.tracks)
    notes: list[Note] = []
    if "drums" in want:
        notes += _drums(pre, cond, energy, bars)
    if "fx" in want:
        notes += _fx(pre, energy, bars)
    if "bass" in want:
        notes += _bass(pre, cond, chords, energy, bars)
    if "chords" in want:
        notes += _chords(pre, cond, chords, energy, bars)
    if "arp" in want:
        notes += _arp(pre, cond, chords, energy, bars)
    if "lead" in want:
        notes += _lead(pre, cond, chords, energy, bars, key_pc, mode, prog if isinstance(prog, LeadSheet) else None)
    arr.notes = sorted(notes, key=lambda n: (n.step, TRACKS.index(n.track), n.pitch))
    arr.check()
    return arr
