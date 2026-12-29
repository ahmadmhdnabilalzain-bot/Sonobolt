"""Scratches from a song's own material: the two hands as data, rendered the way a record plays.

Everything here follows from ``docs/SCRATCH-KNOWLEDGE.md`` ("Knowledge"); section 9 there lists each number, where it comes
from and which ones are only a choice. Nothing was set by looking at ``ears.transition_study.scratch_events``.

* ``choose_sample``: a word's onset or a hit from the song's own stem, with the reason, or a refusal naming the reason.
* ``TECHNIQUES``: record-hand strokes and fader intervals on the 16th grid. ``curves`` turns them into platter speed, position
  and fader gain. A phrase ends on the one (DJAI-058).
* ``render``: integrate speed into position, read the groove there with a speed-tracking sinc, multiply by speed (a cartridge
  outputs velocity), replay through RIAA and the cartridge's band, then the fader. At a steady 1x it is the source.
* ``scratch_decision``: the rule proposal, a plain dict for the rulebook.

Off in customer mixes (DJAI-438): the mixer plays one only for ``mix.deck.SCRATCH``, which nothing chooses yet. No MC shouts, ever (DJAI-155): the source is a stem.

Limits: synthetic tests show the curves and the chain do what they say, not that it sounds like a turntablist; only the owner's
ear can say that. Every gesture number comes from 4 DJs and one sample at KTH.
"""
from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.signal import butter, lfilter, sosfilt

from . import SAMPLE_RATE as SR
from .audio_io import encode_mp3, load, save_wav
from .ears.common import resample
from .ears.stemcheck import THRESHOLDS, hits_of, measure, power_db
from .ears.transition_study import RATE, scratch_events
from .fx import loudest_window_rms

# --- gesture, Knowledge 2 and 9
NOMINAL_DEG_S = 200.0   # 33 1/3 rpm: 1 degree is 5 ms of record at nominal
LEAD_S = 0.051          # the record starts this long before the note it makes (Hansen 2011, mean, SD 34-37 ms)
INTO_S = 0.002          # of record: what a hand moving at a tenth of its speed would take 20 ms to cross
LEAD_MAX_SHARE = 0.4    # ... but the fader must open before the stroke's peak at 0.5 (derived), so short strokes lead less
MEAN_SPEED = 0.94       # 170 deg/s against 180 nominal (Hansen 2011)
RETURN_RATIO = 1.11     # the return is this much faster, and the forward stroke takes the longer share of the time
MAX_SPEED = 5.0         # needle starts to lose contact (Mixxx developer's comment, single source; Hansen's top is about 4x)
DRAG_SPEED = 0.5        # chosen: under Hansen's band, an octave down; no source gives a number
STAB_SPEED = 2.1        # chosen: peak 1.875 x this = 3.9x, Hansen's top speed
THROW_SPEED = 4.0       # a spin-back's start, Hansen's top speed. Hand-set in reality
# --- fader
FADER_RAMP_S = 0.002    # bracketed by 1 ms (declick) and 3 ms (proposed for scratching); 21 ms is too soft (Mixxx bugs)
FADER_CURVE = 1.5       # gain = 1 - (1 - u) ** this, one Vestax reading: most of the rise is in the first quarter of the travel
TURN_GUARD_S = 0.005 + FADER_RAMP_S   # shut this long before a silent turn; 5 ms is Hansen's rough figure for a turn's silence
# --- chain, Knowledge 8
RIAA_US = (3180.0, 318.0, 75.0)
CARTRIDGE_HZ = (20.0, 17000.0)        # Shure M44-7 rating
ZEROS = 32              # sinc zero crossings each side at full band
KAISER_BETA = 9.0       # about -90 dB stopband
ROLL = 0.91             # the transition band ends at Nyquist instead of straddling it
TABLE_PER_ZERO = 512
# --- sample, Knowledge 3
ATTACK_MIN_DB = 20.0    # chosen: a strong attack has no number in any source; the ear decides
LEVEL_MIN_DB = -12.0    # chosen: against the stem's loud moments, so a leak stays far under the sample
BODY_FLOOR_DB = -30.0   # the sound is over when it falls this far under its peak
BODY_MIN_S, BODY_MAX_S = 0.1, 0.8     # a chirp's 20 degrees of record; Hansen's longest tones
BODY_ROOM_S = 0.25      # room for a stroke that isn't a chirp (mean 36 deg = 180 ms, plus turn room)
CENTROID_MIN_HZ = 500.0 # low sounds are hard to stretch (Hansen 2006, single source); the RIAA shelf starts here
CENTROID_MAX_HZ = CARTRIDGE_HZ[1] / 4 # over this, a stroke at Hansen's top speed (4x) lifts it out of the cartridge's band: a hi-hat
HIT_CLEAR_S = 0.03      # a word onset this far from a drum hit isn't hiding one
LIFT_S, EDGE_S = 0.002, 0.005    # the cut-out's own edges: the groove around it is blank, so they mustn't click
# --- rule, Knowledge 6
PASSAGES_PER_MIN = 0.28 # long play (docs/TRANSITION-STUDY.md 6)
BAR_BEATS = 4           # the phrase when a caller knows none: one bar
PHRASE_MAX_BEATS = 64   # a guard for memory, as the booth's turntable has it, not a rule of taste: no scratch is refused for its length
                        # (DJAI-639). A note, not a limit: measured passages last 1.2 s in the middle, 0.4 to 2.7 s p10 to p90


@dataclass(frozen=True)
class Stroke:
    """One move of the record hand. ``speed``: mean speed against nominal, + forward; None: back to where the cycle started.
    ``shape``: hand (a reach: minimum jerk), motor (released to the platter, caught at the end), release (the same, never caught),
    fall (speed falls in a line to 0, ``speed`` = start)."""
    steps: float            # 16ths on the grid
    speed: float | None
    shape: str = "hand"


@dataclass(frozen=True)
class Technique:
    """Both hands, per cycle. ``open``: fader-open intervals in 16ths from the cycle's start. ``lead``: the record starts
    ``LEAD_S`` early, so the note lands on the grid. ``silent_turns``: the fader is shut around every turn. ``sounds``: per cycle."""
    name: str
    strokes: tuple[Stroke, ...]
    open: tuple[tuple[float, float], ...]
    sounds: int
    lead: bool = False
    silent_turns: bool = False
    hit_ok: bool = False    # suits a drum hit: the attack is the point (Hansen 2006: a snare is unfit for pitch play)

    @property
    def steps(self) -> float:
        return sum(s.steps for s in self.strokes)


def _pair(steps: float, speed: float = MEAN_SPEED, silent: bool = False) -> tuple[Stroke, Stroke]:
    """Forward and back over the same span. A silent turn lets the measured asymmetry show; an audible one stays on the grid."""
    if not silent:
        return Stroke(steps / 2, speed), Stroke(steps / 2, None)
    return Stroke(steps * RETURN_RATIO / (1 + RETURN_RATIO), speed * 2 / (1 + RETURN_RATIO)), Stroke(steps / (1 + RETURN_RATIO), None)


def _open_home(stroke: float, notes: tuple[float, ...], gap: float) -> tuple[tuple[float, float], ...]:
    """Fader resting open over a forward and a back stroke, closing for ``gap`` just before each note so it reopens on it.
    No close before a turn: the turn is a sound too, which makes sounds = clicks + turns (Knowledge 4)."""
    closes = [(k * stroke + n - gap, k * stroke + n) for k in (0, 1) for n in notes]
    edges = [0.0] + [e for c in closes for e in c] + [2 * stroke]
    return tuple((edges[i], edges[i + 1]) for i in range(0, len(edges), 2))


_T = Technique
TECHNIQUES = {t.name: t for t in (
    _T("baby", _pair(2), ((0, 2),), 2),
    _T("forward", (Stroke(2, 1.0, "motor"), Stroke(2, None)), ((0, 2),), 1, lead=True, silent_turns=True, hit_ok=True),
    _T("backward", _pair(4, silent=True), ((2, 4),), 1, lead=True, silent_turns=True),
    _T("drag", _pair(4, DRAG_SPEED), ((0, 4),), 2),
    # one sensor trace (Sounding Object fig. 11.27): up; a third of the way down; a stop; the rest of the way
    _T("tear", (Stroke(2, MEAN_SPEED), Stroke(0.75, -MEAN_SPEED * 0.9), Stroke(0.25, 0.0), Stroke(1, None)), ((0, 4),), 3),
    _T("chirp", _pair(2, silent=True), ((0, 0.5), (1, 1.5)), 2, lead=True, silent_turns=True, hit_ok=True),
    _T("stab", (Stroke(1, STAB_SPEED), Stroke(1, None), Stroke(2, 0.0)), ((0, 0.75),), 1, lead=True, silent_turns=True, hit_ok=True),
    # the record is slow against the fader; 2 clicks each way (DJ Shortcut, single source for the number)
    _T("transformer", _pair(4, DRAG_SPEED, silent=True), ((0, .5), (1, 1.5), (2, 2.5), (3, 3.5)), 4, lead=True, silent_turns=True),
    _T("flare_1", _pair(4), _open_home(2, (1,), 0.25), 4),
    _T("orbit", _pair(6), _open_home(3, (1, 2), 0.25), 6),
    # four fingers in 32nds after the turn: the measured short fader interval (75 ms at 90 bpm), so the burst has room
    _T("crab", _pair(6), _open_home(3, (.5, 1, 1.5, 2), 0.125), 10),
    # a crab of two fingers, late in the stroke
    _T("twiddle", _pair(4), _open_home(2, (1, 1.5), 0.125), 6),
    # tiny quick strokes with the fader open, about 20 degrees (100 ms of record) each way, 16 turns a second at 120 BPM
    _T("scribble", _pair(1, 1.6), ((0, 1),), 2),
    # a released forward to end a phrase: no return, the fader shuts on the one
    _T("release", (Stroke(4, 1.0, "release"),), ((0, 4),), 1, lead=True, hit_ok=True),
    _T("slow_down", (Stroke(4, 1.0, "fall"),), ((0, 4),), 1),
    _T("spin_back", (Stroke(8, -THROW_SPEED, "fall"),), ((0, 8),), 1),
)}


@dataclass(frozen=True)
class Part:
    """A technique repeated. ``scale``: 2/3 turns a figure of 6 sounds in 6 steps into 16th triplets; 2 is half time."""
    technique: str
    repeats: int = 1
    scale: float = 1.0


def phrase(body: str, beats: int = 4, scale: float = 1.0) -> tuple[Part, ...]:
    """``body`` for all but the last beat, then a released forward: long, and the fader shuts on the one.
    One DJ: 7 of 9 forwards on beat 4, and a released forward is a typical end of a phrase (Hansen)."""
    room = (beats - 1) * 4.0
    cycle = TECHNIQUES[body].steps * scale
    repeats = room / cycle
    if abs(repeats - round(repeats)) > 1e-9:
        raise ValueError(f"{body} doesn't fill {beats - 1} beats: a cycle is {cycle} steps")
    return Part(body, int(round(repeats)), scale), Part("release")


PHRASES = {
    "chirp_out": phrase("chirp"),
    "baby_out": phrase("baby"),
    "transform_out": phrase("transformer"),
    "orbit_triplets": phrase("orbit", scale=2 / 3),
    "combo": (Part("baby", 2), Part("chirp", 2), Part("flare_1", 1), Part("release")),
    "two_beat_tease": (Part("chirp", 2), Part("release")),
}


# --------------------------------------------------------------------------- the hands against time
def _lead_s(stroke_s: float) -> float:
    return min(LEAD_S, LEAD_MAX_SHARE * stroke_s)


def _rise_s(T: float) -> float:
    return min(LEAD_S, T / 3)       # chosen: no time constant is published for a released record


def _travel(s: Stroke, T: float, t: float | None = None) -> float:
    """Source seconds a stroke covers by time ``t`` of it (its whole length by default)."""
    t = T if t is None else min(t, T)
    u = t / T if T else 0.0
    if s.shape == "hand":
        return s.speed * T * (10 * u ** 3 - 15 * u ** 4 + 6 * u ** 5)
    if s.shape == "fall":
        return s.speed * T * (u - u * u / 2)
    r = _rise_s(T)                  # motor, release
    if t < r:
        return s.speed * (t - r / np.pi * np.sin(np.pi * t / r)) / 2
    if t <= T - r or s.shape == "release":
        return s.speed * (t - r / 2)
    return s.speed * (T - r) - _travel(s, T, T - t)


def _velocity(s: Stroke, T: float, t: np.ndarray) -> np.ndarray:
    u = t / T
    if s.shape == "hand":
        return s.speed * 30 * u * u * (1 - u) * (1 - u)
    if s.shape == "fall":
        return s.speed * (1 - u)
    r = _rise_s(T)
    e = np.minimum((t if s.shape == "release" else np.minimum(t, T - t)) / r, 1.0)
    return s.speed * (1 - np.cos(np.pi * e)) / 2


@dataclass
class Curves:
    """Sample-exact curves. Index ``pre`` is the phrase's first grid point, ``-1`` is its last frame before the one."""
    speed: np.ndarray       # against nominal, + forward
    position: np.ndarray    # source seconds from the cue
    gain: np.ndarray        # fader, 0 to 1
    pre: int
    turns: np.ndarray       # frames where direction flips
    notes: np.ndarray       # seconds from the first grid point where the fader opens or reopens
    rate: int


def curves(parts: tuple[Part, ...], bpm: float, rate: int = SR, ahead_s: float = 0.0, first_s: float = 0.0,
           knots: tuple[tuple[float, float], ...] = (), fit: tuple[float, float] = (1.0, 0.0),
           vary: tuple[float, int] = (0.0, 0)) -> Curves:
    """Lay the parts on the grid. Strokes of one part may overlap the next part's lead: the speeds add, as gestures blend.
    So that a soft start is HEARD on the grid: ``ahead_s``, every stroke of the record runs this much ahead of the fader (a stroke
    from rest is heard this long after it turns); ``first_s``, the very first stroke starts this much earlier still, to be moving
    when it reaches the cue. ``knots``: (seconds from the first grid point, seconds the record runs ahead there), between them
    in a line, so that one turn can be early and the next not. ``fit``: (scale, shift in source seconds) of the record's place,
    to keep the hand inside a short sound; the times stay. ``vary``: (share, seed): each reach of the hand goes up to that share
    further or shorter, the same for the same seed; the times stay."""
    hand = np.random.default_rng(vary[1])
    # ponytail: every cycle repeats exactly. Real hands drift (1 DJ: 25 % of pairs return to the same spot) but no source gives a
    # jitter figure on the grid, so none is invented. Add a seeded one if the owner hears it as dead (Knowledge 10).
    step = 60.0 / bpm / 4
    placed: list[tuple[Stroke, float, float]] = []    # stroke, start, length in seconds from the first grid point
    opened: list[tuple[float, float, bool]] = []
    # each part's first stroke starts behind the cue by what its lead will travel, so the cue passes the needle on the grid
    plans, at = [], 0.0
    for p in parts:
        t = TECHNIQUES[p.technique]
        first = t.strokes[0]
        T = first.steps * p.scale * step
        base = _lead_s(T) if t.lead else 0.0
        lead = base + ahead_s
        # where the record turns: only a pattern's own lead puts that behind the cue, so that a turn there is not a crawl through
        # the word's attack
        behind = _travel(first, T, base) if base and first.speed else 0.0
        plans.append((t, p, at, lead, behind))
        at += t.steps * p.scale * p.repeats
    total_steps = at
    pos = -plans[0][4]
    reach_back = 0.0                        # the first stroke's own start behind that, when it starts early (``first_s``)
    t, p, _, lead, behind = plans[0]
    opening = t.strokes[0]
    if first_s and opening.speed and opening.shape in ("hand", "fall"):
        T = opening.steps * p.scale * step
        share = _travel(Stroke(0.0, 1.0, opening.shape), T + first_s, lead + first_s) / _travel(Stroke(0.0, 1.0, opening.shape), T + first_s)
        reach_back = share * (_travel(opening, T) + behind) / (1 - share) - behind if share < 1 else 0.0
    for k, (t, p, at, lead, behind) in enumerate(plans):
        next_behind = plans[k + 1][4] if k + 1 < len(plans) else behind
        for r in range(p.repeats):
            start = at + r * t.steps * p.scale
            cycle_from, moved = pos, start
            for i, s in enumerate(t.strokes):
                T = s.steps * p.scale * step + (lead if s.shape == "release" else 0.0)    # a released record runs to the end
                if s.speed is None:
                    last = r == p.repeats - 1 and all(x.speed == 0 for x in t.strokes[i + 1:])
                    to = -next_behind if last else cycle_from
                    s = Stroke(s.steps, (to - pos) / T, s.shape)
                elif vary[0] and s.speed and s.shape == "hand":
                    s = Stroke(s.steps, s.speed * (1 + hand.uniform(-vary[0], vary[0])), s.shape)
                if k == 0 and r == 0 and i == 0 and first_s and s.shape in ("hand", "fall"):
                    top = pos + _travel(s, T)                      # it ends where it would have
                    unit = _travel(Stroke(0.0, 1.0, s.shape), T + first_s)
                    placed.append((Stroke(s.steps, (top - pos + reach_back + behind) / unit, s.shape),
                                   moved * step - lead - first_s, T + first_s))
                    pos = top
                    moved += s.steps * p.scale
                    continue
                placed.append((s, moved * step - lead, T))
                pos += _travel(s, T)
                moved += s.steps * p.scale
            opened += [(start * step + a * p.scale * step, start * step + b * p.scale * step, t.silent_turns) for a, b in t.open]
    end_s = total_steps * step
    pre = int(np.ceil((max(pl[3] for pl in plans) + first_s) * rate))
    n = pre + int(round(end_s * rate))
    v = np.zeros(n)
    t_s = (np.arange(n) - pre + 0.5) / rate       # the speed over each frame, taken at its middle
    for s, a, T in placed:
        i, j = max(0, int(np.ceil((a * rate) - 0.5)) + pre), min(n, int(np.ceil(((a + T) * rate) - 0.5)) + pre)
        if s.speed and j > i:
            v[i:j] += _velocity(s, T, t_s[i:j] - a)
    if np.abs(v).max() > MAX_SPEED:
        raise ValueError(f"needs {np.abs(v).max():.1f}x, over the {MAX_SPEED}x a needle holds: too slow a tempo for these strokes")
    p = np.concatenate(([0.0], np.cumsum(v)[:-1])) / rate      # integrate: speed over each frame moves the needle to the next
    if ahead_s or first_s:
        p -= plans[0][4] + reach_back - INTO_S                  # from where the first stroke starts: its turns stay at the cue,
                                                                # a hair inside it, or a slow hand reads its attack late
    else:
        p -= p[pre]                                             # the needle sits on the cue when the first note is due
    if knots:
        t_all = (np.arange(n) - pre) / rate
        kt, ka = zip(*sorted(knots))
        p = np.interp(t_all + np.interp(t_all, kt, ka), t_all, p)
        v = np.append(np.diff(p) * rate, 0.0)
        if np.abs(v).max() > MAX_SPEED:
            raise ValueError(f"needs {np.abs(v).max():.1f}x, over the {MAX_SPEED}x a needle holds")
    if fit != (1.0, 0.0):
        p, v = fit[1] + fit[0] * p, fit[0] * v
    d = _direction(v)
    turns = np.flatnonzero(d[:-1] * d[1:] < 0) + 1
    gain, notes = _fader(opened, (turns - pre) / rate, end_s, pre, n, rate)
    return Curves(v, p, gain, pre, turns, notes, rate)


def _direction(v: np.ndarray) -> np.ndarray:
    """Sign of the speed; a stop keeps the direction it came from, so a stop isn't a turn."""
    s = np.sign(v)
    return s[np.maximum.accumulate(np.where(s != 0, np.arange(len(s)), 0))]


def _fader(opened: list[tuple[float, float, bool]], turns_s: np.ndarray, end_s: float, pre: int, n: int, rate: int):
    """Fader gain, and where each note opens. Silent-turn tones keep clear of every turn; the phrase's last frame is shut."""
    shut_by = (n - 1 - pre) / rate - FADER_RAMP_S       # the array's real last frame: the grid may end between two frames
    spans = []
    for a, b, silent in opened:
        for t in turns_s if silent else ():
            if a - TURN_GUARD_S < t < b + TURN_GUARD_S:     # the tone stops short of the turn, or starts clear of it
                a, b = (a, t - TURN_GUARD_S) if t - TURN_GUARD_S > a else (t + TURN_GUARD_S, b)
        if min(b, shut_by) - a > 2 * FADER_RAMP_S:
            spans.append((a, min(b, shut_by)))
    spans.sort()
    merged: list[list[float]] = []
    for a, b in spans:
        if merged and a <= merged[-1][1] + 1e-9:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    t = (np.arange(n) - pre) / rate
    g = np.zeros(n)
    for a, b in merged:
        up = np.clip((t - a) / FADER_RAMP_S, 0, 1)
        down = np.clip((b + FADER_RAMP_S - t) / FADER_RAMP_S, 0, 1)
        g = np.maximum(g, np.minimum(1 - (1 - up) ** FADER_CURVE, 1 - (1 - down) ** FADER_CURVE))
    g[-1] = 0.0
    return g, np.array([a for a, _ in merged])


# --------------------------------------------------------------------------- the chain
def _riaa(rate: int) -> tuple[np.ndarray, np.ndarray]:
    """Replay filter, matched-z: minimum phase, so its inverse is the groove's pre-emphasis exactly. Unity at 1 kHz. Above about
    10 kHz the magnitude leaves the analog curve; the inverse still cancels it at 1x, and scratches have little up there."""
    p1, z, p3 = (np.exp(-1e6 / (us * rate)) for us in RIAA_US)
    b, a = np.array([1.0, -z]), np.array([1.0, -(p1 + p3), p1 * p3])
    w = np.exp(-2j * np.pi * 1000.0 / rate)
    return b / abs(np.polyval(b[::-1], w) / np.polyval(a[::-1], w)), a


_TABLE: dict[str, np.ndarray] = {}


def _table() -> np.ndarray:
    if "h" not in _TABLE:
        u = np.arange(ZEROS * TABLE_PER_ZERO + 2) / TABLE_PER_ZERO
        win = np.i0(KAISER_BETA * np.sqrt(np.clip(1 - (u / ZEROS) ** 2, 0, 1))) / np.i0(KAISER_BETA)
        _TABLE["h"] = ROLL * np.sinc(ROLL * u) * win
    return _TABLE["h"]


def read_groove(x: np.ndarray, frames: np.ndarray, speed: np.ndarray, chunk: int = 4096) -> np.ndarray:
    """Windowed-sinc read at fractional ``frames``. The cutoff falls as 1 / max(1, |speed|), so nothing folds back, and the same
    kernel works through a stop and a reversal with no special case. Outside the record: silence."""
    h, out = _table(), np.zeros((len(frames), x.shape[1]))
    last = len(x) - 1
    for i in range(0, len(frames), chunk):
        f, c = frames[i:i + chunk], 1.0 / np.maximum(1.0, np.abs(speed[i:i + chunk]))
        half = int(np.ceil(ZEROS / c.min())) + 1
        base = np.floor(f).astype(np.int64)
        idx = base[:, None] + np.arange(-half + 1, half + 1)
        u = np.abs(f[:, None] - idx) * c[:, None] * TABLE_PER_ZERO
        k = np.minimum(u.astype(np.int64), len(h) - 2)
        w = (h[k] + (u - k) * (h[k + 1] - h[k])) * c[:, None] * (u <= ZEROS * TABLE_PER_ZERO)
        inside = (idx >= 0) & (idx <= last)
        s = x[np.clip(idx, 0, last)] * (w * inside)[..., None]
        out[i:i + len(f)] = s.sum(axis=1)
    return out


@dataclass(frozen=True)
class Sample:
    """The piece of record the needle reads. ``attack``: the frame of ``audio`` the cue sits on. Silence around it, as a blank
    groove: a chosen sample has nothing before its attack; a whole song (``kind`` song, for brakes) keeps what is there."""
    audio: np.ndarray       # (frames, 2)
    attack: int
    kind: str               # word, hit, song
    start_s: float          # where ``audio[attack]`` sits in the song
    reason: str
    rate: int = SR


def render(parts: tuple[Part, ...], sample: Sample, bpm: float) -> np.ndarray:
    """Exactly the phrase's frames, last frame just before the one. The record's early start is silent by construction."""
    return render_curves(curves(parts, bpm, sample.rate), sample)


def render_curves(c: Curves, sample: Sample) -> np.ndarray:
    rate = sample.rate
    b, a = _riaa(rate)
    pad = int(0.1 * rate) + ZEROS * int(MAX_SPEED)
    audio = np.asarray(sample.audio, np.float64)
    record = np.concatenate((np.zeros((pad, 2)), audio, np.zeros((pad, 2))))
    groove = lfilter(a, b, record, axis=0)
    frames = pad + sample.attack + c.position * rate
    y = read_groove(groove, frames, c.speed) * c.speed[:, None]     # a cartridge outputs stylus velocity
    y = lfilter(b, a, y, axis=0)
    y = sosfilt(butter(2, CARTRIDGE_HZ, "bandpass", fs=rate, output="sos"), y, axis=0)
    return (y * c.gain[:, None])[c.pre:]


# --------------------------------------------------------------------------- the sample
def _envelope(x: np.ndarray, rate: int, win_s: float = 0.005) -> np.ndarray:
    """Power per ``win_s``, one value per millisecond exactly: index i is frame i * rate // 1000, with no drift over a song."""
    w = max(1, int(win_s * rate))
    c = np.concatenate(([0.0], np.cumsum(x * x)))
    i = np.arange(max(1, (len(x) - w) * 1000 // rate)) * rate // 1000
    return (c[i + w] - c[i]) / w


def _centroid(x: np.ndarray, rate: int) -> float:
    P = np.abs(np.fft.rfft(x * np.hanning(len(x)))) ** 2
    f = np.fft.rfftfreq(len(x), 1.0 / rate)
    return float((f * P).sum() / (P.sum() + 1e-20))


STEM_GATES = {
    "word": (("drums_in_vocals_db", lambda N: N["leak"]["drums_in_vocals"]["re_stem_db"]),
             ("melody_in_vocals_db", lambda N: N["leak"]["melody_in_vocals"]["re_stem_db"]),
             ("vocal_floor_db", lambda N: N["vocal_floor"]["floor_db"]),
             ("gating_per_min", lambda N: N["gating"]["vocals"]["steps_per_min"]),
             ("musical_noise_db", lambda N: N["musical_noise"]["vocals"]["spottiness_db"])),
    "hit": (("vocals_in_drums_db", lambda N: N["leak"]["vocals_in_drums"]["re_stem_db"]),
            ("melody_in_drums_db", lambda N: N["leak"]["melody_in_drums"]["re_stem_db"]),
            ("drums_sustained_db", lambda N: N["drums_tonal"]["sustained_db"]),
            ("chopped_share", lambda N: N["chopped"]["share"])),
}


def stem_verdict(numbers: dict, kind: str) -> list[str]:
    """What stops this stem being scratched, from ``ears.stemcheck.measure``. Warn level, not fail: a scratch isolates the slice and
    pitches it up to 4x, so nothing masks a leak (stemcheck's own reasoning for a drum stem played solo)."""
    bad = []
    for key, read in STEM_GATES[kind]:
        v = read(numbers)
        if v is not None and v > THRESHOLDS[key][0]:
            bad.append(f"{key} {v:.1f} over {THRESHOLDS[key][0]:g}")
    return bad


@dataclass(frozen=True)
class Choice:
    sample: Sample | None
    reason: str
    numbers: dict           # the chosen candidate's measures, or how many candidates each gate stopped

    @property
    def ok(self) -> bool:
        return self.sample is not None


def choose_sample(stem: np.ndarray, kind: str, stem_numbers: dict | None, rate: int = SR, words: list[dict] | None = None,
                  drum_hits_s: np.ndarray | None = None) -> Choice:
    """A word's onset (``kind`` word, the vocal stem) or a hit (``kind`` hit, the drum stem), or a refusal.

    ``stem_numbers``: ``ears.stemcheck.measure`` of the song. None refuses: without them nothing says the stem is clean.
    ``words``: Whisper timings only, used to keep to real word starts; text is never read. ``drum_hits_s``: a word that doesn't
    land on a drum hit can't be hiding one, so those rank first.

    Gates: one onset (77 listeners preferred those, Hansen 2010), an attack standing out from what precedes it, a body of
    ``BODY_MIN_S`` to ``BODY_MAX_S``, a centre where pitch sweeps stay audible."""
    if kind not in STEM_GATES:
        raise ValueError(kind)
    if stem_numbers is None:
        return Choice(None, f"refused: no stem numbers for this {kind}: nothing says the stem is clean", {})
    dirty = stem_verdict(stem_numbers, kind)
    if dirty:
        return Choice(None, f"refused: {'vocal' if kind == 'word' else 'drum'} stem isn't clean enough to solo: " + "; ".join(dirty), {"stem": dirty})
    stem = np.asarray(stem, np.float64)
    mono = stem.mean(axis=1) if stem.ndim == 2 else stem
    stereo = stem if stem.ndim == 2 else np.stack((stem, stem), axis=1)
    env = _envelope(mono, rate)
    starts = hits_of(mono, rate)
    if words:
        at = np.array(sorted(float(w["start"]) for w in words if w.get("start") is not None))
        if len(at) and len(starts):
            near = np.abs(starts[:, None] / rate - at[None, :]).min(axis=1) <= 0.06
            starts = starts[near]
    stops = {"attack": 0, "quiet": 0, "too_short": 0, "too_low": 0, "too_high": 0}
    loud = float(np.percentile(env, 99.5))
    best, best_key = None, None
    for a in starts:
        ms = int(a * 1000 / rate)
        if ms < 80 or ms + 60 >= len(env):
            continue
        pre, post = float(env[ms - 70:ms - 10].mean()), float(env[ms:ms + 40].mean())
        attack_db = power_db(post) - power_db(pre)
        if attack_db < ATTACK_MIN_DB:
            stops["attack"] += 1
            continue
        end_ms = min(ms + int(BODY_MAX_S * 1000), len(env) - 1)
        body = env[ms:end_ms]
        top = int(body[:60].argmax())
        peak = float(body[top])
        if peak < loud * 10 ** (LEVEL_MIN_DB / 10):
            stops["quiet"] += 1
            continue
        fell = np.flatnonzero(np.convolve(body, np.ones(20) / 20, mode="valid") < peak * 10 ** (BODY_FLOOR_DB / 10))     # over 20 ms: a low tone dips each cycle
        fell = fell[fell > top]
        length = int(fell[0]) if len(fell) else len(body)
        # a second onset: 10 ms over the 30 ms before it by 6 dB, within 12 dB of the first
        short = np.convolve(body, np.ones(10) / 10, mode="valid")
        long_ = np.convolve(body, np.ones(30) / 30, mode="valid")
        n = max(0, min(len(short) - 30, len(long_)))
        second = np.flatnonzero((short[30:30 + n] > 4.0 * long_[:n]) & (short[30:30 + n] > peak * 10 ** -1.2))
        second = second[second + 30 > 40]
        if len(second) and second[0] + 30 < length:
            length = int(second[0]) + 30
        if length / 1000 < BODY_MIN_S:
            stops["too_short"] += 1
            continue
        seg = mono[a:a + int(length * rate / 1000)]
        centre = _centroid(seg, rate)
        if centre < CENTROID_MIN_HZ:
            stops["too_low"] += 1
            continue
        if centre > CENTROID_MAX_HZ:
            stops["too_high"] += 1
            continue
        clear = drum_hits_s is None or not len(drum_hits_s) or np.abs(drum_hits_s - a / rate).min() >= HIT_CLEAR_S
        key = (clear, length / 1000 >= BODY_ROOM_S, min(attack_db, 60.0))
        if best_key is None or key > best_key:
            best_key = key
            best = dict(start_s=a / rate, frame=int(a), length_s=length / 1000, attack_db=attack_db, centroid_hz=centre, clear_of_drums=bool(clear))
    if best is None:
        return Choice(None, f"refused: no {kind} in this stem passes: " + ", ".join(f"{k} {v}" for k, v in stops.items()), {"stopped": stops})
    n, lift = int(best["length_s"] * rate), int(LIFT_S * rate)
    a = best["frame"] - lift
    audio = stereo[a:a + lift + n].copy()
    audio[:lift] *= np.linspace(0.0, 1.0, lift)[:, None]
    fade = np.linspace(1.0, 0.0, min(int(EDGE_S * rate), n))[:, None]
    audio[-len(fade):] *= fade
    numbers = {k: round(v, 3) if isinstance(v, float) else v for k, v in best.items() if k != "frame"}
    what = "word onset" if kind == "word" else "hit"
    reason = (f"{what} at {best['start_s']:.2f} s: attack {best['attack_db']:.0f} dB over what precedes it, one onset in "
              f"{best['length_s']:.2f} s, centre {best['centroid_hz']:.0f} Hz"
              + ("" if best["clear_of_drums"] else ", on a drum hit: no cleaner one") + "; stem passes stemcheck's warn levels")
    return Choice(Sample(audio, lift, kind, best["start_s"], reason, rate), reason, numbers)


# --------------------------------------------------------------------------- the rule, as a proposal
WORD_ORDER = ("chirp", "flare_1", "transformer", "orbit", "baby", "tear", "drag", "crab", "twiddle")    # a first guess, by ear later
HIT_ORDER = ("stab", "chirp", "forward")
SOURCES = ("Knowledge 6: DJ.Studio on where a scratch goes and on overuse (single source); DJAI-058 on ending on the one; "
           "docs/TRANSITION-STUDY.md 6 for the rate; DJAI-639 on length")


def scratch_decision(shape: str, a_sings: bool, b_sings: bool, vocals_cuttable: bool, seconds_since_last: float | None,
                     joins_since_last: int | None, last_technique: str | None, sample_a: Choice | None, sample_b: Choice | None,
                     phrase_beats: int = BAR_BEATS) -> dict:
    """Does a scratch belong on this join, and how. Plain data; ``reason/rules.py`` owns the rulebook.

    ``shape``: the join's energy, as ``transition_fx`` reads it: rise, level, drop or cut. ``a_sings``/``b_sings``: over the phrase.
    ``vocals_cuttable``: clean stems let the vocal come out for the phrase. ``sample_a``/``sample_b``: ``choose_sample`` per song.
    ``phrase_beats``: how long the phrase to fill is; the scratch is as long, whatever that is.
    What sits under it, what is cut and the low cut are proposals: no source gives them for a scratch (Knowledge 6)."""
    def no(why: str) -> dict:
        return {"use": False, "because": why, "source": SOURCES, "strength": "practitioner"}
    if shape == "drop":
        return no("energy falls here: a scratch announces, and there is nothing to announce")
    if seconds_since_last is not None and seconds_since_last * PASSAGES_PER_MIN / 60 < 1:
        return no(f"too soon: long play measures {PASSAGES_PER_MIN} passages a minute, one every {60 / PASSAGES_PER_MIN:.0f} s")
    if joins_since_last is not None and joins_since_last < 2:
        return no("the join before had one: scratching every transition is the first thing called amateur")
    if (a_sings or b_sings) and not vocals_cuttable:
        return no("someone sings over the phrase and the stems can't take the vocal out: never over a line")
    source, chosen = ("incoming", sample_b) if sample_b is not None and sample_b.ok else ("outgoing", sample_a)
    if chosen is None or not chosen.ok:
        return no("neither song's stem gives a clean sample: refused, not faked with a foreign one")
    order = HIT_ORDER if chosen.sample.kind == "hit" else WORD_ORDER
    technique = next(t for t in order if t != last_technique)
    return {"use": True, "technique": technique, "beats": min(phrase_beats, PHRASE_MAX_BEATS), "sample_from": source, "sample": chosen.reason,
            "ends": "on the one of the join (DJAI-058): the last frame is just before it",
            "because": ("nobody sings here" if not (a_sings or b_sings) else "the vocal comes out for the phrase")
                       + ", so a scratch has the room to point at what's coming: "
                       + ("it teases the incoming song with its own sound" if source == "incoming" else "it hands over on the outgoing song's own sound"),
            "under": "the drums of whichever song holds the beat: a reference for the hands to sit on",
            "cut": ("vocals", ) if a_sings or b_sings else (),
            "low_cut": "as transition_fx's scratch finish; no source gives a number",
            "limit": f"at most {PASSAGES_PER_MIN} a minute, never on consecutive joins, never the same technique twice running",
            "source": SOURCES, "strength": "practitioner"}


# --------------------------------------------------------------------------- demo for the owner's ear, and the check
def check_events(y: np.ndarray, rate: int = SR) -> dict:
    """``scratch_events`` on a rendered phrase. A check, never the method (Knowledge 9): nothing here feeds back into the data."""
    ev = scratch_events(resample(y.mean(axis=1), rate, RATE), RATE)
    p = ev["passages"]
    return {"strokes": len(ev["strokes"]), "passages": len(p), "rate_per_s": [round(q["rate_per_s"], 1) for q in p],
            "st_per_s": [round(q["median_st_per_s"]) for q in p], "length_s": [round(q["end"] - q["start"], 2) for q in p],
            "gate_db": [round(q["gate_db"]) for q in p], "flip_ratio": [round(q["flip_ratio"], 2) for q in p],
            "brakes_s": [round(b["dur"], 2) for b in ev["brakes"]]}


DEMO = ("baby", "forward", "backward", "drag", "tear", "chirp", "stab", "transformer", "flare_1", "orbit", "crab", "twiddle",
        "slow_down", "spin_back")


def demo(track_dir: str | Path, mix_path: str | Path, out_dir: str | Path, start_s: float = 45.0) -> dict:
    """One short example per technique from one song, MP3 only: a bar of its own drums and bass to set the time, the phrase over
    the next bar, then the one. The level against the backing is a choice (loudest 100 ms matched): no source gives a number."""
    from .music.track import Track      # deferred: music pulls librosa, only this demo needs it
    T, out = Track.open(track_dir), Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    stems = {n: load(T.stem_path(n)).astype(np.float64) for n in ("vocals", "drums", "bass", "other") if T.stem_path(n)}
    mix = load(mix_path).astype(np.float64)
    n = min(len(mix), *(len(v) for v in stems.values()))
    stems, mix = {k: v[:n] for k, v in stems.items()}, mix[:n]
    rest = sum(v.mean(axis=1) for k, v in stems.items() if k not in ("vocals", "drums"))
    words = [{"start": w.get("start"), "end": w.get("end")} for w in T.words()]    # timings only
    numbers = measure(mix.mean(axis=1), stems["drums"].mean(axis=1), stems["vocals"].mean(axis=1), rest, words=words)
    word = choose_sample(stems["vocals"], "word", numbers, words=words, drum_hits_s=hits_of(stems["drums"].mean(axis=1), SR) / SR)
    hit = choose_sample(stems["drums"], "hit", numbers)
    bars = T.bars
    b0 = int(np.argmax(bars > start_s))
    s0 = int(bars[b0] * SR)
    bar_n, bpm = int(round((bars[b0 + 1] - bars[b0]) * SR)), 240.0 / (bars[b0 + 1] - bars[b0])
    bed = stems["drums"] + stems.get("bass", 0.0)
    report = {"track": Path(track_dir).name, "bpm": round(bpm, 1), "word": word.reason, "hit": hit.reason, "takes": {}}
    for i, name in enumerate(DEMO):
        t = TECHNIQUES[name]
        one = s0 + 2 * bar_n
        if name in ("slow_down", "spin_back"):    # the song itself under the hand, up to the one
            parts = (Part(name),)
            cue = one - int(t.steps * 60.0 / bpm / 4 * SR)
            source = Sample(mix[cue - 8 * SR:cue + 8 * SR], 8 * SR, "song", cue / SR, "the song at the cut", SR)
            z = mix[s0:s0 + 3 * bar_n].copy()
        else:
            chosen = hit if t.hit_ok and hit.ok else word if word.ok else hit
            if not chosen.ok:
                report["takes"][name] = {"refused": chosen.reason}
                continue
            parts, source = phrase(name), chosen.sample
            z = bed[s0:s0 + 3 * bar_n].copy()
        y = render(parts, source, bpm)
        at = 2 * bar_n - len(y)
        if source.kind == "song":
            z[at:2 * bar_n] = y
        else:
            z[at:2 * bar_n] += y * loudest_window_rms(z, SR, 0.1) / max(loudest_window_rms(y, SR, 0.1), 1e-9)
        z /= max(1.0, float(np.abs(z).max()) / 0.98)
        wav = out / f"{i + 1:02d}_{name}.wav"
        save_wav(wav, z.astype(np.float32))
        encode_mp3(wav, wav.with_suffix(".mp3"))
        wav.unlink()
        report["takes"][name] = {"sample": source.kind, "phrase_s": round(len(y) / SR, 2), "events": check_events(y)}
    (out / f"demo_{Path(track_dir).name}.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    return report


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m djai.lean.scratch", description=__doc__.split("\n")[0])
    ap.add_argument("track_dir")
    ap.add_argument("mix")
    ap.add_argument("out_dir")
    a = ap.parse_args(argv)
    print(json.dumps(demo(a.track_dir, a.mix, a.out_dir), indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
