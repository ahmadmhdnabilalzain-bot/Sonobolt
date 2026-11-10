"""Phrase composer (scratch v3): scratch phrases that play WITH the music, from the owner's 15 lessons. Prototype, off by default.

A phrase is built from short units (one hit or one small figure each) placed on the 16th grid, then rendered by
``scratch_ttm``. Rules, each with where it comes from ([inference] = my reading, not shown in a lesson):

1. Technique switches every 1-2 bars, baby -> chirp -> transform -> flare by default: L13 automates Gross Beat's time slot
   with stepped points so the pattern changes per section ("moving from here to there to 11 to 10"); one pattern on
   everything is only a start (L13).
2. Irregular strokes: every stroke's span is scaled by U(1 - v, 1 + v), v = ``variation`` (default 0.2, asked range
   0.15-0.30): L13's Scrt Patt presets are irregular staircases (steps of different sizes). The amount is a choice.
3. Occasional jump and wiggle: a unit may start from a later point of the sound (L13 Scrt Patt 5: a vertical jump of the
   offset, a cut back in time) or be a down-up-down wiggle (L13 Scrt Patt 11). Probabilities are choices.
4. Cut-type hits start at full speed and slow (``dive`` strokes), the depth varied per hit: L12/L14 (pitch envelope decay
   only, tension decreased, AMT ridden live so each hit drops a different amount).
5. Call and response with the drums [inference]: a unit is less likely on a 16th where the drums hit (kick or snare onset)
   and more likely on the 16th right after a snare, so the scratch answers the drums instead of covering them. No lesson
   states this; L15's chops sit on the grid with gaps, never stacked on the song's hits.
6. Fill gaps between the song's phrases [inference]: where the vocal is active, units are very unlikely (L04: never move
   under a sung phrase; L10: vocals and instrumentals kept apart). Needs a vocal-activity curve; without one the rule is off.
7. Build into the transition [inference]: over the last ``build_bars`` the density doubles and the hits get deeper (higher
   pitch), cut-type hits only; the phrase is silent before the next downbeat (the golden rule, applied by the caller).
   L15's last chop sits right before the song's downbeat; the rising density is my inference.
8. Onsets stay on the grid: every unit's audible onset is its grid line (``scratch_ttm`` lead strokes and fader edges).

No ducking and no space effects come with a phrase (owner, 10 Nov: "duck nothing and add no space effects on the routine
except what the lessons show"; no FL lesson processes the scratch).
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from . import scratch_ttm as S

SCHEDULE = ("baby", "chirp", "transform", "flare")
UNIT_STEPS = {"baby": 2, "chirp": 2, "transform": 4, "flare": 4, "dive": 2, "wiggle": 2}
DENSITY = {"baby": 3, "chirp": 3, "transform": 2, "flare": 2, "dive": 4, "wiggle": 3}     # units per bar (choice)


@dataclass
class Phrase:
    pattern: S.Pattern
    units: list[dict] = field(default_factory=list)
    blocks: list[tuple[int, int, str]] = field(default_factory=list)     # (first bar, bars, technique)


def _scaled(rng, v: float) -> float:
    return float(1.0 + rng.uniform(-v, v)) if v > 0 else 1.0


def _unit(kind: str, bpm: float, rng, v: float, depth: float, jump: float) -> S.Pattern:
    """One unit starting on its grid line at step 0, the record returning to cue by its end. ``jump``: degrees into the sound
    where the unit starts (0 = the sticker)."""
    span = S._span(1, bpm) * depth
    if kind == "dive":
        hold = float(rng.uniform(0.45, 0.85))
        mv = (S.Move(0, 0.9, jump + span * 0.9 * _scaled(rng, v), "dive", lead_ms=20.0, at=jump), S.Move(0.9, 1.1, S.CUE))
        return S.Pattern("dive", 2, mv, (S.Fader(0, "open"), S.Fader(hold, "closed")), None, "closed")
    if kind == "baby":
        mv = (S.Move(0, 1, jump + span * _scaled(rng, v), lead_ms=S.BABY_LEAD_MS, at=jump), S.Move(1, 1, S.CUE))
        return S.Pattern("baby", 2, mv, (), None, "open")
    if kind == "chirp":
        mv = (S.Move(0, 0.6, jump + S.CHIRP_SPAN_DEG * depth * _scaled(rng, v), lead_ms=S.BABY_LEAD_MS, at=jump),
              S.Move(0.6, 1.4, S.CUE))
        return S.Pattern("chirp", 2, mv, (S.Fader(0.6, "click", hold_ms=S.CHIRP_CLOSED_MS, align="centre"),), None, "open")
    if kind == "transform":
        s2 = S._span(2, bpm) * depth * _scaled(rng, v)
        mv = (S.Move(0, 1.7, jump + s2, lead_ms=S.LEAD_MS, at=jump), S.Move(1.7, 2.3, S.CUE))
        fd = []
        for k in (0, 1, 2, 3):
            fd += [S.Fader(k, "open"), S.Fader(k + 0.4, "closed")]
        return S.Pattern("transform", 4, mv, tuple(fd), None, "closed")
    if kind == "flare":
        h, lead = S._ms_steps(S.CLICK_MS, bpm), S._ms_steps(S.LEAD_MS, bpm)
        push = 2 - h + lead
        mv = (S.Move(0, push, jump + S._span(2, bpm) * depth * _scaled(rng, v), lead_ms=S.LEAD_MS, at=jump),
              S.Move(push, 4 - push, S.CUE))
        return S.Pattern("flare", 4, mv, (S.Fader(1, "click"), S.Fader(3, "click")), None, "open")
    if kind == "wiggle":
        w = 8.0 * depth
        mv = (S.Move(0, 0.4, jump + w * _scaled(rng, v), lead_ms=S.BABY_LEAD_MS, at=jump),
              S.Move(0.4, 0.3, jump + w * 0.3), S.Move(0.7, 0.4, jump + w * 1.2 * _scaled(rng, v)), S.Move(1.1, 0.9, S.CUE))
        return S.Pattern("wiggle", 2, mv, (), None, "open")
    raise ValueError(f"unknown unit {kind!r}")


def _blocks(bars: int, build_bars: int, schedule, switch, rng) -> list[tuple[int, int, str]]:
    out, b, k = [], 0, int(rng.integers(len(schedule)))
    body = bars - build_bars
    while b < body:
        n = int(min(rng.choice(switch), body - b))
        out.append((b, n, schedule[k % len(schedule)]))
        b, k = b + n, k + 1
    if build_bars:
        out.append((body, build_bars, "build"))
    return out


def _scores(steps: int, drums, vocal) -> np.ndarray:
    sc = np.ones(steps)
    if drums is not None:
        d = np.asarray(drums, float)[:steps]
        sc *= np.where(d > 0.5, 0.15, 1.0)                        # rule 5: not on the drums' hits
        after = np.concatenate([[0.0], d[:-1]])
        sc *= np.where(after > 0.5, 1.6, 1.0)                     # ... but right after them
    if vocal is not None:
        sc *= np.where(np.asarray(vocal, float)[:steps] > 0.5, 0.05, 1.0)   # rule 6: fill the gaps
    return sc


def compose(bars: int, bpm: float, *, drums=None, vocal=None, seed: int = 0, variation: float = 0.2,
            schedule=SCHEDULE, switch=(1, 2), build_bars: int = 1, jump_p: float = 0.12, wiggle_p: float = 0.12,
            density_scale: float = 1.0) -> Phrase:
    """Compose ``bars`` bars at ``bpm``. ``drums`` / ``vocal``: per-16th 0..1 curves (length bars * 16) or None."""
    if not 0.0 <= variation <= 0.5:
        raise ValueError("variation must be 0..0.5")
    if bars < 1 or not 0 <= build_bars <= bars:
        raise ValueError("bad bar counts")
    rng = np.random.default_rng(seed)
    total = bars * 16
    score = _scores(total, drums, vocal)
    taken = np.zeros(total + 4, bool)
    units = []
    blocks = _blocks(bars, build_bars, schedule, switch, rng)
    for b0, nb, tech in blocks:
        lo, hi = b0 * 16, (b0 + nb) * 16
        if tech == "build":
            # rule 7: cut-type hits, density doubling across the build, deeper towards its end
            steps = [s for s in range(lo, hi - 1, 2) if s < lo + (hi - lo) // 2] + list(range(lo + (hi - lo) // 2, hi - 1))
            for s in steps:
                frac = (s - lo) / max(hi - lo, 1)
                units.append(dict(step=s, kind="dive", depth=1.0 + 0.3 * frac, jump=0.0))
                taken[s:s + 1] = True
            continue
        want = int(round(DENSITY[tech] * nb * density_scale))
        cand = list(range(lo, hi - UNIT_STEPS[tech] + 1))
        for _ in range(want):
            free = [s for s in cand if not taken[s:s + UNIT_STEPS[tech]].any() and score[s] >= 0.1]   # never under a vocal
            if not free:
                break
            p = score[free] / score[free].sum()
            s = int(rng.choice(free, p=p))
            kind = tech
            if rng.random() < wiggle_p and not taken[s:s + 2].any():
                kind = "wiggle"
            jump = float(rng.uniform(15.0, 40.0)) if rng.random() < jump_p else 0.0
            units.append(dict(step=s, kind=kind, depth=float(rng.uniform(0.85, 1.15)), jump=jump))
            taken[s:s + UNIT_STEPS[kind]] = True
    units.sort(key=lambda u: u["step"])
    for scale in (1.0, 0.85, 0.72, 0.6, 0.5):       # a figure too fast for the hands is made smaller, not refused
        pat = _assemble(units, total, bpm, np.random.default_rng(seed + 1), variation, scale)
        try:
            S.validate(pat, bpm)
            break
        except ValueError:
            continue
    else:
        raise ValueError("no playable phrase: too fast at this tempo")
    pat = S.Pattern(pat.name, pat.steps, pat.moves, pat.fader, None, pat.fader_start,
                    "composed: " + ", ".join(f"bars {b + 1}-{b + n}: {t}" for b, n, t in blocks), "scratch_phrase (L12-L15)")
    return Phrase(pat, units, blocks)


def _assemble(units, total, bpm, rng, variation, scale) -> S.Pattern:
    parts, pos = [], 0
    for u in units:
        if u["step"] > pos:
            parts.append(S.Pattern("rest", u["step"] - pos, (), (), None, "closed"))
        up = _unit(u["kind"], bpm, rng, variation, u["depth"] * scale, u["jump"])
        nxt = min([w["step"] for w in units if w["step"] > u["step"]], default=total)
        if u["step"] + up.steps > nxt:           # a dense build: shorten the unit to the next onset
            up = _shorten(up, nxt - u["step"])
        parts.append(up)
        pos = u["step"] + up.steps
    if pos < total:
        parts.append(S.Pattern("rest", total - pos, (), (), None, "closed"))
    pat = S.concat(parts, name=f"phrase{total // 16}")
    return S.Pattern(pat.name, pat.steps, pat.moves, pat.fader, None, parts[0].fader_start)


def _shorten(p: S.Pattern, steps: float) -> S.Pattern:
    """Squeeze a unit into ``steps`` (a build's 16th-note hits): moves and fader events scaled in time, spans by k^1.5 so the
    hands stay under ``scratch_ttm.MAX_SPEED`` (a faster figure is a smaller one)."""
    k = steps / p.steps

    def to(m):
        if m.to is S.CUE or m.to is None:
            return m.to
        return m.at + (m.to - m.at) * k ** 1.5
    mv = tuple(S.Move(m.step * k, m.steps * k, to(m), m.shape, m.unit, m.lead_ms, m.at) for m in p.moves)
    fd = tuple(S.Fader(f.step * k, f.state, f.edge_ms, f.hold_ms, f.align) for f in p.fader)
    return S.Pattern(p.name, steps, mv, fd, p.start, p.fader_start, p.ttm, p.source)


def drum_curve(audio: np.ndarray, sr: int, grid_times: np.ndarray) -> np.ndarray:
    """Per-16th drum hit curve 0..1 from the music itself: kick band (30-150 Hz) and snare band (150-400 Hz plus 2-5 kHz)
    onset strengths at each 16th (``downbeat.band_onset``), each normalised by its 90th percentile, the larger kept."""
    from .downbeat import band_onset
    k = band_onset(audio, sr, grid_times, 30.0, 150.0)
    s = band_onset(audio, sr, grid_times, 150.0, 400.0) + band_onset(audio, sr, grid_times, 2000.0, 5000.0)
    norm = lambda v: np.clip(v / max(np.percentile(v, 90), 1e-9), 0, 1)     # noqa: E731
    return np.maximum(norm(k), norm(s))
