"""BPM-gap bridge beat, prototype (DJAI-235, DJAI-285): a drum groove built from the two songs' own hits carries the tempo
from song A to song B, blended with both, with scratches on top.

Demo and gate work only: off by default; nothing in the planner or renderer imports this module.

Design: ``research/bridge/DESIGN.md`` (outside Git), from the owner's spec and lessons L01-L10. ``choose_method`` maps the
BPM gap to the taught method; this module builds the 10-35 BPM rows. Counted in the owner's bars (bar 0 = the end of A's
chorus = his "bar 1"):

* bars -4..-1: A's chorus end at A's own tempo. Over the 16ths after its clap on beat 4 of bar -3 the beat TAKES OVER A's
  drums (A's drums stem out, the same one-shots in A's pattern on A's grid in), so nothing doubles; A (now vocals and
  music) is high-passed 30 -> 400 Hz over its last 2 bars (L09/L10's filter that prepares the ear).
* bar 0: A stops on the 1 (10 ms). A's last beat (vocal+melody stems) goes into an echo whose repeats land on the RIDDEN
  grid (L08: the echo at the new tempo) and a long reverb (L10); for gaps over ``LOOP_GAP_BPM`` it is also held as a
  1-beat loop, rolled to 1/2 beat in its last bar, high-passed and faded (L09 loop, L01 slip rolls: the masked ride).
* bars 0..R-1: the ride. The beat (with A's tail and a small room) speeds from A's tempo to B's on a smoothstep in beats;
  hats cross-fade to B's over the ride's first bar, the snare switches on its middle downbeat, the kick at its end. R is
  the shortest ride inside the lessons' rates (mean <= ``RATE_MEAN_MAX``, peak <= ``RATE_PEAK_MAX`` BPM/s).
* bars R..7: hold at B's tempo in B's pattern. Scratches (B's kick, babies on the off-beats) over the owner's bars 1-8.
* bars 8..15: B's intro, its own audio at its own tempo (never stretched), comes in on its own grid, lows cut, held
  ``B_INTRO_DB`` under; the beat's hits follow B's own hits within ``FOLLOW_MS``; its hats and snare recede; the
  cue-drop build in bars 14-15, silent ``GOLDEN_GAP_MS`` before the 1 or before B's vocal pickup.
* bar 16 (the landing, the 1): B's lead-vocal bar. B full with its lows, the beat's kick and snare out, hats decay.

Key lock: no song is resampled, the beat's hits are placed on the tempo map (never pitch-shifted) and A's loop repeats
are re-triggered and cut, so nothing changes pitch (L01: "otherwise it's gonna go pretty chipmunky").
Licence: every drum hit comes from the two songs' drums stems; no third-party sample.
Timing: one detector (``bridge_judge.voice_attacks``) times the songs' hits, the one-shots and the rendered beat; each kit
keeps its song's micro-timing per voice and step (``Kit.feel``).

Values marked "choice" are mine, not taught. Nothing here is listening-accepted.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np
from scipy.signal import butter, sosfilt, sosfiltfilt

from . import SAMPLE_RATE as SR

# ---------------------------------------------------------------- design numbers
GAP_BPM = 10.0              # DJAI-053: up to 10 BPM the engine blends; above it the bridge
LOOP_GAP_BPM = 20.0         # choice inside DESIGN.md's table: from here A is also held as a 1-beat loop (A5 mask)
MAX_RIDE_GAP_BPM = 50.0     # L08: "85 and 128, you don't want to solve that by adjusting the tempo"; L01 ~50 "weird"
RATE_MEAN_MIN = 1.6         # BPM/s, lessons measured: L06 1.6, L07 1.7
RATE_MEAN_MAX = 2.7         # choice: smoothstep peaks at 1.5x its mean, so a mean of 2.7 peaks near 4.0
RATE_PEAK_MAX = 4.0         # BPM/s, lessons measured: L09 4, L02 3.3-3.6, L05 3 (means); the owner's bar
RIDE_BARS = (2, 8)          # the ride's length in bars (L07 plans 8; most lessons ~5)
LAYIN_BARS = 4              # the beat comes up over A's chorus's last 4 bars (owner: "on A's second chorus")
BRIDGE_BARS = 16            # the owner's 16 bars (DJAI-235)
BLEND_BARS = 8              # his bars 9-16: B's intro blends in
B_FADE_BARS = 2             # B's intro is fully up 2 bars after it enters (choice)
DROP_BARS = 2               # the cue-drop scratch build before the 1 (scratch_kick)
SWEEP_BARS = 2              # A's high-pass sweep over its last 2 bars (L09 PRO TIP, L10 "filter off")
SWEEP_HZ = (30.0, 400.0)    # choice: from inaudible to a thin A by the 1
B_LOW_CUT_HZ = 200.0        # B's lows held back until the 1 (one low end at a time; parked prototype's research 5.5)
ECHO_FEEDBACK = 0.5         # choice; L10 "a lot of echo"
ECHO_HP_HZ, ECHO_LP_HZ = 300.0, 6000.0    # the scratch bus's throw band (scratch_bus.BusSettings)
ECHO_LEVEL_DB = -4.0        # choice: A's echo relative to A
REVERB_SEND = 0.30          # L10 "a lot of reverb"; choice
LOOP_LEVEL_DB = -3.0        # choice: A's loop relative to A
LOOP_HP_HZ = (250.0, 2500.0)  # the loop's high-pass rises over the loop (L09 PRO TIP "echo + high-pass")
TARGET_LUFS = -14.0         # both songs (the engine's target)
BEAT_UNDER_DB = -3.0        # choice: the beat alone sits 3 LU under the songs (drums alone at a song's LUFS sound huge)
SCRATCH_LU = 0.0            # choice inside the scratch judge's provisional -5..+5 LU window (DJAI-283)
SCRATCH_PEAK_SPEED = 2.0    # choice: a baby's fastest point (scratch_kick uses 1.5: at 98 BPM its strokes peaked under the
#                             judge's 1.3x "hand stroke" floor once the record's inertia smoothed them)
SCRATCH_PRESENCE_DB = 12.0  # choice: lift of the scratch's 250 Hz-2 kHz band (see default_scratch)
DROP_BOOST_DB = 0.0         # choice: the cue-drop build over B's intro, above the ride's strokes (6 dB made the build
#                             louder than B's 1: 3-4 LU over the songs, then a drop at the landing)
B_INTRO_DB = 6.0            # choice: B's intro under its full level until the 1
BEAT_ROOM_SEND = 0.45       # choice: the beat's room return re the dry beat
BEAT_ROOM_RT60 = 1.3        # choice: a live room (0.25 / 0.9 s still left 110-150 ms under -60 dBFS at 98 BPM)
RECEDE = 0.35               # choice: the beat's hats and snare by the last bar before the 1, re full
FOLLOW_MS = 25.0            # choice: under B's intro a beat hit moves onto B's own hit this close
GOLDEN_GAP_MS = 30.0        # scratch silent before B's 1 (DJAI-253 golden rule; judge needs >= 20 ms)
CEILING_DBTP = -1.0
EDGE_MS = 10.0              # every gain step is a raised-cosine ramp this long: no clicks
STEPS = 16                  # the pattern grid: 16ths in a 4/4 bar
BPB = 4


def choose_method(a_bpm: float, b_bpm: float) -> dict:
    """The design table (DESIGN.md): which taught method a join A -> B gets. Gaps in the fast song's frame, as
    ``mix.tempo.join_relation`` measures them (half/double-time first)."""
    from .mix.tempo import join_relation
    gap, rel = join_relation(a_bpm, b_bpm, max_gap=GAP_BPM)
    if gap > GAP_BPM and rel != "direct":
        gap, rel = abs(b_bpm - a_bpm), "direct"     # half/double time does not bring it within 10: ride the real gap
    r = b_bpm / a_bpm
    out = dict(gap_bpm=round(gap, 2), relation=rel, ratio=round(r, 4))
    if gap <= GAP_BPM:
        return dict(out, method="blend", bridge=False, lessons="DJAI-053; L10 meet halfway" if rel == "direct" else
                    "A9 half/double-time pairing (L06, L10)")
    near_43 = min(abs(r - 4 / 3) / (4 / 3), abs(r - 3 / 4) / (3 / 4))
    if gap > MAX_RIDE_GAP_BPM:
        return dict(out, method="drop_on_one_echo_out", bridge=False, lessons="A1, A2 (L01, L08, L10)")
    try:
        ride_bars(a_bpm, b_bpm)
    except ValueError as e:
        return dict(out, method="drop_on_one_echo_out", bridge=False, lessons="A1, A2 (L01, L08, L10); A7 split (L04)",
                    why=str(e))
    loop = gap > LOOP_GAP_BPM
    out.update(method="bridge_beat_masked_ride" if loop else "bridge_beat_ride", bridge=True, a_loop=loop,
               lessons="A4 sync ride (L02, L05, L09, L10) + A2 echo at the new tempo (L08)" +
                       (" + A5 1-beat loop / rolls, echo, HPF (L01, L09)" if loop else ""))
    if near_43 <= 0.015:
        out["also_possible"] = "A8 3/4-beat ratio loop (L03), not built in v1"
    return out


# ---------------------------------------------------------------- the tempo map
def smoothstep(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


@dataclass(frozen=True)
class TempoMap:
    """Beats -> clip seconds through knots (dense in the ride). Beat 0 is the first lay-in bar's downbeat."""
    knot_beats: np.ndarray
    knot_s: np.ndarray
    a_bpm: float
    b_bpm: float
    ride_start_beat: float
    ride_beats: float

    def time_of(self, beats):
        b = np.asarray(beats, float)
        t = np.interp(b, self.knot_beats, self.knot_s)
        lo, hi = b < self.knot_beats[0], b > self.knot_beats[-1]
        t = np.where(lo, self.knot_s[0] + (b - self.knot_beats[0]) * 60.0 / self.a_bpm, t)
        return np.where(hi, self.knot_s[-1] + (b - self.knot_beats[-1]) * 60.0 / self.b_bpm, t)

    def beat_of(self, t):
        t = np.asarray(t, float)
        u = np.interp(t, self.knot_s, self.knot_beats)
        u = np.where(t < self.knot_s[0], self.knot_beats[0] + (t - self.knot_s[0]) * self.a_bpm / 60.0, u)
        return np.where(t > self.knot_s[-1], self.knot_beats[-1] + (t - self.knot_s[-1]) * self.b_bpm / 60.0, u)

    def bpm_at(self, beats):
        x = (np.asarray(beats, float) - self.ride_start_beat) / max(self.ride_beats, 1e-9)
        return self.a_bpm + (self.b_bpm - self.a_bpm) * smoothstep(x)

    def rate(self, beats) -> np.ndarray:
        """d(BPM)/dt in BPM per second at ``beats`` (analytic: dBPM/dbeat x dbeat/dt)."""
        x = (np.asarray(beats, float) - self.ride_start_beat) / max(self.ride_beats, 1e-9)
        inside = (x > 0) & (x < 1)
        dsdx = np.where(inside, 6 * x * (1 - x), 0.0)
        return (self.b_bpm - self.a_bpm) * dsdx / self.ride_beats * self.bpm_at(beats) / 60.0

    def ride_seconds(self) -> float:
        return float(self.time_of(self.ride_start_beat + self.ride_beats) - self.time_of(self.ride_start_beat))


def tempo_map(a_bpm: float, b_bpm: float, t0: float, ride_start_beat: float, ride_beats: float, end_beat: float,
              knots_per_beat: int = 64) -> TempoMap:
    """A at ``a_bpm`` from beat 0 (clip time ``t0``), a smoothstep ride over ``ride_beats`` from ``ride_start_beat``, B's
    tempo after it until ``end_beat`` (and beyond, by extension). Seconds are the integral of 60 / BPM (trapezoids)."""
    beats = np.linspace(0.0, end_beat, int(end_beat * knots_per_beat) + 1)
    x = (beats - ride_start_beat) / ride_beats
    bpm = a_bpm + (b_bpm - a_bpm) * smoothstep(x)
    spb = 60.0 / bpm
    s = t0 + np.concatenate(([0.0], np.cumsum(np.diff(beats) * (spb[1:] + spb[:-1]) / 2)))
    return TempoMap(beats, s, float(a_bpm), float(b_bpm), float(ride_start_beat), float(ride_beats))


def ride_rates(a_bpm: float, b_bpm: float, bars: int) -> dict:
    """Mean and peak rate (BPM/s) of a smoothstep ride of ``bars`` bars."""
    m = tempo_map(a_bpm, b_bpm, 0.0, 0.0, bars * BPB, bars * BPB)
    dur = m.ride_seconds()
    u = np.linspace(0, bars * BPB, 2001)
    return dict(bars=bars, seconds=dur, mean=abs(b_bpm - a_bpm) / dur, peak=float(np.abs(m.rate(u)).max()))


def ride_bars(a_bpm: float, b_bpm: float) -> dict:
    """The shortest ride (bars) inside the lessons' rates: mean <= RATE_MEAN_MAX and peak <= RATE_PEAK_MAX; if that
    ride's mean is under RATE_MEAN_MIN (a small gap) the shortest one at or over it is kept (RIDE_BARS[0] at least)."""
    rows = [ride_rates(a_bpm, b_bpm, k) for k in range(RIDE_BARS[0], RIDE_BARS[1] + 1)]
    ok = [r for r in rows if r["mean"] <= RATE_MEAN_MAX and r["peak"] <= RATE_PEAK_MAX]
    if not ok:
        raise ValueError(f"no ride of {RIDE_BARS} bars keeps {a_bpm:.1f} -> {b_bpm:.1f} inside the lessons' rates")
    pick = ok[0]
    return dict(pick, candidates=[{k: round(v, 3) for k, v in r.items()} for r in rows])


# ---------------------------------------------------------------- drum hits from a drums stem
def _mono(x):
    x = np.asarray(x, np.float64)
    return x.mean(axis=1) if x.ndim == 2 else x


def _band(x, lo, hi, sr=SR, order=4):
    if lo is None:
        sos = butter(order, hi, btype="low", fs=sr, output="sos")
    elif hi is None:
        sos = butter(order, lo, btype="high", fs=sr, output="sos")
    else:
        sos = butter(order, [lo, hi], btype="band", fs=sr, output="sos")
    return sosfiltfilt(sos, _mono(x))


VOICE_BANDS = {"kick": (30.0, 150.0), "snare": (1000.0, 5000.0), "hat": (7000.0, None)}


def voice_onsets(drums: np.ndarray, sr: int = SR) -> dict[str, list[float]]:
    """Attacks per voice in a drums stem (``bridge_judge.voice_attacks``: kick 30-150 Hz, snare 1-5 kHz, hat above
    7 kHz; floors -15/-18/-20 dB under the loudest, as scratch_kick's kick detector). Seconds from the stem's start. A
    snare on a kick's step is kept (beats 2 and 4 of a four-on-the-floor); which steps are the snare's is read from band
    energy (``energy_pattern``)."""
    from .ears.bridge_judge import voice_attacks
    return {v: voice_attacks(drums, v, sr, floor_rel_db=f) for v, f in (("kick", -15.0), ("snare", -18.0), ("hat", -20.0))}


def backbeat_phase(bpm: float, downbeat: float, drums: np.ndarray, sr: int = SR) -> tuple[float, dict]:
    """``downbeat`` moved by whole beats so the snare band (1-5 kHz) is loudest on beats 2 and 4 (the backbeat): the
    30-150 Hz phase rule cannot tell the bar's beats apart under a four-on-the-floor kick (song 22's claps read as beats
    1 and 3). Only moved when the backbeat pair is at least 3 dB clearer than the current one (choice)."""
    x = _band(drums, *VOICE_BANDS["snare"], sr)
    beat = 60.0 / bpm
    n = int((len(x) / sr - downbeat) / beat) - 1
    lv = np.full(4, -200.0)
    acc = [[] for _ in range(4)]
    for k in range(max(0, int(np.ceil(-downbeat / beat))), n):
        t = downbeat + k * beat
        seg = x[int((t - 0.005) * sr):int((t + 0.035) * sr)]
        if seg.size:
            acc[k % 4].append(10 * np.log10(np.mean(seg ** 2) + 1e-20))
    for i in range(4):
        lv[i] = np.median(acc[i]) if acc[i] else -200.0
    pair = [(lv[(1 + s) % 4] + lv[(3 + s) % 4]) / 2 - (lv[s % 4] + lv[(2 + s) % 4]) / 2 for s in range(4)]
    best = int(np.argmax(pair))
    info = dict(beat_levels_db=[round(float(v - lv.max()), 1) for v in lv], backbeat_margin_db=round(float(pair[0]), 1))
    if best != 0 and pair[best] - pair[0] >= 3.0:
        return downbeat + best * beat, dict(info, shifted_beats=best)
    return downbeat, dict(info, shifted_beats=0)


def refine_grid(bpm: float, downbeat: float, drums: np.ndarray, sr: int = SR) -> tuple[float, float, dict]:
    """(bpm, downbeat) refitted on a drums stem excerpt (time 0 = its start): the stem's snare and hat attacks within a
    third of a 16th of the given grid are numbered by their 16th and a line is fitted (least squares, twice, outliers
    over 3 MAD dropped). Keeps the bar phase of the given grid; fixes its tempo and offset where the bridge plays (a
    whole-song grid extrapolated 100 s, or a beat tracker that locks to 4/3 of the tempo, is not trusted there)."""
    ons = voice_onsets(drums, sr)
    t = np.array(sorted(ons["snare"] + ons["hat"]))
    q = 60.0 / bpm / 4
    info = dict(attacks=int(t.size))
    for _ in range(2):
        k = np.round((t - downbeat) / q)
        d = t - (downbeat + k * q)
        ok = np.abs(d) < q / 3
        if ok.sum() < 8:
            return bpm, downbeat, dict(info, refined=False)
        med = np.median(np.abs(d[ok] - np.median(d[ok])))
        ok &= np.abs(d - np.median(d[ok])) <= max(3 * med, 0.002)
        q, c = np.polyfit(k[ok], t[ok], 1)
        downbeat = float(c)
    resid = t[ok] - (downbeat + k[ok] * q)
    return 15.0 / q, downbeat, dict(info, refined=True, used=int(ok.sum()), bpm=round(15.0 / q, 4),
                                    resid_ms_median=round(1000 * float(np.median(np.abs(resid))), 2))


def energy_pattern(drums: np.ndarray, voice: str, bpm: float, downbeat: float, t0: float, t1: float, sr: int = SR,
                   rise_db: float = 6.0, rel_db: float | None = None) -> tuple[list[int], dict]:
    """16th steps of ``voice`` from its band's level in the 40 ms after each step (median over the bars). Hat: steps
    whose level rises >= ``rise_db`` over the 30 ms before and is within ``rel_db`` (10 dB) of the loudest such step.
    Snare: the steps within ``rel_db`` (3 dB) of the loudest step, not falling (a kick's click alone sat 5 dB under the
    snare in 1-5 kHz on song 23's four-on-the-floor; song 12's snap on beat 4 sat 2.8 dB under its beat 2)."""
    rel_db = rel_db if rel_db is not None else {"snare": 3.0, "hat": 10.0, "kick": 8.0}[voice]
    x = _band(drums, *VOICE_BANDS[voice], sr)
    bar = 240.0 / bpm
    k0, k1 = int(np.ceil((t0 - downbeat) / bar)), int(np.floor((t1 - downbeat) / bar))
    if k1 <= k0:
        return [], dict(bars=0)
    lev = np.zeros((k1 - k0, STEPS))
    rise = np.zeros((k1 - k0, STEPS))

    def db(a, b):
        seg = x[max(0, int(a * sr)):max(0, int(b * sr))]
        return 10 * np.log10(np.mean(seg ** 2) + 1e-20) if seg.size else -200.0

    for i, k in enumerate(range(k0, k1)):
        for st in range(STEPS):
            g = downbeat + k * bar + st * bar / STEPS
            lev[i, st] = db(g - 0.005, g + 0.035)
            rise[i, st] = lev[i, st] - db(g - 0.035, g - 0.005)
    A, R = np.median(lev, axis=0), np.median(rise, axis=0)
    if voice == "snare":
        # the loudest steps in 1-5 kHz, whatever rings before them (song 22's claps on 2 and 4 rise only 0.6 dB out of
        # its off-beat open hats' tails, which rise 33 dB on 2, 6, 10, 14)
        top = float(A.max())
        keep = [st for st in range(STEPS) if A[st] >= top - rel_db and R[st] >= -1.0]
    else:
        cand = [st for st in range(STEPS) if R[st] >= rise_db]
        top = max((A[st] for st in cand), default=-200.0)
        keep = [st for st in cand if A[st] >= top - rel_db]
    return keep, dict(bars=k1 - k0, level_db=[round(float(v - top), 1) for v in A], rise_db=[round(float(v), 1) for v in R])


def pattern_of(onsets: list[float], bpm: float, downbeat: float, t0: float, t1: float, tol_s: float = 0.025,
               keep: float = 0.5) -> tuple[list[int], dict]:
    """16th steps (0..15) where a voice hits in at least ``keep`` of the whole bars between ``t0`` and ``t1``. Grid from
    ``bpm`` and one ``downbeat`` (seconds, same clock as the onsets)."""
    bar = 240.0 / bpm
    k0 = int(np.ceil((t0 - downbeat) / bar))
    k1 = int(np.floor((t1 - downbeat) / bar))
    bars = list(range(k0, k1))
    if not bars:
        return [], dict(bars=0)
    on = np.asarray(onsets, float)
    occ = np.zeros(STEPS)
    for k in bars:
        for s in range(STEPS):
            g = downbeat + k * bar + s * bar / STEPS
            if on.size and np.min(np.abs(on - g)) <= tol_s:
                occ[s] += 1
    occ /= len(bars)
    return [s for s in range(STEPS) if occ[s] >= keep], dict(bars=len(bars), occupancy=[round(float(v), 2) for v in occ])


def _cut(m: np.ndarray, t: float, length_s: float, sr: int, fade_ms: float) -> np.ndarray:
    i = max(0, int((t - 0.012) * sr))
    seg = m[i:i + int((length_s + 0.012) * sr)]
    pk = np.abs(seg).max() if seg.size else 0.0
    # the hit's first sample: within 24 dB of its peak (scratch_kick's 36 dB kept a soft smear in front of song 22's
    # hat, which the attack detector timed 10.6 ms early in one context and not in another)
    j = int(np.argmax(np.abs(seg) >= pk * 10 ** (-24 / 20))) if pk > 0 else 0
    y = seg[j:j + int(length_s * sr)].astype(np.float64).copy()
    a = min(int(0.0005 * sr), len(y))
    y[:a] *= np.linspace(0, 1, a)
    k = min(int(fade_ms / 1000 * sr), len(y))
    y[len(y) - k:] *= np.cos(np.linspace(0, np.pi / 2, k)) ** 2
    return y


def one_shot(drums: np.ndarray, onsets: list[float], voice: str, others: list[float], sr: int = SR,
             length_s: float = 0.2, on_grid: list[float] | None = None) -> tuple[np.ndarray | None, dict]:
    """The cleanest hit of ``voice``: of its onsets (``on_grid``: only those), the one whose cut holds no other attack and
    whose energy sits most in the voice's band (least bleed); cut ``length_s`` (shorter when the next attack comes
    sooner), 0.5 ms fade-in, cosine fade-out; snare high-passed at 120 Hz and hat at 3 kHz (kick bleed removed)."""
    m = _mono(drums)
    lo, hi = VOICE_BANDS[voice]
    band = _band(m, lo, hi, sr)
    allon = np.array(sorted(set(list(onsets) + list(others))))
    best = None
    for t in (on_grid if on_grid is not None else onsets):
        nxt = allon[allon > t + 0.05]          # a kick under it is timed ~10 ms late, a clap's own bursts follow within
        #                                        ~35 ms (song 22): part of this hit, not the next one
        ln = min(length_s, (nxt[0] - t - 0.01) if nxt.size else length_s)
        if ln < 0.04:
            continue
        i0, i1 = int(t * sr), int((t + ln) * sr)
        e_all = float(np.sum(m[i0:i1] ** 2)) + 1e-20
        share = float(np.sum(band[i0:i1] ** 2)) / e_all
        if best is None or share > best[0]:
            best = (share, t, ln)
    if best is None:
        return None, dict(voice=voice, found=False)
    share, t, ln = best
    # high-pass first (kick bleed out), then cut from the hit's first loud sample: cutting first left song 22's hat
    # with 12 ms of quiet bleed in front of its transient, which the attack detector timed inconsistently
    hp = {"snare": 120.0, "hat": 3000.0}.get(voice)
    src = sosfiltfilt(butter(2, hp, btype="high", fs=sr, output="sos"), m) if hp else m
    y = _cut(src, t, ln, sr, fade_ms=min(30.0, 1000 * ln / 3))
    y = _sharpen(y, voice, sr)
    return y, dict(voice=voice, found=True, t=round(t, 4), length_s=round(len(y) / sr, 3),
                   band_share_db=round(10 * np.log10(share), 1))


def _sharpen(y: np.ndarray, voice: str, sr: int = SR, rel_db: float = -20.0) -> np.ndarray:
    """The one-shot from 1 ms before the first millisecond of its band within ``rel_db`` of the band's loudest, faded in
    over that millisecond: a separated hit's slow pre-rise (song 12's snap rose 33 dB over 12 ms) is timed by the attack
    detector at its start in one context and 10 ms later in another (measured), so it is cut off."""
    lo, hi = VOICE_BANDS[voice]
    b = _band(y, lo, hi, sr)
    w = max(1, int(0.001 * sr))
    k = len(b) // w
    if k < 4:
        return y
    e = 10 * np.log10(np.mean(b[:k * w].reshape(k, w) ** 2, axis=1) + 1e-20)
    j = int(np.argmax(e >= e.max() + rel_db))
    i0 = max(0, (j - 1) * w)
    out = y[i0:].copy()
    out[:w] *= np.linspace(0, 1, w)
    return out


@dataclass
class Kit:
    """One song's hits and pattern: one-shots (mono), the 16th steps each voice plays, and how they were found.
    ``onset``: seconds from a one-shot's first sample to its attack as the judge's detector times it (``attack_offset``);
    the hit is placed that much early so its attack sits where the song's own would. ``feel``: where the song plays
    that voice against the grid (median of its attacks at its pattern's steps; song 22's claps sit ~20 ms behind its
    hats, which the grid is fitted to): the beat keeps each song's micro-timing."""
    label: str
    hits: dict[str, np.ndarray]
    pattern: dict[str, list[int]]
    gains: dict[str, float]
    report: dict = field(default_factory=dict)
    onset: dict[str, float] = field(default_factory=dict)
    feel: dict[str, float] = field(default_factory=dict)     # each voice's median offset from the grid in the song (s)
    feel_step: dict[str, dict[int, float]] = field(default_factory=dict)   # the same per 16th step, where measured

    def feel_at(self, voice: str, step: int) -> float:
        return self.feel_step.get(voice, {}).get(step, self.feel.get(voice, 0.0))


def attack_offset(x: np.ndarray, voice: str, sr: int = SR) -> float:
    """Where ``bridge_judge.voice_attacks`` times the attack of one-shot ``x`` (seconds from its first sample; 50 ms of
    silence padded around). The kits' micro-timing is measured with the same detector in the stems, so placing a hit at
    grid + feel - offset puts its attack where the song's own would be."""
    from .ears.bridge_judge import voice_attacks
    pad = int(0.05 * sr)
    y = np.concatenate([np.zeros(pad), np.asarray(x, np.float64), np.zeros(pad)])
    a = voice_attacks(y, voice, sr)
    # may be negative: the zero-phase band filter rings ahead of a hit that starts from silence (a synthetic kick was
    # timed 40 ms early); the same filter times the songs' hits, so the offset is kept as measured
    return a[0] - pad / sr if a else 0.0


DEFAULT_PATTERN = {"kick": [0, 8], "snare": [4, 12], "hat": [0, 2, 4, 6, 8, 10, 12, 14]}


def kit_from_stem(drums: np.ndarray, bpm: float, downbeat: float, label: str, sr: int = SR,
                  span: tuple[float, float] | None = None) -> Kit:
    """A song's kit from its drums stem (time 0 = the stem's start; ``downbeat``: one of the song's bar starts on that
    clock; ``span``: the stretch to read the pattern from, default the whole stem)."""
    from .scratch_kick import isolate_first_kick
    ons = voice_onsets(drums, sr)
    dur = len(drums) / sr
    t0, t1 = span or (0.0, dur)
    pats, rep = {}, dict(onsets={k: len(v) for k, v in ons.items()})
    p, info = pattern_of([t for t in ons["kick"] if t0 <= t <= t1], bpm, downbeat, t0, t1)
    pats["kick"], rep["pattern_kick"] = p, info
    for v in ("snare", "hat"):
        pats[v], rep[f"pattern_{v}"] = energy_pattern(drums, v, bpm, downbeat, t0, t1, sr)
    if pats["hat"] and set(pats["hat"]) <= set(pats["snare"]):
        # the "hats" are the snare's own top end: this song has no separate hat line here
        rep["pattern_hat"]["dropped"] = f"hat steps {pats['hat']} are the snare's ({pats['snare']})"
        pats["hat"] = []
    hits, gains = {}, {}
    beat = 60.0 / bpm

    def step_of(t):
        u = (t - downbeat) / (beat / 4)
        return int(round(u)) % STEPS if abs(u - round(u)) < 0.2 else None

    grid_on = {v: [t for t in ons[v] if t0 <= t <= t1 and step_of(t) is not None] for v in ons}
    # kick: on a downbeat if one has a kick, through scratch_kick (clean hit, or aligned average of the same kick)
    kicks = grid_on["kick"]
    if kicks:
        t1st = min(kicks, key=lambda t: abs(((t - downbeat) / (4 * beat)) - round((t - downbeat) / (4 * beat))))
        try:
            k, krep = isolate_first_kick(drums, t1st, sr)
            hits["kick"], rep["kick"] = k, krep
        except ValueError as e:
            rep["kick"] = dict(found=False, error=str(e))
    kick_arr = np.array(ons["kick"]) if ons["kick"] else np.array([1e9])
    for v, ln in (("snare", 0.22), ("hat", 0.07)):
        if not pats[v]:
            rep[v] = dict(voice=v, found=False, why="no step of its own")
            continue
        on_steps = [t for t in grid_on[v] if step_of(t) in pats[v]]
        alone = [t for t in on_steps if np.min(np.abs(kick_arr - t)) > 0.03]      # prefer hits without a kick under them
        others = [t for w, ts in ons.items() if w != v for t in ts]
        y, info = one_shot(drums, ons[v], v, others, sr, ln, on_grid=alone or on_steps or None)
        info["with_kick_under"] = not alone
        rep[v] = info
        if y is not None:
            hits[v] = y
    for v in hits:
        if not pats.get(v):
            pats[v] = list(DEFAULT_PATTERN[v])
            rep[f"pattern_{v}"]["fallback"] = True
    # the song's own balance, band by band: each one-shot is scaled so its level in its voice's band matches the
    # stem's median level in that band over the 40 ms after the voice's onsets
    for v in hits:
        lo, hi = VOICE_BANDS[v]
        band = _band(drums, lo, hi, sr)
        lv = [np.sqrt(np.mean(band[int(t * sr):int((t + 0.04) * sr)] ** 2)) for t in (grid_on[v] or ons[v])[:64]
              if int((t + 0.04) * sr) < len(band)]
        hb = _band(hits[v], lo, hi, sr)
        own = np.sqrt(np.mean(hb[:int(0.04 * sr)] ** 2)) + 1e-12
        gains[v] = float(np.median(lv)) / own if lv else 1.0
    rep["voice_gain_db"] = {v: round(20 * np.log10(max(g, 1e-9)), 1) for v, g in gains.items()}
    feel, feel_step = {}, {}
    q = beat / 4
    for v in hits:
        rows = [(step_of(t), ((t - downbeat) / q - round((t - downbeat) / q)) * q) for t in grid_on[v] if step_of(t) in pats[v]]
        feel[v] = float(np.median([d for _, d in rows])) if len(rows) >= 3 else 0.0
        per = {}
        for st in set(s_ for s_, _ in rows):
            d = [d for s_, d in rows if s_ == st]
            if len(d) >= 3:
                per[st] = float(np.median(d))        # song 12's snap sits 11 ms later on beat 4 than on beat 2
        feel_step[v] = per
    rep["feel_ms"] = {v: round(1000 * f, 1) for v, f in feel.items()}
    rep["feel_step_ms"] = {v: {st: round(1000 * f, 1) for st, f in d.items()} for v, d in feel_step.items()}
    return Kit(label, hits, pats, gains, rep, feel=feel, feel_step=feel_step)


def complete(kit: Kit, other: Kit) -> Kit:
    """A voice missing from ``kit`` (its stem gave no clean hit) is borrowed from ``other`` with ``other``'s pattern for
    that voice; reported. Never a third-party sample."""
    for v in ("kick", "snare", "hat"):
        if v not in kit.hits and v in other.hits:
            kit.hits[v] = other.hits[v]
            kit.gains[v] = other.gains[v]
            kit.pattern[v] = list(other.pattern[v])
            if v in other.onset:
                kit.onset[v] = other.onset[v]
            kit.feel[v] = other.feel.get(v, 0.0)
            kit.feel_step[v] = dict(other.feel_step.get(v, {}))
            kit.report.setdefault("borrowed", []).append(f"{v} from {other.label}")
    return kit


# ---------------------------------------------------------------- the beat
@dataclass
class Hit:
    t: float                # the grid time (clip seconds)
    beat: float
    voice: str
    kit: str
    gain: float
    feel: float = 0.0       # the kit's micro-timing for this voice: the attack sounds at t + feel

    @property
    def attack(self) -> float:
        return self.t + self.feel


def _voice_switch(plan: "Plan") -> dict[str, tuple[float, float]]:
    """Beats where each voice goes from A's kit to B's: (start, end) of a cross-fade; equal ends = a switch."""
    r0 = plan.ride_start_beat
    rb = plan.ride_beats
    mid = r0 + BPB * int(round(rb / BPB / 2))
    return {"hat": (r0, r0 + BPB), "snare": (mid, mid), "kick": (r0 + rb, r0 + rb)}


def _layin_gain(voice: str, bar: int) -> float:
    """Gains under A's chorus end (bars -4..-1): hats rise from the first bar, snare joins for the last two; the kick only
    from bar 0, where A's own kick stops: A's lows are swept out over its last 2 bars (the build), and the beat's kick (A's
    own kick, on A's grid) takes the floor on the 1, so two kicks never play together (choice)."""
    if voice == "hat":
        return {-4: 0.45, -3: 0.6, -2: 0.8}.get(bar, 1.0)
    if voice == "snare":
        return {-2: 0.7}.get(bar, 1.0 if bar >= -1 else 0.0)
    return 1.0 if bar >= 0 else 0.0


def beat_hits(kit_a: Kit, kit_b: Kit, plan: "Plan") -> list[Hit]:
    """Every hit of the bridge beat: from the first lay-in bar to one bar after the landing (hats only there, decaying)."""
    sw = _voice_switch(plan)
    out = []
    first_bar, last_bar = -plan.layin_bars, plan.bridge_bars
    for bar in range(first_bar, last_bar + 1):
        for s in range(STEPS):
            u = (bar + plan.layin_bars) * BPB + s / 4.0      # beats from beat 0
            for v in ("kick", "snare", "hat"):
                if bar >= plan.bridge_bars and v != "hat":
                    continue                                   # one low end: B's own drums from the 1
                a0, a1 = sw[v]
                w = 0.0 if u < a0 else (1.0 if u >= a1 else (u - a0) / (a1 - a0))
                if plan.takeover:
                    x0, x1 = plan.takeover_beats()
                    g_lay = 0.0 if u < x0 else (1.0 if u >= x1 else (u - x0) / (x1 - x0))
                else:
                    g_lay = _layin_gain(v, bar) if bar < 0 else 1.0
                if bar >= plan.bridge_bars:
                    g_lay = max(0.0, 0.6 * (1 - s / STEPS))     # hats decay over the bar after the 1
                elif v != "kick" and bar >= plan.bridge_bars - plan.blend_bars + B_FADE_BARS:
                    # B's intro is up with its own top drums: the beat's hats and snare recede to RECEDE by the last
                    # bar (no doubled top end, no build louder than B's 1); its kick holds the floor until the 1, as
                    # B's lows are held back until then
                    k0 = plan.bridge_bars - plan.blend_bars + B_FADE_BARS
                    x = (bar - k0 + s / STEPS) / max(1, plan.bridge_bars - k0)
                    g_lay *= 1 - (1 - RECEDE) * x
                for kit, kw in ((kit_a, 1 - w), (kit_b, w)):
                    if kw <= 1e-6 or v not in kit.hits or s not in kit.pattern.get(v, ()):
                        continue
                    g = kw * g_lay * kit.gains[v] * (1.0 if v != "hat" or s % 4 == 0 else 0.75)
                    if g > 1e-4:
                        out.append(Hit(float(plan.tmap.time_of(u)), u, v, kit.label, g, kit.feel_at(v, s)))
    return out


def render_hits(hits: list[Hit], kits: dict[str, Kit], n: int, sr: int = SR) -> dict[str, np.ndarray]:
    """Each voice's track (mono): every hit's one-shot added at its time (rounded to the sample, 23 us)."""
    out = {v: np.zeros(n) for v in ("kick", "snare", "hat")}
    for h in hits:
        k = kits[h.kit]
        x = k.hits[h.voice]
        if h.voice not in k.onset:
            k.onset[h.voice] = attack_offset(x, h.voice, sr)
        i = int(round((h.attack - k.onset[h.voice]) * sr))
        m = min(len(x), n - i)
        if 0 <= i < n and m > 0:
            out[h.voice][i:i + m] += h.gain * x[:m]
    return out


# ---------------------------------------------------------------- song A's exit: sweep, echo on the ridden grid, loop
def sweep_tail(x: np.ndarray, t0: float, t1: float, f: tuple[float, float] = SWEEP_HZ, sr: int = SR,
               lead_s: float = 0.5) -> np.ndarray:
    """``x`` (n, 2) with a high-pass rising from f[0] at ``t0`` to f[1] at ``t1`` (scratch_transitions.sweep_hpf: a
    per-sample state-variable filter, no zipper); the filtered stretch starts ``lead_s`` early at f[0] and is cross-faded
    in over that lead, so the change makes no step."""
    i0, i1 = max(0, int((t0 - lead_s) * sr)), min(len(x), int(t1 * sr) + int(0.02 * sr))
    seg = x[i0:i1]
    n_lead = int(t0 * sr) - i0
    corner = np.concatenate([np.full(n_lead, f[0]), f[0] * (f[1] / f[0]) ** (np.linspace(0, 1, len(seg) - n_lead) ** 2)])
    y = _sweep(seg, corner, sr)
    w = np.ones(len(seg))
    w[:n_lead] = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, n_lead))
    out = x.copy()
    out[i0:i1] = seg * (1 - w[:, None]) + y * w[:, None]
    return out


def _sweep(x: np.ndarray, corner: np.ndarray, sr: int) -> np.ndarray:
    """4th-order Butterworth high-pass with a per-sample corner (two TPT state-variable stages, as
    ``scratch_transitions.sweep_hpf``), stereo."""
    g = np.tan(np.pi * np.minimum(corner, 0.45 * sr) / sr)
    y = np.asarray(x, np.float64).copy()
    for q in (0.5412, 1.3066):
        k = 1.0 / q
        a1 = 1.0 / (1.0 + g * (g + k))
        out = np.empty_like(y)
        for c in range(y.shape[1]):
            s1 = s2 = 0.0
            col = y[:, c].tolist()
            res = out[:, c]
            gl, al = g.tolist(), a1.tolist()
            for i, v in enumerate(col):
                gi, ai = gl[i], al[i]
                v1 = ai * (s1 + gi * (v - s2))
                v2 = s2 + gi * v1
                s1, s2 = 2 * v1 - s1, 2 * v2 - s2
                res[i] = v - k * v1 - v2
        y = out
    return y


def edge_gain(n: int, t_on: float | None, t_off: float | None, ms: float = EDGE_MS, sr: int = SR) -> np.ndarray:
    """0 before ``t_on``, 1 between, 0 after ``t_off``, with raised-cosine edges of ``ms`` ENDING at ``t_on``/``t_off``
    (a cut at a downbeat is finished on the downbeat)."""
    g = np.ones(n)
    k = max(1, int(ms / 1000 * sr))
    ramp = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, k))
    if t_on is not None:
        e = int(round(t_on * sr))
        g[:max(0, e - k)] = 0.0
        a = max(0, e - k)
        g[a:e] = ramp[k - (e - a):]
    if t_off is not None:
        e = int(round(t_off * sr))
        a = max(0, e - k)
        g[a:e] *= ramp[::-1][k - (e - a):]
        g[e:] = 0.0
    return g


def fade_gain(n: int, t0: float, t1: float, sr: int = SR) -> np.ndarray:
    """0 before ``t0``, raised-cosine up to 1 at ``t1``."""
    t = np.arange(n) / sr
    u = np.clip((t - t0) / max(t1 - t0, 1e-9), 0, 1)
    return 0.5 - 0.5 * np.cos(np.pi * u)


def taps_echo(src: np.ndarray, at_beat: float, tmap: TempoMap, n: int, feedback: float = ECHO_FEEDBACK,
              taps: int = 10, sr: int = SR) -> np.ndarray:
    """An echo whose repeats land on the tempo map's beats after ``at_beat`` (L08: the echo at the NEW tempo; through a
    ride the repeats follow the ride). Each repeat ``feedback`` times the last and once more through the loop's band
    (300 Hz-6 kHz). ``src`` (m, 2) starts at ``at_beat``. Returns (n, 2)."""
    hp = butter(2, ECHO_HP_HZ, btype="high", fs=sr, output="sos")
    lp = butter(2, ECHO_LP_HZ, fs=sr, output="sos")
    out = np.zeros((n, 2))
    e = np.asarray(src, np.float64)
    g = 1.0
    for k in range(1, taps + 1):
        e = sosfilt(lp, sosfilt(hp, e, axis=0), axis=0)
        g *= feedback
        if g < 1e-3:
            break
        i = int(round(float(tmap.time_of(at_beat + k)) * sr))
        m = min(len(e), n - i)
        if 0 <= i < n and m > 0:
            out[i:i + m] += g * e[:m]
    return out


def roll_loop(src: np.ndarray, start_beat: float, beats: int, tmap: TempoMap, n: int, sr: int = SR,
              roll_last_bar: bool = True) -> tuple[np.ndarray, list[float]]:
    """A's last beat held as a loop on the tempo map: one repeat per beat for ``beats`` beats (the last 4 as 1/2-beat
    rolls when ``roll_last_bar``: L01 1/2 -> 1/4 -> 1/8 slip rolls, here only the first step). Each repeat starts on its
    grid point and is cut at the next one (2 ms in, 5 ms out): re-triggered, never resampled, so its pitch never moves.
    Returns (track (n, 2), repeat start times)."""
    out = np.zeros((n, 2))
    starts = []
    pos = []
    for j in range(beats):
        if roll_last_bar and j >= beats - BPB:
            pos += [start_beat + j, start_beat + j + 0.5]
        else:
            pos.append(start_beat + j)
    pos.append(start_beat + beats)
    a, b = int(0.002 * sr), int(0.005 * sr)
    for u0, u1 in zip(pos[:-1], pos[1:]):
        t0, t1 = float(tmap.time_of(u0)), float(tmap.time_of(u1))
        ln = min(len(src), int((t1 - t0) * sr))
        seg = np.asarray(src[:ln], np.float64).copy()
        seg[:a] *= np.linspace(0, 1, a)[:, None]
        seg[-b:] *= np.linspace(1, 0, b)[:, None]
        i = int(round(t0 * sr))
        m = min(ln, n - i)
        if m > 0:
            out[i:i + m] += seg[:m]
        starts.append(t0)
    return out, starts


# ---------------------------------------------------------------- scratches: the interface and a default
@dataclass
class ScratchRequest:
    """What the bridge asks of a scratch function: B's kick (mono), the tempo map, the bars to scratch (bar index ->
    technique: "offbeat" = strokes between the beat's kicks, "drop" = the cue-drop build before the 1), the steps the
    beat's kick occupies (strokes avoid them), the landing time, the music under the scratch (for a level fit)."""
    source: np.ndarray
    tmap: TempoMap
    plan: "Plan"
    bars: dict[int, str]
    kick_steps: list[int]
    landing_s: float
    n: int
    stop_s: float | None = None       # nothing sounds from here on: B's vocal pickup when it starts before the 1


@dataclass
class ScratchLayer:
    dry: np.ndarray                   # (n, 2) the strokes after the bus EQ, before sends
    wet: np.ndarray                   # (n, 2) echo + reverb returns
    stroke_speeds: list[dict]         # per sounding stroke: {t, min, peak} of |record speed| (x nominal) (judge SC3)
    onsets: list[float]               # intended audible onsets (s)
    report: dict = field(default_factory=dict)


ScratchFn = Callable[[ScratchRequest], ScratchLayer]


def _offbeat_steps(kick_steps: list[int], bar: int) -> list[int]:
    """Stroke steps for one ride/hold bar: the off-beat 8ths not taken by the beat's kick, alternating two shapes per bar
    (the lessons' pattern switching every 1-2 bars, SUMMARY ranked change 2): even bars 2, 6, 10, 14; odd bars 2, 7, 10,
    13; any step the beat's kick plays is left out."""
    base = [2, 6, 10, 14] if bar % 2 == 0 else [2, 7, 10, 13]
    return [s for s in base if s not in kick_steps]


def drop_build(bpm: float, bars: int = DROP_BARS, peak_speed: float | None = None):
    """The cue-drop build before B's 1 (scratch_kick's stroke grid: quarters, then beats and "ands" in the last bar), as
    babies: push a 16th, pull back in 3/4 of a 16th, the hand starting ``BABY_LEAD_MS`` early. scratch_kick.drop_babies
    pulls back in 0.9 of a 16th with a 51 ms lead: on the last bar's eighths the next push's lead began inside the
    return, and every one of those strokes clicked (measured: 7 of 7 at 98 BPM)."""
    from . import scratch_kick as K
    from . import scratch_ttm as S
    peak = peak_speed or SCRATCH_PEAK_SPEED
    span = S._span(1.0, bpm, peak / 1.875)
    mv = []
    for o in K.stroke_steps(bars):
        mv += [S.Move(o, 1.0, span, lead_ms=S.BABY_LEAD_MS), S.Move(o + 1.0, 0.75, S.CUE)]
    return S.Pattern("drop_build", bars * STEPS, tuple(mv), (), None, "open",
                     "quarters, then beats and ands in the last bar: push a 16th, pull 3/4 of a 16th", "cue drop; TTM baby")


def default_scratch(req: ScratchRequest) -> ScratchLayer:
    """Babies on B's kick (``scratch_ttm`` record-position renderer: real stroke motion, pitch follows the hand), one bar
    at a time with that bar's start and end tempo from the map; the cue-drop build over the
    "drop" bars (``drop_build``); silent ``GOLDEN_GAP_MS`` before the 1. Bus: 60 Hz high-pass (rumble only: the kick's body stays), mono dry,
    an echo whose repeats fall on the map's 8ths after the last stroke of each bar (DJAI-252 throw on the last scratch of a
    phrase), a short room; every send high-passed at 300 Hz so the lows stay dry and mono (DJAI-284).
    Stand-in until the scratch prototype's reusable kick-scratch function lands; same interface."""
    from . import scratch_bus as B
    from . import scratch_ttm as S
    src = S.Source(np.asarray(req.source, np.float64), "song B's kick (drums stem)", synthetic=False)
    tm, plan = req.tmap, req.plan
    dry = np.zeros(req.n)
    speeds, onsets, rows = [], [], []
    drop_bars = sorted(b for b, k in req.bars.items() if k == "drop")
    for bar, kind in sorted(req.bars.items()):
        if kind == "drop" and bar != drop_bars[0]:
            continue
        nb = len(drop_bars) if kind == "drop" else 1
        u0 = (bar + plan.layin_bars) * BPB
        b0, b1 = float(tm.bpm_at(u0)), float(tm.bpm_at(u0 + nb * BPB))
        if kind == "drop":
            pat = drop_build(0.5 * (b0 + b1), nb)
            pat = S.end_before(pat, b1, GOLDEN_GAP_MS)
        else:
            mv = []
            span = S._span(1.0, 0.5 * (b0 + b1), SCRATCH_PEAK_SPEED / 1.875)    # sized at this bar's tempo
            for o in _offbeat_steps(req.kick_steps, bar):
                mv += [S.Move(o, 1.0, span, lead_ms=S.BABY_LEAD_MS), S.Move(o + 1.0, 1.0 / S.BACK_RATIO, S.CUE)]
            pat = S.Pattern(f"offbeat_babies_{bar % 2}", STEPS, tuple(mv), (), None, "open",
                            "babies on the off-beat 8ths, between the beat's kicks", "TTM baby; P1 s.4.3")
        bpm = (b0, b1) if abs(b1 - b0) > 1e-6 else b0
        r = S.render(pat, bpm, src)
        t_bar = float(tm.time_of(u0))
        i = int(round(t_bar * SR))
        y = _mono(r.audio)
        m = min(len(y), req.n - i)
        dry[i:i + m] += y[:m]
        onsets += [t_bar + o for o in r.onsets]
        for w0, w1 in r.windows:
            j0, j1 = int(w0 * SR), max(int(w0 * SR) + 1, int(w1 * SR))
            sp = np.abs(r.speed[j0:j1])          # source samples per output sample = x nominal speed
            speeds.append(dict(t=round(t_bar + w0, 4), min=float(sp.min()), peak=float(sp.max())))
        rows.append(dict(bar=bar, kind=kind, bpm=(round(b0, 2), round(b1, 2)), pattern=pat.name, strokes=len(r.onsets)))
    dry = sosfilt(butter(2, 60.0, btype="high", fs=SR, output="sos"), dry)
    # a scratched kick lives mostly under 200 Hz (its body is a 50-60 Hz tone): small speakers and the music mask it (the
    # owner heard none of v4/v5's). A linear presence lift of its 250 Hz-2 kHz part (its attack and upper partials) makes
    # the strokes stand out there. Saturation was tried first and clicked (tanh drive 3: 33 clicks in 8 bars, drive 1.5:
    # 12; the judge's click detector, 10 Nov)
    bp = sosfiltfilt(butter(2, [250.0, 2000.0], btype="band", fs=SR, output="sos"), dry)
    dry = dry + (10 ** (SCRATCH_PRESENCE_DB / 20) - 1) * bp
    # the golden gap: nothing sounds in the last GOLDEN_GAP_MS before the 1 (the drop pattern already ends early; this
    # also stops any ring of the last stroke)
    stop = min(req.landing_s, req.stop_s or req.landing_s)
    dry = dry * edge_gain(req.n, None, stop - GOLDEN_GAP_MS / 1000.0, ms=5.0)
    # the build before the 1 plays over B's intro (fully up by then): it is lifted DROP_BOOST_DB so its strokes are not
    # masked (pair 1 at an even level: 4 of its last 12 strokes under the judge's audibility margin), ramped over a 16th
    if drop_bars:
        u_d = (drop_bars[0] + plan.layin_bars) * BPB
        t_d = float(tm.time_of(u_d))
        dry = dry * (1 + (10 ** (DROP_BOOST_DB / 20) - 1) * fade_gain(req.n, t_d - 0.06, t_d))
    send = sosfilt(butter(2, 300.0, btype="high", fs=SR, output="sos"), dry)
    # echo on the map's 8ths after the last stroke of each scratched bar
    wet = np.zeros((req.n, 2))
    for bar, kind in sorted(req.bars.items()):
        if kind == "drop":
            continue
        u0 = (bar + plan.layin_bars) * BPB
        last = max(_offbeat_steps(req.kick_steps, bar) or [14]) / 4.0
        t0 = float(tm.time_of(u0 + last))
        t1 = float(tm.time_of(u0 + last + 0.5))
        i0, i1 = int(t0 * SR), int(t1 * SR)
        seg = np.stack([send[i0:i1]] * 2, axis=1).copy()
        f = min(int(0.005 * SR), len(seg) // 2)
        if f:
            seg[:f] *= np.linspace(0, 1, f)[:, None]
            seg[-f:] *= np.linspace(1, 0, f)[:, None]      # the send window opens and closes in 5 ms: no clicks
        for k in range(1, 5):
            g = 0.32 ** k
            j = int(round(float(tm.time_of(u0 + last + 0.5 * k)) * SR))
            mm = min(len(seg), req.n - j)
            if mm > 0:
                pan = (0.75, 1.0) if k % 2 else (1.0, 0.75)          # ping-pong above 300 Hz only
                wet[j:j + mm] += g * seg[:mm] * np.array(pan)
    wet += B.room(send, 0.12, SR, B.room_ir(SR, seconds=0.8, rt60=0.5, seed=11))
    wet = wet * edge_gain(req.n, None, stop - 0.005, ms=40.0)[:, None]
    dry2 = np.stack([dry, dry], axis=1)
    return ScratchLayer(dry2, wet, speeds, onsets, dict(bars=rows, bus="60 Hz HPF dry mono; 8th echo + room above 300 Hz",
                                                         implementation="bridge_beat.default_scratch (stand-in)"))


# ---------------------------------------------------------------- the plan and the render
@dataclass
class Plan:
    a_bpm: float
    b_bpm: float
    method: dict
    ride: dict
    tmap: TempoMap
    layin_bars: int
    bridge_bars: int
    blend_bars: int
    ride_start_beat: float
    ride_beats: float
    t_bar0: float               # clip time of bar 0 (A's chorus end, the ride's start)
    t_land: float               # clip time of the landing (B's vocal bar, the 1)
    t_b_in: float               # clip time B's intro starts to come in
    n: int
    a_offset: float             # song A time = clip time + a_offset
    b_offset: float             # song B time = clip time + b_offset
    a_loop: bool
    takeover: bool = False      # the beat takes over A's own drums (A's drums stem given): see ``takeover_beats``

    def takeover_beats(self) -> tuple[float, float]:
        """Beats over which A's drums hand over to the beat: from the 16th after A's clap on beat 4 of bar -3 to the
        downbeat of bar -2 (choice: a short hand-over, so the two never double a clap or a kick; the same one-shots on
        the same grid then carry on)."""
        u1 = (self.layin_bars - 2) * BPB
        return u1 - 0.75, u1

    def bar_time(self, bar: int) -> float:
        return float(self.tmap.time_of((bar + self.layin_bars) * BPB))


def plan_bridge(a_bpm: float, a_exit_s: float, b_bpm: float, b_land_s: float, *, pre_bars: int = 4, post_bars: int = 4,
                layin_bars: int = LAYIN_BARS, bridge_bars: int = BRIDGE_BARS, blend_bars: int = BLEND_BARS) -> Plan:
    """Times of everything. ``a_exit_s``: A's chorus end (a downbeat) in A's seconds; ``b_land_s``: B's vocal downbeat in
    B's seconds. The clip starts ``pre_bars`` of A before the lay-in and ends ``post_bars`` of B after the landing."""
    method = choose_method(a_bpm, b_bpm)
    if not method["bridge"]:
        raise ValueError(f"no bridge for {a_bpm:.2f} -> {b_bpm:.2f}: {method['method']}")
    if method["relation"] != "direct":
        raise NotImplementedError("half/double-time residual bridges are not built in v1")
    ride = ride_bars(a_bpm, b_bpm)
    if ride["bars"] > bridge_bars - blend_bars:
        raise ValueError("the ride does not fit the bars before B's intro")
    bar_a = 240.0 / a_bpm
    t_lay = pre_bars * bar_a
    r0 = layin_bars * BPB
    rb = ride["bars"] * BPB
    end = (layin_bars + bridge_bars + post_bars + 1) * BPB
    tm = tempo_map(a_bpm, b_bpm, t_lay, r0, rb, end)
    t_bar0 = float(tm.time_of(r0))
    t_land = float(tm.time_of((layin_bars + bridge_bars) * BPB))
    t_b_in = float(tm.time_of((layin_bars + bridge_bars - blend_bars) * BPB))
    n = int((float(tm.time_of(end)) + 0.5) * SR)
    return Plan(a_bpm, b_bpm, method, ride, tm, layin_bars, bridge_bars, blend_bars, r0, rb, t_bar0, t_land, t_b_in, n,
                a_offset=a_exit_s - t_bar0, b_offset=b_land_s - t_land, a_loop=bool(method.get("a_loop")))


def place(song: np.ndarray, offset: float, n: int, sr: int = SR) -> np.ndarray:
    """``song`` (m, 2) on the clip: clip time t plays song time t + ``offset`` (silence outside the song)."""
    out = np.zeros((n, 2))
    i0 = int(round(offset * sr))
    a, b = max(0, -i0), min(n, len(song) - i0)
    if b > a:
        out[a:b] = song[i0 + a:i0 + b]
    return out


def low_cut_until(x: np.ndarray, t_end: float, hz: float = B_LOW_CUT_HZ, ms: float = EDGE_MS, sr: int = SR) -> np.ndarray:
    """``x`` with its lows (8th-order zero-phase high-pass at ``hz``) taken out until ``t_end``, cross-fading back to the
    full signal over ``ms`` ending at ``t_end`` (B's lows return ON the 1)."""
    hp = sosfiltfilt(butter(8, hz, btype="high", fs=sr, output="sos"), x, axis=0)
    w = edge_gain(len(x), None, t_end, ms, sr)
    return hp * w[:, None] + x * (1 - w[:, None])


def lufs(x: np.ndarray, sr: int = SR) -> float:
    from .ears.scratch_judge import k_loudness
    return k_loudness(x, sr)


@dataclass
class Bridge:
    audio: np.ndarray                 # the master (n, 2)
    parts: dict[str, np.ndarray]      # each layer at its mix level, before the master gain
    plan: Plan
    hits: list[Hit]
    scratch: ScratchLayer | None
    report: dict
    voices: dict[str, np.ndarray] = field(default_factory=dict)   # the beat's voices (mono) at their mix level
    gains: dict[str, float] = field(default_factory=dict)          # linear gains applied to A and B before the master


def render_bridge(a_audio: np.ndarray, a_stems_last_beat: np.ndarray | None, kit_a: Kit, b_audio: np.ndarray, kit_b: Kit,
                  plan: Plan, b_kick: np.ndarray | None, scratch_fn: ScratchFn | None = default_scratch,
                  scratch_lu: float = SCRATCH_LU, a_drums: tuple[float, np.ndarray] | None = None,
                  b_vocal_s: float | None = None, b_attacks: dict[str, np.ndarray] | None = None) -> Bridge:
    """The bridge clip. ``a_stems_last_beat``: A's vocal+melody stems of the beat before bar 0 ((m, 2), at least one beat
    long; None: A's full audio of that beat, high-passed at 300 Hz); ``b_kick``: B's kick for the scratches (None: no
    scratches); ``a_drums``: (song-A time of its first sample, A's drums stem (m, 2)) over the lay-in: given, the beat
    takes over from A's drums (``Plan.takeover_beats``) instead of doubling them (a doubled clap read as a 20-39 ms flam
    on song 22: its claps rise slowly), and A plays on without its drums under the sweep. ``b_vocal_s``: B's first lead
    vocal (B's seconds): when it starts before the 1 (a pickup), the scratches stop before it (no scratch over a sung
    phrase: scratch judge R3; DJAI-253's golden rule). ``b_attacks``: B's drums-stem attacks per voice (B's seconds,
    ``bridge_judge.voice_attacks``): under B's intro the beat's hits follow B's own hits where B plays one within
    ``FOLLOW_MS`` (a played song drifts: song 12's snaps sit up to 11 ms off a straight grid before its verse)."""
    if a_drums is not None and not plan.takeover:
        from dataclasses import replace as _replace
        plan = _replace(plan, takeover=True)
    n, tm = plan.n, plan.tmap
    rep = dict(method=plan.method, ride=plan.ride, a_bpm=plan.a_bpm, b_bpm=plan.b_bpm,
               bars=dict(layin=plan.layin_bars, bridge=plan.bridge_bars, blend=plan.blend_bars, ride=plan.ride["bars"]),
               times=dict(bar0=round(plan.t_bar0, 4), landing=round(plan.t_land, 4), b_in=round(plan.t_b_in, 4)),
               playback_ratio=dict(A=1.0, B=1.0, A_loop=1.0, beat_hits=1.0))
    # ---- song A: placed, swept, stopped on the 1
    a = place(np.asarray(a_audio, np.float64), plan.a_offset, n)
    ref0, ref1 = plan.bar_time(-plan.layin_bars), plan.t_bar0
    ga = 10 ** ((TARGET_LUFS - lufs(a[int(ref0 * SR):int(ref1 * SR)])) / 20)
    a = a * ga
    if plan.takeover:
        off, dr = a_drums
        x0, x1 = (float(tm.time_of(u)) for u in plan.takeover_beats())
        w = fade_gain(n, x0, x1)
        a = a - place(np.asarray(dr, np.float64), plan.a_offset - off, n) * ga * w[:, None]
        rep["takeover"] = dict(from_s=round(x0, 4), to_s=round(x1, 4), how="A's drums stem out, the beat in")
    a = sweep_tail(a, plan.bar_time(-SWEEP_BARS), plan.t_bar0)
    a = a * edge_gain(n, None, plan.t_bar0)[:, None]
    # ---- A's last beat: the echo on the ridden grid (+ the loop when masked) and a long reverb
    from . import scratch_bus as B
    u_last = plan.ride_start_beat - 1
    t_last = float(tm.time_of(u_last))
    if a_stems_last_beat is None:
        seg = place(np.asarray(a_audio, np.float64), plan.a_offset + t_last, int((t_last - float(tm.time_of(u_last - 1))) * SR) * 2)
        seg = sosfilt(butter(2, 300.0, btype="high", fs=SR, output="sos"), seg, axis=0)
    else:
        seg = np.asarray(a_stems_last_beat, np.float64)
    seg = seg * ga
    beat_len = int(round((plan.t_bar0 - t_last) * SR))
    one = seg[:beat_len].copy()
    one[-int(0.005 * SR):] *= np.linspace(1, 0, int(0.005 * SR))[:, None]
    fx = np.zeros((n, 2))
    if plan.a_loop:
        loop_beats = max(BPB, plan.ride_beats - BPB)          # the loop lives over all but the ride's last bar
        lp, starts = roll_loop(seg, plan.ride_start_beat, int(loop_beats), tm, n)
        t_l1 = float(tm.time_of(plan.ride_start_beat + loop_beats))
        corner = LOOP_HP_HZ[0] * (LOOP_HP_HZ[1] / LOOP_HP_HZ[0]) ** (np.clip((np.arange(n) / SR - plan.t_bar0) /
                                                                         (t_l1 - plan.t_bar0), 0, 1) ** 1.5)
        i0, i1 = int(plan.t_bar0 * SR), int(t_l1 * SR) + int(0.01 * SR)
        lp[i0:i1] = _sweep(lp[i0:i1], corner[i0:i1], SR)
        env = 1 - fade_gain(n, plan.t_bar0 + 0.25 * (t_l1 - plan.t_bar0), t_l1)
        lp = lp * env[:, None] * 10 ** (LOOP_LEVEL_DB / 20)
        fx += lp
        echo_src_beat = plan.ride_start_beat + loop_beats - 0.5
        src = lp[int(float(tm.time_of(echo_src_beat)) * SR):int(t_l1 * SR)]
        if not np.any(src):
            src = one * 10 ** (LOOP_LEVEL_DB / 20) * 0.3
        rep["a_loop"] = dict(beats=int(loop_beats), repeats=len(starts), hp_hz=LOOP_HP_HZ, rolls="1 beat, then 1/2 beat in its last bar")
        fx += taps_echo(src, echo_src_beat, tm, n, feedback=0.4) * 10 ** (ECHO_LEVEL_DB / 20)
    fx += taps_echo(one, u_last, tm, n) * 10 ** (ECHO_LEVEL_DB / 20)
    rv_in = np.zeros(n)
    i = int(t_last * SR)
    rv_in[i:i + len(one)] = _mono(sosfilt(butter(2, 300.0, btype="high", fs=SR, output="sos"), one, axis=0))
    fx += B.room(rv_in, REVERB_SEND, SR, B.room_ir(SR, seconds=3.0, rt60=2.0, seed=3))
    fx = fx * edge_gain(n, None, plan.t_b_in + 2 * 240.0 / plan.b_bpm, ms=200.0)[:, None]
    rep["a_echo"] = dict(source="A's last beat (vocal+melody stems)" if a_stems_last_beat is not None else "A's last beat, 300 Hz HPF",
                         taps="on the tempo map's beats (the ridden grid)", feedback=ECHO_FEEDBACK, level_db=ECHO_LEVEL_DB,
                         reverb=dict(send=REVERB_SEND, rt60=2.0))
    # ---- the beat
    hits = beat_hits(kit_a, kit_b, plan)
    if b_attacks:
        moved = 0
        for h in hits:
            if plan.t_b_in - 0.05 <= h.t <= plan.t_land + 0.05 and h.kit == kit_b.label and h.voice in b_attacks:
                at = np.asarray(b_attacks[h.voice], float) - plan.b_offset
                if at.size:
                    j = int(np.argmin(np.abs(at - h.attack)))
                    if abs(at[j] - h.attack) <= FOLLOW_MS / 1000:
                        h.feel, moved = float(at[j] - h.t), moved + 1
        rep["follow_b"] = dict(hits_moved=moved, within_ms=FOLLOW_MS)
    kits = {kit_a.label: kit_a, kit_b.label: kit_b}
    # each kit to the same loudness where it plays alone (A's from bar 0 to the snare switch, B's over the hold): song
    # 18's kit came out 2 LU over song 22's at equal stem balance, a step the ear hears in the middle of the bridge
    sw = _voice_switch(plan)
    spans = {kit_a.label: (plan.t_bar0, float(tm.time_of(sw["snare"][0]))),
             kit_b.label: (float(tm.time_of(sw["kick"][1])), plan.t_b_in)}
    kg = {}
    for lab, (t0, t1) in spans.items():
        own = render_hits([h for h in hits if h.kit == lab], kits, n)
        x = sum(own.values())[int(t0 * SR):int(t1 * SR)]
        l = lufs(x) if t1 - t0 > 0.5 else -np.inf
        kg[lab] = 10 ** ((TARGET_LUFS + BEAT_UNDER_DB - l) / 20) if np.isfinite(l) else 1.0
    for h in hits:
        h.gain *= kg[h.kit]
    voices = render_hits(hits, kits, n)
    beat = sum(voices.values())
    beat2 = np.stack([beat, beat], axis=1)                  # mono beat: mono-safe lows by construction
    # the beat's room: dry one-shots alone left digital silence between the hits once A's echo had gone (pair 2: -200 dB
    # between hits for seconds, a "dead air" the ear hears as a hole). A short room, sent above 200 Hz (lows stay dry
    # and mono), fills it as a drum booth would
    room_in = sosfilt(butter(2, 200.0, btype="high", fs=SR, output="sos"), beat)
    beat_room = B.room(room_in, BEAT_ROOM_SEND, SR, B.room_ir(SR, seconds=1.6, rt60=BEAT_ROOM_RT60, seed=7))
    beat2 = beat2 + beat_room
    rep["beat_room"] = dict(send=BEAT_ROOM_SEND, rt60=BEAT_ROOM_RT60, hp_hz=200.0)
    # ---- song B: placed, lows cut until the 1, faded in over B_FADE_BARS
    b = place(np.asarray(b_audio, np.float64), plan.b_offset, n)
    gbb = 10 ** ((TARGET_LUFS - lufs(b[int(plan.t_land * SR):int((plan.t_land + 4 * 240 / plan.b_bpm) * SR)])) / 20)
    b = b * gbb
    b = low_cut_until(b, plan.t_land)
    b_full = plan.t_b_in + B_FADE_BARS * 240.0 / plan.b_bpm
    b = b * fade_gain(n, plan.t_b_in, b_full)[:, None]
    # B's intro sits B_INTRO_DB under its full level until the 1 and steps up with its lows ON the 1 (30 ms): with the
    # beat and the scratches over it, a full-level intro made the bars before the 1 louder than the 1 (3-4 LU, v1's
    # first pass): the 1 must land, not dip
    # A vocal pickup before the 1 is sung at full level (stepping up mid-phrase would be a jump the ear hears): B comes
    # up over 150 ms ending at the pickup instead; its lows still return on the 1
    t_up = plan.t_land if b_vocal_s is None else min(plan.t_land, b_vocal_s - plan.b_offset - 0.02)
    ms_up = 30.0 if t_up >= plan.t_land else 150.0
    up = 10 ** (-B_INTRO_DB / 20) + (1 - 10 ** (-B_INTRO_DB / 20)) * (1 - edge_gain(n, None, t_up, ms=ms_up))
    b = b * up[:, None]
    rep["b_intro"] = dict(db=-B_INTRO_DB, full_at_s=round(t_up, 3), pickup=t_up < plan.t_land)
    parts = dict(a=a, a_fx=fx, beat=beat2, b=b)
    # ---- scratches
    layer = None
    if scratch_fn is not None and b_kick is not None:
        bars = {k: "offbeat" for k in range(0, plan.bridge_bars - plan.blend_bars)}
        bars.update({k: "drop" for k in range(plan.bridge_bars - DROP_BARS, plan.bridge_bars)})
        kick_steps = sorted(set(kit_a.pattern.get("kick", [])) | set(kit_b.pattern.get("kick", [])))
        stop = None if b_vocal_s is None else b_vocal_s - plan.b_offset
        req = ScratchRequest(np.asarray(b_kick, np.float64), tm, plan, bars, kick_steps, plan.t_land, n, stop)
        layer = scratch_fn(req)
        music = a + fx + beat2 + b
        sc = layer.dry + layer.wet
        act = np.abs(_mono(layer.dry)) > 1e-6
        idx = np.flatnonzero(act)
        s0, s1 = idx[0] / SR, idx[-1] / SR
        lm = lufs(music[int(s0 * SR):int(s1 * SR)])
        ls = lufs(sc[int(s0 * SR):int(s1 * SR)])
        g = 10 ** ((scratch_lu - (ls - lm)) / 20)
        layer.dry, layer.wet = layer.dry * g, layer.wet * g
        parts["scratch"], parts["scratch_wet"] = layer.dry, layer.wet
        rep["scratch"] = dict(layer.report, target_lu=scratch_lu, gain_db=round(20 * np.log10(g), 2),
                              span_s=(round(s0, 3), round(s1, 3)), strokes=len(layer.stroke_speeds))
    from .scratch_transitions import master
    audio, mg = master(list(parts.values()), CEILING_DBTP)
    rep.update(master_gain_db=round(mg, 2), gains_db=dict(A=round(20 * np.log10(ga), 2), B=round(20 * np.log10(gbb), 2),
                                                           beat={k: round(20 * np.log10(v), 2) for k, v in kg.items()}),
               kits=dict(A=kit_a.report, B=kit_b.report), patterns=dict(A=kit_a.pattern, B=kit_b.pattern),
               hits=len(hits), switches={k: [round(v[0], 2), round(v[1], 2)] for k, v in _voice_switch(plan).items()})
    return Bridge(audio, parts, plan, hits, layer, rep, voices, dict(a=ga, b=gbb, master=10 ** (mg / 20)))
