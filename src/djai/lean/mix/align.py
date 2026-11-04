"""Beat alignment: where a deck's 2-9 kHz hits fall, by grid phase and by cross-correlation."""
from __future__ import annotations

import numpy as np
from scipy.signal import butter

from .state import DeckPass, RenderState

MAX_NUDGE_MS = 30.0       # cross-correlation fallback: incoming deck moved by at most this
PHASE_NUDGE_MAX_MS = 100.0  # grid-phase alignment (primary): up to this
PHASE_PROM_MIN = 2.5      # beat-folded onset peak / mean of a 4-bar window to trust its phase (ears.beats)
PHASE_PROM_MIN_ALL = 1.6  # ... or of the whole window when no 4-bar window passes
PHASE_BARS = 8            # solo bars each side measured for the grid phase
NUDGE_MIN_MS = 2.0        # smaller lags are left alone


def _onset_env(x: np.ndarray, rate: int) -> np.ndarray:
    """2-9 kHz attack envelope at 1 ms resolution (the ears' beat critic uses the same band)."""
    from scipy.signal import resample_poly, sosfilt

    x = np.asarray(x, np.float64)
    x = x.mean(axis=1) if x.ndim == 2 else x
    sr = 22050
    y = resample_poly(x, 1, 2) if rate == 44100 else resample_poly(x, sr, rate)
    y = sosfilt(butter(4, [2000.0, 9000.0], "bandpass", fs=sr, output="sos"), y)
    hop = sr // 1000
    n = len(y) // hop
    p = np.mean((y[:n * hop] ** 2).reshape(n, hop), axis=1)
    k = np.ones(3) / 3
    e = np.log10(np.convolve(p, k, "same") + 1e-10)
    return np.maximum(np.diff(e, prepend=e[:1]), 0.0)


def onset_lag_ms(outgoing: np.ndarray, incoming: np.ndarray, rate: int,
                 max_ms: float = MAX_NUDGE_MS) -> tuple[float, float]:
    """(lag ms, + = incoming late; correlation gain over lag 0) of two
    output-aligned signals of the same span, by cross-correlating their 2-9 kHz
    onset envelopes within +-``max_ms``."""
    a, b = _onset_env(outgoing, rate), _onset_env(incoming, rate)
    n = min(len(a), len(b))
    a, b = a[:n] - a[:n].mean(), b[:n] - b[:n].mean()
    m = int(max_ms)
    if n <= 2 * m + 10:
        return 0.0, 0.0
    cs = np.array([float(np.dot(a[m:n - m], b[m + k:n - m + k])) for k in range(-m, m + 1)])
    k = int(np.argmax(cs))
    den = float(np.sqrt(np.dot(a, a) * np.dot(b, b))) + 1e-12
    return float(k - m), float((cs[k] - cs[m]) / den)


def grid_phase_ms(x: np.ndarray, beats: np.ndarray, rate: int, half_ms: int = 80
                  ) -> tuple[float | None, float]:
    """(phase ms, prominence) of signal ``x``'s 2-9 kHz hits against the beat grid
    ``beats`` (frames into ``x``): the onset envelope is folded over every beat
    (+-``half_ms``), its peak offset is the phase (+ = hits after the grid). The
    critic (``ears.beats``) measures a flam as the difference of two songs' phases,
    so lining the phases up is what makes their hits land together (a 43 ms flam on
    40 -> 37 had a 0.02 overlap cross-correlation: too weak to trust, phase is not)."""
    e = _onset_env(x, rate)
    step_ms = (22050 // 1000) * 1000.0 / 22050      # _onset_env hop: 22 samples at 22.05 kHz
    idx = np.round(np.asarray(beats, np.float64) * 1000.0 / rate / step_ms).astype(np.int64)
    h = int(round(half_ms / step_ms))
    idx = idx[(idx >= h) & (idx < len(e) - h - 1)]
    if len(idx) < 8:
        return None, 0.0
    prof = np.sum([e[b - h:b + h + 1] for b in idx], axis=0)
    prof = np.convolve(prof, np.ones(3) / 3, "same")
    k = int(np.argmax(prof))
    return float(round((k - h) * step_ms, 1)), float(prof[k] / (np.mean(prof) + 1e-12))


def deck_grid_phase(x: np.ndarray, x0: int, bounds: np.ndarray, gbeats: np.ndarray, g0: int, g1: int,
                    rate: int) -> tuple[float | None, float, int]:
    """Grid phase of a deck signal ``x`` (output frame ``x0`` = its index 0) over
    global bars [g0, g1): the median of the 4-bar windows whose fold is prominent
    (as ``ears.beats.deck_phase`` measures), else the whole span's fold if it is
    prominent enough. Returns (phase ms | None, prominence, windows used)."""
    e_ph = []
    for g in range(g0, g1 - 3, 4):
        b = _grid_beats(bounds, gbeats, g, g + 4) - x0
        ph, pr = grid_phase_ms(x, b[(b >= 0) & (b < len(x))], rate)
        if ph is not None and pr >= PHASE_PROM_MIN:
            e_ph.append(ph)
    b = _grid_beats(bounds, gbeats, g0, g1) - x0
    ph, pr = grid_phase_ms(x, b[(b >= 0) & (b < len(x))], rate)
    if e_ph:
        return float(np.median(e_ph)), pr, len(e_ph)
    return (ph if ph is not None and pr >= PHASE_PROM_MIN_ALL else None), pr, 0


def _grid_beats(bounds: np.ndarray, gbeats: np.ndarray, g0: int, g1: int) -> np.ndarray:
    """Output frames of every beat of global bars [g0, g1) (plan grid)."""
    out = []
    for g in range(max(0, g0), min(g1, len(bounds) - 1)):
        nb = max(1, int(gbeats[g]) if g < len(gbeats) and gbeats[g] else 4)
        a, b = float(bounds[g]), float(bounds[g + 1])
        out += [a + k * (b - a) / nb for k in range(nb)]
    return np.asarray(out)


def align_incoming(st: RenderState, dk: DeckPass) -> None:
    """Move an entering deck so its hits land with the outgoing ones (``dk.o0``); reported as ``beat_align``."""
    i, d, g0, o0, local, y, u_in, incoming, cut_in = dk.i, dk.d, dk.g0, dk.o0, dk.local, dk.y, dk.u_in, dk.incoming, dk.cut_in
    prev_track, prev_end, overlap, units, rate, events = st.prev_track, st.prev_end, st.overlap, st.units, st.rate, st.events
    bounds, gbeats = st.grid.bounds, st.grid.gbeats
    if not (incoming or cut_in) or prev_track is None or dk.bridge_bars:
        return
    # beat alignment: line the incoming hits up with the outgoing ones as placed.
    # Primary: each deck's 2-9 kHz grid phase (its solo bars next to the join plus,
    # for a blend, the overlap), the measure the critic uses; the incoming deck is
    # moved by phase_out - phase_in. Fallback (a phase not prominent): the
    # cross-correlation of the two onset envelopes in the overlap. At a tempo cut
    # nothing overlaps; the incoming downbeat is still put on the outgoing's one.
    po, py = prev_track
    ov_in = 0 if cut_in else overlap
    u_last = units[i - 1]["out"]
    # the windows are 4-bar multiples ending at the outgoing's last full bar / starting
    # at the incoming's first, like the critic's
    ph_out, pr_out, nw_out = deck_grid_phase(py, po, bounds, gbeats,
                                             g0 + ov_in - u_last - 4 * ((PHASE_BARS + ov_in) // 4),
                                             g0 + ov_in - u_last, rate)
    yin = y.mean(axis=1)
    ph_in, pr_in, nw_in = deck_grid_phase(yin, o0, bounds, gbeats, g0, g0 + ov_in + PHASE_BARS, rate)
    del yin
    lag, gain = 0.0, 0.0
    if incoming:
        a_out = o0 + local[0] - po
        # bars before the outgoing song's last native bar (that one fades/echoes)
        span = int(local[overlap - u_in["out"]])
        if a_out >= 0 and a_out + span <= len(py) and span > rate:
            lag, gain = onset_lag_ms(py[a_out:a_out + span], y[:span], rate)
    dov = d.info.get("overrides") or {}
    method = "none"
    auto = 0.0
    if ph_out is not None and ph_in is not None:
        auto = float(np.clip(ph_out - ph_in, -PHASE_NUDGE_MAX_MS, PHASE_NUDGE_MAX_MS))
        method = "grid_phase"
        if abs(auto) < NUDGE_MIN_MS:
            auto = 0.0
    elif abs(lag) >= NUDGE_MIN_MS and gain > 0.02:
        auto, method = -lag, "xcorr"
    shift_ms = float(np.clip(auto + float(dov.get("nudge_ms", 0.0)),
                             -PHASE_NUDGE_MAX_MS, PHASE_NUDGE_MAX_MS))
    sh = int(round(shift_ms * rate / 1000))
    if cut_in:
        # the outgoing deck ends where its own alignment put it, off the plan grid:
        # starting later than that would leave digital silence at the cut
        sh = min(sh, prev_end - o0)
    if sh < 0 and o0 + sh < 0:
        sh = -o0
    o0 += sh
    d.info["beat_align"] = {"method": method, "phase_out_ms": ph_out, "phase_in_ms": ph_in,
                            "phase_prominence": [round(pr_out, 2), round(pr_in, 2)],
                            "phase_windows": [nw_out, nw_in],
                            "measured_lag_ms": lag, "corr_gain": round(gain, 4),
                            "auto_shift_ms": auto, "override_ms": float(dov.get("nudge_ms", 0.0)),
                            "applied_shift_ms": round(sh * 1000 / rate, 2)}
    events.append({"deck": d.name, "event": "beat_align", "shift_ms": round(sh * 1000 / rate, 2),
                   "measured_lag_ms": lag, "method": method})
    dk.o0 = o0
