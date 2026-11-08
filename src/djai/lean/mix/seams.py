"""Loudness at the seam: post-handover and tempo-cut fader rides (gain only)."""
from __future__ import annotations

import numpy as np

from ..limiter import gain_curve
from ..loudness import _lufs, short_term_lufs
from .deck import Deck, bar_beats, bar_scale, cue_bar, first_section_bars
from .state import DeckPass, RenderState

ENV_WINDOW_S = 0.05       # deck_envelopes.npz: one RMS value per this
INTRO_LIMIT_MAX_DB = 4.0  # ... beyond that peak cap, the boosted intro's peaks are limited (<= this)
SEAM_RIDE_MIN_LU = 1.0    # handover loudness step (incoming first bars vs outgoing solo) left alone
SEAM_RIDE_MAX_DB = 4.0    # post-handover fader ride cap, up
SEAM_RIDE_CUT_MAX_DB = 8.0  # ... and down: a song leaving through its quiet bars meets a chorus 7 LU over them
SEAM_OUT_S = 9.5          # the step is judged as the ear compares: median 3 s loudness of the outgoing
SEAM_IN_S = 11.5          # song's last solo seconds, and of the incoming song's first seconds
SEAM_RIDE_PEAK_DBFS = -3.3  # ... and the ridden deck's peaks stay under this (pre-master, -3 dBTP
SEAM_RIDE_MAX_GR_DB = 3.0   # with 0.3 dB inter-sample margin): a lift runs through the transparent
                            # per-song limiter (limiter.py), never more than this reduction
SEAM_RIDE_LEAVE_LU = 0.7    # a ride stops this short of level: part of the step is the song arriving
SEAM_RIDE_HOLD_S = SEAM_IN_S / 2 + 1.5  # held through the median 3 s window of the first SEAM_IN_S, no longer
SEAM_RIDE_BACK_BARS = 1     # ... then back on the channel trim on the first bar line this far on (a chorus must lift)
SEAM_RIDE_DEEP_LU = 3.0     # a step over this is ridden differently (owner's notes of 5 Nov 2026, 39 -> 31 and 34 -> 36):
                            # the fader is down 2 bars before the handover and starts back at it, no hold after it
SEAM_RIDE_DEEP_BARS = (6, 2)  # ... moving between these many bars before the handover: bars 1-2 keep the song arriving
SEAM_RIDE_BACK_DB_PER_BAR = 0.5   # ... and returns at this rate: hold then back within a bar measured +5 LU in 4 bars
SEAM_RIDE_DEEP_LEAVE_LU = 1.0     # ... stopping this short of level: the next song should land, not sneak in
SEAM_RIDE_LAST_BAR_DB = 3.0       # ... and its bed comes up this much over the last bar, while the outgoing song fades
SEAM_RIDE_SNAP_S = 0.02           # back on the fader across the handover in this long: no click
LANDING_RISE_LU = 3.0     # a song landing out of a big-gap fall starts at most this far over the 3 s before it (critic's "good" rise) ...
LANDING_MAX_DB = 5.0      # ... by a fader this far down at most, coming back at SEAM_RIDE_BACK_DB_PER_BAR
WIDTH_JUMP_MAX_DB = 5.0     # side level of the incoming song over the outgoing one left alone ...
WIDTH_RIDE_MAX_DB = 8.0     # ... a larger jump is narrowed at most this much at the handover, back at the same rate


def _seam_lufs(x: np.ndarray, rate: int) -> float | None:
    """Median short-term loudness (R128 3 s, ungated): what one level sounds like. An integrated
    figure hides a song falling 6 LU in its last bars (39's: -17.3 LUFS, played at -20.2)."""
    if len(x) < int(3.5 * rate):
        return _lufs(x, rate)
    v = short_term_lufs(x, rate)[1]
    v = v[np.isfinite(v) & (v > -70)]
    return float(np.median(v)) if len(v) else None


def _seam_shape(n: int, a: int, h: int, m: int, e: int, G: float) -> np.ndarray:
    """Fader curve: 1 -> G over [a, h) (cosine), G until m, back to 1 by e at a steady dB rate."""
    g = np.ones(n, np.float32)
    g[a:h] = 1 + (G - 1) * (0.5 - 0.5 * np.cos(np.linspace(0, np.pi, max(1, h - a))))
    g[h:m] = G
    g[m:e] = G ** np.linspace(1.0, 0.0, max(1, e - m))
    return g


def seam_ride(out_ref: np.ndarray, y: np.ndarray, local: np.ndarray, overlap: int, d: "Deck",
              rate: int) -> tuple[np.ndarray | None, dict]:
    """Engineer's post-handover fader ride for an incoming deck (gain only).

    Measures the loudness (``_seam_lufs``) of the outgoing song's last ``SEAM_OUT_S`` before
    the overlap (``out_ref``, the mix as summed so far: what the critic and the floor
    compare) against the incoming deck's first ``SEAM_IN_S`` after the handover. A step over
    ``SEAM_RIDE_MIN_LU`` is ridden to within ``SEAM_RIDE_LEAVE_LU`` (capped at
    ``SEAM_RIDE_CUT_MAX_DB`` down and ``SEAM_RIDE_MAX_DB`` up; a lift keeps the deck's peaks under
    ``SEAM_RIDE_PEAK_DBFS`` through the transparent per-song limiter, at most
    ``SEAM_RIDE_MAX_GR_DB`` of reduction): the fader moves over the 2 bars before the handover,
    holds only as long as the ear compares levels (``SEAM_RIDE_HOLD_S``) and returns to the channel
    trim on the first bar line ``SEAM_RIDE_BACK_BARS`` on, or on the first section's end when half a
    bar or more away, so the song's own dynamics are back within its first phrases. Returns
    (gain curve over the deck span or None, report row). A step over ``SEAM_RIDE_DEEP_LU`` is ridden out in
    full, down before the outgoing song leaves (``SEAM_RIDE_DEEP_BARS``), and returns from the handover at
    ``SEAM_RIDE_BACK_DB_PER_BAR``, the bed rising ``SEAM_RIDE_LAST_BAR_DB`` over the last bar as the outgoing song fades:
    pulling the last 2 bars down sagged the mix just as the outgoing song left,
    and the quick return read as the volume jumping up after the transition (owner's notes, 5 Nov 2026)."""
    # ponytail: the whole step is ridden on the incoming deck, so a big one takes 12-16 bars to come back.
    # Lifting a quiet outgoing tail instead needs a limiter: its hits already reach the peak ceiling.
    h = int(local[overlap])
    nb = len(local) - 1
    l_out = _seam_lufs(out_ref[-int(SEAM_OUT_S * rate):], rate)
    l_in = _seam_lufs(y[h:h + int(SEAM_IN_S * rate)], rate)
    row = {"outgoing_lufs": None if l_out is None else round(l_out, 2),
           "incoming_lufs": None if l_in is None else round(l_in, 2), "gain_db": 0.0, "applied": False}
    if (d.info.get("overrides") or {}).get("seam_ride") is False:
        row["disabled"] = True
        return None, row
    if l_out is None or l_in is None:
        return None, row
    step = l_in - l_out
    row["step_lu"] = round(step, 2)
    if abs(step) <= SEAM_RIDE_MIN_LU:
        return None, row
    deep = abs(step) > SEAM_RIDE_DEEP_LU
    leave = SEAM_RIDE_DEEP_LEAVE_LU if deep else SEAM_RIDE_LEAVE_LU
    gain_db = float(np.clip(np.sign(step) * leave - step, -SEAM_RIDE_CUT_MAX_DB, SEAM_RIDE_MAX_DB))
    sec = first_section_bars(d) * max(1, bar_scale(d, cue_bar(d)))
    m = min(h + int(SEAM_RIDE_HOLD_S * rate), int(local[nb]))
    hold = float(np.interp(m, local, np.arange(nb + 1))) - overlap
    back = int(np.ceil(hold + SEAM_RIDE_BACK_BARS))
    if hold + 0.5 <= sec < back:
        back = sec
    a, down = int(local[max(0, overlap - 2)]), h
    if deep:
        a, down = (int(local[max(0, overlap - k)]) for k in SEAM_RIDE_DEEP_BARS)
        m, hold = h, 0.0
        back = int(np.ceil(abs(gain_db) / SEAM_RIDE_BACK_DB_PER_BAR))
    e = int(local[min(nb, overlap + back)])
    lim = None
    if gain_db > 0:
        # songs already peak at -3 dBTP: a lift goes through the transparent per-song
        # limiter (as the channel trims do), backed off until it needs <= SEAM_RIDE_MAX_GR_DB
        ceil = 10 ** (SEAM_RIDE_PEAK_DBFS / 20)
        for _ in range(4):
            G = 10 ** (gain_db / 20)
            gs = _seam_shape(len(y), a, down, m, e, G)[a:e]
            lim = gain_curve(np.asarray(y[a:e]) * gs[:, None], ceil, rate)
            # the ride never makes a bar quieter than it was (peaks over the ceiling
            # before the handover come from the intro ride and stay the master's job)
            lim = np.maximum(lim, 1.0 / gs).astype(np.float32)
            gr = -20 * np.log10(max(float(lim[h - a:].min(initial=1.0)), 1e-9))
            if gr <= SEAM_RIDE_MAX_GR_DB + 0.05:
                break
            row["peak_capped"] = True
            gain_db = max(0.0, gain_db - (gr - SEAM_RIDE_MAX_GR_DB))
        else:
            gain_db, lim = 0.0, None
        row["limiter_gr_db"] = round(gr, 2) if lim is not None else None
    if abs(gain_db) < 0.05:
        return None, row
    g = _seam_shape(len(y), a, down, m, e, 10 ** (gain_db / 20))
    if deep and gain_db < 0 and overlap >= 1:
        b0, snap = int(local[overlap - 1]), int(SEAM_RIDE_SNAP_S * rate)
        lift = SEAM_RIDE_LAST_BAR_DB * np.minimum(np.linspace(0.0, 1.0, h - b0), np.linspace((h - b0) / max(1, snap), 0.0, h - b0))
        g[b0:h] *= (10 ** (lift / 20)).astype(np.float32)
    if lim is not None:
        g[a:e] *= lim
    row.update(applied=True, gain_db=round(gain_db, 2), ramp_in_bars=SEAM_RIDE_DEEP_BARS[0] - SEAM_RIDE_DEEP_BARS[1] if deep else int(overlap - max(0, overlap - 2)),
               hold_bars=round(hold, 2), back_at_bar_after_handover=back)
    return g, row


def _side_db(x: np.ndarray) -> float | None:
    """Level of the side channel, dB; None for a mono or silent signal."""
    if x.ndim < 2 or x.shape[1] < 2 or not len(x):
        return None
    p = float(np.mean(np.square(0.5 * (x[:, 0].astype(np.float64) - x[:, 1]))))
    return 10 * np.log10(p) if p > 1e-12 else None


def width_ride(out_ref: np.ndarray, y: np.ndarray, local: np.ndarray, overlap: int, rate: int) -> dict:
    """Narrow an incoming song much wider than the outgoing one, in place, then let it open up.

    40 (nearly mono) -> 35 (wide) measured no loudness step and +9.1 dB of side level, and the owner heard
    it as "track felt louder once the transition finished"; 36 -> 37 at +5.5 dB was fine. The side channel over
    ``WIDTH_JUMP_MAX_DB`` is taken out up to the handover and returns at ``SEAM_RIDE_BACK_DB_PER_BAR``; the mid
    takes up the power it lost, so the ride moves width and not the meter.

    ponytail: one bad and one fine join, judged on the side level alone; no model of perceived width."""
    h, nb = int(local[overlap]), len(local) - 1
    a, b = _side_db(out_ref), _side_db(y[h:h + int(SEAM_IN_S * rate)])
    row = {"outgoing_side_db": None if a is None else round(a, 2), "incoming_side_db": None if b is None else round(b, 2),
           "narrow_db": 0.0}
    if a is None or b is None or b - a <= WIDTH_JUMP_MAX_DB:
        return row
    cut = min(b - a - WIDTH_JUMP_MAX_DB, WIDTH_RIDE_MAX_DB)
    e = int(local[min(nb, overlap + int(np.ceil(cut / SEAM_RIDE_BACK_DB_PER_BAR)))])
    g = np.ones(len(y), np.float32)
    g[:h] = 10 ** (-cut / 20)
    g[h:e] = 10 ** (-cut / 20 * np.linspace(1.0, 0.0, max(1, e - h)))
    mid, side = 0.5 * (y[:, 0] + y[:, 1]), 0.5 * (y[:, 0] - y[:, 1])
    pm, ps = float(np.mean(mid[h:e] ** 2)), float(np.mean(side[h:e] ** 2))
    gm = np.sqrt((pm + ps) / (pm + ps * g.astype(np.float64) ** 2)).astype(np.float32)
    y[:, 0] = mid * gm + side * g
    y[:, 1] = mid * gm - side * g
    row["narrow_db"] = round(cut, 2)
    return row


def cut_intro_ride(out_ref: np.ndarray, y: np.ndarray, body: np.ndarray | None, hc: int, beat: int,
                   row: dict, rate: int) -> np.ndarray | None:
    """Fader over the intro phrase a tempo cut drops into, ``y[:hc]`` (gain only).

    Nothing overlaps at a cut, so the intro bed alone is what the floor hears after the
    outgoing song: ``seam_ride`` judges the body behind it, and a bed sits 4-5 LU under
    its song (33's: -20 LUFS against -14.5). Judged on the bed itself: a step over
    ``SEAM_RIDE_MIN_LU`` against the outgoing bars ``out_ref`` is ridden out, through the
    per-song limiter (at most ``INTRO_LIMIT_MAX_DB`` of reduction, as a blend's intro ride)
    and landing on the body's fader (``body``) over the intro's last beat. Returns the
    gain curve over the deck span (or ``body`` when the intro is left alone)."""
    l_out, l_in = _lufs(out_ref, rate), _lufs(y[:hc], rate)
    row.update(intro_lufs=None if l_in is None else round(l_in, 2), intro_gain_db=0.0)
    gain_db = 0.0
    if l_out is not None and l_in is not None and abs(l_in - l_out) > SEAM_RIDE_MIN_LU:
        peak_db = 20 * np.log10(max(float(np.abs(y[:hc]).max()), 1e-9))
        gain_db = float(np.clip(l_out - l_in, -SEAM_RIDE_MAX_DB, SEAM_RIDE_PEAK_DBFS + INTRO_LIMIT_MAX_DB - peak_db))
    if body is None and abs(gain_db) < 0.05:
        return None
    G = 10 ** (gain_db / 20)
    # the ride never makes a bar quieter than it was
    lim = np.maximum(gain_curve(np.asarray(y[:hc]) * G, 10 ** (SEAM_RIDE_PEAK_DBFS / 20), rate), min(1.0, 1.0 / G))
    g = np.ones(len(y), np.float32) if body is None else body
    g[:hc] = G * lim
    r = min(hc, beat)
    g[hc - r:hc] *= (10 ** (row["gain_db"] / 20) / G) ** np.linspace(0.0, 1.0, r, dtype=np.float32)
    row.update(intro_gain_db=round(gain_db, 2), intro_limiter_gr_db=round(-20 * np.log10(float(lim.min())), 2))
    return g


def landing_ride(before: np.ndarray, y: np.ndarray, local: np.ndarray, rate: int) -> tuple[np.ndarray | None, dict]:
    """Fader on a song landing out of a big-gap fall. ``seam_ride`` matches it to the outgoing song before its fall; what
    the ear compares a moment later is the fall itself (35 -> 33 rose 7.8 LU in 4 s with a 0.5 LU step). So it lands
    ``LANDING_RISE_LU`` over the fall's last 3 s and comes back slowly. Returns (gain curve or None, report row)."""
    n = int(3 * rate)
    l_a, l_b = _lufs(before[-n:], rate), _lufs(y[:n], rate)
    row = {"before_lufs": None if l_a is None else round(l_a, 2), "landing_lufs": None if l_b is None else round(l_b, 2), "gain_db": 0.0}
    if l_a is None or l_b is None or l_b - l_a <= LANDING_RISE_LU:
        return None, row
    cut = float(min(l_b - l_a - LANDING_RISE_LU, LANDING_MAX_DB))
    e = int(local[min(len(local) - 1, int(np.ceil(cut / SEAM_RIDE_BACK_DB_PER_BAR)))])
    g = np.ones(len(y), np.float32)
    g[:e] = 10 ** (-cut / 20 * np.linspace(1.0, 0.0, max(1, e)))
    row["gain_db"] = round(-cut, 2)
    return g, row


def apply_rides(st: RenderState, dk: DeckPass) -> None:
    """The fader over an entering deck (``seam_ride``, ``cut_intro_ride``), and the bridge in the bars before its drop."""
    i, d, g0, first, local, y, vv_full, env_full, env_low = dk.i, dk.d, dk.g0, dk.first, dk.local, dk.y, dk.vv_full, dk.env_full, dk.env_low
    cut_in, bridge_bars = dk.cut_in, dk.bridge_bars
    out, rate, units, decks, bridges, seam_rows, bridge_rows = (st.out, st.rate, st.units, st.decks, st.bridges,
                                                                st.seam_rows, st.bridge_rows)
    bounds = st.grid.bounds
    if not (dk.incoming or cut_in):
        return
    # post-handover fader ride (loudness step at the seam), gain only. Tempo cut:
    # judged on the 4 outgoing bars before its sweep, against the incoming song's
    # first 4 body bars and, separately, the intro phrase it drops into
    if cut_in:
        # the exit shape's first move: the level to match is the song before it
        sh = dk.shape_in
        first_move = max(sh.sweep_bars, sh.low_out_bars, sh.stems_out_bars[0] if sh.stems_out_bars else 0, 1)
        sw = first_move * units[i - 1]["out"] + bridge_bars
        gb, ga = int(bounds[max(0, g0 - sw)]), int(bounds[max(0, g0 - sw - 4)])
        j_cue = cue_bar(d) - first
    else:
        gb = int(bounds[g0])                     # overlap start (unshifted grid)
        ga = max(0, gb - int(SEAM_OUT_S * rate))
        j_cue = dk.ov_in
    gcurve, srow = seam_ride(out[ga:gb], y, local, j_cue, d, rate)
    if cut_in and j_cue > 0 and not srow.get("disabled"):     # 0: no intro, it lands on its line
        gcurve = cut_intro_ride(out[ga:gb], y, gcurve, int(local[j_cue]),
                                int(local[j_cue] - local[j_cue - 1]) // bar_beats(d, first + j_cue - 1, rate),
                                srow, rate)
    if not cut_in:
        srow["width"] = width_ride(out[ga:gb], y, local, j_cue, rate)
    if cut_in and dk.shape_in.stems_out_bars and j_cue == 0 and not srow.get("disabled"):
        land, srow["landing"] = landing_ride(out[max(0, dk.o0 - int(3 * rate)):dk.o0], y, local, rate)
        if land is not None:
            gcurve = land if gcurve is None else gcurve * land
    srow.update({"from": decks[i - 1].name, "to": d.name})
    seam_rows.append(srow)
    d.info["seam_ride"] = srow
    if gcurve is not None:
        y *= gcurve[:, None]
        vv_full *= gcurve
        w = int(ENV_WINDOW_S * rate)
        gdb = (20 * np.log10(gcurve[:len(env_full) * w:w] + 1e-12)).astype(np.float32)
        env_full[:len(gdb)] += gdb
        env_low[:len(gdb)] += gdb[:len(env_low)]
        del gcurve
    if bridge_bars:
        # the bridge sits in the bars before this drop, leveled to what it hands over
        # from (the outgoing song's last full bars) and to (this intro)
        from ..bridge import level_bridge      # deferred: bridge imports mix.deck, so importing it at module level is a cycle
        pcm, lvl = level_bridge(bridges[i - 1].pcm, out[ga:gb], y[:local[cue_bar(d) - first]], rate, bridges[i - 1])
        a0 = int(bounds[g0 - bridge_bars])
        out[a0:a0 + len(pcm)] += pcm
        bridge_rows[-1]["level"] = lvl
