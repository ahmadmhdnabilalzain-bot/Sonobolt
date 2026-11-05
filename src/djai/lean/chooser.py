"""The transition chooser: picks the technique of each join, renders the candidates, keeps the best.

``plan_transitions`` is the entry. Each technique below is a small function from ``JoinFacts`` to a ``Shape``, or to
a sentence saying why not. Every candidate left is rendered for the join's window only and judged by
``ears.transition_judge``; the rating plus two small priors picks the winner, and every number and refusal goes in
the run manifest. The set may not have more than ``FAMILY_CAP`` of its joins in one family.

Where the numbers come from: ``docs/TRANSITION-STUDY.md`` sections 4, 5, 7 and 10, 181 seams from 5 recorded sets,
signal rules only, nobody listened. Not used as evidence (its section 2): vocal overlap, loop, brake and bass-swap
frequencies. The priors are judgement on top of that. The critic's rating is a measurement, not quality: the owner
has already heard a 9.4 join as horrible, and nothing here has been heard.

Set level: which joins may cut is decided from the joins' facts before anything renders (``cuts_allowed``). The incoming bass
waits ``BASS_IN_BARS`` past the handover under its kick, on at most ``BASS_RUN_MAX`` joins running. A big gap's held part comes
up by what it lacks, and the next song lands near the fall (``mix.seams.landing_ride``).

Limits: the window renders one join with its neighbours left out, so the riser differs from the full render's (its
pick is seeded by the song order) and a full render's rating can differ. Facts come from the prepared decks' audio.
The set is chosen join by join in order, not solved as a whole, and a pitched deck carries into its next join.
``quality`` is not judged by the critic, so a candidate's stem bleed and stretch damage are invisible in its rating:
big gap refuses when its stems don't take the drums out, and a pitch shift has its own measured checks.
"""
from __future__ import annotations

import copy
import gc
import json
import logging
import shutil
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, replace
from pathlib import Path

import numpy as np

from . import SAMPLE_RATE
from .audio_io import write_json
from .intro import COUPLING_DIRTY
from .mix.deck import CUT_INTRO_BARS, INTRO_BARS, TEMPO_CUT, Deck, Shape, cue_bar, vbar
from .mix.plan import plan
from .mix.render import render
from .mix.tempo import entry_exit_bpm, join_relation

log = logging.getLogger("djai.lean.chooser")

FAMILY_CAP = 0.60          # no family over this share of a set's joins (critic rule one_shape, reference max 57 %)
BLEND_MAX_GAP_PCT = 8.0    # study section 5: over this, references pull the drums and let the beat go
BIG_GAP_MIN_PCT = 5.0      # under this a big-gap join breaks a tempo that could simply hold (practitioners' 5 % rule)
BIG_GAP_BONUS = 1.0        # over ``BLEND_MAX_GAP_PCT``: 13 of 14 measured seams pull the drums; a cut doesn't
TARGET_WEIGHT = 1.5        # rating points per unit of share away from the reference mix
REPEAT_PENALTY = 0.5       # the same family as the join before: the seam should change shape (study rule 1)
EXIT_WORD_DB = -18.0       # outgoing vocal in the last eighth of a bar, against its own line: still singing
LINE_DB = -30.0            # incoming vocal in its first bar under this, against the deck: no first line
ENTRY_PEAK_DB = 3.0        # drop swap: first 4 bars within this of the next 16 bars' peak (study: 3 dB)
HOLD_DB = 10.0             # a vocal or melody this far under the outgoing mix cannot carry a big gap
QUICK_ENTRY_DB = 6.0       # a cut into a line this far under the outgoing song's level drops the floor
STEMS_MIN_DROP_DB = 6.0    # removing drums + bass must take this much of the percussive level, or the stems bleed
WINDOW_BARS = 20           # bars of song each side of a join in its candidate render: the critic's 8 plain bars, the zone, the seam ride
BED_OUT_CLASH = 50.0       # ``music.clash`` over this: the incoming intro drops its harmony under the outgoing voice and melody
PITCH_MIN_DROP = 12.0      # a pitch shift must lower ``music.clash`` by at least this ...
PITCH_MIN_CLASH = 40.0     # ... on a join that rubs at least this much (first guess; no listener has rated the scale)
ATTACK_MAX_LOSS_DB = 3.0   # pitch shift quality: attacks within this of the original (bridge notes: 3-4 dB on real stems)
ONSET_MIN_CORR = 0.85      # ... onset envelope still follows the original
PEAK_MAX_RISE_DB = 2.0     # ... and peaks don't jump (the stretch module's known risk on dense masters)
WORKERS = 3                # candidates rendered at once; the machine is shared
BASS_IN_BARS = 2           # incoming bass stem waits this long past the handover (study rule 3 reads the first 2 bars)
BASS_HOLE_DB = 15.0        # ... unless what is left of its low end sits this far under the song's: no kick there, so a hole
BASS_RUN_MAX = 2           # ... and never more than this many joins running: the study's 38-72 % of seams, and the seam changes shape (rule 1)
HOLD_LEAVE_DB = 1.0        # big gap: what is held comes up to this far under the mix it stands in for (study rule 7: zone median 0 to -0.9 LU) ...
HOLD_LIFT_MAX_DB = 6.0     # ... by at most this
# ponytail: about a minute per join on the 22-thread machine, so an 8 h set would add hours. A budget (fewer candidates
# on long sets, ranked by priors) is the next step when sets that long are rendered with the chooser.


@dataclass
class JoinFacts:
    """What a DJ knows walking up to one join."""
    a: str
    b: str
    gap_pct: float                 # tempo gap in the best relation (half and double time count as one pulse)
    gap_bpm: float
    relation: str                  # direct, half, double
    same_meter: bool
    exit_line_clean: bool          # the outgoing song is not mid-word at its last bar line
    b_has_line: bool               # the incoming song sings in its first bar
    pickup_s: float
    entry_db: float                # incoming first 4 bars against the outgoing song's last 8
    entry_peak_db: float           # incoming first 4 bars against the peak of its next 16
    hook_at_entry: bool            # its first section is a chorus, by the edit plan
    a_has_kick: bool               # outgoing low end in its last bar, against its bars before
    hold: str | None               # what can stay on the way out: "vocal", "melody" or None
    stems_drop_db: float | None    # how much of the percussive level the stems take away; None: no stems
    a_bars: int                    # bars from the outgoing song's cue to its exit
    b_bars: int
    clash: float | None = None     # ``music.clash`` of the last 8 outgoing bars against the last 8 intro bars
    clash_shift: tuple[int, float] | None = None   # the best semitones on the incoming side and the clash there
    b_kick_db: float | None = None # incoming low end without its bass stem over its first bars, against with it over the next 8; None: no stem
    hold_gap_db: float = 0.0       # the outgoing mix over what would be held, last 4 bars
    bed_unclean: bool = False      # the incoming bed's drums follow the singer (``intro.drum_vocal_coupling``), and no other bar could loop


# --------------------------------------------------------------------------- techniques
def big_gap(f: JoinFacts) -> Shape | str:
    """Drums and bass out over the last 4 bars to 2 before the end, voice or melody held, an echo tail, B lands on its line."""
    if f.gap_pct < BIG_GAP_MIN_PCT:
        return f"gap {f.gap_pct:.1f} % is under {BIG_GAP_MIN_PCT:.0f} %: the tempo can simply hold"
    if f.stems_drop_db is None:
        return "no drum and bass stems on the outgoing bars"
    if f.stems_drop_db < STEMS_MIN_DROP_DB:
        return f"the stems only take {f.stems_drop_db:.1f} dB of the drums out: they bleed"
    if not f.b_has_line:
        return "the next song has no line to land on in its first bar"
    # nothing left to hold: the breath stays one bar (2 bars of 35 -> 33 measured a 10 LU jump back in)
    out, low = ((4, 2), 2) if f.hold else ((3, 1), 1)
    return Shape(technique="big_gap", family="big_gap", overlap=0, intro_bars=0, sweep_bars=0, echo=False, effect=False,
                 fade_beats=0.25, low_out_bars=low, stems_out_bars=out, hold=f.hold, bass_in_bars=_bass_in(f),
                 hold_lift_db=round(float(np.clip(f.hold_gap_db - HOLD_LEAVE_DB, 0.0, HOLD_LIFT_MAX_DB)), 1))


def quick_cut(f: JoinFacts) -> Shape | str:
    """Phrase end to line start on the one: the low end out for the last bar when it has one, level from ``seam_ride``."""
    if not f.exit_line_clean:
        return "the outgoing song is still singing at its last bar line: a cut would chop the word"
    if not f.b_has_line:
        return "the next song has no line to start on in its first bar"
    if f.entry_db < -QUICK_ENTRY_DB:
        return f"the next song's line sits {-f.entry_db:.1f} dB under the outgoing chorus: a cut would drop the floor"
    return Shape(technique="quick_cut", family="quick_cut", overlap=0, intro_bars=0, sweep_bars=0, echo=False, effect=False,
                 fade_beats=0.125, low_out_bars=1 if f.a_has_kick else 0, bass_in_bars=_bass_in(f))


def filter_fade(f: JoinFacts) -> Shape | str:
    """The high-pass knob over the last 2 bars, into the next song's line or the end of its intro."""
    if f.b_has_line and not f.exit_line_clean and f.pickup_s > 0:
        return "the outgoing song is still singing into the next song's pickup"
    if not f.b_has_line and f.bed_unclean:
        return "it would drop into the next song's intro alone, and that drum loop isn't clean"
    return Shape(technique="filter_fade", family="filter_fade", overlap=0, intro_bars=0 if f.b_has_line else CUT_INTRO_BARS,
                 sweep_bars=2, echo=False, effect=False, fade_beats=1.0, bass_in_bars=_bass_in(f) if f.b_has_line else 0)


def drop_swap(f: JoinFacts) -> Shape | str:
    """A 2-bar kick gap on the outgoing song, the next song's hook landing near its peak."""
    if not f.hook_at_entry:
        return "the next song does not open on a chorus in this edit: no reliable hook to land"
    if f.entry_peak_db < -ENTRY_PEAK_DB:
        return f"its hook lands {-f.entry_peak_db:.1f} dB under its next peak (limit {ENTRY_PEAK_DB:.0f} dB)"
    if not f.a_has_kick:
        return "the outgoing song has no kick in its last bars to take out"
    if not f.exit_line_clean:
        return "the outgoing song is still singing at its last bar line: nothing leads into the gap"
    return Shape(technique="drop_swap", family="drop_swap", overlap=0, intro_bars=0, sweep_bars=0, echo=False, effect=False,
                 fade_beats=0.25, low_out_bars=2)


def _bass_in(f: JoinFacts) -> int:
    """Bars the incoming bass waits past the handover, when its kick can hold the low end without it."""
    return BASS_IN_BARS if f.b_kick_db is not None and f.b_kick_db > -BASS_HOLE_DB else 0


def _blend(f: JoinFacts, bars: int, name: str) -> Shape | str:
    if f.gap_pct > BLEND_MAX_GAP_PCT:
        return f"gap {f.gap_pct:.1f} %: over {BLEND_MAX_GAP_PCT:.0f} % a blend means a ride, and references let the beat go"
    if not f.same_meter:
        return "different meters: the bars don't lie on each other"
    if f.gap_bpm > 10.05:
        return f"{f.gap_bpm:.1f} BPM apart: over the blend limit"
    if f.a_bars < bars or f.b_bars < bars:
        return f"a song here is too short for {bars} bars ({f.a_bars} and {f.b_bars})"
    if f.relation != "direct" and bars % 2:
        return "half/double-time joins need an even overlap"
    return Shape(technique=name, family=name, overlap=bars, echo=False, effect=True, fade_beats=1.0, low_out_bars=2,
                 bass_late=True, bed_harmony_out=f.clash is not None and f.clash >= BED_OUT_CLASH, bass_in_bars=_bass_in(f))


def long_blend(f: JoinFacts) -> Shape | str:
    """8 bars with the exit shape: A's low end gone 2 bars before it leaves, its voice and melody up, B's kick taking over, its bass after the one."""
    if f.bed_unclean:
        return "the next song's drum loop isn't clean, and 8 bars of it is too long to hide"
    return _blend(f, 8, "long_blend")


def short_blend(f: JoinFacts) -> Shape | str:
    """The same exit shape in 4 bars."""
    return _blend(f, 4, "short_blend")


TECHNIQUES = (big_gap, drop_swap, quick_cut, filter_fade, short_blend, long_blend)


def candidates(f: JoinFacts) -> tuple[list[Shape], list[dict]]:
    """(shapes that can play this join, refusals with their reasons)."""
    shapes, refused = [], []
    for tech in TECHNIQUES:
        r = tech(f)
        if isinstance(r, str):
            refused.append({"technique": tech.__name__, "reason": r})
        else:
            shapes.append(r)
    return shapes, refused


# --------------------------------------------------------------------------- facts
def _db(x: np.ndarray) -> float:
    return float(10 * np.log10(np.mean(np.square(x, dtype=np.float64)) + 1e-12))


def _low(x: np.ndarray, rate: int) -> np.ndarray:
    from scipy.signal import butter, sosfiltfilt
    return sosfiltfilt(butter(4, 150.0, "low", fs=rate, output="sos"), np.asarray(x, np.float64), axis=0)


def _stems_drop_db(d: Deck, rate: int) -> float | None:
    """Percussive level of the outgoing instruments with and without their drums and bass, vocal left out on both sides
    (its consonants read as percussion): did the stems really take the drums out? Leftover hits are what the ear catches.
    Measured on the first 6 songs of new10: 3.6-20.8 dB. A guitar's attacks count too, so it can refuse a clean stem."""
    import librosa

    from .ears.common import SR, resample
    st = d.exit_stems
    if not st:
        return None
    a, n = st["start"], len(st["drums"])
    mix = np.array(d.mix[a:a + n], np.float32)
    n = len(mix)
    if n < rate:
        return None
    inst = mix - np.asarray(d.vocals[a:a + n], np.float32)

    def perc(x):
        return librosa.effects.percussive(resample(x.mean(axis=1), rate, SR).astype(np.float32), margin=2.0)
    return round(_db(perc(inst)) - _db(perc(inst - st["drums"][:n] - st["bass"][:n])), 1)


def _kick_db(b: Deck, cue: int, rate: int) -> float | None:
    """Low end of the incoming song's first bars with its bass stem out, against the low end of the 8 bars after them
    with it in. Far under: no kick, so holding the bass back would leave a hole."""
    if b.entry_bass is None:
        return None
    f0, f1 = int(b.bar_frames[cue]), int(b.bar_frames[vbar(b, INTRO_BARS + BASS_IN_BARS)])
    f2 = int(b.bar_frames[min(vbar(b, INTRO_BARS + BASS_IN_BARS + 8), len(b.bar_frames) - 1)])
    s0 = b.entry_bass["start"]
    if f1 <= f0 or f2 <= f1 or f0 != s0:
        return None
    return round(_db(_low(np.asarray(b.mix[f0:f1]) - b.entry_bass["bass"][:f1 - f0], rate)) - _db(_low(b.mix[f1:f2], rate)), 1)


def _hold_of(d: Deck, end: int, bar: int, rate: int) -> str | None:
    """What can carry the big gap: a vocal still singing in the last bar, else a melody, else nothing."""
    a = max(0, end - 2 * bar)
    v, m = np.asarray(d.vocals[a:end]), np.asarray(d.mix[a:end])
    if _db(np.asarray(d.vocals[end - bar:end])) > _db(m) - HOLD_DB:
        return "vocal"
    st = d.exit_stems
    if st and a >= st["start"]:
        i = a - st["start"]
        rest = m - st["drums"][i:i + len(m)] - st["bass"][i:i + len(m)] - v
        if _db(rest) > _db(m) - HOLD_DB:
            return "melody"
    return None


def _hold_gap_db(d: Deck, end: int, bar: int, hold: str | None) -> float:
    """How far what would be held sits under the mix over the last 4 bars: the level a big gap loses when the rest leaves."""
    st, a = d.exit_stems, max(0, end - 4 * bar)
    if hold is None or (hold == "melody" and not (st and a >= st["start"])):
        return 0.0
    m, v = np.asarray(d.mix[a:end]), np.asarray(d.vocals[a:end])
    if hold == "vocal":
        return round(_db(m) - _db(v), 1)
    i = a - st["start"]
    return round(_db(m) - _db(m - st["drums"][i:i + len(m)] - st["bass"][i:i + len(m)] - v), 1)


def join_facts(a: Deck, b: Deck, bpms: tuple[tuple[float, float], tuple[float, float]], rate: int = SAMPLE_RATE) -> JoinFacts:
    """Everything a technique needs to know, measured on the two prepared decks."""
    ao, bi = bpms[0][1], bpms[1][0]
    gap, mode = join_relation(ao, bi, 10.0)
    pct = 100.0 * gap / max(ao * (2 if mode == "double" else 1), bi * (2 if mode == "half" else 1), 1e-6)
    exit_bar = a.exit_bar if a.exit_bar is not None else len(a.bar_frames) - 1
    ea, bar_a = int(a.bar_frames[exit_bar]), int(a.bar_frames[exit_bar] - a.bar_frames[exit_bar - 1])
    cue = cue_bar(b)
    cb = int(b.bar_frames[cue])
    bar_b = int(b.bar_frames[cue + 1] - cb)
    v_line = _db(np.asarray(a.vocals[max(0, ea - 2 * bar_a):ea]))
    v_end = _db(np.asarray(a.vocals[ea - bar_a // 8:ea]))
    head = np.asarray(b.mix[cb:cb + 4 * bar_b])
    tail = np.asarray(a.mix[max(0, ea - 8 * bar_a):ea])
    nxt = [_db(np.asarray(b.mix[cb + k * bar_b:cb + (k + 1) * bar_b])) for k in range(1, 17) if cb + (k + 1) * bar_b <= len(b.mix)]
    low_last, low_before = _db(_low(a.mix[ea - bar_a:ea], rate)), _db(_low(a.mix[max(0, ea - 4 * bar_a):ea], rate))
    segs = ((b.info.get("djedit") or {}).get("plan") or {}).get("segments") or []
    first = next((s for s in segs if s.get("kind") != "intro"), {})
    return JoinFacts(a=a.name, b=b.name, gap_pct=round(pct, 2), gap_bpm=round(abs(ao - bi) if mode == "direct" else gap, 2),
                     relation=mode, same_meter=a.beats_per_bar == b.beats_per_bar,
                     exit_line_clean=v_end < max(v_line + EXIT_WORD_DB, _db(np.asarray(a.mix[ea - bar_a // 8:ea])) - 30.0),
                     b_has_line=_db(np.asarray(b.vocals[cb:cb + bar_b])) > _db(np.asarray(b.mix[cb:cb + bar_b])) + LINE_DB,
                     pickup_s=round(float(b.info.get("pickup_frames", 0) or 0) / rate, 3), entry_db=round(_db(head) - _db(tail), 2),
                     entry_peak_db=round(_db(head) - max(nxt, default=_db(head)), 2),
                     hook_at_entry=first.get("kind") == "chorus_copy" or "chorus" in str(first.get("label", "")).split("->")[0],
                     a_has_kick=low_last > low_before - 6.0 and low_last > -50.0, hold=_hold_of(a, ea, bar_a, rate),
                     stems_drop_db=_stems_drop_db(a, rate), a_bars=exit_bar - cue_bar(a), b_bars=len(b.bar_frames) - 1 - cue,
                     b_kick_db=_kick_db(b, cue, rate), hold_gap_db=_hold_gap_db(a, ea, bar_a, _hold_of(a, ea, bar_a, rate)),
                     bed_unclean=abs((b.info.get("donor_metrics") or {}).get("drum_vocal_coupling") or 0.0) > COUPLING_DIRTY)


def _passage(d: Deck, b0: int, b1: int):
    """``music.clash`` passage of prepared bars [b0, b1), from the deck's own audio."""
    from .ears.common import band, resample
    from .ears.transition_judge import harmonic_part
    from .music.clash import from_audio
    from .music.track import SR
    fa, fb = int(d.bar_frames[b0]), int(d.bar_frames[b1])
    x = resample(np.asarray(d.mix[fa:fb]).mean(axis=1), SAMPLE_RATE, SR).astype(np.float32)
    v = resample(np.asarray(d.vocals[fa:fb]).mean(axis=1), SAMPLE_RATE, SR).astype(np.float32)
    beat_s = 60.0 / max(float(d.bpm), 1.0)
    return from_audio(x, harmonic_part(x, v), band(x, SR, None, 150).astype(np.float32), np.arange(0.0, len(x) / SR, beat_s), d.beats_per_bar)


def measure_clash(a: Deck, b: Deck) -> tuple[float, tuple[int, float]] | None:
    """Clash of the outgoing song's last 8 bars with the intro bars under them, and with the intro up or down a semitone."""
    from .music.clash import clash
    try:
        e = int(a.exit_bar)
        pa, pb = _passage(a, max(0, e - 8), e), _passage(b, max(0, cue_bar(b) - 8), cue_bar(b))
        scores = {s: float(clash(pa, pb, s)["clash"]) for s in (0, -1, 1)}
    except (ValueError, IndexError) as exc:    # a passage too short or silent: no clash number, never a failed mix
        log.warning("no clash for %s -> %s: %s", a.name, b.name, exc)
        return None
    best = min((-1, 1), key=lambda s: scores[s])
    return scores[0], (best, scores[best])


# --------------------------------------------------------------------------- a pitch shift, when it earns it
def pitch_quality(orig: np.ndarray, shifted: np.ndarray, rate: int) -> dict:
    """Measured damage of a pitch shift on a passage: attacks, onset pattern, peaks. Passing says no gross damage."""
    import librosa
    a, b = np.asarray(orig, np.float32).mean(axis=1), np.asarray(shifted, np.float32).mean(axis=1)
    n = min(len(a), len(b))
    ea = librosa.onset.onset_strength(y=a[:n], sr=rate, hop_length=512)
    eb = librosa.onset.onset_strength(y=b[:n], sr=rate, hop_length=512)
    q = {"attack_db": round(float(20 * np.log10((np.percentile(eb, 95) + 1e-9) / (np.percentile(ea, 95) + 1e-9))), 2),
         "onset_corr": round(float(np.corrcoef(ea, eb)[0, 1]), 3),
         "peak_rise_db": round(float(20 * np.log10((np.abs(b[:n]).max() + 1e-9) / (np.abs(a[:n]).max() + 1e-9))), 2)}
    q["ok"] = bool(q["attack_db"] >= -ATTACK_MAX_LOSS_DB and q["onset_corr"] >= ONSET_MIN_CORR and q["peak_rise_db"] <= PEAK_MAX_RISE_DB)
    return q


def pitched(d: Deck, semitones: int, rate: int = SAMPLE_RATE) -> Deck:
    """The deck played ``semitones`` off through Rubber Band, every bar line where it was."""
    from .stretch import rubberband
    ratio = 2.0 ** (semitones / 12.0)

    def shift(x):
        if x is None:
            return None
        y = rubberband(np.asarray(x, np.float32), 1.0, rate, pitch=ratio)
        return np.pad(y, ((0, max(0, len(x) - len(y))), (0, 0)))[:len(x)].astype(np.float32)
    stems = d.exit_stems and {"start": d.exit_stems["start"], "drums": shift(d.exit_stems["drums"]), "bass": shift(d.exit_stems["bass"])}
    entry = d.entry_bass and {"start": d.entry_bass["start"], "bass": shift(d.entry_bass["bass"])}
    return replace(d, mix=shift(d.mix), vocals=shift(d.vocals), intro_other=shift(d.intro_other), exit_stems=stems, entry_bass=entry,
                   info={**d.info, "pitch_semitones": int(semitones)})


# --------------------------------------------------------------------------- one candidate
def window_decks(a: Deck, b: Deck, bars: int = WINDOW_BARS) -> tuple[Deck, Deck]:
    """Just the two ends that meet: the outgoing deck's last ``bars`` and the incoming deck to ``bars`` past its cue."""
    e = int(a.exit_bar)
    a0 = max(0, e - bars)
    off = int(a.bar_frames[a0])
    end = int(a.bar_frames[min(e + 1, len(a.bar_frames) - 1)])
    info_a = {k: v for k, v in a.info.items() if k not in ("outro", "tempo_hold_bar")}
    info_a["exit"] = {**(a.info.get("exit") or {}), "prepared_bar": e - a0}
    info_a = copy.deepcopy(info_a)
    for seg in ((info_a.get("djedit") or {}).get("plan") or {}).get("segments") or []:      # the critic reads bars through these
        seg["out_start_bar"] -= a0
        seg["out_end_bar"] -= a0
    stems = a.exit_stems and {**a.exit_stems, "start": a.exit_stems["start"] - off}
    wa = replace(a, mix=np.asarray(a.mix[off:end]), vocals=np.asarray(a.vocals[off:end]), intro_other=None, exit_bar=e - a0,
                 bar_frames=[int(f) - off for f in a.bar_frames[a0:e + 2]], info=info_a, exit_stems=stems, entry_bass=None)
    cue = cue_bar(b)
    last = min(cue + bars, len(b.bar_frames) - 1)
    end = int(b.bar_frames[last])
    info_b = {k: v for k, v in b.info.items() if k not in ("outro", "exit")}
    wb = replace(b, mix=np.asarray(b.mix[:end]), vocals=np.asarray(b.vocals[:end]), exit_bar=None,
                 bar_frames=list(b.bar_frames[:last + 1]), info=copy.deepcopy(info_b), exit_stems=None)
    return wa, wb


def render_candidate(a: Deck, b: Deck, shape: Shape, tmp: Path, rate: int = SAMPLE_RATE, work_dirs: list | None = None) -> dict:
    """One join, one technique: rendered for its window, judged. Returns the critic's row with its seconds of work."""
    from .ears.common import MixContext as Context
    from .ears.transition_judge import judge
    t0 = time.time()
    wa, wb = window_decks(a, b)
    tmp.mkdir(parents=True, exist_ok=True)
    p = plan([wa, wb], overlap=shape.overlap or 8, allow_cuts=True, rate=rate, techniques=[shape])
    rep = render([wa, wb], p, tmp, rate=rate, encode=False)
    rep["tracks"] = [{"name": d.name, "bpm": d.bpm, "beats_per_bar": d.beats_per_bar, **d.info} for d in p["decks"]]
    write_json(tmp / "mix_report.json", rep)
    ctx = Context(tmp, work_dirs=work_dirs)
    t_render = time.time() - t0
    row = judge(ctx)["joins"][0]
    del ctx
    gc.collect()
    shutil.rmtree(tmp, ignore_errors=True)
    return {"rating": row["rating"], "word": row["word"], "summary": row["summary"],
            "dims": {k: v["rating"] for k, v in row["dimensions"].items()}, "kind": row["kind"], "bars": row["bars"],
            "seconds": row["seconds"], "render_s": round(t_render, 1), "judge_s": round(time.time() - t0 - t_render, 1)}


# --------------------------------------------------------------------------- the set
def targets(group: str = "club_long_play") -> dict[str, float]:
    """Target shares per family from the study's reference group (long play by default). Filter share is not evidence
    (study section 9), and big gaps and drop swaps come from their own measured rates."""
    ref = Path(__file__).parent / "ears" / "reference_transitions.json"
    tech = json.loads(ref.read_text(encoding="utf-8"))["groups"][group]["techniques"]
    return {"long_blend": tech["long_blend"]["share"], "short_blend": tech["short_blend"]["share"],
            "quick_cut": tech["quick_cut"]["share"], "drop_swap": tech["drop_swap"]["share"], "filter_fade": 0.1, "big_gap": 0.1}


def score(rating: float, shape: Shape, f: JoinFacts, want: dict[str, float], used: dict[str, int], done: int, prev: str | None) -> dict:
    """The rating with its priors, every part spelled out so the choice can be explained."""
    share = used.get(shape.family, 0) / max(done, 1) if done else 0.0
    parts = {"rating": rating, "target_mix": round(TARGET_WEIGHT * (want.get(shape.family, 0.0) - share), 2),
             "same_as_last_join": -REPEAT_PENALTY if shape.family == prev else 0.0,
             "big_gap_over_8pct": BIG_GAP_BONUS if shape.family == "big_gap" and f.gap_pct > BLEND_MAX_GAP_PCT else 0.0}
    return {"score": round(sum(parts.values()), 2), "parts": parts}


def pick(rows: list[dict], cap_left: dict[str, int], no_overlap_left: int = 1) -> tuple[dict | None, list[dict]]:
    """The best-scoring candidate whose family still has room; (winner, the ones the cap ruled out). Joins with nothing
    overlapping count together as well, as long as a blend can still play this join: 4 kinds of cut are still cuts."""
    rows = sorted(rows, key=lambda r: -r["score"])
    open_rows = [r for r in rows if cap_left.get(r["family"], 1) > 0]
    if no_overlap_left <= 0 and any(not r.get("no_overlap") for r in open_rows):
        open_rows = [r for r in open_rows if not r.get("no_overlap")]
    return (open_rows[0] if open_rows else None), [r for r in rows if r not in open_rows]


def cuts_allowed(facts: list[JoinFacts], want_share: float, cap: int) -> tuple[set[int], list[dict]]:
    """Which joins may play with nothing overlapping, from the join's facts alone. First the joins no blend can play: a
    big tempo gap or a meter a blend can't carry, whatever the target says. Then the reference's share of cuts (long play
    14-17 %), spent where two harmonies would rub most if they played together (``music.clash``), because a cut never stacks
    them. Every other join blends. At most ``cap`` in all. Returns (joins, why each one is a cut)."""
    def opens(f: JoinFacts, overlap: bool) -> bool:
        return any(s.no_overlap != overlap for s in candidates(f)[0])
    allowed = {k: "no blend can play this join" for k, f in enumerate(facts) if not opens(f, True)}
    room = int(np.ceil(want_share * len(facts))) - len(allowed)
    free = sorted((k for k, f in enumerate(facts) if k not in allowed and opens(f, False)), key=lambda k: -(facts[k].clash or 0.0))
    for k in free[:max(0, min(room, cap - len(allowed)))]:
        allowed[k] = f"within the set's {want_share:.0%} of cuts: the harmonies would clash {facts[k].clash} of 100 together"
    return set(allowed), [{"join": k, "why": w} for k, w in sorted(allowed.items())]


def _reason(best: dict, others: list[dict], capped: list[dict]) -> str:
    bits = [f"{best['technique']} scored {best['score']} (critic {best['rating']})"]
    if others:
        bits.append("over " + ", ".join(f"{r['technique']} {r['score']}" for r in others))
    if capped:
        bits.append("family cap ruled out " + ", ".join(r["technique"] for r in capped))
    return "; ".join(bits)


def _judge_candidates(a: Deck, b: Deck, shapes: list[Shape], tmp: Path, rate: int, work_dirs: list | None) -> list[dict]:
    def one(s: Shape) -> dict:
        try:
            return {"technique": s.technique, "family": s.family, "no_overlap": s.no_overlap,
                    **render_candidate(a, b, s, tmp / s.technique, rate, work_dirs)}
        except Exception as exc:    # one failed candidate never costs the mix: it says why and the others stand
            log.exception("candidate %s failed", s.technique)
            return {"technique": s.technique, "family": s.family, "failed": f"{type(exc).__name__}: {exc}"}
    with ThreadPoolExecutor(WORKERS) as ex:
        return list(ex.map(one, shapes))


def _try_pitch(a: Deck, b: Deck, best: Shape, f: JoinFacts, base_rating: float, tmp: Path, rate: int,
               work_dirs: list | None) -> tuple[Deck, Shape, dict] | None:
    """A semitone on the incoming deck when ``music.clash`` says it helps, the stretch checks pass and the rendered
    window rates better. Only over a blend: nothing else has two harmonies at once."""
    if f.clash is None or f.clash_shift is None or best.no_overlap:
        return None
    s, after = f.clash_shift
    row = {"semitones": s, "clash_before": round(f.clash, 1), "clash_after": round(after, 1)}
    if f.clash < PITCH_MIN_CLASH or f.clash - after < PITCH_MIN_DROP:
        return None
    cue = int(b.bar_frames[cue_bar(b)])
    n = int(b.bar_frames[min(cue_bar(b) + 8, len(b.bar_frames) - 1)])
    pb = pitched(b, s, rate)
    row["quality"] = pitch_quality(np.asarray(b.mix[cue:n]), np.asarray(pb.mix[cue:n]), rate)
    if not row["quality"]["ok"]:
        row["refused"] = "the shifted deck fails the stretch checks"
        return b, best, row
    shape = replace(best, semitones=s)
    row.update(render_candidate(a, pb, shape, tmp / "pitch", rate, work_dirs))
    if row["rating"] <= base_rating:
        row["refused"] = f"rendered {row['rating']}, no better than {base_rating} unshifted"
        return b, best, row
    return pb, shape, row


def _facts_of(a: Deck, b: Deck, rate: int) -> JoinFacts:
    bpms = [entry_exit_bpm(d, 8, rate) for d in (a, b)]
    f = join_facts(a, b, (bpms[0], bpms[1]), rate)
    c = measure_clash(a, b)
    if c:
        f.clash, f.clash_shift = round(c[0], 1), (c[1][0], round(c[1][1], 1))
    return f


def plan_transitions(decks: list[Deck], work_dir: str | Path, *, rate: int = SAMPLE_RATE, use_bridges: bool = False,
                     group: str = "club_long_play", analysis_dirs: list | None = None) -> tuple[list[Deck], list[Shape], dict]:
    """The chooser: (decks, one ``Shape`` per join, the manifest's account of it). ``decks`` can differ from the input
    when a pitch shift earned its place. Set order is given; every song plays. ``analysis_dirs``: where the critic finds
    each song's structure."""
    t0 = time.time()
    n = len(decks) - 1
    cap = max(1, int(np.floor(FAMILY_CAP * n)))
    want = targets(group)
    tmp = Path(work_dir) / "candidates"
    decks_in, decks = decks, list(decks)
    used: dict[str, int] = {}
    prev, bass_run = None, 0
    shapes, rows = [], []
    first = [_facts_of(decks[k], decks[k + 1], rate) for k in range(n)]
    allowed, cuts_why = cuts_allowed(first, want["quick_cut"], cap)
    for k in range(n):
        a, b = decks[k], decks[k + 1]
        f = first[k] if a is decks_in[k] else _facts_of(a, b, rate)       # a pitched deck changes the next join
        if use_bridges and f.gap_bpm > 10.05:     # the old path, on request (--bridges)
            shapes.append(TEMPO_CUT)
            rows.append({"join": k, "from": a.name, "to": b.name, "facts": asdict(f), "chosen": "bridge", "reason": "--bridges"})
            continue
        cand, refused = candidates(f)
        if k not in allowed and any(not c.no_overlap for c in cand):
            refused += [{"technique": c.technique, "reason": "the set's share of cuts is spent where they're needed more"} for c in cand if c.no_overlap]
            cand = [c for c in cand if not c.no_overlap]
        if bass_run >= BASS_RUN_MAX:
            cand = [replace(c, bass_in_bars=0) for c in cand]
        judged = _judge_candidates(a, b, cand, tmp / f"{k:02d}", rate, analysis_dirs)
        ok = [r for r in judged if "rating" in r]
        for r in ok:
            s = next(x for x in cand if x.technique == r["technique"])
            r.update(score(r["rating"], s, f, want, used, k, prev))
        best, capped = pick(ok, {fam: cap - used.get(fam, 0) for fam in want})
        if best is None:      # every candidate refused, failed or capped: the old cut always plays
            shapes.append(TEMPO_CUT)
            rows.append({"join": k, "from": a.name, "to": b.name, "facts": asdict(f), "refused": refused, "candidates": judged,
                         "chosen": TEMPO_CUT.technique, "reason": "no candidate left"})
            used[TEMPO_CUT.family] = used.get(TEMPO_CUT.family, 0) + 1
            prev = TEMPO_CUT.family
            continue
        shape = next(x for x in cand if x.technique == best["technique"])
        pitch = _try_pitch(a, b, shape, f, best["rating"], tmp / f"{k:02d}", rate, analysis_dirs)
        if pitch:
            decks[k + 1], shape, pitch_row = pitch
        rows.append({"join": k, "from": a.name, "to": b.name, "facts": asdict(f), "refused": refused, "candidates": judged,
                     "chosen": shape.technique, "family": shape.family, "semitones": shape.semitones,
                     **({"pitch": pitch_row} if pitch else {}),
                     "reason": _reason(best, [r for r in ok if r is not best and r not in capped], capped)})
        log.info("join %d %s -> %s: %s", k, a.name, b.name, rows[-1]["reason"])
        shapes.append(shape)
        bass_run = bass_run + 1 if shape.bass_in_bars else 0
        used[shape.family] = used.get(shape.family, 0) + 1
        prev = shape.family
    shutil.rmtree(tmp, ignore_errors=True)
    return decks, shapes, {"group": group, "targets": want, "family_cap": FAMILY_CAP, "joins": rows, "cuts": cuts_why,
                           "bass_held_joins": f"{sum(s.bass_in_bars > 0 for s in shapes)} of {len(shapes)}",
                           "family_counts": used, "runtime_s": round(time.time() - t0, 1),
                           "note": "Heuristic scores from the critic plus priors, not probabilities. Nobody has listened."}
