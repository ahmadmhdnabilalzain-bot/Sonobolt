"""One deck through the mixer: bass knob, band split and the master ride over a handover (DJAI-055, 068)."""
from __future__ import annotations

import numpy as np
from scipy.ndimage import minimum_filter1d, uniform_filter1d
from scipy.signal import butter, sosfiltfilt

from ..fx import smoothstep
from ..limiter import gain_curve
from .buffer import STREAM_CHUNK
from .deck import Shape, bar_beats, cue_bar
from .seams import ENV_WINDOW_S, INTRO_LIMIT_MAX_DB
from .state import DeckPass, RenderState

CROSSOVER_HZ = 150.0
CUT_FADE_IN_S = 0.003     # tempo cut: incoming de-click
BASS_KNOB_MIN_DB = -12.0  # incoming bass knob at minimum during overlap bars 1-4 (DJAI-055)
INTRO_TARGET_DB = -5.0    # incoming intro as played (bars 1-4: bass knob down) vs the outgoing song
INTRO_BOOST_MAX_DB = 15.0 # intro fader boost cap (highs only), also capped by the outgoing peaks
RIDE_ALLOW_DB = 1.0     # an overlap may sit at most this much above the solo song
RIDE_PEAK_HEADROOM_DB = 2.0   # leave at most this much for the brickwall in overlaps
WEAK_BAR_DB = 3.0         # an intro bed's bar this far under its median bar is lifted back to there ...
WEAK_BAR_MAX_DB = 6.0     # ... by at most this
BASS_LATE_DB = -30.0      # incoming bass knob while it waits for the handover (``Shape.bass_late``)
BIG_GAP_LAST_BAR_DB = -6.0    # big gap: what falls, at the start of the last bar ...
BIG_GAP_FALL_DB = -18.0   # ... and at the handover (study: lowest melody bar -24 dB over 8 % gaps; -14 and -24 here jumped 12 LU)


def _active(v: np.ndarray, rate: int, floor_db: float = -40.0) -> float:
    if len(v) == 0:
        return 0.0
    win = int(0.05 * rate)
    m = v.mean(axis=1) if v.ndim == 2 else v
    n = len(m) // win
    if n == 0:
        return 0.0
    db = 10 * np.log10(np.mean(m[:n * win].reshape(n, win) ** 2, axis=1) + 1e-12)
    return float(np.mean(db > floor_db))


def _deck_mix(m, v, low_gain, rel, ride, vrel, trim, rate: int, mid_cut=None, ride_lo=None):
    """One deck's output (float32) from its warped mix/vocals and gain curves, in
    chunks: (y, 50 ms low-band dB, 50 ms full-band dB, mono vocal).

    Per chunk (+0.5 s context each side, so the zero-phase filters match the
    whole-array result): instruments and vocals are split at ``CROSSOVER_HZ``; the
    bass knob (``low_gain``), outgoing release (``rel``/``vrel``) and intro fader
    (``ride``; ``ride_lo`` on the instrument bass, default ``ride``) are applied; ``mid_cut`` = (a, e, depth) subtracts a 300 Hz-3 kHz
    band of the instruments over [a, e) (key rule)."""
    L = len(m)
    w = int(ENV_WINDOW_S * rate)
    C = max(w, (STREAM_CHUNK // w) * w)
    P = int(0.5 * rate)
    sos_lo = butter(4, CROSSOVER_HZ, btype="low", fs=rate, output="sos")
    sos_mid = butter(2, [300.0, 3000.0], "bandpass", fs=rate, output="sos") if mid_cut else None
    y = np.empty((L, 2), np.float32)
    vv = np.empty(L, np.float32)
    low_db, full_db = [], []
    for a in range(0, L, C):
        b = min(L, a + C)
        a0, b0 = max(0, a - P), min(L, b + P)
        s = slice(a - a0, b - a0)
        vc = np.asarray(v[a0:b0], np.float64)
        inst = np.asarray(m[a0:b0], np.float64) - vc
        lo_i = sosfiltfilt(sos_lo, inst, axis=0)
        hi_i = inst - lo_i
        if mid_cut is not None:
            am, em, depth = mid_cut
            c0, c1 = max(a, am), min(b, em)
            if c1 > c0:
                mid = sosfiltfilt(sos_mid, hi_i, axis=0)
                hi_i[c0 - a0:c1 - a0] -= mid[c0 - a0:c1 - a0] * depth[c0 - am:c1 - am, None]
        lo_v = sosfiltfilt(sos_lo, vc, axis=0)
        hi_v = vc - lo_v
        g_lo = (low_gain[a:b] * rel[a:b] * (ride if ride_lo is None else ride_lo)[a:b])[:, None]
        g_hi = (rel[a:b] * ride[a:b])[:, None]
        g_v = vrel[a:b, None]
        lo_c = (lo_i[s] * g_lo + lo_v[s] * (low_gain[a:b, None] * g_v)) * trim
        yc = (lo_i[s] * g_lo + hi_i[s] * g_hi + (lo_v[s] * low_gain[a:b, None] + hi_v[s]) * g_v) * trim
        y[a:b] = yc
        vv[a:b] = ((vc[s] * g_v).mean(axis=1) * trim)
        k = (b - a) // w
        if k:
            low_db.append(10 * np.log10(np.mean(lo_c[:k * w].reshape(k, w, 2) ** 2, axis=(1, 2)) + 1e-12))
            full_db.append(10 * np.log10(np.mean(yc[:k * w].reshape(k, w, 2) ** 2, axis=(1, 2)) + 1e-12))
    cat = (lambda x: np.concatenate(x).astype(np.float32) if x else np.zeros(0, np.float32))
    return y, cat(low_db), cat(full_db), vv


def split_bands(pcm: np.ndarray, rate: int) -> tuple[np.ndarray, np.ndarray]:
    sos = butter(4, CROSSOVER_HZ, btype="low", fs=rate, output="sos")
    low = sosfiltfilt(sos, pcm.astype(np.float64), axis=0)
    return low.astype(np.float32), (pcm - low).astype(np.float32)


def _weak_bars(m: np.ndarray, bars, rate: int) -> np.ndarray:
    """Fader that lifts the bars of an intro bed more than ``WEAK_BAR_DB`` under its median bar back to there (at most
    ``WEAK_BAR_MAX_DB``), moving over a tenth of a second. A donor phrase whose last bar is weak (36's: 6 dB under its
    first) leaves a hole in the mix exactly as the outgoing song fades. Gain over the whole deck span, 1 past the bars."""
    g = np.ones(len(m), np.float32)
    bars = [int(b) for b in bars]
    lv = np.array([10 * np.log10(np.mean(np.square(m[a:b], dtype=np.float64)) + 1e-12) for a, b in zip(bars, bars[1:])])
    if len(lv) < 2:
        return g
    want = np.clip(float(np.median(lv)) - WEAK_BAR_DB - lv, 0.0, WEAK_BAR_MAX_DB)
    if not want.any():
        return g
    for (a, b), d in zip(zip(bars, bars[1:]), want):
        g[a:b] = 10 ** (d / 20)
    k = int(0.1 * rate)
    return np.convolve(np.pad(g, k, mode="edge"), np.ones(k) / k, "same")[k:-k].astype(np.float32)


def overlap_ride(out: np.ndarray, a: int, b: int, ref_a: int, rate: int,
                 ceiling_dbtp: float = -3.0) -> dict:
    """Constant-energy master fader ride over one handover (DJAI-068 "play smart").

    Two songs at -3 dBTP sum louder than either; a DJ rides the faders so the
    room level stays put. Short-term RMS (400 ms) of the summed overlap is held
    to the outgoing song's solo level (the 2 bars before the overlap) + 1 dB with a
    slow (1/4 s smoothed) gain, so the true-peak limiter only catches transients.
    Applied in place; returns what it did.
    """
    if b <= a or a - ref_a < rate // 2:
        return {"applied": False}
    ref = float(np.sqrt(np.mean(np.square(out[ref_a:a], dtype=np.float64)) + 1e-12))
    win, hop = int(0.4 * rate), int(0.1 * rate)
    seg = out[a:b]
    starts = np.arange(0, max(1, len(seg) - win + 1), hop)
    rms = np.array([np.sqrt(np.mean(np.square(seg[k:k + win], dtype=np.float64)) + 1e-12)
                    for k in starts])
    allow = ref * 10 ** (RIDE_ALLOW_DB / 20)
    g = np.minimum(1.0, allow / rms)
    # two beat-matched kicks sum: keep the overlap's peaks within a couple of dB
    # of the ceiling so the brickwall only shaves, never squashes
    pk = np.array([float(np.abs(seg[k:k + win]).max(initial=0.0)) for k in starts])
    pk_allow = 10 ** ((ceiling_dbtp + RIDE_PEAK_HEADROOM_DB) / 20)
    g = np.minimum(g, np.minimum(1.0, pk_allow / np.maximum(pk, 1e-9)))
    g = minimum_filter1d(g, size=5, mode="nearest")
    g = uniform_filter1d(g, size=5, mode="nearest")
    g[0] = g[-1] = 1.0                            # start and end of the window at unity
    centres = starts + win // 2
    gf = np.interp(np.arange(len(seg)), np.concatenate(([0], centres, [len(seg) - 1])),
                   np.concatenate(([1.0], g, [1.0]))).astype(np.float32)
    seg *= gf[:, None]
    return {"applied": True, "start_s": round(a / rate, 2), "end_s": round(b / rate, 2),
            "max_cut_db": round(float(-20 * np.log10(gf.min())), 2)}


def _intro_fader(st: RenderState, dk: DeckPass, idx: np.ndarray) -> None:
    """An incoming deck's fader and bass knob over the overlap (DJAI-055)."""
    d, first, length, local, o0, m, u_in = dk.d, dk.first, dk.length, dk.local, dk.o0, dk.m, dk.u_in
    overlap, rate, prev_tail = dk.ov_in, st.rate, st.prev_tail
    ride, ride_lo, low_gain = dk.ride, dk.ride_lo, dk.low_gain
    late, gradual = dk.shape_in.bass_late, dk.shape_in.bass_gradual
    bar4, bar6 = local[u_in["k4"]], local[u_in["k6"]]
    # DJAI-055: fader fully up from bar 1 (1-beat fade-in only to avoid a
    # click); bass knob at minimum (BASS_KNOB_MIN_DB) for bars 1-4, then turned
    # up to centre across bars 5-6, so from bar 7 all bass is this song's
    beat_in = max(1, local[1] // max(1, bar_beats(d, first, rate)))
    ride = np.ones(length, np.float32)
    # fader ride, judged on the intro as it actually plays in bars 1-4 (after
    # the key-rule cut, bass knob at its minimum, channel trim) against the
    # outgoing song as placed: the incoming highs are lifted to
    # ``INTRO_TARGET_DB`` under it (the bass stays on its knob), capped at
    # ``INTRO_BOOST_MAX_DB`` and at the outgoing song's peaks there (+2 dB); eased back
    # to unity across bar 8 so the song itself enters at its own level
    dov = d.info.get("overrides") or {}
    floor_db = float(dov.get("bass_min_db", BASS_LATE_DB if late else BASS_KNOB_MIN_DB))
    kmin = 10 ** (floor_db / 20)
    if gradual:      # the bass as it averages over the bars the fader is judged on (the first half of the crossfade)
        kmin = float(np.sqrt(0.5 - 1.0 / np.pi))
    trim_in = 10 ** (d.trim_db / 20)
    # stereo power, as the critic hears it (deck_envelopes): a mono fold-down
    # under-reads a wide outgoing chorus against a centred drums+bass intro bed
    # (key rule) by up to 3 dB -- the intros came out 8-9 dB under, not 5
    seg = np.asarray(m[:bar4], np.float64) * trim_in
    lo_s = sosfiltfilt(butter(4, CROSSOVER_HZ, btype="low", fs=rate, output="sos"), seg, axis=0) \
        if len(seg) > 64 else np.zeros_like(seg)
    hi_s = seg - lo_s
    ref = None
    if prev_tail is not None:
        pt0, pty = prev_tail
        a_o = o0 - pt0
        if a_o >= 0 and a_o + bar4 <= len(pty):
            ref = np.asarray(pty[a_o:a_o + bar4], np.float64)
    boost_db, cap_db, diff0, ref_peak = 0.0, INTRO_BOOST_MAX_DB, None, None
    if ref is not None and len(hi_s) and np.mean(hi_s ** 2) > 1e-12:
        p_out = float(np.mean(ref ** 2))
        p_hi, p_lo = float(np.mean(hi_s ** 2)), float(np.mean((lo_s * kmin) ** 2))
        diff0 = 10 * np.log10((p_hi + p_lo + 1e-12) / (p_out + 1e-12))
        p_t = p_out * 10 ** ((INTRO_TARGET_DB + float(dov.get("ride_db", 0.0))) / 10)
        g2 = (p_t - p_lo) / p_hi
        boost_db = 10 * np.log10(g2) if g2 > 1.0 else 0.0
        pk_hi = float(np.abs(hi_s).max())
        if pk_hi > 0:
            # peaks may reach the outgoing song's + the brickwall headroom the
            # overlap ride leaves (RIDE_PEAK_HEADROOM_DB)
            cap_db = min(cap_db, 20 * np.log10(max(float(np.abs(ref).max()), 1e-9) / pk_hi)
                         + RIDE_PEAK_HEADROOM_DB)
        # past the peak cap the intro's transients go through the per-song
        # limiter (at most INTRO_LIMIT_MAX_DB of reduction) instead of the level
        # stopping short of the target
        boost_db = float(np.clip(boost_db, 0.0, max(0.0, cap_db + INTRO_LIMIT_MAX_DB)))
        ref_peak = float(np.abs(ref).max())
    boost = np.ones(length, np.float32) * np.float32(10 ** (boost_db / 20))
    # eased back across the outgoing song's last native bar (2 fast bars if slow)
    r0, r1 = local[overlap - u_in["out"]], local[overlap]
    boost[r0:r1] = np.linspace(boost[0], 1.0, r1 - r0)
    boost[r1:] = 1.0
    ride_lo = ride.copy()
    ride *= boost
    d.info["intro_fader_boost_db"] = round(boost_db, 2)
    d.info["intro_ride"] = {"as_played_vs_outgoing_db": None if diff0 is None else round(float(diff0), 2),
                            "target_db": INTRO_TARGET_DB, "boost_db": round(boost_db, 2),
                            "cap_db": round(float(cap_db), 2), "applies_to": "highs (> 150 Hz)",
                            "measure": "stereo power, bars 1-4"}
    intro_limit = None
    if ref_peak is not None and boost_db > cap_db + 0.05:
        intro_limit = (int(r1), ref_peak * 10 ** (RIDE_PEAK_HEADROOM_DB / 20))
    weak = _weak_bars(m, local[:overlap + 1], rate)
    ride *= weak
    ride_lo *= weak
    ride[:beat_in] *= np.linspace(0.0, 1.0, beat_in).astype(np.float32)
    ride_lo[:beat_in] *= np.linspace(0.0, 1.0, beat_in).astype(np.float32)
    # the knob: DJAI-055's bars 5-6, or (``bass_late``) up over the last half beat, full on the one
    hb = int(local[overlap]) - beat_in // 2
    x = np.clip((idx - hb) / max(1, beat_in // 2), 0, 1) if late else np.clip((idx - bar4) / max(1, bar6 - bar4), 0, 1)
    knob_db = floor_db * (1 - smoothstep(x))
    if gradual:      # up over the whole overlap, full on the one; equal power against ``_outgoing_release``
        low_gain *= np.sin(0.5 * np.pi * np.clip(idx / max(1, local[overlap]), 0, 1)).astype(np.float32)
    else:
        low_gain *= (10 ** (knob_db / 20)).astype(np.float32)
    dk.ride, dk.ride_lo, dk.intro_limit = ride, ride_lo, intro_limit


def _outgoing_release(st: RenderState, dk: DeckPass, idx: np.ndarray) -> None:
    """An outgoing deck's bass knob and fade over the overlap; its vocal out of the way of a pickup (DJAI-004)."""
    d, first, length, local, o0, n, v, u_out, i = dk.d, dk.first, dk.length, dk.local, dk.o0, dk.n, dk.v, dk.u_out, dk.i
    overlap = dk.ov_out
    low_gain, rel, vrel, shape = dk.low_gain, dk.rel, dk.vrel, dk.shape_out
    # DJAI-055: outgoing bass untouched for bars 1-4, knob turned down across
    # bars 5-6 (gone from bar 7)
    # bars 5-6 (snapped to the slower song's downbeats, ``_join_units``), on this
    # deck's own overlap bars
    s0 = n - overlap
    a, b = local[s0 + u_out["k4"]], local[s0 + u_out["k6"]]
    if shape.low_out_bars:          # gone this many native bars before it leaves, over up to 2 bars
        a, b = local[max(s0, n - (shape.low_out_bars + 2) * u_out["out"])], local[n - shape.low_out_bars * u_out["out"]]
    if shape.bass_gradual:          # down over the whole overlap, gone on the one
        a, b = local[s0], local[n]
    knob_out = (a, b)
    low_gain *= np.cos(0.5 * np.pi * np.clip((idx - a) / max(1, b - a), 0, 1)).astype(np.float32)
    e = local[n]
    # outgoing plays at full through its last chorus line and fades only
    # inside its final NATIVE bar (one slow bar = 2 fast bars), gone exactly
    # when the intro ends
    fade = _last_fade(dk, length, shape, e)
    rel *= fade
    vrel *= fade
    dk.pickup_gate, dk.knob_out = _pickup_gate(st, dk), knob_out


def _last_fade(dk: DeckPass, length: int, shape: Shape, e: int) -> np.ndarray:
    """The outgoing deck's fade into the handover ``e``: its whole last native bar, or (``fade_beats``) its last beats."""
    f0 = dk.local[dk.n - dk.u_out["out"]]
    if shape.fade_beats is not None:
        beat = (e - f0) // max(1, bar_beats(dk.d, dk.first + dk.n - 1))
        f0 = e - max(1, int(shape.fade_beats * beat))
    fade = np.ones(length, np.float32)
    fade[f0:e] = (0.5 + 0.5 * np.cos(np.linspace(0, np.pi, e - f0))).astype(np.float32)
    fade[e:] = 0
    return fade


def _pickup_gate(st: RenderState, dk: DeckPass, echo_too: bool = False) -> int | None:
    """DJAI-004: any outgoing singing over the incoming pickup is faded out just before it. Returns where, or None.
    ``echo_too``: where, even with nothing singing there, because an echo of earlier words would ring on over it."""
    d, local, n, v, i, vrel = dk.d, dk.local, dk.n, dk.v, dk.i, dk.vrel
    rate, nxt = st.rate, st.decks[i + 1]
    pickup = nxt.info.get("pickup_frames", 0)
    if not pickup:
        return None
    e, vf = local[n], int(0.06 * rate)
    nc = cue_bar(nxt)
    # landing on the line, the pickup comes in at its own speed (``render._carry_pickup``)
    scale = 1.0 if dk.cut_out else (local[n] - local[n - 1]) / (nxt.bar_frames[nc] - nxt.bar_frames[nc - 1])
    ps = max(0, e - int(round(pickup * scale)))
    if _active(v[max(0, ps - vf):e], rate) <= 0.02:
        return ps if echo_too else None
    f0 = max(0, ps - vf)
    vrel[f0:ps] = np.minimum(vrel[f0:ps], np.linspace(1, 0, ps - f0))
    vrel[ps:] = 0
    st.events.append({"deck": d.name, "event": "outgoing_vocal_faded_for_pickup", "output_s": (dk.o0 + ps) / rate})
    return ps                       # the echo-out must not repeat over the pickup


def _cut_exit(st: RenderState, dk: DeckPass) -> None:
    """An outgoing deck with nothing overlapping: plays to its last bars, silent exactly at the cut. By shape: its low
    end leaves first; on a big-gap join what is left of it (no drums or bass, ``warp_deck``) falls or holds."""
    d, length, local, n, u = dk.d, dk.length, dk.local, dk.n, dk.u_out["out"]
    low_gain, rel, vrel, s = dk.low_gain, dk.rel, dk.vrel, dk.shape_out
    e = int(local[n])
    fade = _last_fade(dk, length, s, e)
    rel *= fade
    vrel *= fade
    beat = (e - int(local[n - u])) // max(1, bar_beats(d, dk.first + n - 1))
    idx = np.arange(length)
    if s.low_out_bars:      # kick and bass out, half a beat before the bar line
        a = int(local[max(0, n - s.low_out_bars * u)])
        low_gain *= np.cos(0.5 * np.pi * np.clip((idx - a + beat // 2) / max(1, beat // 2), 0, 1)).astype(np.float32)
    if s.stems_out_bars:
        at = [int(local[max(0, n - k * u)]) for k in (s.stems_out_bars[0], 1)] + [e]
        fall = (10 ** (np.interp(idx, at, (0.0, BIG_GAP_LAST_BAR_DB, BIG_GAP_FALL_DB)) / 20)).astype(np.float32)
        if s.hold != "melody":       # the melody falls on the vocal's or everything's way out
            rel *= fall
        if s.hold != "vocal":
            vrel *= fall
        if s.hold and s.hold_lift_db:
            lift = (10 ** (np.interp(idx, at[:2], (0.0, s.hold_lift_db)) / 20)).astype(np.float32)
            (vrel if s.hold == "vocal" else rel)[:e] *= lift[:e]
    dk.pickup_gate = _pickup_gate(st, dk, s.echo) if s.intro_bars == 0 else None     # an intro played first: its pickup is bars away


def deck_curves(st: RenderState, dk: DeckPass) -> None:
    """Every gain curve of one deck in the mixer, by how it enters and how it leaves (``dk`` second block)."""
    d, first, length, local, n, u_out, i = dk.d, dk.first, dk.length, dk.local, dk.n, dk.u_out, dk.i
    incoming, outgoing, cut_in, cut_out = dk.incoming, dk.outgoing, dk.cut_in, dk.cut_out
    rate, rules = st.rate, st.rules
    idx = np.arange(length)
    ride = np.ones(length, np.float32)      # incoming intro fader (instruments only)
    ride_lo = None                          # its bass: no boost (the knob decides)
    low_gain = np.ones(length, np.float32)
    rel = np.ones(length, np.float32)       # outgoing instrument release
    vrel = np.ones(length, np.float32)      # outgoing vocal release
    dk.ride, dk.ride_lo, dk.low_gain, dk.rel, dk.vrel = ride, ride_lo, low_gain, rel, vrel
    if incoming:
        _intro_fader(st, dk, idx)
    if outgoing:
        _outgoing_release(st, dk, idx)
    elif cut_out:
        # no bass swap (nothing overlaps); silent exactly at the cut
        _cut_exit(st, dk)
    else:          # last song: short fade at the very end of the file
        f = min(length, int(0.05 * rate))
        rel[length - f:] *= np.linspace(1, 0, f)
        vrel[length - f:] *= np.linspace(1, 0, f)
    if cut_in:
        # tempo cut: the song drops in on the one at full level (3 ms de-click only)
        f = max(1, int(CUT_FADE_IN_S * rate))
        rel[:f] *= np.linspace(0.0, 1.0, f, dtype=np.float32)
        vrel[:f] *= np.linspace(0.0, 1.0, f, dtype=np.float32)
    trim = np.float32(10 ** (d.trim_db / 20))
    mid_cut = None
    if outgoing and rules[i + 1]["apply"] and rules[i + 1]["outgoing_mid_db"] < 0:
        # clashing keys: thin the outgoing harmony (instrument mids) in the last 2
        # overlap bars, eased in over one beat, so the incoming song can take over
        a_m, e_m = int(local[max(0, n - 2)]), int(local[n])
        bt = max(1, (e_m - a_m) // (2 * bar_beats(d, first + n - 1, rate)))
        gm = 10 ** (rules[i + 1]["outgoing_mid_db"] / 20)
        cut = np.full(e_m - a_m, 1.0 - gm)
        cut[:bt] *= np.linspace(0, 1, min(bt, len(cut)))
        mid_cut = (a_m, e_m, cut)
        d.info["key_rule_outgoing_mid_db"] = rules[i + 1]["outgoing_mid_db"]
    dk.trim, dk.mid_cut = trim, mid_cut


def mix_deck_chunks(dk: DeckPass, rate: int) -> None:
    """The deck through its curves (``_deck_mix``), then the boosted intro's peaks through the limiter (``dk`` third block)."""
    d, m, v, low_gain, rel, ride, vrel, trim, mid_cut, ride_lo, intro_limit = (dk.d, dk.m, dk.v, dk.low_gain, dk.rel, dk.ride,
                                                                               dk.vrel, dk.trim, dk.mid_cut, dk.ride_lo,
                                                                               dk.intro_limit)
    # bass knobs, fader rides and releases applied chunk by chunk (one deck span,
    # never the whole set, in RAM; zero-phase band split with 0.5 s context)
    y, env_low, env_full, vv_full = _deck_mix(m, v, low_gain, rel, ride, vrel, trim, rate, mid_cut, ride_lo)
    if intro_limit is not None:
        r_end, ceil = intro_limit
        gl = gain_curve(y[:r_end], float(ceil), rate)
        y[:r_end] *= gl[:, None]
        vv_full[:r_end] *= gl
        w = int(ENV_WINDOW_S * rate)
        k = min(len(env_full), r_end // w)
        if k:
            gdb = 10 * np.log10(np.mean(gl[:k * w].reshape(k, w).astype(np.float64) ** 2, axis=1) + 1e-12)
            env_full[:k] += gdb.astype(np.float32)
            env_low[:k] += gdb[:len(env_low[:k])].astype(np.float32)
        d.info["intro_ride"]["peak_limit_db"] = round(float(-20 * np.log10(max(float(gl.min()), 1e-9))), 2)
        del gl
    dk.y, dk.env_low, dk.env_full, dk.vv_full = y, env_low, env_full, vv_full
