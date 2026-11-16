"""A measured mix-balance step for the composer, replacing fixed per-voice trims.

Two measurements, both on the rendered stems before the master:

1. Stem levels. Each stem's gated RMS (400 ms blocks, only blocks within 30 dB of the stem's loudest block, so rests and
   tails do not count) is set to a target relative to the drums stem, per style (``STEM_REL_DB``). Kick vs bass is one
   of the checks reported (low-band energy of the drums stem against the bass stem).
2. Tonal balance. The summed mix's share of power in eight bands (the same bands and the same "share" definition as the
   engine's ``hear`` module: band power relative to total power, in dB) is moved towards a target by a zero-phase FFT
   equaliser, at most ``MAX_CUT_DB`` down and ``MAX_BOOST_DB`` up per band, two passes. The same filter is applied to every
   stem, so the stems still sum to the mix.

Targets. ``BAND_TARGET_DB`` are medians of 30 one-minute excerpts of real songs (the owner's test set: dance family 12,
hip-hop family 8, other 10, families by ``hear``'s rule-based genre, measured on 16 Nov 2026 with ``hear.describe`` on
decoded mp3). Air is raised 3 dB over the median because the references are mp3 (lossy encoders low-pass near 16 kHz), so their
top band reads low. The numbers describe those songs and the rule-based family labels, not a genre in general. The stem-level
table ``STEM_REL_DB`` is a rule of thumb (no isolated stems of real records were measured); it is a starting point to be
corrected by listening.

Limits. Share in a band is a power share of the whole piece (a long-term spectrum), not a short-term or perceptual measure; the
EQ cannot fix a band that has no energy; nothing here has been listened to.
"""
from __future__ import annotations

import numpy as np

BANDS = (("sub", 20, 60), ("bass", 60, 250), ("low_mid", 250, 500), ("mid", 500, 2000), ("upper_mid", 2000, 4000),
         ("presence", 4000, 6000), ("brilliance", 6000, 12000), ("air", 12000, 20000))
MAX_CUT_DB, MAX_BOOST_DB = 8.0, 4.0
GATE_DB = 30.0
BLOCK_S = 0.4

_DANCE = {"sub": -5.5, "bass": -4.2, "low_mid": -9.8, "mid": -8.6, "upper_mid": -14.5, "presence": -18.6, "brilliance": -17.1, "air": -23.8}
_HIPHOP = {"sub": -7.1, "bass": -3.7, "low_mid": -9.2, "mid": -7.3, "upper_mid": -15.4, "presence": -21.4, "brilliance": -19.5, "air": -25.9}
_OTHER = {"sub": -6.7, "bass": -4.8, "low_mid": -9.2, "mid": -6.8, "upper_mid": -14.4, "presence": -20.0, "brilliance": -18.6, "air": -26.8}
BAND_TARGET_DB = {"house": _DANCE, "tech_house": _DANCE, "afro_house": _DANCE, "pop_dance": _DANCE, "amapiano": _DANCE,
                  "boom_bap": _HIPHOP, "arabic_pop": _OTHER}

# dB relative to the drums stem's gated RMS (drums = 0)
STEM_REL_DB = {
    "house": {"bass": -2.0, "chords": -5.0, "arp": -9.0, "lead": -6.0, "fx": -8.0},
    "tech_house": {"bass": -2.0, "chords": -6.0, "arp": -8.0, "lead": -7.0, "fx": -8.0},
    "afro_house": {"bass": -2.0, "chords": -5.0, "arp": -8.0, "lead": -6.0, "fx": -8.0},
    "pop_dance": {"bass": -3.0, "chords": -4.0, "arp": -8.0, "lead": -4.0, "fx": -8.0},
    "amapiano": {"bass": -2.0, "chords": -4.0, "arp": -8.0, "lead": -5.0, "fx": -9.0},
    "boom_bap": {"bass": -1.0, "chords": -5.0, "arp": -9.0, "lead": -6.0, "fx": -9.0},
    "arabic_pop": {"bass": -3.0, "chords": -5.0, "arp": -8.0, "lead": -4.0, "fx": -9.0},
}


def gated_rms_db(x: np.ndarray, rate: int) -> float:
    """Mean-square level (dBFS) of the blocks that are within ``GATE_DB`` of the loudest block; -120 for silence."""
    m = x.mean(axis=1) if x.ndim == 2 else x
    n = max(1, int(BLOCK_S * rate))
    k = len(m) // n
    if k == 0:
        p = np.array([np.mean(m ** 2)])
    else:
        p = (m[:k * n].reshape(k, n) ** 2).mean(axis=1)
    top = p.max()
    if top < 1e-14:
        return -120.0
    keep = p[p >= top * 10 ** (-GATE_DB / 10)]
    return float(10 * np.log10(keep.mean()))


def stem_gains_db(stems: dict[str, np.ndarray], style: str, rate: int) -> tuple[dict[str, float], dict[str, float]]:
    """Gain (dB) per stem to reach the style's relative targets, and the measured gated levels (dBFS) before the gain."""
    levels = {k: gated_rms_db(v, rate) for k, v in stems.items()}
    rel = STEM_REL_DB.get(style, STEM_REL_DB["house"])
    ref = levels.get("drums")
    if ref is None or ref <= -100:
        ref = max(levels.values())
    gains = {}
    for k, lv in levels.items():
        if lv <= -100:
            gains[k] = 0.0
        elif k == "drums":
            gains[k] = 0.0
        else:
            gains[k] = float(np.clip(ref + rel.get(k, -8.0) - lv, -24.0, 24.0))
    return gains, levels


def band_shares_db(x: np.ndarray, rate: int) -> dict[str, float]:
    """Power in each band relative to the total power, dB (long-term spectrum of the mono sum)."""
    m = x.mean(axis=1) if x.ndim == 2 else x
    spec = np.abs(np.fft.rfft(m)) ** 2
    f = np.fft.rfftfreq(len(m), 1 / rate)
    total = spec.sum() + 1e-30
    return {n: float(10 * np.log10(spec[(f >= lo) & (f < hi)].sum() / total + 1e-12)) for n, lo, hi in BANDS}


def _eq_curve(f: np.ndarray, gains_db: dict[str, float]) -> np.ndarray:
    """Smooth gain curve through the band centres (log-frequency interpolation), flat beyond the outer bands."""
    centres = np.array([np.sqrt(lo * hi) for _, lo, hi in BANDS])
    g = np.array([gains_db[n] for n, _, _ in BANDS])
    return 10 ** (np.interp(np.log10(np.maximum(f, 1.0)), np.log10(centres), g) / 20)


def _min_phase(mag: np.ndarray, n: int) -> np.ndarray:
    """Complex frequency response with magnitude ``mag`` (rfft bins of length ``n``) and minimum phase: causal, so the equaliser
    adds no pre-ringing before a kick."""
    cep = np.fft.irfft(np.log(np.maximum(mag, 1e-6)), n=n)
    fold = np.zeros(n)
    fold[0] = cep[0]
    fold[1:n // 2] = 2 * cep[1:n // 2]
    fold[n // 2] = cep[n // 2]
    return np.exp(np.fft.rfft(fold))


def tonal_eq(stems: dict[str, np.ndarray], rate: int, style: str, passes: int = 2,
             measure: dict[str, np.ndarray] | None = None) -> tuple[dict[str, np.ndarray], dict]:
    """Move the sum's band shares towards the style target; returns the filtered stems and a report. ``measure``: stems to
    measure instead of ``stems`` (the render passes the mix before the sidechain, so the duck is not equalised away); the
    resulting filter is applied to ``stems``."""
    target = BAND_TARGET_DB.get(style, _DANCE)
    mix = sum((measure or stems).values())
    before = band_shares_db(mix, rate)
    n0 = len(mix)
    n = n0 + 2 * rate + (n0 % 2)                              # zero padding: the filter cannot wrap the tail round to the start
    f = np.fft.rfftfreq(n, 1 / rate)
    total = {b: 0.0 for b, _, _ in BANDS}
    cur = mix
    for _ in range(passes):
        s = band_shares_db(cur, rate)
        step = {b: float(np.clip(0.85 * (target[b] - s[b]), -MAX_CUT_DB - total[b], MAX_BOOST_DB - total[b])) for b in total}
        for b in total:
            total[b] += step[b]
        curve = _min_phase(_eq_curve(f, total), n)
        cur = np.fft.irfft(np.fft.rfft(mix, n=n, axis=0) * curve[:, None], n=n, axis=0)[:n0]
    curve = _min_phase(_eq_curve(f, total), n)
    out = {k: np.fft.irfft(np.fft.rfft(v, n=n, axis=0) * curve[:, None], n=n, axis=0)[:n0] for k, v in stems.items()}
    after = band_shares_db(sum(out.values()), rate)
    report = {"target": {b: round(target[b], 1) for b in target}, "before": {b: round(v, 1) for b, v in before.items()},
              "after": {b: round(v, 1) for b, v in after.items()}, "eq_db": {b: round(v, 1) for b, v in total.items()}}
    return out, report


def low_end_check(stems: dict[str, np.ndarray], rate: int) -> dict[str, float]:
    """Kick vs bass: power below 120 Hz of the drums stem and the bass stem (dB, drums minus bass); None-like when a stem is absent."""
    from scipy.signal import butter, sosfilt
    sos = butter(4, 120, "low", fs=rate, output="sos")
    p = {k: float(np.mean(sosfilt(sos, stems[k].mean(axis=1)) ** 2) + 1e-20) for k in ("drums", "bass") if k in stems}
    if len(p) < 2:
        return {}
    return {"drums_minus_bass_below_120hz_db": round(10 * float(np.log10(p["drums"] / p["bass"])), 1)}


__all__ = ["BAND_TARGET_DB", "STEM_REL_DB", "band_shares_db", "gated_rms_db", "low_end_check", "stem_gains_db", "tonal_eq"]
