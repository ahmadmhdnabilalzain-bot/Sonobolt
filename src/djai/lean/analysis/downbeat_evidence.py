"""Downbeat evidence from section novelty and the start-of-music prior (BUILD-LIST items 7 and 8;
sources 349 S1/S2, 360 F15/F11).

Both return evidence in the shape ``downbeat.combine`` takes (``{"P", "u", "k", "bars", "best"}``), so the
coordinator can add them as weighted sources in ``downbeat.decide_phase``; **this module does not change the
vote** (``downbeat.py`` is not in this package). The weights are for PR-11 data to set.

**Novelty (item 7).** Per half beat, a 12-band log-spectrum profile (60 Hz - 8 kHz, dB). For each scale of 1, 2, 4
and 8 bars the novelty at half beat ``i`` is the RMS (over bands) of the difference between the mean profile of
the next block and the previous block of that length. Strict local maxima of the novelty (greater than every other
value within half a block, and above ``MIN_NOVELTY_DB`` and a quarter of the scale's own maximum) are scored
modulo ``2 * beats_per_bar`` half beats, each peak adding its value divided by the scale's maximum. Sections
change on bar 1, so the winning position is where bar 1 falls. An **odd** winner means the bar line is on a half
beat, i.e. the grid is half a beat off. The gate says "no evidence" for fewer than ``MIN_PEAKS`` peaks, a winner
holding less than ``MIN_SHARE`` of the score, or novelty never above the floor.

**Start-of-music prior (item 8).** The first beat whose interval is above -65 dBFS gets one low-weight vote for
bar 1 (``k`` is capped at ``PRIOR_K_MAX``; it can never decide alone). It is **cancelled** when a pickup is seen:
audible material in the beat interval before the first strong low-band (20-150 Hz) onset, because then the first
sound is an upbeat, not bar 1. A track with no low-band onsets keeps the vote at half strength and says the
pickup check was unknown. ClubCraft's rule (let the first beat decide) is not used.

Limits: both are heuristics on the audio's energy only; a stationary track, a pad intro with the kick coming in
later (the prior then cancels), and a bar line that does not coincide with an energy change all give no
evidence. Nothing here has been measured on real songs.
"""
from __future__ import annotations

import numpy as np

from .gridaudit import FRAME as _FLUX_FRAME
from .gridaudit import HOP as _FLUX_HOP
from .gridaudit import band_flux, band_share, to_analysis_rate

N_BANDS = 12
BAND_LO, BAND_HI = 60.0, 8000.0
FRAME, HOP = 2048, 512
SCALES_BARS = (1, 2, 4, 8)
MIN_NOVELTY_DB = 1.5
PEAK_FRAC = 0.25
MIN_PEAKS = 3
MIN_SHARE = 0.45
START_FLOOR_DB = -65.0
PRIOR_K_MAX = 0.25
KICK_PEAK_FRAC = 0.5
SILENT_FRAC, STRONG_FRAC = 0.10, 0.70
LOW_BAND_SHARE = 1e-3              # less of the spectrum than this below 150 Hz: no kick, pickup check unknown


# ------------------------------------------------------------------------------------ novelty
def half_beat_profiles(x: np.ndarray, rate: int, beats: np.ndarray, n_bands: int = N_BANDS) -> np.ndarray:
    """``(2 * (len(beats) - 1), n_bands)`` mean log-band profile (dB) of every half-beat interval."""
    y, r = to_analysis_rate(x, rate)
    beats = np.asarray(beats, float)
    edges = np.empty(2 * len(beats) - 1)
    edges[0::2] = beats
    edges[1::2] = 0.5 * (beats[:-1] + beats[1:])
    n = 1 + max(0, (len(y) - FRAME) // HOP)
    win = np.hanning(FRAME)
    f = np.fft.rfftfreq(FRAME, 1 / r)
    cuts = np.geomspace(BAND_LO, min(BAND_HI, 0.45 * r), n_bands + 1)
    sel = [(f >= cuts[k]) & (f < cuts[k + 1]) for k in range(n_bands)]
    logb = np.empty((n, n_bands))
    for a in range(0, n, 1024):
        fr = np.arange(a, min(n, a + 1024))
        idx = np.arange(FRAME)[None, :] + HOP * fr[:, None]
        p = np.abs(np.fft.rfft(y[np.minimum(idx, len(y) - 1)] * win, axis=1)) ** 2
        for k, s in enumerate(sel):
            logb[fr, k] = 10 * np.log10(p[:, s].sum(axis=1) + 1e-12)
    centres = (np.arange(n) * HOP + FRAME / 2) / r
    c = np.vstack([np.zeros((1, n_bands)), np.cumsum(logb, axis=0)])
    lo = np.searchsorted(centres, edges[:-1], side="left")
    hi = np.searchsorted(centres, edges[1:], side="left")
    out = np.empty((len(edges) - 1, n_bands))
    for i in range(len(out)):
        if hi[i] > lo[i]:
            out[i] = (c[hi[i]] - c[lo[i]]) / (hi[i] - lo[i])
        else:                                          # interval shorter than a frame hop: nearest frame
            out[i] = logb[min(max(lo[i], 0), n - 1)]
    return out


def novelty(profile: np.ndarray, w: int) -> np.ndarray:
    """Novelty at every half beat for block length ``w`` half beats (0 where a full block does not fit)."""
    n = len(profile)
    nov = np.zeros(n)
    if w < 1 or n < 2 * w:
        return nov
    c = np.vstack([np.zeros((1, profile.shape[1])), np.cumsum(profile, axis=0)])
    for i in range(w, n - w + 1):
        nxt = (c[i + w] - c[i]) / w
        prv = (c[i] - c[i - w]) / w
        nov[i] = float(np.sqrt(np.mean((nxt - prv) ** 2)))
    return nov


def _strict_peaks(nov: np.ndarray, half: int) -> np.ndarray:
    out = []
    for i in range(1, len(nov) - 1):
        lo, hi = max(0, i - half), min(len(nov), i + half + 1)
        seg = np.delete(nov[lo:hi], i - lo)
        if len(seg) and nov[i] > seg.max():
            out.append(i)
    return np.asarray(out, int)


def novelty_evidence(profile: np.ndarray, beats_per_bar: int = 4, *, scales_bars=SCALES_BARS) -> dict:
    """Score the bar-line position from half-beat ``profile`` (see ``half_beat_profiles``).

    ``{"evidence": bool, "scores" (2*bpb), "best", "offbeat", "beat_phase", "share", "n_peaks", "peaks_by_scale",
    "reason"}``. ``beat_phase`` = beat index (mod ``beats_per_bar``) of bar 1 when the winner is on a beat, else None."""
    m = 2 * beats_per_bar
    S = np.zeros(m)
    peaks_by: dict[int, int] = {}
    for s in scales_bars:
        w = s * m
        nov = novelty(profile, w)
        top = float(nov.max()) if len(nov) else 0.0
        if top < MIN_NOVELTY_DB:
            peaks_by[s] = 0
            continue
        pk = [i for i in _strict_peaks(nov, max(1, w // 2)) if nov[i] >= max(PEAK_FRAC * top, MIN_NOVELTY_DB)]
        peaks_by[s] = len(pk)
        for i in pk:
            S[i % m] += nov[i] / top
    n_peaks = int(sum(peaks_by.values()))
    total = float(S.sum())
    best = int(np.argmax(S)) if total > 0 else None
    share = float(S[best] / total) if best is not None else 0.0
    ev = n_peaks >= MIN_PEAKS and share >= MIN_SHARE
    reason = ("ok" if ev else "no novelty peaks above the floor" if n_peaks == 0 else
              f"fewer than {MIN_PEAKS} peaks" if n_peaks < MIN_PEAKS else
              f"no position holds {MIN_SHARE:.0%} of the score (best {share:.0%})")
    return {"evidence": bool(ev), "scores": [round(float(v), 4) for v in S], "best": best if ev else None,
            "offbeat": bool(ev and best % 2 == 1), "beat_phase": (best // 2) if ev and best % 2 == 0 else None,
            "share": round(share, 4), "n_peaks": n_peaks, "peaks_by_scale": {str(k): v for k, v in peaks_by.items()},
            "reason": reason, "score_kind": "heuristic"}


def novelty_profile(ev: dict, beats_per_bar: int = 4) -> dict:
    """``downbeat.combine`` evidence from ``novelty_evidence``: positions on a beat only; no evidence or an
    off-beat winner abstains (``k`` 0)."""
    bpb = beats_per_bar
    S = np.asarray(ev["scores"], float)[0::2]
    flat = {"P": [1.0 / bpb] * bpb, "u": [0.0] * bpb, "k": 0.0, "bars": 0, "best": None}
    if not ev["evidence"] or ev["offbeat"] or S.sum() <= 0:
        return flat
    P = S / S.sum()
    best = int(np.argmax(P))
    top = P.max() - 1.0 / bpb
    u = (P - 1.0 / bpb) / top if top > 1e-9 else np.zeros(bpb)
    k = float(np.clip((P[best] - 1.0 / bpb) / (1 - 1.0 / bpb), 0, 1) * min(1.0, ev["n_peaks"] / 6))
    return {"P": P.round(4).tolist(), "u": u.round(4).tolist(), "k": round(k, 4), "bars": ev["n_peaks"], "best": best}


def novelty_from_audio(x: np.ndarray, rate: int, beats: np.ndarray, beats_per_bar: int = 4) -> dict:
    """Convenience: profiles -> evidence, with the ``profile`` for the vote attached."""
    ev = novelty_evidence(half_beat_profiles(x, rate, beats), beats_per_bar)
    ev["profile"] = novelty_profile(ev, beats_per_bar)
    return ev


# ------------------------------------------------------------------------------------ start prior
def beat_levels_dbfs(x: np.ndarray, rate: int, beats: np.ndarray) -> np.ndarray:
    """RMS level (dBFS, full scale 1.0) of every beat interval."""
    y = np.asarray(x, np.float64)
    y = y.mean(axis=1) if y.ndim == 2 else y
    beats = np.asarray(beats, float)
    ends = np.append(beats[1:], beats[-1] + (np.median(np.diff(beats)) if len(beats) > 1 else 0.5))
    out = np.full(len(beats), -120.0)
    for j, (a, b) in enumerate(zip(beats, ends)):
        seg = y[max(0, int(a * rate)):int(b * rate)]
        if len(seg):
            out[j] = 10 * np.log10(np.mean(seg ** 2) + 1e-12)
    return out


def silent_lead_index(strengths: np.ndarray) -> int:
    """F11: if beat 0's onset strength is below 10 % of the strongest of the first eight, the first of beats 1-3
    reaching 70 % of that maximum; else 0. A hint for a tie-break, never an override."""
    s = np.asarray(strengths, float)[:8]
    if len(s) < 4 or s.max() <= 0 or s[0] >= SILENT_FRAC * s.max():
        return 0
    for j in (1, 2, 3):
        if s[j] >= STRONG_FRAC * s.max():
            return j
    return 0


def start_of_music_prior(x: np.ndarray, rate: int, beats: np.ndarray, beats_per_bar: int = 4, *,
                         floor_db: float = START_FLOOR_DB) -> dict:
    """One low-weight vote for bar 1 from where the music starts, cancelled when a pickup is seen.

    ``{"vote": beat index or None, "position", "pickup": True|False|None, "cancelled", "k", "reason",
    "profile"}``. ``profile`` is the ``downbeat.combine`` shape (``k`` at most ``PRIOR_K_MAX``)."""
    beats = np.asarray(beats, float)
    bpb = beats_per_bar
    flat = {"P": [1.0 / bpb] * bpb, "u": [0.0] * bpb, "k": 0.0, "bars": 0, "best": None}
    res = {"vote": None, "position": None, "pickup": None, "cancelled": False, "k": 0.0, "reason": "",
           "first_audible_beat": None, "first_kick_beat": None, "floor_db": floor_db, "profile": flat,
           "score_kind": "heuristic"}
    if len(beats) < bpb + 2:
        res["reason"] = "too few beats"
        return res
    lv = beat_levels_dbfs(x, rate, beats)
    aud = np.flatnonzero(lv >= floor_db)
    if not len(aud):
        res["reason"] = f"no beat above {floor_db} dBFS"
        return res
    j0 = int(aud[0])
    res["first_audible_beat"] = j0
    y, r = to_analysis_rate(x, rate)
    pad = int(0.1 * r)                              # a kick on sample 0 has no rise before it: pad (as timeline.py)
    low, fps = band_flux(np.concatenate([np.zeros(pad), y]), r, (20.0, 150.0))
    centre = lambda i: (np.asarray(i, float) * _FLUX_HOP + _FLUX_FRAME / 2 - pad) / r        # original-time centre of flux frame i
    jk = None
    if len(low) and low.max() > 0 and band_share(y, (20.0, 150.0), r) >= LOW_BAND_SHARE:
        t0, t1 = beats[max(0, j0 - 1)] - 0.1, beats[min(len(beats) - 1, j0 + 16)] + 0.1
        ci = centre(np.arange(len(low)))
        sel = np.flatnonzero((ci >= t0) & (ci <= t1))
        seg = low[sel]
        if len(seg) > 2 and seg.max() > 0:
            thr = KICK_PEAK_FRAC * seg.max()
            hit = np.flatnonzero((seg[1:-1] >= seg[:-2]) & (seg[1:-1] > seg[2:]) & (seg[1:-1] >= thr)) + 1
            if len(hit):
                jk = int(np.argmin(np.abs(beats - ci[sel][hit[0]])))
    res["first_kick_beat"] = jk
    k = PRIOR_K_MAX
    if jk is None:
        res["pickup"] = None
        k = PRIOR_K_MAX / 2
        res["reason"] = "no low-band onset: pickup check unknown, vote at half strength"
    else:
        pick = jk >= 1 and bool(lv[jk - 1] >= floor_db)
        res["pickup"] = pick
        if pick:
            res.update(cancelled=True, reason=f"audio before the first kick on beat {jk}: a pickup, prior cancelled")
            return res
        res["reason"] = "first audible beat is also the first kick beat"
    res.update(vote=j0, position=j0 % bpb, k=round(k, 3))
    P = np.full(bpb, 0.4 / max(bpb - 1, 1))
    P[j0 % bpb] = 0.6
    u = np.zeros(bpb)
    u[j0 % bpb] = 1.0
    res["profile"] = {"P": P.round(4).tolist(), "u": u.tolist(), "k": round(k, 3), "bars": 1, "best": j0 % bpb}
    return res
