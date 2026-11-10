"""Kick scratch drop (DJAI-282): scratch B's first-beat kick over A's last bars, then drop B on the 1 and stop A.

Demo and gate work only: scratches stay OFF in customer mixes; nothing in the planner or renderer imports this.

The technique, as researched for the owner (notes outside Git: research/scratching/KICK-SCRATCH-DROP.md):
* the "scratch drop" / "cue drop": B is cued on its first beat (the kick on the 1); while A plays, that cue is scratched
  "to let the audience know something is about to happen"; on the 1 of the next measure B is released and A stops at the
  same moment (hard cut);
* timing: A's last 1-2 bars; first bar one stroke per beat (1, 2, 3, 4), last bar strokes on the beats AND the "ands"
  (eighths), so the density builds into the drop; every stroke on the grid; silent ``gap_ms`` before B's 1 (golden rule);
* the bass of a scratched kick clashes with A's bass, so A's lows come down during the scratch bars (bass swap: lows from
  one deck at a time);
* the source is B's own first-beat kick, isolated from B's drums stem (``isolate_first_kick``); a comparison variant
  scratches B's full audio at its first beat (what a DJ literally does).

Isolation (``isolate_first_kick``): kick onsets are attacks of the drums stem's 30-150 Hz band. The first-beat hit is used
as it is when it is clean: little energy above 2 kHz (snare/hat bleed, ``max_hf_db``) and no other drum attack inside the
cut. Otherwise the hits of the SAME kick (their first 80 ms of low band correlate with the first-beat hit's at >= 0.8)
with the least bleed are aligned on it (cross-correlation) and averaged: the kick adds up, uncorrelated bleed does not.
Cut 2 ms before the onset, ``length_s`` long, 1 ms fade-in, 30 ms cosine fade-out; nothing else (dry).
"""
from __future__ import annotations

import numpy as np
from scipy.signal import butter, sosfiltfilt

from . import SAMPLE_RATE as SR
from . import scratch_bus as B
from . import scratch_transitions as X
from . import scratch_ttm as S
from .ears import scratch_judge as J

LOW = (30.0, 150.0)
ISO_BAND = (30.0, 500.0)
HF_HZ = 2000.0
KICK_LENGTH_S = 0.19       # song 18 doubles its kick 204 ms after the beat: a 190 ms cut holds one hit
MAX_HF_DB = -25.0          # choice: a hit with more than this share of energy above 2 kHz carries snare/hat bleed
SAME_KICK_CORR = 0.8       # choice
MIN_GAP_TO_NEXT_MS = 10.0  # a cut kick ends this long before the next low hit (choice)
MIN_KICK_S = 0.045         # and is never shorter than this (choice: the attack and the first cycles of the thump)
STAB_SPEED = 1.0           # a stab plays the kick at its own pitch (the owner: no squeal)
BABY_PEAK_SPEED = 1.5      # a baby's fastest point: the kick at most 1.5x (+7 semitones) at the peak of a stroke
A_LOW_CUT_HZ = 250.0       # A's lows come down under the kick scratch (bass swap: a DJ mixer's low band reaches about
#                            250 Hz; at 150 Hz the 100-150 Hz part of A's kick and bass stayed 8-13 dB under the scratch)
LOW_CUT_ORDER = 8          # applied forwards and backwards: 96 dB/octave, so A's kick and bass are gone under 150 Hz
KICK_BUS = dict(X.LESSON_BUS, hpf_on=False, dip_on=False)
"""The v3 lesson bus without the 150 Hz high-pass (it would remove the kick) and without the 3.2 kHz dip; mono (no Haas,
so the lows stay mono), the -1 dBFS limiter kept."""


def _mono(x):
    x = np.asarray(x, np.float64)
    return x.mean(axis=1) if x.ndim == 2 else x


def _band(x, lo, hi, sr=SR):
    return sosfiltfilt(butter(4, [lo, hi], btype="band", fs=sr, output="sos"), _mono(x))


def kick_onsets(drums: np.ndarray, sr: int = SR) -> list[float]:
    """Attacks of the drums stem's 30-150 Hz band (the judge's detector, 9 dB rise in 25 ms, 200 ms apart)."""
    return [a["t"] for a in J.attacks(_band(drums, *LOW, sr), sr, rise_db=9.0, rise_ms=25.0, floor_rel_db=-15.0,
                                      min_gap_ms=200.0, smooth_ms=J.PERC_SMOOTH_MS)]


def hit_metrics(drums: np.ndarray, t: float, sr: int = SR, length_s: float = KICK_LENGTH_S, all_onsets=None) -> dict:
    """Bleed and isolation of the hit at ``t``: energy above 2 kHz relative to the hit (dB), the steadiness of its decay
    (std of the log envelope around a straight-line fit after the peak, dB) and the next attack in ``all_onsets``
    (default: any drum attack) after it (ms)."""
    m = _mono(drums)
    i, n = max(0, int((t - 0.002) * sr)), int(length_s * sr)
    seg = m[i:i + n]
    hi = sosfiltfilt(butter(4, HF_HZ, btype="high", fs=sr, output="sos"), seg)
    e = float(np.sum(seg ** 2)) + 1e-20
    env = 10 * np.log10(np.convolve(seg ** 2, np.ones(441) / 441, "same") + 1e-12)
    k = int(np.argmax(env))
    tail = env[k:]
    tt = np.arange(len(tail))
    resid = float(np.std(tail - np.polyval(np.polyfit(tt, tail, 1), tt))) if len(tail) > 10 else 99.0
    acts = all_onsets if all_onsets is not None else [a["t"] for a in J.attacks(m, sr, floor_rel_db=-30.0)]
    nxt = [a for a in acts if a > t + 0.01]
    return dict(t=round(t, 4), hf_db=round(10 * np.log10(float(np.sum(hi ** 2)) / e + 1e-20), 1),
                decay_resid_db=round(resid, 2), level_dbfs=round(10 * np.log10(e / max(len(seg), 1)), 1),
                next_attack_ms=round(1000 * (min(nxt) - t), 1) if nxt else None)


def _clean(h: dict, length_s: float) -> bool:
    return h["hf_db"] <= MAX_HF_DB and (h["next_attack_ms"] is None or h["next_attack_ms"] >= 1000 * length_s)


def _lag(ref: np.ndarray, x: np.ndarray, max_lag: int) -> tuple[int, float]:
    c = np.correlate(x, ref, "full")[len(ref) - 1 - max_lag:len(ref) + max_lag]
    j = int(np.argmax(c))
    den = float(np.sqrt(np.dot(ref, ref) * np.dot(x, x))) + 1e-20
    return j - max_lag, float(c[j] / den)


def _cut(m: np.ndarray, t: float, length_s: float, sr: int) -> np.ndarray:
    """``length_s`` from the hit's first sample: the detector times a smoothed onset a few ms late, so the cut starts at
    the first sample within 36 dB of the hit's peak in the 15 ms before ``t`` onwards."""
    i = max(0, int((t - 0.015) * sr))
    seg = m[i:i + int((length_s + 0.015) * sr)]
    pk = np.abs(seg).max() if seg.size else 0.0
    j = int(np.argmax(np.abs(seg) >= pk * 10 ** (-36 / 20))) if pk > 0 else 0
    return seg[j:j + int(length_s * sr)].copy()


def finish(x: np.ndarray, sr: int = SR, fade_ms: float = 30.0) -> np.ndarray:
    y = np.asarray(x, np.float64).copy()
    a = min(int(0.001 * sr), len(y))
    y[:a] *= np.sin(np.linspace(0, np.pi / 2, a)) ** 2
    k = min(int(fade_ms / 1000 * sr), len(y))
    y[len(y) - k:] *= np.cos(np.linspace(0, np.pi / 2, k)) ** 2
    return y


def isolate_first_kick(drums: np.ndarray, first_beat_t: float, sr: int = SR, length_s: float = KICK_LENGTH_S,
                       k: int = 6, window_ms: float = 40.0) -> tuple[np.ndarray, dict]:
    """B's first-beat kick from B's drums stem (time 0 = the stem's start), mono. Returns (kick, report)."""
    m = _mono(drums)
    ons = kick_onsets(drums, sr)
    # isolation: no other low-band attack inside the cut (a kick roll or double kick), however close; hats every 16th are
    # bleed, measured by hf_db
    # (30-500 Hz: a kick's pitch sweeps down INTO 30-150 Hz, which that band alone hears as a second attack)
    allacts = [a["t"] for a in J.attacks(_band(drums, *ISO_BAND, sr), sr, rise_db=9.0, rise_ms=25.0, floor_rel_db=-20.0,
                                         smooth_ms=J.PERC_SMOOTH_MS)]
    near = [t for t in ons if abs(t - first_beat_t) <= window_ms / 1000.0]
    if not near:
        raise ValueError("no kick onset near B's first beat in the drums stem")
    t1 = min(near, key=lambda t: abs(t - first_beat_t))
    first = hit_metrics(drums, t1, sr, length_s, allacts)
    rep = dict(onsets=len(ons), first_beat_hit=first)
    if _clean(first, length_s):
        out = finish(_cut(m, t1, length_s, sr), sr)
        rep.update(method="the first-beat hit itself (clean)", hits_used=[t1])
    else:
        lo = _band(m, *LOW, sr)
        n80 = int(0.08 * sr)
        ref = lo[max(0, int((t1 - 0.002) * sr)):][:n80]
        cands = []
        for t in ons:
            if abs(t - t1) < 0.05:
                continue
            h = hit_metrics(drums, t, sr, length_s, allacts)
            seg = lo[max(0, int((t - 0.002) * sr) - 220):][:n80 + 440]
            if len(seg) < n80 + 440:
                continue
            lag, corr = _lag(ref, seg[220:220 + n80], 220)
            if corr >= SAME_KICK_CORR and (h["next_attack_ms"] is None or h["next_attack_ms"] >= 1000 * length_s):
                cands.append((h["hf_db"], t, lag, corr, h))
        cands.sort()
        use = cands[:k]
        if not use:
            # every hit of this kick is followed by another low hit (a double kick or an 808 retrigger): cut the
            # first-beat hit short, MIN_CUT_MS before the next low attack, so one stroke plays one hit
            nxt = first["next_attack_ms"]
            ln = length_s if nxt is None else float(np.clip((nxt - MIN_GAP_TO_NEXT_MS) / 1000, MIN_KICK_S, length_s))
            out = finish(_cut(m, t1, ln, sr), sr, fade_ms=min(30.0, 1000 * ln / 3))
            rep.update(method=f"the first-beat hit, cut {1000 * ln:.0f} ms long, before the next low hit "
                              f"({nxt} ms later; no hit of the same kick stands alone)", hits_used=[t1])
        else:
            acc = np.zeros(int(length_s * sr))
            for _, t, lag, _, _ in use:
                x = _cut(m, t + lag / sr, length_s, sr)
                acc[:len(x)] += x
            out = finish(acc / len(use), sr)
            rep.update(method=f"average of {len(use)} aligned hits of the same kick (first-beat hit not clean)",
                       hits_used=[round(u[1], 4) for u in use], correlations=[round(u[3], 3) for u in use],
                       hits_hf_db=[u[0] for u in use])
    hi = sosfiltfilt(butter(4, HF_HZ, btype="high", fs=sr, output="sos"), out)
    rep.update(result_hf_db=round(10 * np.log10(float(np.sum(hi ** 2)) / (float(np.sum(out ** 2)) + 1e-20) + 1e-20), 1),
               length_s=round(len(out) / sr, 3))
    return out, rep


# ---------------------------------------------------------------- patterns (A's last bars, B's tempo)
def stroke_steps(bars: int = 2) -> list[float]:
    """Quarters in every bar but the last, beats and "ands" (eighths) in the last bar (the cue-drop build)."""
    out = [b * 16 + q for b in range(bars - 1) for q in (0, 4, 8, 12)]
    return out + [(bars - 1) * 16 + e for e in range(0, 16, 2)]


def drop_stabs(bpm: float, bars: int = 2, kick_s: float = KICK_LENGTH_S, speed: float = STAB_SPEED) -> S.Pattern:
    """Stabs: on each stroke step a push at ``speed`` (constant, so the kick keeps its pitch) with the fader open ON the
    grid line and closed before the next stroke, then a silent return. A quarter plays the kick for a 16th; an eighth for
    0.8 of a 16th (room for the return)."""
    steps = stroke_steps(bars)
    t16 = 60.0 / bpm / 4
    mv, fd = [], []
    for i, o in enumerate(steps):
        nxt = steps[i + 1] if i + 1 < len(steps) else bars * 16
        ln = min(1.0 if nxt - o >= 4 else 0.8, kick_s / t16)
        span = S._span(ln, bpm, speed)
        mv += [S.Move(o, ln, span, "linear", lead_ms=S.STAB_LEAD_MS), S.Move(o + ln, nxt - o - ln, S.CUE)]
        fd += [S.Fader(o, "open"), S.Fader(o + ln, "closed")]
    return S.Pattern("drop_stabs", bars * 16, tuple(mv), tuple(fd), None, "closed",
                     "quarters, then beats and ands in the last bar: open on the line, push at 1x, cut, silent return",
                     "cue drop (Atendido; Liftoff; DDJT); TTM stab")


def drop_babies(bpm: float, bars: int = 2, peak_speed: float = BABY_PEAK_SPEED) -> S.Pattern:
    """Babies (no fader): on each stroke step a push over a 16th and a pull back over the next, minimum-jerk, sized so
    the fastest point is ``peak_speed``; the record rests between strokes (a resting record is silent). The hand starts
    51 ms early (Hansen P3's lead), so the record already moves when it crosses the kick on the grid line (with the 25 ms
    baby lead the kick sounded 16 ms late, R31)."""
    steps = stroke_steps(bars)
    span = S._span(1.0, bpm, peak_speed / 1.875)      # min-jerk peak speed = 1.875 x mean
    mv = []
    for o in steps:
        mv += [S.Move(o, 1.0, span, lead_ms=S.LEAD_MS), S.Move(o + 1.0, 1.0 / S.BACK_RATIO, S.CUE)]
    return S.Pattern("drop_babies", bars * 16, tuple(mv), (), None, "open",
                     "quarters, then beats and ands in the last bar: push a 16th, pull a 16th, fader open",
                     "cue drop; TTM baby")


PATTERNS = {"stabs": drop_stabs, "babies": drop_babies}


# ---------------------------------------------------------------- the transition
def low_cut(x: np.ndarray, t0: float, t1: float, hz: float = A_LOW_CUT_HZ, ramp_ms: float = 30.0, sr: int = SR) -> np.ndarray:
    """``x`` with its lows taken out between ``t0`` and ``t1``: an 8th-order high-pass (zero phase) cross-faded in and out
    over ``ramp_ms`` (raised cosine), so the change makes no click (the bass-swap EQ move)."""
    x = np.asarray(x, np.float64)
    hp = sosfiltfilt(butter(LOW_CUT_ORDER, hz, btype="high", fs=sr, output="sos"), x, axis=0)
    n = len(x)
    w = np.zeros(n)
    i0, i1, r = int(t0 * sr), int(t1 * sr), max(1, int(ramp_ms / 1000 * sr))
    w[i0:i1] = 1.0
    up = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, r))
    w[max(0, i0 - r):i0] = up[r - min(r, i0):]
    j = min(n, i1 + r)
    w[i1:j] = up[::-1][:j - i1]
    w = w[:, None] if x.ndim == 2 else w
    return x * (1 - w) + hp * w


def kick_drop(a: X.Song, a_final_bar: int, b: X.Song, source: S.Source, rules: X.Rules = X.Rules(), bars: int = 2,
              pattern: str = "stabs", b_bars: int = 2, gain_db: float = -12.0, carve: bool = True,
              cut_a_low_until_tb: bool = True) -> X.Transition:
    """The scratch drop: ``pattern`` on ``source`` (B's kick) over A's last ``bars`` bars at A's (= B's) tempo, silent
    ``gap_ms`` before B's 1; A's lows carved under the scratch; A hard-cut at B's 1; B dropped from its first beat.
    ``gain_db``: the scratch channel's gain (the level fit sets it). Beat-matched: A must already be at B's tempo."""
    if abs(a.bpm - b.bpm) > 0.05:
        raise ValueError("kick_drop is beat-matched: A and B need the same tempo")
    rep = X.assess(a, a_final_bar, b, rules)
    a0, fa, tb = X._frame(a, a_final_bar, bars)
    start = tb - bars * a.bar()
    n = int((tb + b_bars * b.bar() + 1.0) * SR)
    s = B.settings(**KICK_BUS)
    pat = PATTERNS[pattern](a.bpm, bars) if pattern == "babies" else drop_stabs(a.bpm, bars, len(source.audio) / SR)
    pat = S.end_before(pat, a.bpm, X.render_gap(rules, s))
    r = S.render(pat, a.bpm, source)
    x = np.zeros(n)
    i = int(round(start * SR))
    x[i:i + len(r.audio)] = _mono(r.audio)
    out = B.process(x, a.bpm, s, gain_db=gain_db, n_out=n)
    out.scratch = X._mute_from(out.scratch, tb - rules.gap_ms / 1000.0)
    a_heard = X._a_track(a, a0, n)
    if carve:
        a_heard = low_cut(a_heard, start, tb if cut_a_low_until_tb else tb - rules.gap_ms / 1000.0)
    a_heard = X._fade_cut(a_heard, tb)
    b_track = X._place(n, b.audio[int(round(b.downbeat * SR)):], tb)
    m = X._scratch_metrics(r, start)
    rep.update(scratch=m, source=source.label, pattern=pat.name, ttm=pat.ttm, strokes=stroke_steps(bars),
               scratch_gain_db=gain_db, a_low_cut=dict(hz=A_LOW_CUT_HZ, from_s=round(start, 4), to_s=round(tb, 4)) if carve
               else None, a_cuts_s=[tb], sends=dict(reverb=False, throw=False), bus="KICK_BUS (no 150 Hz high-pass, mono)")
    parts = dict(a=a_heard, b=b_track, scratch=out.scratch)
    return X._finish("kick_drop", parts, tb, rep, out.scratch, b_track, rules.gap_ms)


def stroke_attacks_on_grid(dry: np.ndarray, tb: float, bpm: float, bars: int = 2, tol_ms: float = 15.0, sr: int = SR) -> dict:
    """Helper for the demo: the dry scratch's attacks against the drop grid (quarters, eighths in the last bar)."""
    acts = [a["t"] for a in J.attacks(dry, sr, smooth_ms=J.PERC_SMOOTH_MS)]
    beat = 60.0 / bpm
    allowed = [tb - bars * 4 * beat + q * beat for q in range((bars - 1) * 4)] + \
              [tb - 4 * beat + e * beat / 2 for e in range(8)]
    d = [min(abs(t - g) for g in allowed) * 1000 for t in acts if t < tb]
    return dict(attacks=len(d), worst_ms=round(max(d), 1) if d else None)


def kick_source(kick: np.ndarray, label: str) -> S.Source:
    return S.Source(np.asarray(kick, np.float64), label, synthetic=False)
