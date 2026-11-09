"""Master gain ride: the primary peak control of the finished mix (owner rule, 9 Nov 2026).

    "Is there anywhere part of the mix peaking above -3 dB? If there is, we don't compress the whole
    file or put a harsh limiter. We find where that part is ... or do a small drop in gain in that
    part, done professionally, gradual: go back maybe 10 seconds, drop the gain slowly until the peak,
    then bring it back up so it feels smooth."

How it works (all on a grid of ``HOP`` = 256 frames, 5.8 ms):

1. **Find.** Per hop, the 4x-oversampled true peak (``levels._chunk_tp``).  The reduction a hop needs is
   ``peak_dB - (ceiling - SAFETY_DB)``; needs under ``MIN_RIDE_DB`` are ignored.
2. **Shape.** Each needed reduction is a raised-cosine dip in dB (zero slope at both ends, so the gain is
   C1 within each dip): it starts ``RIDE_IN_S`` (10 s) before the peak, reaches exactly the
   needed dB ``HOLD_S`` before the peak, holds through it, and recovers over ``RIDE_OUT_S`` (10 s).
   The envelope is the *maximum* of all dips (events are taken largest first and skipped when an
   earlier dip already covers them), so overlapping rides merge into one with no extra depth: the
   gain is never lower than the deepest dip needs.  Where dips intersect the envelope is C0 only (a kink
   in slope, never a step); a maximum of shapes is as steep as the steepest shape, so the slope bound holds
   for the merged ride too.
3. **Where 10 s is wrong** (decided, not left to chance):
   * *Start or end of the file*: the ramp is cut to the audio that exists.
   * *Quiet lead-in or lead-out* (the 1 s RMS level over the ramp, median, is more than ``QUIET_DB``
     under the level at the peak: a breakdown or build into a drop, or the silence around the
     start/end): the ramp is ``QUIET_RIDE_S`` (2 s) on that side.  A 10 s dip through a breakdown
     would take the energy out of the build; the quiet part hides a short move.
   * *Transitions*: no special case.  The ride is a gain on the finished sum, so it moves both
     songs of an overlap together and the blend between them is unchanged.
4. **Apply** one smooth gain per frame (envelope interpolated in dB between hops), uniform on both
   channels.  No compression, no EQ, nothing between the dips.

The true-peak clamp (``mix.buffer.stream_master_limit``) runs afterwards as a last resort and is
expected to touch 0 frames; the report counts them.  The MP3 encoder's overshoot is handled the same
way, by local rides planned from the decoded MP3 (``plan_encoder_correction``).  Nothing ever scales
the whole file; a mix whose MP3 is still over the ceiling after that is flagged, not trimmed.

Bass-driven peaks: a low-shelf cut was measured and not adopted (docs/PROGRESS.md, 10 Nov 2026).
"""
from __future__ import annotations

import numpy as np
from scipy.ndimage import maximum_filter1d, uniform_filter1d

from .levels import BLOCK, CHUNK, _chunk_tp, _db

HOP = 8 * BLOCK            # envelope grid, frames (5.8 ms at 44.1 kHz); CHUNK is a multiple of it
RIDE_IN_S = 10.0           # ramp down before the peak
RIDE_OUT_S = 10.0          # ramp back up after it
HOLD_S = 0.05              # full reduction held this long either side of the peak hop
QUIET_RIDE_S = 2.0         # ramp on a side whose level is far under the peak's
QUIET_DB = 12.0
LEVEL_WIN_S = 1.0          # window of the level used by the quiet rule
MIN_RIDE_DB = 0.05         # smaller needs are ignored (inaudible, and not worth a ride)
SAFETY_DB = 0.15           # under the ceiling: clears the clamp's 0.1 dB (it stays idle) and a re-encode's ~0.1 dB
REPORT_MAX_RIDES = 200


def _per_hop(per_frame: np.ndarray, reduce) -> np.ndarray:
    """``reduce`` (np.max or np.mean) of a per-frame series over consecutive hops (the last one zero-padded)."""
    pad = np.zeros(-(-len(per_frame) // HOP) * HOP, np.float32)
    pad[:len(per_frame)] = per_frame
    return reduce(pad.reshape(-1, HOP), axis=1)


def measure(out: np.ndarray, buf=None) -> tuple[np.ndarray, np.ndarray]:
    """Per hop: true peak (linear) and mean square, chunked (``buf.drop()`` releases mapped pages)."""
    nh = -(-len(out) // HOP)
    peaks, ms = np.zeros(nh, np.float32), np.zeros(nh, np.float32)
    for i, a in enumerate(range(0, len(out), CHUNK)):
        b = min(len(out), a + CHUNK)
        tp = _per_hop(_chunk_tp(out, a, b), np.max)
        sq = _per_hop(np.square(np.asarray(out[a:b], np.float32)).mean(axis=1), np.mean)
        peaks[a // HOP:a // HOP + len(tp)] = tp
        ms[a // HOP:a // HOP + len(sq)] = sq
        if buf is not None and i % 16 == 15:
            buf.drop()
    return peaks, ms


def _dip(offsets: np.ndarray, hold: int, n_in: int, n_out: int) -> np.ndarray:
    """Raised-cosine shape (0..1) at signed hop offsets from the peak hop (negative = before it)."""
    shape = np.zeros(len(offsets))
    past_hold = np.abs(offsets) - hold
    shape[past_hold <= 0] = 1.0
    for side, n in ((offsets < 0, n_in), (offsets > 0, n_out)):
        ramp = side & (past_hold > 0) & (past_hold < n)
        shape[ramp] = 0.5 * (1.0 + np.cos(np.pi * past_hold[ramp] / n))
    return shape


def plan_envelope(peaks: np.ndarray, ms: np.ndarray, rate: int, ride_target_db: float) -> np.ndarray:
    """Reduction in dB (>= 0) per hop that keeps every hop's true peak at or under ``ride_target_db``."""
    env = np.zeros(len(peaks))
    need = np.maximum(0.0, 20.0 * np.log10(np.maximum(peaks, 1e-9)) - ride_target_db)
    need = maximum_filter1d(need, size=3, mode="nearest")      # the envelope is sampled at hop centres
    need[need < MIN_RIDE_DB] = 0.0
    events = np.nonzero(need)[0]
    if not len(events):
        return env
    to_hops = rate / HOP
    hold, full_in, full_out, quiet, win = (max(1, int(round(s * to_hops))) for s in
                                           (HOLD_S, RIDE_IN_S, RIDE_OUT_S, QUIET_RIDE_S, LEVEL_WIN_S))
    level = 10.0 * np.log10(np.maximum(uniform_filter1d(ms.astype(np.float64), win, mode="nearest"), 1e-12))
    around = maximum_filter1d(level, size=2 * win + 1, mode="nearest")      # loudest level near each hop

    def ramp(h: int, room: int, full: int, before: bool) -> int:
        n = max(1, min(full, room))
        side = level[max(0, h - n):h + 1] if before else level[h:h + n + 1]
        return quiet if n > quiet and np.median(side) < around[h] - QUIET_DB else n

    for h in events[np.argsort(-need[events], kind="stable")]:
        if env[h] >= need[h] - 1e-9:
            continue                                               # an earlier, deeper dip already covers it
        n_in = ramp(h, h - hold, full_in, before=True)
        n_out = ramp(h, len(env) - 1 - h - hold, full_out, before=False)
        a, b = max(0, h - hold - n_in), min(len(env), h + hold + n_out + 1)
        env[a:b] = np.maximum(env[a:b], need[h] * _dip(np.arange(a, b) - h, hold, n_in, n_out))
    return env


def rides_from_envelope(env: np.ndarray, rate: int, floor_db: float = 0.02) -> list[dict]:
    """The merged rides: contiguous stretches where the envelope is above ``floor_db``."""
    on = env > floor_db
    edges = np.diff(np.concatenate([[0], on.astype(np.int8), [0]]))
    rows = []
    for a, b in zip(np.nonzero(edges == 1)[0], np.nonzero(edges == -1)[0]):
        k = a + int(np.argmax(env[a:b]))
        rows.append({"start_s": round(a * HOP / rate, 2), "deepest_at_s": round((k + 0.5) * HOP / rate, 2),
                     "end_s": round(b * HOP / rate, 2), "reduction_db": round(float(env[k]), 2)})
    return rows


def apply_envelope(out: np.ndarray, env: np.ndarray, buf=None) -> None:
    """Multiply ``out`` in place by the envelope (dB, linear between hop centres), uniform on both channels."""
    n, nh = len(out), len(env)
    for i, a in enumerate(range(0, n, CHUNK)):
        b = min(n, a + CHUNK)
        if env[max(0, a // HOP - 1):min(nh, b // HOP + 2)].max(initial=0.0) <= 0.0:
            continue
        x = (np.arange(a, b) + 0.5) / HOP - 0.5
        g = np.power(10.0, -np.interp(x, np.arange(nh), env) / 20.0).astype(np.float32)
        out[a:b] *= g[:, None]
        if buf is not None and i % 16 == 15:
            buf.drop()


def ride_row(env: np.ndarray, rate: int) -> dict:
    """Report fields of a ride envelope."""
    rides = rides_from_envelope(env, rate)
    deepest = float(env.max(initial=0.0))
    return {"max_gain_reduction_db": round(deepest, 2),
            "max_reduction_at_s": round((int(np.argmax(env)) + 0.5) * HOP / rate, 2) if deepest > 0 else None,
            "fraction_riding": round(float(np.mean(env > MIN_RIDE_DB)), 5) if len(env) else 0.0,
            "reduction_db_seconds": round(float(env.sum() * HOP / rate), 1),
            "n_rides": len(rides), "rides": rides[:REPORT_MAX_RIDES]}


def plan_ride(out: np.ndarray, rate: int, ceiling_dbtp: float, buf=None) -> tuple[np.ndarray, dict]:
    """The master gain ride for ``out`` (not applied): its envelope (dB per hop) and the report row.

    Planned before the join lift guard so the guard can judge each join as it will be delivered
    (``gain_at``); ``apply_envelope`` then applies this same envelope."""
    peaks, ms = measure(out, buf)
    target = ceiling_dbtp - SAFETY_DB
    env = plan_envelope(peaks, ms, rate, target)
    in_db = _db(float(peaks.max(initial=0.0)))
    return env, {"ceiling_dbtp": ceiling_dbtp, "ride_target_dbtp": round(target, 2),
                 "input_true_peak_dbtp": round(in_db, 2),
                 "needed_db_over_ceiling": round(max(0.0, in_db - ceiling_dbtp), 2),
                 **ride_row(env, rate), "ramp_in_s": RIDE_IN_S, "ramp_out_s": RIDE_OUT_S, "shape": "raised cosine in dB"}


def gain_at(env: np.ndarray, frame: int) -> float:
    """Linear gain the ride puts on ``frame``."""
    return float(10.0 ** (-np.interp((frame + 0.5) / HOP - 0.5, np.arange(len(env)), env) / 20.0))


def plan_encoder_correction(decoded: np.ndarray, rate: int, ceiling_dbtp: float,
                            deeper_db: float = 0.0) -> tuple[np.ndarray, float]:
    """Ride envelope that takes the *decoded MP3's* true peaks under the ceiling, and that peak (dBTP).

    The encoder overshoots the WAV it was given, by a different amount at every peak (measured: 0 to 0.5 dB
    on a 15 min mix).  A fixed margin would shade every song's peak to cover the worst case; this ride
    exists only where the decoded file really is over.  ``deeper_db`` rides the spots further down (the last try)."""
    peaks, ms = measure(decoded)
    env = plan_envelope(peaks, ms, rate, ceiling_dbtp - SAFETY_DB - deeper_db)
    return env, _db(float(peaks.max(initial=0.0)))
