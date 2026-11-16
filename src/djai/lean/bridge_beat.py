"""BPM-gap bridge beat, prototype (DJAI-235, DJAI-285): a drum groove built from the two songs' own hits carries the tempo
from song A to song B, blended with both, with scratches on top.

Demo and gate work only: off by default; the planner names it only behind ``use_bridge_beat``, the renderer never.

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

v2 (DJAI-295/297, ``render_bridge(..., a_cont=, b_pad=)``): the owner heard v1's loudness drop at the transition's start
and an empty long bridge. v2 takes only A's lows first and keeps A's music (a loop of its chorus's last bars on the
ridden grid) until B's pad (B's own intro, looped on its bars) takes over, adds a bass pulse, brings B in 2 dB under,
fits the bed's balance to A's band shape and levels everything but B to A's short-term loudness (``level_and_lift``).
The bridge judge's analyser rules (SP1-SP3) are blocking. ``docs/bridge/DESIGN.md`` "As built v2" has every step.
Planner: ``reason.rules.BRIDGE_BEAT`` behind ``use_bridge_beat`` (off); ``mix.render`` does not play it yet.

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
B_INTRO_DB = 6.0            # choice (v1): B's intro under its full level until the 1
B_INTRO_DB_V2 = 2.0         # v2 (DJAI-295, the owner's "only ~2 dB under"): the bridge is levelled per bar instead
BEAT_ROOM_SEND = 0.45       # choice: the beat's room return re the dry beat
BEAT_ROOM_RT60 = 1.3        # choice: a live room (0.25 / 0.9 s still left 110-150 ms under -60 dBFS at 98 BPM)
RECEDE = 0.35               # choice: the beat's hats and snare by the last bar before the 1, re full
FOLLOW_MS = 25.0            # choice: under B's intro a beat hit moves onto B's own hit this close
GOLDEN_GAP_MS = 30.0        # scratch silent before B's 1 (DJAI-253 golden rule; judge needs >= 20 ms)
CEILING_DBTP = -1.0
EDGE_MS = 10.0              # every gain step is a raised-cosine ramp this long: no clicks
STEPS = 16                  # the pattern grid: 16ths in a 4/4 bar
BPB = 4

# ---------------------------------------------------------------- v2 (DJAI-295): no loudness hole, no empty bridge
# The owner on v1: "the moment the transition starts, the vocals / loudness drop" and the long transition "feels empty".
# Measured: 3.5-4 LU (pair 1) and up to 5.9 LU (pair 2) under A from the take-over to B's 1; 250 Hz-10 kHz empty. v2
# (``render_bridge`` with ``a_cont``) keeps A's music, gives the bed a bass and a pad from B, and levels it per bar.
A_SWEEP_HZ = (30.0, 200.0)  # v2: only A's lows go over its last 2 bars (v1 swept 30 -> 400 Hz and stopped A on the 1)
A_KEEP = 0.5                # v2 (choice): A's music (its drums out, lows out) plays on, beat by beat on the ridden grid, at
#                             full level over the ride's first half ...
A_OUT = 1.0                 # ... then fades, its high-pass rising A_OUT_HP, until the ride's end, as B's pad comes up (a
#                             first try ended A at 7/8 of the ride: a 1 s gap before the pad, SP1's mids empty)
A_OUT_HP = (200.0, 500.0)    # (a 1 kHz end emptied the low-mids before the pad was up: SP1, pair 1)
A_LOOP_BARS = 2             # v2 (choice): what A plays on the ride is a loop of its chorus's last 2 bars (vocal included),
#                             as a DJ loops the line he leaves on; A's next bars were sparse (song 23's mids 7 dB down)
BALANCE_RANGE_DB = (-15.0, 9.0)    # the bed's layers (kick, snare, hats, bass pulse, pad) re each other (choice; a
#                                    first fit at -24..+12 put the snare 23 dB up for presence, and its peaks took the
#                                    master down 11 dB)
SLICE_XF_MS = 10.0          # cross-fade between consecutive beat slices (raised cosine, sums to 1)
PAD_BARS = 4                # B's pad: the fullest PAD_BARS of its melody stem's intro bars (aligned on B's 4-bar phrases),
#                             looped on B's bars until the 1 (choice; B's first 2 bars, then its own bars in step, left
#                             song 12's rests in: one bar of every two empty in the mids, SP1 and a pumping leveller)
PAD_HP_HZ = 200.0           # the pad's lows stay out until the 1, as B's intro's (one low end)
PAD_WASH = (1.0, 3.5)       # the pad's long reverb (send, RT60 s): B's struck chords (song 12's piano) decayed over each
#                             bar and the mix's momentary loudness sagged at every bar end (SP3); the wash sustains them
PAD_RE_A_DB = -3.0          # choice: the pad's 250 Hz-2 kHz level re A's before the transition (then levelled with the bed)
BASS_STEPS = (2, 6, 10, 14)  # the bass pulse on the off-beat 8ths: between the beat's kicks, no low-end clash (choice)
BASS_NOTE_16THS = 1.5       # each note lasts 1.5 16ths (choice)
BASS_HARMONICS = (1.0, 0.35, 0.12)   # fundamental + 2nd and 3rd: audible on small speakers (choice)
BASS_RE_A_DB = -3.0         # choice: the pulse's 30-250 Hz level re A's before the transition
SCRATCH_ROOM_LU = 0.5       # the bed is levelled this far under A, room for a later scratch layer: one at -6 LU re the
#                             music adds ~1 LU, so the bed + scratch still sits within SP3's +-1 LU (re-levelled with it)
LEVEL_RANGE_DB = (-9.0, 9.0)    # the leveller's range on the bridge's own layers (choice)
LEVEL_PASSES = 16
LEVEL_WINDOW_S = 1.0        # the window each node reads (s); 3 s (the short-term's own) let 0.5 s dips through
TARGET_GLIDE_LU = 0.25      # the level target's glide toward B's level, at most (a 0.5 LU glide + the 0.5 LU room sat
#                             0.9 LU under A before the 1: too near SP3's line)
DIP_LIFT_LU = 2.5           # the dip lift keeps the momentary loudness within this of A's level (SP3's line is 3 LU)
DIP_LIFT_MAX_DB = 6.0       # ... lifting the bed at most this much (choice)
DIP_LIFT_MIN_S = 0.25       # ... and only dips at least this long (SP3 lets 0.3 s pass; lifting every trough between the
#                             kicks lifted the whole bridge 6 LU)
LEVEL_STEP_BEATS = 1        # the leveller's nodes: one per beat, each reading the LEVEL_WINDOW_S around it (``level_bed``)
PAD_EQ_DB = (-12.0, 12.0)   # v2: the pad is the bed's spectral fill: each analyser band group of it gets its own gain
#                             (a graphic EQ fitted to A's shape, ``balance_to``) within this range (choice)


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


def beat_hits(kit_a: Kit, kit_b: Kit, plan: "Plan", recede: float = RECEDE) -> list[Hit]:
    """Every hit of the bridge beat: from the first lay-in bar to one bar after the landing (hats only there, decaying).
    ``recede``: the hats' and snare's level by the last bar before the 1 (v2 passes 1.0: its leveller keeps the 1 landing,
    and a receding top end emptied the presence band over B's intro, SP1/SP2)."""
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
                    g_lay *= 1 - (1 - recede) * x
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


def in_gain(n: int, t0: float, t1: float, sr: int = SR) -> np.ndarray:
    """Equal-power fade in: 0 before ``t0``, sin(pi/2 u) to 1 at ``t1``; with ``out_gain`` over the same span two
    unrelated layers keep their summed power (a raised-cosine pair dipped 3 dB midway)."""
    t = np.arange(n) / sr
    u = np.clip((t - t0) / max(t1 - t0, 1e-9), 0, 1)
    return np.sin(0.5 * np.pi * u)


def out_gain(n: int, t0: float, t1: float, sr: int = SR) -> np.ndarray:
    """Equal-power fade out from ``t0`` to ``t1`` (cos(pi/2 u))."""
    t = np.arange(n) / sr
    u = np.clip((t - t0) / max(t1 - t0, 1e-9), 0, 1)
    return np.cos(0.5 * np.pi * u)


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


# ---------------------------------------------------------------- v2 layers: A's music on the ride, B's pad, the bass pulse
def ride_slices(keep_beats: int, out_beats: int, masked: bool, loop_beats: int | None = None,
                held: int | None = None) -> list[tuple[float, float, float]]:
    """A's music over the ride, as (from beat, to beat, source beat) counted from bar 0. Source beats in order (modulo
    ``loop_beats``: a loop of that many beats) while kept; on a masked ride (A5) one beat (``held``, default the last kept)
    is then held as a loop, rolled to half beats in its last bar (L01, L09); on a sync ride the loop simply carries on
    until ``out_beats``."""
    def src_of(j):
        return float(j % loop_beats if loop_beats else j)

    hold = float(held) if held is not None else src_of(keep_beats - 1)
    rows: list[tuple[float, float, float]] = []
    for j in range(out_beats):
        if not masked or j < keep_beats:
            rows.append((float(j), float(j + 1), src_of(j)))
        elif j >= out_beats - BPB:
            rows += [(float(j), j + 0.5, hold), (j + 0.5, float(j + 1), hold)]
        else:
            rows.append((float(j), float(j + 1), hold))
    return rows


def _read(src: np.ndarray, t0_song: float, t: float, length: int, sr: int = SR) -> np.ndarray:
    """``length`` samples of ``src`` (its first sample at song time ``t0_song``) from song time ``t``; zeros outside."""
    out = np.zeros((length, src.shape[1]))
    i = int(round((t - t0_song) * sr))
    a, b = max(0, -i), min(length, len(src) - i)
    if b > a:
        out[a:b] = src[i + a:i + b]
    return out


def place_slices(src: np.ndarray, src_t0: float, beat0_song: float, beat_s: float, rows, start_beat: float,
                 tmap: TempoMap, n: int, xf_ms: float = SLICE_XF_MS, sr: int = SR) -> np.ndarray:
    """Each row's source beat (song time ``beat0_song + source * beat_s``) placed from the tempo map's beat ``start_beat +
    from`` to ``start_beat + to``: re-triggered on the ridden grid, never resampled (its pitch never moves). A slice longer
    than its source beat (a slowing ride) runs on into the source; a shorter one is cut. Neighbours cross-fade over
    ``xf_ms`` centred on their shared beat (raised cosine, the two gains sum to 1). Returns (n, 2)."""
    out = np.zeros((n, 2))
    h = max(1, int(round(xf_ms / 2000 * sr)))
    ramp = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, 2 * h))
    for u0, u1, s in rows:
        t0, t1 = float(tmap.time_of(start_beat + u0)), float(tmap.time_of(start_beat + u1))
        i0 = int(round(t0 * sr)) - h
        ln = int(round(t1 * sr)) + h - i0
        seg = _read(src, src_t0, beat0_song + s * beat_s - h / sr, ln, sr)
        seg[:2 * h] *= ramp[:, None]
        seg[-2 * h:] *= ramp[::-1][:, None]
        a, b = max(0, -i0), min(ln, n - i0)
        if b > a:
            out[i0 + a:i0 + b] += seg[a:b]
    return out


def bass_root(x: np.ndarray, sr: int = SR, band: tuple[float, float] = (35.0, 250.0)) -> tuple[int, dict]:
    """The pitch class (0 = C) that carries most of ``x``'s energy in ``band`` (its bass line): the magnitude spectrum
    there folded onto pitch classes. A measurement of the bass notes, not a key finder; ``share`` says how clear it is."""
    m = _mono(x)
    if not m.size or not np.any(m):
        return 0, dict(found=False)
    spec = np.abs(np.fft.rfft(m * np.hanning(len(m)))) ** 2
    f = np.fft.rfftfreq(len(m), 1 / sr)
    sel = (f >= band[0]) & (f <= band[1])
    pc = np.round(12 * np.log2(f[sel] / 440.0) + 69).astype(int) % 12
    w = np.bincount(pc, weights=spec[sel], minlength=12)
    k = int(np.argmax(w))
    return k, dict(found=True, pitch_class=k, share=round(float(w[k] / max(w.sum(), 1e-20)), 3),
                   name=["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"][k])


def pulse_freq(pc: int) -> float:
    """The pitch class in the octave A1-G#2 (55-104 Hz): a bass line's range, in the analyser's bass group (60-250 Hz) for
    all but A1 (an E1-D#2 octave first put most roots under 60 Hz, a sub the small speakers lose and SP1 reads as bass
    missing)."""
    midi = 33 + (pc - 9) % 12
    return 440.0 * 2 ** ((midi - 69) / 12)


def bass_pulse(tmap: TempoMap, layin_bars: int, bars: range, roots: list[tuple[int, int]], n: int,
               sr: int = SR) -> tuple[np.ndarray, list[float]]:
    """A bass note on each of ``BASS_STEPS`` of each bar in ``bars`` (owner's bars, 0 = A's chorus end), on the tempo map:
    between the beat's kicks, so the low end has one voice at a time. ``roots``: (from bar, pitch class) in order. Each
    note: harmonics ``BASS_HARMONICS``, 4 ms in, held, 25 ms out (raised cosine), phase 0 at its start. Mono (n,) and the
    note times."""
    out = np.zeros(n)
    times = []
    for bar in bars:
        pc = [p for b0, p in roots if b0 <= bar][-1]
        f = pulse_freq(pc)
        for st in BASS_STEPS:
            u0 = (bar + layin_bars) * BPB + st / 4.0
            t0 = float(tmap.time_of(u0))
            t1 = float(tmap.time_of(u0 + BASS_NOTE_16THS / 4.0))
            i0, ln = int(round(t0 * sr)), int(round((t1 - t0) * sr))
            if i0 < 0 or ln < 8 or i0 >= n:
                continue
            t = np.arange(ln) / sr
            y = sum(a * np.sin(2 * np.pi * f * (k + 1) * t) for k, a in enumerate(BASS_HARMONICS))
            env = np.ones(ln)
            a_, r_ = min(int(0.004 * sr), ln // 3), min(int(0.025 * sr), ln // 3)
            env[:a_] = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, a_))
            env[ln - r_:] = 0.5 + 0.5 * np.cos(np.linspace(0, np.pi, r_))
            m = min(ln, n - i0)
            out[i0:i0 + m] += (y * env)[:m]
            times.append(t0)
    return out, times


def gate_lead(vocals: np.ndarray, ref: np.ndarray | None = None, rel_db: float = -6.0, frame_s: float = 0.05,
              fade_s: float = 0.03, sr: int = SR) -> np.ndarray:
    """``vocals`` with its lead lines taken out: frames within ``rel_db`` of ``ref``'s (default its own) 95th-percentile
    frame level (the rule that finds B's lead vocal, ``bridge_demo.pick_landing``) are muted, with ``fade_s`` ramps; hums
    and ad-libs under that stay. B's pad keeps its intro's texture and never teases its first line."""
    x = np.asarray(vocals, np.float64)
    m = _mono(x)
    r = _mono(np.asarray(ref, np.float64)) if ref is not None else m
    w = int(frame_s * sr)

    def fdb(y):
        k = len(y) // w
        return 10 * np.log10(np.mean(y[:k * w].reshape(k, w) ** 2, axis=1) + 1e-20) if k else np.zeros(0)

    fr, rr = fdb(m), fdb(r)
    if not fr.size or not rr.size:
        return x
    lead = fr >= np.percentile(rr, 95) + rel_db
    g = np.repeat(np.where(lead, 0.0, 1.0), w)
    g = np.concatenate([g, np.full(len(m) - len(g), g[-1] if len(g) else 1.0)])
    k = max(1, int(fade_s * sr))
    g = np.convolve(np.pad(g, (k, k), mode="edge"), np.ones(2 * k + 1) / (2 * k + 1), mode="valid")[:len(m)]
    return x * (g[:, None] if x.ndim == 2 else g)


def pad_loop_start(src: np.ndarray, bar_s: float, bars_avail: int, sr: int = SR) -> tuple[int, dict]:
    """Which ``PAD_BARS`` of B's intro to loop: of the windows starting on B's 4-bar phrase lines (bar 0, 4, ...) that fit
    in ``bars_avail``, the one whose weakest bar is loudest at 250 Hz-6 kHz (the pad carries the mids and presence)."""
    rows = []
    for i0 in range(0, max(1, bars_avail - PAD_BARS + 1), PAD_BARS):
        lv = [band_rms_db(src[int((i0 + k) * bar_s * sr):int((i0 + k + 1) * bar_s * sr)], 250.0, 6000.0)
              for k in range(PAD_BARS)]
        rows.append(dict(start_bar=i0, weakest_bar_db=round(min(lv), 1)))
    best = max(rows, key=lambda r: r["weakest_bar_db"])
    return best["start_bar"], dict(candidates=rows)


def pad_layer(src: np.ndarray, bar_s: float, tmap: TempoMap, layin_bars: int, bars: range, first_bar: int, n: int,
              loop_start: int = 0, xf_ms: float = SLICE_XF_MS, sr: int = SR) -> np.ndarray:
    """B's pad: ``src`` (B's melody stem from its first intro downbeat, (m, 2), at B's tempo) bar by bar on the tempo map
    over ``bars``: B's bars ``loop_start`` .. + ``PAD_BARS`` looped, phased on B's own bars (``first_bar``: B's first
    downbeat on the bridge's bars), so where B's intro plays under it the pad plays the same place of B's phrase.
    Re-triggered and cut per bar, never resampled."""
    out = np.zeros((n, 2))
    h = max(1, int(round(xf_ms / 2000 * sr)))
    ramp = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, 2 * h))
    for bar in bars:
        i = loop_start + (bar - first_bar) % PAD_BARS
        t0 = float(tmap.time_of((bar + layin_bars) * BPB))
        t1 = float(tmap.time_of((bar + 1 + layin_bars) * BPB))
        j0 = int(round(t0 * sr)) - h
        ln = int(round(t1 * sr)) + h - j0
        seg = _read(src, 0.0, i * bar_s - h / sr, ln, sr)
        seg[:2 * h] *= ramp[:, None]
        seg[-2 * h:] *= ramp[::-1][:, None]
        a, b = max(0, -j0), min(ln, n - j0)
        if b > a:
            out[j0 + a:j0 + b] += seg[a:b]
    return out


def band_rms_db(x: np.ndarray, lo: float, hi: float, sr: int = SR) -> float:
    y = _band(x, lo, hi, sr)
    return float(10 * np.log10(np.mean(y ** 2) + 1e-20)) if y.size else -200.0


def level_bed(fixed: np.ndarray, own: np.ndarray, nodes_s: list[float], target_lufs, sr: int = SR,
              rng_db: tuple[float, float] = LEVEL_RANGE_DB, passes: int = LEVEL_PASSES, window_s: float = 3.0,
              damping: float = 0.5, until_s: float | None = None, anchor_first: bool = False) -> tuple[np.ndarray, list[dict]]:
    """A gain curve (n,) for the bridge's ``own`` layers so that ``fixed + gain * own`` reads ``target_lufs`` (one value,
    or one per node) in the ``window_s`` window centred on each of ``nodes_s`` (clip seconds): the analyser's short-term
    loudness (ungated K-weighted, BS.1770's block formula, ``ears.spectrum``), measured where SP3 measures it. Node
    gains are interpolated linearly in dB (no gain steps). First pass: the exact constant gain over each window (the
    K-weighted energies are a quadratic in the gain; ``until_s``: no window reads past it; ``anchor_first``: the first
    node is held at 0 dB, and the curve with it before it); later passes correct each node by ``damping`` x what the
    interpolated curve reads (neighbouring windows overlap), then smooth the nodes over their neighbours (1/4, 1/2, 1/4) so
    the gain rides the level, not the groove (0.15, 0.7, 0.15). Clamped to ``rng_db``. Returns the curve and a row per node.

    v2's first leveller matched each bar (then each beat) on its own: per bar, A's fade inside one bar left 3 s windows
    across it 2.2 LU low; per beat, it fought the groove (+9 / -12 dB on beats with and without a kick)."""
    from .ears.spectrum import _kweight
    kf, ko = _kweight(fixed, sr), _kweight(own, sr)
    n = len(fixed)
    c_ff = np.concatenate([[0.0], np.cumsum(np.sum(kf * kf, axis=1))])
    c_fo = np.concatenate([[0.0], np.cumsum(np.sum(kf * ko, axis=1))])
    c_oo = np.concatenate([[0.0], np.cumsum(np.sum(ko * ko, axis=1))])
    h = int(window_s * sr / 2)
    end = n if until_s is None else min(n, int(until_s * sr))
    wins = [(max(0, int(t * sr) - h), max(min(end, int(t * sr) + h), int(t * sr) + 1)) for t in nodes_s]
    centres = np.asarray(nodes_s, float) * sr
    tg = np.broadcast_to(np.asarray(target_lufs, float), (len(wins),))
    nodes = np.zeros(len(wins))
    for i, (a, b) in enumerate(wins):
        m = max(b - a, 1)
        eff, efo, eoo = ((c[b] - c[a]) / m for c in (c_ff, c_fo, c_oo))
        if eoo <= 1e-20:
            continue
        et = 10 ** ((tg[i] + 0.691) / 10)
        disc = efo * efo - eoo * (eff - et)
        g = (-efo + np.sqrt(disc)) / eoo if disc >= 0 else 0.0
        nodes[i] = 20 * np.log10(g) if g > 0 else rng_db[0]
    nodes = np.clip(nodes, *rng_db)
    if anchor_first:
        nodes[0] = 0.0

    def curve(nd):
        return 10 ** (np.interp(np.arange(n), centres, nd) / 20)

    def read(c):
        out = np.empty(len(wins))
        for i, (a, b) in enumerate(wins):
            y = kf[a:b] + c[a:b, None] * ko[a:b]
            out[i] = -0.691 + 10 * np.log10(max(float(np.sum(y * y)) / max(b - a, 1), 1e-20))
        return out

    for _ in range(max(0, passes - 1)):
        nodes = nodes + damping * (tg - read(curve(nodes)))
        if len(nodes) > 2:
            nodes[1:-1] = 0.15 * nodes[:-2] + 0.7 * nodes[1:-1] + 0.15 * nodes[2:]
        nodes = np.clip(nodes, *rng_db)
        if anchor_first:
            nodes[0] = 0.0
    c = curve(nodes)
    got = read(c)
    rows = [dict(t=round(float(t), 3), gain_db=round(float(g), 2), target=round(float(x), 2), lufs=round(float(v), 2))
            for t, g, x, v in zip(nodes_s, nodes, tg, got)]
    return c, rows


def level_and_lift(parts: dict[str, np.ndarray], voices: dict[str, np.ndarray], fixed_keys, own_keys, nodes_t, target,
                   floor_lufs: float, t0: float, t1: float, rounds: int = 2) -> tuple[list[dict], dict]:
    """``level_bed`` then ``lift_dips`` on the ``own_keys`` layers of ``parts`` (and the beat's ``voices``), in place,
    ``rounds`` times: the lift raises sustained dips, the next levelling takes back what that put over the target (one
    round left 3 s windows 1.4 LU over A where a long dip had been lifted, pair 1)."""
    rows, lrep = [], {}
    for _ in range(rounds):
        fixed = sum(parts[k] for k in fixed_keys if k in parts)
        curve, rows = level_bed(fixed, sum(parts[k] for k in own_keys), nodes_t, target, window_s=LEVEL_WINDOW_S, until_s=t1,
                                anchor_first=True)
        # after the 1 only the beat's decaying hats are left of the bed: back to unity on the 1 (30 ms), so they decay at
        # the kit's level under B (the bed's last gain, +5 dB on pair 2, put the 3 s around the 1 1.3 LU over A)
        w = edge_gain(len(curve), None, t1 + 0.03, ms=30.0)
        curve = curve * w + (1 - w)
        for k in own_keys:
            parts[k] = parts[k] * curve[:, None]
        lift, lrep = lift_dips(fixed, sum(parts[k] for k in own_keys), floor_lufs, t0, t1)
        for k in own_keys:
            parts[k] = parts[k] * lift[:, None]
        for k in voices:
            voices[k] = voices[k] * curve * lift
    return rows, lrep


def lift_dips(fixed: np.ndarray, own: np.ndarray, floor_lufs: float, t0: float, t1: float, sr: int = SR,
              window_s: float = 0.4, step_s: float = 0.05, max_db: float = DIP_LIFT_MAX_DB,
              smooth_s: float = 0.2, min_s: float = DIP_LIFT_MIN_S) -> tuple[np.ndarray, dict]:
    """An upward-only gain (n,) on the bridge's ``own`` layers between ``t0`` and ``t1``: wherever the mix's momentary
    loudness (``window_s``, ungated K-weighted) would fall under ``floor_lufs`` for ``min_s`` or longer, the gain that lifts
    it back (closed form,
    as ``level_bed``), at most ``max_db``; the node gains are spread by a running max and smoothed over ``smooth_s`` so the
    lift opens before the dip and never steps. Never cuts: the groove's peaks are left alone. An upward compressor for the
    bed, set by SP3's momentary line (song 12's struck piano and A's breaths left 0.5 s dips under it)."""
    from .ears.spectrum import _kweight
    kf, ko = _kweight(fixed, sr), _kweight(own, sr)
    n = len(fixed)
    c = {k: np.concatenate([[0.0], np.cumsum(np.sum(x, axis=1))]) for k, x in (("ff", kf * kf), ("fo", kf * ko), ("oo", ko * ko))}
    h = int(window_s * sr / 2)
    ts = np.arange(t0, t1, step_s)
    et = 10 ** ((floor_lufs + 0.691) / 10)
    g = np.zeros(len(ts))
    for i, t in enumerate(ts):
        a, b = max(0, int(t * sr) - h), min(n, int(t * sr) + h)
        m = max(b - a, 1)
        eff, efo, eoo = ((c[k][b] - c[k][a]) / m for k in ("ff", "fo", "oo"))
        if eff + 2 * efo + eoo >= et or eoo <= 1e-20:
            continue
        disc = efo * efo - eoo * (eff - et)
        gl = (-efo + np.sqrt(max(disc, 0.0))) / eoo
        g[i] = float(np.clip(20 * np.log10(max(gl, 1.0)), 0.0, max_db))
    run = int(round(min_s / step_s))
    i = 0
    while i < len(g):                       # short troughs (between two kicks) are the groove: left alone
        if g[i] > 0:
            j = i
            while j < len(g) and g[j] > 0:
                j += 1
            if j - i < run:
                g[i:j] = 0.0
            i = j
        else:
            i += 1
    k = max(1, int(round(smooth_s / step_s)))
    if len(g):
        g = np.array([g[max(0, i - k):i + k + 1].max() for i in range(len(g))])
        g = np.convolve(np.pad(g, k, mode="edge"), np.ones(2 * k + 1) / (2 * k + 1), mode="valid")
    curve = np.ones(n)
    if len(ts):
        idx = np.arange(int(t0 * sr), min(n, int(t1 * sr)))
        curve[idx] = 10 ** (np.interp(idx / sr, ts, g) / 20)
    return curve, dict(floor_lufs=round(floor_lufs, 2), lifted_s=round(float(np.sum(g > 0.05) * step_s), 2),
                       max_lift_db=round(float(g.max()) if len(g) else 0.0, 2))


def band_split(x: np.ndarray, sr: int = SR) -> dict[str, np.ndarray]:
    """``x`` split into the analyser's band groups (``ears.spectrum.GROUPS``) by zero-phase low-passes: band = LP(hi) -
    LP(lo), so the bands sum back to ``x`` exactly (the differences telescope; the top band is ``x`` - LP(6 kHz))."""
    from .ears.spectrum import GROUPS
    y = np.asarray(x, np.float64)
    edges = sorted({lo for lo, _ in GROUPS.values()} | {hi for _, hi in GROUPS.values()})

    def lp(f):
        if f <= edges[0]:
            return np.zeros_like(y)
        if f >= edges[-1]:
            return y
        return sosfiltfilt(butter(4, f, fs=sr, output="sos"), y, axis=0)

    low = {f: lp(f) for f in edges}
    return {g: low[hi] - low[lo] for g, (lo, hi) in GROUPS.items()}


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


def beat_track(voices: dict[str, np.ndarray]) -> np.ndarray:
    """The beat (n, 2): its voices summed mono (mono-safe lows by construction), plus its room. Dry one-shots alone left
    digital silence between the hits once A's echo had gone (pair 2: -200 dB between hits for seconds, a "dead air" the
    ear hears as a hole); a short room, sent above 200 Hz (lows stay dry and mono), fills it as a drum booth would."""
    beat = sum(voices.values())
    room_in = sosfilt(butter(2, 200.0, btype="high", fs=SR, output="sos"), beat)
    return np.stack([beat, beat], axis=1) + _beat_room(room_in)


def _beat_room(x: np.ndarray) -> np.ndarray:
    from . import scratch_bus as B
    return B.room(x, BEAT_ROOM_SEND, SR, B.room_ir(SR, seconds=1.6, rt60=BEAT_ROOM_RT60, seed=7))


def group_profile(x: np.ndarray, sr: int = SR) -> dict[str, float]:
    """``x``'s mean power per analyser band group (``ears.spectrum.GROUPS``), dB."""
    from .ears import spectrum as SPm
    a = SPm.analyse(x, sr)
    return {g: float(10 * np.log10(np.mean(10 ** (v / 10)) + 1e-20)) for g, v in a.groups_db.items()}


def balance_to(target: dict[str, float], layers: dict[str, np.ndarray],
               rng_db: tuple[float, float] | dict[str, tuple[float, float]] = BALANCE_RANGE_DB,
               sr: int = SR) -> tuple[dict[str, float], dict]:
    """dB gains for ``layers`` (each the same stretch of audio) so their sum has ``target``'s band-group shape (its
    overall level is free: the leveller sets it). Least squares in dB over the six groups, with a light pull of each gain
    to 0 dB (the problem has one free offset). A measurement fit, not taste: it makes the bed's spectrum A's, not good."""
    from scipy.optimize import least_squares
    groups = list(target)
    keys = [k for k, x in layers.items() if np.any(x)]
    if not keys:
        return {k: 0.0 for k in layers}, dict(fitted=False)
    prof = {k: group_profile(layers[k], sr) for k in keys}
    P = np.array([[10 ** (prof[k][g] / 10) for g in groups] for k in keys])
    T = np.array([target[g] for g in groups])

    def resid(v):
        pw = (10 ** (v[:-1] / 10))[:, None] * P
        return np.concatenate([10 * np.log10(np.maximum(pw.sum(axis=0), 1e-20)) - (T + v[-1]), 0.05 * v[:-1]])

    rng = rng_db if isinstance(rng_db, dict) else {k: rng_db for k in keys}
    lo = [rng[k][0] for k in keys] + [-200.0]
    hi = [rng[k][1] for k in keys] + [200.0]
    x0 = np.zeros(len(keys) + 1)
    x0[-1] = float(np.median(10 * np.log10(P.sum(axis=0) + 1e-20) - T))
    r = least_squares(resid, x0, bounds=(lo, hi))
    gains = {k: float(r.x[i]) for i, k in enumerate(keys)}
    fit = 10 * np.log10(((10 ** (r.x[:-1] / 10))[:, None] * P).sum(axis=0) + 1e-20) - r.x[-1]
    return ({k: gains.get(k, 0.0) for k in layers},
            dict(fitted=True, gains_db={k: round(v, 2) for k, v in gains.items()},
                 target_shape_db={g: round(float(t - T.max()), 1) for g, t in zip(groups, T)},
                 bed_shape_db={g: round(float(f - T.max()), 1) for g, f in zip(groups, fit)}))


def planned_moves(br: Bridge) -> list[tuple[str, float, float]]:
    """The band-group moves the bridge means (``ears.spectrum.rules``' ``planned``), so SP1 does not count them as holes:
    A's lows swept out over its last ``SWEEP_BARS`` bars (with the sweep's 0.5 s lead) until the bass pulse's first note
    (half a beat after bar 0; v1: until the beat's kick takes the floor on bar 0), plus the analyser's smoothing (0.3 s).
    The lows' return on B's 1 is a rise, not a hole: nothing to declare."""
    p = br.plan
    t0 = p.bar_time(-SWEEP_BARS) - 0.5
    t1 = float(p.tmap.time_of(p.ride_start_beat + 0.5)) + 0.3
    out = [("sub", t0, t1), ("bass", t0, t1)]
    bi = br.report.get("b_intro", {})
    if bi.get("pickup"):
        # B sings its pickup at full level while its lows stay held back until the 1 (one low end): the bass pulse
        # gives way under the leveller there; meant, so declared
        u0 = float(bi["full_at_s"]) - 0.3
        out += [("sub", u0, p.t_land + 0.3), ("bass", u0, p.t_land + 0.3)]
    return out


def render_bridge(a_audio: np.ndarray, a_stems_last_beat: np.ndarray | None, kit_a: Kit, b_audio: np.ndarray, kit_b: Kit,
                  plan: Plan, b_kick: np.ndarray | None, scratch_fn: ScratchFn | None = default_scratch,
                  scratch_lu: float = SCRATCH_LU, a_drums: tuple[float, np.ndarray] | None = None,
                  b_vocal_s: float | None = None, b_attacks: dict[str, np.ndarray] | None = None,
                  a_cont: tuple[float, np.ndarray] | None = None, b_pad: tuple[float, np.ndarray] | None = None,
                  roots: tuple[int, int] | None = None) -> Bridge:
    """The bridge clip. ``a_stems_last_beat``: A's vocal+melody stems of the beat before bar 0 ((m, 2), at least one beat
    long; None: A's full audio of that beat, high-passed at 300 Hz); ``b_kick``: B's kick for the scratches (None: no
    scratches); ``a_drums``: (song-A time of its first sample, A's drums stem (m, 2)) over the lay-in: given, the beat
    takes over from A's drums (``Plan.takeover_beats``) instead of doubling them (a doubled clap read as a 20-39 ms flam
    on song 22: its claps rise slowly), and A plays on without its drums under the sweep. ``b_vocal_s``: B's first lead
    vocal (B's seconds): when it starts before the 1 (a pickup), the scratches stop before it (no scratch over a sung
    phrase: scratch judge R3; DJAI-253's golden rule). ``b_attacks``: B's drums-stem attacks per voice (B's seconds,
    ``bridge_judge.voice_attacks``): under B's intro the beat's hits follow B's own hits where B plays one within
    ``FOLLOW_MS`` (a played song drifts: song 12's snaps sit up to 11 ms off a straight grid before its verse).

    v2 (DJAI-295), when ``a_cont`` is given: (song-A time of its first sample, A without its drums (m, 2)) from the lay-in
    to past the ride. Only A's lows go before the 1 (``A_SWEEP_HZ``); A's music plays on through the ride's first half,
    beat by beat on the ridden grid (``ride_slices``, ``place_slices``: re-triggered, never resampled), then fades with a
    rising high-pass, its echo carrying it out (a masked ride holds its last kept beat as a rolled loop). ``b_pad``: (B
    song time of B's first intro downbeat, B's melody stem from there (m, 2)): B's first bars loop under the ride's last
    bar and the hold at B's intro level, handing over to B's own intro, which comes up only 2 dB under. A bass pulse
    (``bass_pulse``, A's root on the ride, B's from its end; ``roots`` or measured with ``bass_root``) gives the bed a low
    end between the kicks. The bridge's own layers (beat, A's echo, the pulse) are then levelled bar by bar
    (``level_bed``) to A's short-term loudness before the transition, ``SCRATCH_ROOM_LU`` under it without a scratch
    layer, at it with one."""
    if a_drums is not None and not plan.takeover:
        from dataclasses import replace as _replace
        plan = _replace(plan, takeover=True)
    v2 = a_cont is not None
    n, tm = plan.n, plan.tmap
    rep = dict(method=plan.method, ride=plan.ride, a_bpm=plan.a_bpm, b_bpm=plan.b_bpm, version="v2" if v2 else "v1",
               bars=dict(layin=plan.layin_bars, bridge=plan.bridge_bars, blend=plan.blend_bars, ride=plan.ride["bars"]),
               times=dict(bar0=round(plan.t_bar0, 4), landing=round(plan.t_land, 4), b_in=round(plan.t_b_in, 4)),
               playback_ratio=dict(A=1.0, B=1.0, A_loop=1.0, beat_hits=1.0))
    if v2:
        rep["playback_ratio"].update(A_ride=1.0, B_pad=1.0)
    hf = SLICE_XF_MS / 2000.0
    # ---- song A: placed, swept, stopped on the 1 (v2: handed to its ride slices across the 1)
    a = place(np.asarray(a_audio, np.float64), plan.a_offset, n)
    ref0, ref1 = plan.bar_time(-plan.layin_bars), plan.t_bar0
    ga = 10 ** ((TARGET_LUFS - lufs(a[int(ref0 * SR):int(ref1 * SR)])) / 20)
    a = a * ga
    x0 = x1 = None
    if plan.takeover:
        off, dr = a_drums
        x0, x1 = (float(tm.time_of(u)) for u in plan.takeover_beats())
        w = fade_gain(n, x0, x1)
        a = a - place(np.asarray(dr, np.float64), plan.a_offset - off, n) * ga * w[:, None]
        rep["takeover"] = dict(from_s=round(x0, 4), to_s=round(x1, 4), how="A's drums stem out, the beat in")
    a = sweep_tail(a, plan.bar_time(-SWEEP_BARS), plan.t_bar0, f=A_SWEEP_HZ if v2 else SWEEP_HZ)
    a = a * edge_gain(n, None, plan.t_bar0 + (hf if v2 else 0.0), ms=SLICE_XF_MS if v2 else EDGE_MS)[:, None]
    from . import scratch_bus as B
    fx = np.zeros((n, 2))
    a_ride = None
    u_last = plan.ride_start_beat - 1
    t_last = float(tm.time_of(u_last))
    if v2:
        # ---- v2: A's music on the ride (its lows out), then out through its echo
        rb = int(round(plan.ride_beats))
        keep = max(1, int(round(A_KEEP * rb)))
        out_b = max(keep + 1, int(round(A_OUT * rb)))
        if plan.a_loop:
            out_b = max(out_b, keep + 2 * BPB)          # the held loop gets at least a bar before its rolled bar
        t0c, xc = a_cont
        src = sosfilt(butter(4, A_SWEEP_HZ[1], btype="high", fs=SR, output="sos"), np.asarray(xc, np.float64) * ga, axis=0)
        beat_a = 60.0 / plan.a_bpm
        a_exit = plan.a_offset + plan.t_bar0
        loop_b = A_LOOP_BARS * BPB
        # the loop: A's fullest A_LOOP_BARS of its chorus's last 2 x A_LOOP_BARS (its very last bar thins out into the
        # chorus end on song 23: a loop of it sagged 3 LU in the ride, SP3)
        cands = []
        for back in (A_LOOP_BARS, 2 * A_LOOP_BARS):
            l0 = a_exit - back * BPB * beat_a
            beats_db = [band_rms_db(_read(src, t0c, l0 + k * beat_a, int(beat_a * SR)), 250.0, 6000.0) for k in range(loop_b)]
            cands.append((min(beats_db), l0, back))
        loop_pick = max(cands)
        loop0 = loop_pick[1]                             # song time of the loop's first beat
        # a masked ride holds the loop's fullest beat (its last kept one can be a breath: pair 2 went narrow, SP2)
        loop_beats_db = [band_rms_db(_read(src, t0c, loop0 + k * beat_a, int(beat_a * SR)), 250.0, 6000.0)
                         for k in range(loop_b)]
        held = int(np.argmax(loop_beats_db))
        rows = ride_slices(keep, out_b, plan.a_loop, loop_b, held if plan.a_loop else None)
        a_ride = place_slices(src, t0c, loop0, beat_a, rows, plan.ride_start_beat, tm, n)
        t_keep = float(tm.time_of(plan.ride_start_beat + keep))
        t_out = float(tm.time_of(plan.ride_start_beat + out_b))
        # A stays at full level until B's pad comes in (the ride's last bar, not before A's kept half) and the two cross
        # over (equal power): a first try faded A from the ride's middle and left pair 2's ride thin for 3 bars (SP2)
        fade_b = max(keep, (plan.ride["bars"] - 1) * BPB) if b_pad is not None else keep
        fade_b = min(fade_b, out_b - 1)
        t_fade = float(tm.time_of(plan.ride_start_beat + fade_b))
        a_ride = a_ride * out_gain(n, t_fade, t_out)[:, None]
        i0, i1 = int(t_fade * SR), min(n, int(t_out * SR) + int(0.02 * SR))
        corner = A_OUT_HP[0] * (A_OUT_HP[1] / A_OUT_HP[0]) ** np.clip((np.arange(i0, i1) / SR - t_fade) / (t_out - t_fade), 0, 1)
        a_ride[i0:i1] = _sweep(a_ride[i0:i1], corner, SR)
        a_ride[i1:] = 0.0
        s_echo = rows[[r[0] for r in rows].index(float(fade_b - 1))][2]
        one = _read(src, t0c, loop0 + s_echo * beat_a, int(round(beat_a * SR)))
        one[-int(0.005 * SR):] *= np.linspace(1, 0, int(0.005 * SR))[:, None]
        one = sosfilt(butter(2, 300.0, btype="high", fs=SR, output="sos"), one, axis=0)
        fx += taps_echo(one, plan.ride_start_beat + fade_b - 1, tm, n) * 10 ** (ECHO_LEVEL_DB / 20)
        rv_in = np.zeros(n)
        i = int(float(tm.time_of(plan.ride_start_beat + fade_b - 1)) * SR)
        m_ = min(len(one), n - i)
        rv_in[i:i + m_] = _mono(one)[:m_]
        fx += B.room(rv_in, REVERB_SEND, SR, B.room_ir(SR, seconds=3.0, rt60=2.0, seed=3))
        rep["a_ride"] = dict(keep_beats=keep, out_beats=out_b, t_keep=round(t_keep, 3), t_fade=round(t_fade, 3),
                             t_out=round(t_out, 3), held_beat=held if plan.a_loop else None,
                             slices=len(rows), held_loop=plan.a_loop, hp_hz=A_SWEEP_HZ[1], out_hp_hz=A_OUT_HP,
                             loop_bars=A_LOOP_BARS, loop_from_song_s=round(loop0, 3),
                             loop_bars_before_exit=loop_pick[2], loop_weakest_beat_db=round(loop_pick[0], 1),
                             how=f"a loop of A's last {A_LOOP_BARS} chorus bars without its drums, its lows out, beat by "
                                 "beat on the ridden grid (re-triggered, never resampled); a masked ride holds the loop's "
                                 "fullest beat from its middle, rolled to 1/2 beats in its last bar; full level until B's "
                                 "pad comes in, then an equal-power cross with it")
        rep["a_echo"] = dict(source=f"A's beat {fade_b - 1} of the ride (no drums, lows out, 300 Hz HPF)",
                             first_repeat_s=round(t_fade, 3), taps="on the tempo map's beats", feedback=ECHO_FEEDBACK,
                             level_db=ECHO_LEVEL_DB, reverb=dict(send=REVERB_SEND, rt60=2.0))
    else:
        # ---- v1: A's last beat: the echo on the ridden grid (+ the loop when masked) and a long reverb
        if a_stems_last_beat is None:
            seg = place(np.asarray(a_audio, np.float64), plan.a_offset + t_last, int((t_last - float(tm.time_of(u_last - 1))) * SR) * 2)
            seg = sosfilt(butter(2, 300.0, btype="high", fs=SR, output="sos"), seg, axis=0)
        else:
            seg = np.asarray(a_stems_last_beat, np.float64)
        seg = seg * ga
        beat_len = int(round((plan.t_bar0 - t_last) * SR))
        one = seg[:beat_len].copy()
        one[-int(0.005 * SR):] *= np.linspace(1, 0, int(0.005 * SR))[:, None]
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
        rep["a_echo"] = dict(source="A's last beat (vocal+melody stems)" if a_stems_last_beat is not None else "A's last beat, 300 Hz HPF",
                             taps="on the tempo map's beats (the ridden grid)", feedback=ECHO_FEEDBACK, level_db=ECHO_LEVEL_DB,
                             reverb=dict(send=REVERB_SEND, rt60=2.0))
    fx = fx * edge_gain(n, None, plan.t_b_in + 2 * 240.0 / plan.b_bpm, ms=200.0)[:, None]
    # ---- the beat
    hits = beat_hits(kit_a, kit_b, plan, 1.0 if v2 else RECEDE)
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
        lv = lufs(x) if t1 - t0 > 0.5 else -np.inf
        kg[lab] = 10 ** ((TARGET_LUFS + BEAT_UNDER_DB - lv) / 20) if np.isfinite(lv) else 1.0
    if v2:
        # v2: the leveller owns the bed's level, so the kits are not each brought to a loudness of their own (kit B's
        # sparse kick and quiet snare pulled its gain, and the hats it shares with A, 10 dB down on pair 2: SP1 air); B's
        # voices are matched to A's voice by voice in each voice's band, so every swap on the ride is level-neutral
        kg[kit_b.label] = kg[kit_a.label]
        match = {}
        for v in ("kick", "snare", "hat"):
            if v in kit_a.hits and v in kit_b.hits:
                lo, hi = VOICE_BANDS[v]
                da = band_rms_db(kit_a.hits[v][:int(0.04 * SR)] * kit_a.gains[v], lo, hi or 20000.0)
                db_ = band_rms_db(kit_b.hits[v][:int(0.04 * SR)] * kit_b.gains[v], lo, hi or 20000.0)
                match[v] = float(np.clip(da - db_, -12.0, 12.0))
        rep["voice_match_db"] = {k: round(v, 2) for k, v in match.items()}
        for h in hits:
            if h.kit == kit_b.label and h.voice in match:
                h.gain *= 10 ** (match[h.voice] / 20)
    for h in hits:
        h.gain *= kg[h.kit]
    voices = render_hits(hits, kits, n)
    beat2 = beat_track(voices)
    rep["beat_room"] = dict(send=BEAT_ROOM_SEND, rt60=BEAT_ROOM_RT60, hp_hz=200.0)
    # ---- song B: placed, lows cut until the 1, faded in over B_FADE_BARS
    b = place(np.asarray(b_audio, np.float64), plan.b_offset, n)
    gbb = 10 ** ((TARGET_LUFS - lufs(b[int(plan.t_land * SR):int((plan.t_land + 4 * 240 / plan.b_bpm) * SR)])) / 20)
    b = b * gbb
    b = low_cut_until(b, plan.t_land)
    bar_b = 240.0 / plan.b_bpm
    t_bf0 = plan.t_b_in
    k_b0 = plan.bridge_bars - plan.blend_bars
    if b_pad is not None:
        # B's own first downbeat on the bridge's bars (its bars before the landing are the map's bars at B's tempo)
        k_b0 = plan.bridge_bars - int(round((plan.b_offset + plan.t_land - b_pad[0]) / bar_b))
        t_bf0 = max(plan.t_b_in, plan.bar_time(k_b0))
    b_full = t_bf0 + B_FADE_BARS * bar_b
    b = b * fade_gain(n, t_bf0, b_full)[:, None]
    # B's intro sits under its full level until the 1 and steps up with its lows ON the 1 (30 ms): with the beat and the
    # scratches over it, a full-level intro made the bars before the 1 louder than the 1 (3-4 LU, v1's first pass): the 1
    # must land, not dip. v1: 6 dB under; v2: 2 dB (the bridge is levelled per bar, so the intro no longer has to make
    # room). A vocal pickup before the 1 is sung at full level (stepping up mid-phrase would be a jump the ear hears): B
    # comes up over 150 ms ending at the pickup instead; its lows still return on the 1
    intro_db = B_INTRO_DB_V2 if v2 else B_INTRO_DB
    t_up = plan.t_land if b_vocal_s is None else min(plan.t_land, b_vocal_s - plan.b_offset - 0.02)
    ms_up = 30.0 if t_up >= plan.t_land else 150.0
    under = 10 ** (-intro_db / 20)
    up = under + (1 - under) * (1 - edge_gain(n, None, t_up, ms=ms_up))
    if v2 and t_up < plan.t_land:
        # v2: B is only 2 dB under, so it rises those 2 dB across its sung pickup to the 1 instead of stepping up at the
        # pickup (the step at full level made the leveller empty the bed under the pickup: SP2, SP3)
        db = -intro_db * (1 - np.clip((np.arange(n) / SR - t_up) / (plan.t_land - t_up), 0, 1))
        up = 10 ** (db / 20)
    b = b * up[:, None]
    rep["b_intro"] = dict(db=-intro_db, from_s=round(t_bf0, 3), full_at_s=round(t_up, 3), pickup=t_up < plan.t_land)
    parts = dict(a=a, a_fx=fx, beat=beat2, b=b)
    if v2:
        parts["a_ride"] = a_ride
        # ---- B's pad: its first intro bars, looped on its bars from the ride's last bar, at its intro's level, handing
        # over to B's own intro as that fades in (the same bar of B in both, so the cross-fade is in phase)
        t_ref1 = x0 if x0 is not None else plan.bar_time(-plan.layin_bars)
        a_before = a[max(0, int((t_ref1 - 8.0) * SR)):int(t_ref1 * SR)]
        from .ears.spectrum import _loudness_track
        # A's level before the transition: 3 s windows that end before the take-over (A alone; windows reaching past it
        # read A without its drums and came out 0.25 LU under the judge's reference on the mix)
        tr = np.arange(max(1.5, t_ref1 - 8.0), t_ref1 - 1.5, 0.1)
        a_pre_l = float(np.median(_loudness_track(a, SR, tr, 3.0))) if tr.size else TARGET_LUFS
        if b_pad is not None:
            p0 = max(0, plan.ride["bars"] - 1)
            psrc = sosfiltfilt(butter(8, PAD_HP_HZ, btype="high", fs=SR, output="sos"), np.asarray(b_pad[1], np.float64),
                               axis=0)
            l0, pad_pick = pad_loop_start(psrc, bar_b, plan.bridge_bars - k_b0)
            pad = pad_layer(psrc, bar_b, tm, plan.layin_bars, range(p0, plan.bridge_bars), k_b0, n, l0)
            pad = pad + B.room(_mono(pad), PAD_WASH[0], SR, B.room_ir(SR, seconds=5.0, rt60=PAD_WASH[1], seed=5))
            t_ride_end = float(tm.time_of(plan.ride_start_beat + plan.ride_beats))
            beat_b = 60.0 / plan.b_bpm
            t_pad0 = t_fade                                  # B's pad comes in as A's loop goes
            pad = pad * (in_gain(n, t_pad0, t_ride_end) * (1 - fade_gain(n, plan.t_land - beat_b, plan.t_land)))[:, None]
            parts["pad"] = pad
            rep["b_pad"] = dict(bars=PAD_BARS, loop_from_b_bar=l0, pick=pad_pick, from_bar=p0, b_first_downbeat_bar=k_b0,
                                hp_hz=PAD_HP_HZ, phase="on B's bars", wash=dict(send=PAD_WASH[0], rt60=PAD_WASH[1]),
                                out_s=round(plan.t_land, 3))
        # ---- the bass pulse: A's root over the ride, B's from its end; matched to A's 60-250 Hz level before
        if roots is None:
            ra = bass_root(_read(np.asarray(xc, np.float64), t0c, a_exit, int(keep * beat_a * SR)))[0]
            rbr = bass_root(np.asarray(b_pad[1], np.float64))[0] if b_pad is not None else ra
            roots = (ra, rbr)
        bass, notes = bass_pulse(tm, plan.layin_bars, range(0, plan.bridge_bars), [(0, roots[0]), (plan.ride["bars"], roots[1])], n)
        a_lo = band_rms_db(a_before, 30.0, 250.0)
        b_lo = band_rms_db(bass[int(plan.t_bar0 * SR):int(plan.t_land * SR)], 30.0, 250.0)
        gb_ = 10 ** ((a_lo + BASS_RE_A_DB - b_lo) / 20)
        parts["bass"] = np.stack([bass, bass], axis=1) * gb_
        rep["bass_pulse"] = dict(roots=[pulse_freq(roots[0]), pulse_freq(roots[1])], pitch_classes=list(roots),
                                 steps=BASS_STEPS, notes=len(notes), level_re_a_db=BASS_RE_A_DB,
                                 switch_bar=plan.ride["bars"], how="sine + 2nd + 3rd harmonic, mono")
        # ---- the bed's balance: kick, the beat's top, the bass pulse and the pad fitted to A's band-group shape before
        # the transition, over the hold (all four play there, nothing of A or B under them). v2's first pass levelled
        # them as v1 balanced them: the kick and the pulse came out 12 dB over A's own bass, the mids 13 dB under A's
        t_ride_end = float(tm.time_of(plan.ride_start_beat + plan.ride_beats))
        j0, j1 = int(t_ride_end * SR), int(max(plan.t_b_in, t_ride_end + 2.0) * SR)
        def solo(v):
            return beat_track({k: (x if k == v else np.zeros(n)) for k, x in voices.items()})[j0:j1]

        layers = dict(kick=solo("kick"), snare=solo("snare"), hat=solo("hat"), bass=parts["bass"][j0:j1])
        pad_bands = band_split(parts["pad"]) if "pad" in parts else {}
        layers.update({f"pad_{g}": x[j0:j1] for g, x in pad_bands.items()})
        before = lufs(sum(layers.values()))
        rng = {k: (PAD_EQ_DB if k.startswith("pad_") else BALANCE_RANGE_DB) for k in layers}
        gains_db, bal = balance_to(group_profile(a_before), layers, rng)
        after = lufs(sum(x * 10 ** (gains_db[k] / 20) for k, x in layers.items()))
        keepl = before - after if np.isfinite(before) and np.isfinite(after) else 0.0   # the bed's loudness is kept:
        gains_db = {k: v + keepl for k, v in gains_db.items()}                         # only its shape moves
        # under A (the lay-in and A's loop on the ride) the beat keeps the kit's own balance: it stands in for A's drums;
        # the bed's balance comes in with B's pad (a first try brought it in over the ride's first bar: under A's loop
        # the kick and the pulse went 9 dB down and the lows emptied, SP2)
        ramp = fade_gain(n, t_pad0 if "pad" in parts else plan.t_bar0, t_ride_end)
        voices = {k: x * (1 + (10 ** (gains_db[k] / 20) - 1) * ramp) for k, x in voices.items()}
        parts["beat"] = beat_track(voices)
        parts["bass"] = parts["bass"] * (1 + (10 ** (gains_db["bass"] / 20) - 1) * ramp)[:, None]
        if pad_bands:
            parts["pad"] = sum(x * 10 ** (gains_db[f"pad_{g}"] / 20) for g, x in pad_bands.items())
        rep["balance"] = dict(bal, applied_db={k: round(v, 2) for k, v in gains_db.items()},
                              span_s=(round(j0 / SR, 3), round(j1 / SR, 3)), to="A's band groups, 8 s before")
        # ---- level the bridge's own layers bar by bar to A's short-term loudness before the transition
        from .ears.spectrum import _loudness_track
        a_pre = a_pre_l
        # everything but B is levelled together from the take-over: under A's loop, A without its drums + the beat in for
        # its drums + the pulse in for its lows is A's own spectrum, so it is scaled as one (levelling the bed against a
        # fixed A loop either emptied the lows or, giving A room, the mids: SP1/SP2 on pairs 1 and 2). The curve is held
        # at 0 dB on the take-over, so A before the transition is untouched
        own_keys = tuple(k for k in ("a", "a_ride", "beat", "a_fx", "bass", "pad") if k in parts)
        fixed_keys = ("b",)
        u_end = (plan.layin_bars + plan.bridge_bars) * BPB
        t_first = x0 if x0 is not None else plan.bar_time(-2)
        # nodes up to the 1 (windows clipped there: one reaching into B's full bar after the 1 cut the bed by 11 dB in the
        # beat before it), and none inside B's sung pickup: B rises its 2 dB there and the bed holds its level through it
        # (nodes on the pickup cut the bed 9 dB and dragged the 3 s windows before it 1.5 LU low, pair 1)
        t_last = min(plan.t_land, t_up) - 0.05
        nodes_t = [t_first] + [t for t in (float(tm.time_of(u)) for u in np.arange(0, u_end + 1e-9, LEVEL_STEP_BEATS))
                               if t_first + 0.25 <= t < t_last] + [t_last]
        # the target: A's level, gliding over B's intro toward B's own level after the 1 (held within TARGET_GLIDE_LU of
        # A's, so with the scratch room SP3's +-1 LU holds); a bed at A's level into a quieter B made the 3 s before the 1
        # louder than after it
        b_post = float(np.median(_loudness_track(b, SR, np.arange(plan.t_land + 1.5, plan.t_land + 4 * bar_b - 1.5, 0.1), 3.0)))
        b_end = float(np.clip(b_post, a_pre - TARGET_GLIDE_LU, a_pre + TARGET_GLIDE_LU))
        mids = np.asarray(nodes_t)
        target = (a_pre + (b_end - a_pre) * np.clip((mids - plan.t_b_in) / (plan.t_land - plan.t_b_in), 0, 1)
                  - SCRATCH_ROOM_LU)
        j0a, j1a = int((plan.t_bar0 - 120.0 / plan.a_bpm) * SR), int(plan.t_bar0 * SR)
        a_last_before = band_rms_db(parts["a"][j0a:j1a], 300.0, 20000.0)
        rows_lv, lift_rep = level_and_lift(parts, voices, fixed_keys, own_keys, nodes_t, target, a_pre - DIP_LIFT_LU,
                                           plan.t_bar0, plan.t_land)
        rep["dip_lift"] = lift_rep
        rep["a_level_db_last_beats"] = round(band_rms_db(parts["a"][j0a:j1a], 300.0, 20000.0) - a_last_before, 2)
        rep["level"] = dict(a_before_lufs=round(a_pre, 2), b_after_lufs=round(b_post, 2),
                            target_lufs=(round(float(target[0]), 2), round(float(target[-1]), 2)), scratch_room_lu=SCRATCH_ROOM_LU,
                            bars=rows_lv, own_layers=list(own_keys), fixed_layers=[k for k in fixed_keys if k in parts])
    # ---- scratches
    layer = None
    if scratch_fn is not None and b_kick is not None:
        bars = {k: "offbeat" for k in range(0, plan.bridge_bars - plan.blend_bars)}
        bars.update({k: "drop" for k in range(plan.bridge_bars - DROP_BARS, plan.bridge_bars)})
        kick_steps = sorted(set(kit_a.pattern.get("kick", [])) | set(kit_b.pattern.get("kick", [])))
        stop = None if b_vocal_s is None else b_vocal_s - plan.b_offset
        req = ScratchRequest(np.asarray(b_kick, np.float64), tm, plan, bars, kick_steps, plan.t_land, n, stop)
        layer = scratch_fn(req)
        music = sum(parts.values())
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
        if v2:
            # re-levelled with the scratch present: the bed makes room for it, the whole sits at A's level
            rows2, _ = level_and_lift(parts, voices, fixed_keys + ("scratch", "scratch_wet"), own_keys, nodes_t,
                                      target + SCRATCH_ROOM_LU, a_pre - DIP_LIFT_LU, plan.t_bar0, plan.t_land)
            rep["level"]["with_scratch"] = dict(target_lufs=round(float(target[0] + SCRATCH_ROOM_LU), 2), bars=rows2)
    from .scratch_transitions import master
    audio, mg = master(list(parts.values()), CEILING_DBTP)
    rep.update(master_gain_db=round(mg, 2), gains_db=dict(A=round(20 * np.log10(ga), 2), B=round(20 * np.log10(gbb), 2),
                                                           beat={k: round(20 * np.log10(v), 2) for k, v in kg.items()}),
               kits=dict(A=kit_a.report, B=kit_b.report), patterns=dict(A=kit_a.pattern, B=kit_b.pattern),
               hits=len(hits), switches={k: [round(v[0], 2), round(v[1], 2)] for k, v in _voice_switch(plan).items()})
    return Bridge(audio, parts, plan, hits, layer, rep, voices, dict(a=ga, b=gbb, master=10 ** (mg / 20)))
