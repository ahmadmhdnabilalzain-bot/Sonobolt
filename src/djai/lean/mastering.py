"""Mastering for Mix and Intros output (owner decision 3 Dec 2026; replaces the -3 dBTP ceiling of DJAI-068).

Spec, in the owner's order of priority:

1. **Ceiling (hard rule):** the true peak never exceeds ``MASTER_CEILING_DBTP`` = -6 dBTP (4x oversampled, BS.1770).
2. **Dynamic range (target):** "DR" here is the peak-to-loudness ratio ``PLR = true peak - integrated LUFS``.
   It is *not* the TT DR meter. EDM-family genres aim for PLR 6-8 dB, live/organic genres for 8-12 dB.
3. **Loudness is the result** of 1 and 2, not a target. A -6 dBTP ceiling with PLR 6-8 gives roughly -14 to -12 LUFS
   integrated and about -10 LUFS short-term (3 s) in the loudest parts. The owner's earlier -8 to -10 LUFS /
   -6 to -7 LUFS wish cannot be met under -6 dBTP (it would need PLR 2-4) and he chose the quieter master.

Owner's further hard rules (3 Dec 2026): no clipping (no sample at or over full scale; ``clip_count`` must be 0),
clean transients (kick and snare attacks not smeared or flattened), no overly aggressive limiting. So the order is:
gain first, then a **gentle compressor** (2:1, attack 25 ms so attacks pass, release 250 ms, at most 6 dB of reduction,
the only stage that lowers PLR), and the **limiter is only a safety catch** (look-ahead 5 ms, min-hold + 3 cascaded moving averages on the gain, release 150 ms as 2 cascaded one-poles)
capped at **3 dB of gain reduction at the peak**. If the PLR band cannot be reached inside those caps the transients
win: the PLR stays higher and the report says ``plr_met: false`` ("target not met"), never a pass.

The chain (``master_buffer``), on the finished mix, in place, in chunks:

* measure the K-weighted energy per 100 ms once (BS.1770 filter, 400 ms blocks at 75 % overlap, -70 LUFS and
  -10 LU gates) and the drum-hit attack crest (peak over following body) on 1 ms peak bins;
* PLR already at or under the aim: one uniform gain puts the true peak at the ceiling, nothing else (a mix already
  squashed below the band is not expanded and is reported as ``plr_met: false``);
* otherwise pre-gain up to what the 3 dB limiter cap allows, then bisection on the compressor's depth (threshold
  under the 90th percentile of its level) until the predicted PLR is at ``AIM``; if the mix is already denser than the
  aim at the cap, the pre-gain is backed off instead (less limiting);
* the true peak is re-measured and trimmed if over; clip count, limiter and compressor statistics (maximum and
  average gain reduction) and the transient check (attack-to-body change on the same drum hits before and after;
  heuristic thresholds) go in the report.

Limits: the search predicts loudness from the energy per 100 ms times the mean squared gain in that window, and
the reported numbers are then measured again on the result (exact). A mix that cannot reach the band inside the caps,
or that is silent, is reported with ``plr_met: false`` and a reason. The PLR bands
are the owner's; which genre family is "EDM" is the author's judgement (``EDM_FAMILIES``). Heuristic, not
validated by listening.
"""
from __future__ import annotations

import numpy as np
from scipy.ndimage import maximum_filter1d, minimum_filter1d, uniform_filter1d
from scipy.signal import lfilter

from .levels import BLOCK, CHUNK, _chunk_tp, _db

MASTER_CEILING_DBTP = -6.0
MARGIN_DB = 0.1                       # the limiter works to ceiling - margin; the final check uses the ceiling itself
PLR_EDM = (6.0, 8.0)
PLR_ORGANIC = (8.0, 12.0)
PLR_UNKNOWN = (6.0, 12.0)             # union of the two: genre unknown, aim at 8 (inside both)
AIM_UNKNOWN = 8.0
#: genre family -> PLR group, the one table (coordinator ruling 3 Dec 2026). Unlisted or unknown: "shared", aim 8.
FAMILY_GROUP = {
    **dict.fromkeys(("house", "techno", "edm", "trance", "dnb", "dubstep", "trap", "hip_hop", "amapiano", "afrobeats",
                     "afro"), "edm"),
    **dict.fromkeys(("rock", "metal", "jazz", "soul", "rnb", "acoustic", "folk", "classical", "country", "ballad"),
                    "organic"),
    **dict.fromkeys(("pop", "latin", "reggaeton", "arabic"), "shared"),
}
EDM_FAMILIES = frozenset(f for f, g in FAMILY_GROUP.items() if g == "edm")
LOOKAHEAD_MS = 5.0
RELEASE_MS = 150.0                    # total, split over RELEASE_STAGES cascaded one-poles
ATTACK_STAGES = 3                     # cascaded moving averages that smooth the gain over the look-ahead
RELEASE_STAGES = 2
MAX_PASSES = 6
LIMITER_CAP_DB = 3.0                  # the limiter is a safety catch: at most this much gain reduction at the peak
COMP_RATIO = 2.0                      # gentle compressor: 2:1, slow attack so kick and snare attacks pass
COMP_ATTACK_MS = 25.0
COMP_RELEASE_MS = 250.0
COMP_MAX_GR_DB = 6.0
COMP_MAX_DEPTH_DB = 12.0
TOLERANCE_DB = 0.25
HOP_S = 0.1                           # BS.1770 block hop (400 ms blocks, 75 % overlap)
ABS_GATE_LUFS = -70.0
REL_GATE_LU = 10.0


# ---- genre -> target -------------------------------------------------------------------------------------------

def plr_target(family: str | None) -> dict:
    """Band and aim of the PLR for a genre family name (``FAMILY_GROUP``; None / unlisted -> 8 dB inside 6-12)."""
    group = FAMILY_GROUP.get(family, "shared") if family else "shared"
    lo, hi = {"edm": PLR_EDM, "organic": PLR_ORGANIC, "shared": PLR_UNKNOWN}[group]
    aim = AIM_UNKNOWN if group == "shared" else lo + 0.75 * (hi - lo)     # upper part: no more squash than needed
    return {"group": group if family in FAMILY_GROUP or not family else "shared", "family": family,
            "plr_lo_db": lo, "plr_hi_db": hi, "aim_db": aim}


def family_of_decks(decks) -> str | None:
    """Most common genre family over the decks' ``info['genre']`` results (``genre.classify`` dicts); None if none."""
    votes: dict[str, int] = {}
    for d in decks:
        g = (getattr(d, "info", None) or {}).get("genre")
        fam = g.get("family") if isinstance(g, dict) else g
        if isinstance(fam, str) and fam:
            votes[fam] = votes.get(fam, 0) + 1
    return max(votes, key=votes.get) if votes else None


def detect_family(track_dir) -> dict | None:
    """The engine's genre result for an analysed song dir (``genre.detect_track``, rhythm and tempo only; family, score and
    margin as plain numbers), or None."""
    try:
        from . import genre
        r = genre.detect_track(track_dir, use_tags=False)
        return {"family": r["family"], "family_score": float(r["family_score"]), "margin": float(r["margin"])}
    except Exception:                      # no analysis files or stems yet: the master falls back to the default band
        return None


# ---- loudness (BS.1770-4) ----------------------------------------------------------------------------------------

def _k_filters(rate: int):
    import pyloudnorm
    return [(f.b, f.a, f.passband_gain) for f in pyloudnorm.Meter(rate)._filters.values()]


def hop_energy(pcm: np.ndarray, rate: int) -> np.ndarray:
    """Mean square of the K-weighted signal per 100 ms hop, summed over channels (stereo weights 1): shape (hops,)."""
    hop = int(round(HOP_S * rate))
    n = len(pcm)
    nh = n // hop                                     # a trailing partial hop is dropped (less than 100 ms)
    out = np.zeros(nh, np.float64)
    if nh == 0:
        return out
    stages = _k_filters(rate)
    ch = pcm.shape[1] if pcm.ndim == 2 else 1
    zi = [[np.zeros(max(len(a), len(b)) - 1) for _ in range(ch)] for b, a, _ in stages]
    step = (CHUNK // hop) * hop
    for a0 in range(0, nh * hop, step):
        a1 = min(nh * hop, a0 + step)
        seg = np.asarray(pcm[a0:a1], np.float64).reshape(a1 - a0, ch)
        y = np.empty_like(seg)
        for c in range(ch):
            x = seg[:, c]
            for k, (b, a, g) in enumerate(stages):
                x, zi[k][c] = lfilter(b, a, x, zi=zi[k][c])
                x = x * g
            y[:, c] = x
        e = (y ** 2).sum(axis=1)
        out[a0 // hop:a1 // hop] = e.reshape(-1, hop).mean(axis=1)
    return out


def _block_loudness(e: np.ndarray, hops: int) -> np.ndarray:
    """LUFS of every window of ``hops`` consecutive hops (400 ms: 4, short-term 3 s: 30)."""
    if len(e) < hops:
        return np.empty(0)
    c = np.concatenate([[0.0], np.cumsum(e)])
    z = (c[hops:] - c[:-hops]) / hops
    return -0.691 + 10.0 * np.log10(np.maximum(z, 1e-12))


def integrated_lufs(e: np.ndarray) -> float | None:
    """Gated integrated loudness from ``hop_energy`` (None for under 400 ms or all-silent audio)."""
    bl = _block_loudness(e, 4)
    if not len(bl):
        return None
    z = 10 ** ((bl + 0.691) / 10)
    keep = bl > ABS_GATE_LUFS
    if not keep.any():
        return None
    rel = -0.691 + 10 * np.log10(z[keep].mean()) - REL_GATE_LU
    keep &= bl > rel
    return float(-0.691 + 10 * np.log10(z[keep].mean())) if keep.any() else None


def max_short_term_lufs(e: np.ndarray) -> float | None:
    """Loudest 3 s window (EBU short-term, ungated); for audio under 3 s the whole of it."""
    sl = _block_loudness(e, min(30, max(1, len(e))))
    return float(sl.max()) if len(sl) else None


# ---- limiter -------------------------------------------------------------------------------------------------------

def _peaks(pcm: np.ndarray) -> np.ndarray:
    """True peak per 32-frame block (4x oversampled), chunked."""
    nb = -(-len(pcm) // BLOCK)
    peaks = np.zeros(nb, np.float32)
    for a in range(0, len(pcm), CHUNK):
        b = min(len(pcm), a + CHUNK)
        tp = _chunk_tp(pcm, a, b)
        k = -(-len(tp) // BLOCK)
        pad = np.zeros(k * BLOCK, np.float32)
        pad[:len(tp)] = tp
        peaks[a // BLOCK:a // BLOCK + k] = pad.reshape(k, BLOCK).max(axis=1)
    return peaks


def limiter_gains(peaks: np.ndarray, ceiling: float, rate: int) -> np.ndarray:
    """Gain per block (<= 1) that keeps ``peaks`` (linear, already pre-gained) under ``ceiling`` (linear).

    The detector is the 4x-oversampled true peak per 32-frame block (``_peaks``). The gain, not the audio, is smoothed:
    a min-hold over the look-ahead (the gain is already down when the peak arrives), then ``ATTACK_STAGES`` cascaded
    moving averages (a smooth ramp, no step), then a release of ``RELEASE_STAGES`` cascaded one-poles (instant attack
    on an already smooth curve, so they never let a peak through). Blocks whose peak is under the ceiling get exactly
    1.0, so audio below the ceiling passes bit-identical."""
    need = np.minimum(1.0, ceiling / np.maximum(peaks, 1e-9)).astype(np.float64)
    if need.min() >= 1.0:
        return need.astype(np.float32)
    la = max(1, int(round(LOOKAHEAD_MS * rate / 1000 / BLOCK)))
    ramp = minimum_filter1d(need, size=2 * la + 1, mode="nearest")      # down from one look-ahead before the peak
    w = max(1, (2 * la) // ATTACK_STAGES + 1)                           # the cascade's support stays inside the min-hold
    for _ in range(ATTACK_STAGES):
        ramp = uniform_filter1d(ramp, size=w, mode="nearest")
    ramp = np.minimum(ramp, need)                                       # a peak is never let through
    rel = float(np.exp(-BLOCK / (RELEASE_MS / RELEASE_STAGES * rate / 1000)))
    g = ramp
    for _ in range(RELEASE_STAGES):
        out = np.empty(len(g))
        cur = 1.0
        for k, t in enumerate(g.tolist()):
            cur = t if t < cur else t + (cur - t) * rel
            out[k] = cur
        g = out
    g = np.where(need >= 1.0, np.minimum(g, 1.0), g)
    return np.where(g > 0.99999, 1.0, g).astype(np.float32)


def quantize16(pcm: np.ndarray, ceiling_dbtp: float = MASTER_CEILING_DBTP, seed: int = 0) -> tuple[np.ndarray, dict]:
    """16-bit PCM with seeded TPDF dither (+-1 LSB triangular), then a final true-peak and clip check.

    Not used by the Mix path (it writes float WAV and MP3); here so any 16-bit export dithers once, last, and re-checks
    the ceiling after quantising. Returns (int16 frames x channels, row)."""
    x = np.asarray(pcm, np.float64) * 32768.0
    for c in range(x.shape[1]):                       # an independent seeded stream per channel
        rng = np.random.default_rng([seed, c])
        x[:, c] += rng.random(len(x)) - rng.random(len(x))
    q = np.clip(np.rint(x), -32768, 32767).astype(np.int16)
    tp = _db(float(_chunk_tp((q / 32768.0).astype(np.float32), 0, len(q)).max(initial=0.0)))
    return q, {"seed": seed, "dither": "TPDF 1 LSB, one seeded stream per channel", "true_peak_dbtp": round(float(tp), 2),
               "ceiling_met": bool(tp <= ceiling_dbtp + 0.05), "clip_count": int(np.count_nonzero(np.abs(q) >= 32767))}


def _hop_gain_sq(g: np.ndarray, hops: int, hop: int) -> np.ndarray:
    """Mean of g^2 over each 100 ms hop (blocks are mapped to the hop that holds their first frame)."""
    idx = np.minimum((np.arange(len(g)) * BLOCK) // hop, hops - 1)
    s = np.bincount(idx, weights=(g.astype(np.float64) ** 2), minlength=hops)
    c = np.bincount(idx, minlength=hops)
    return s / np.maximum(c, 1)


def _predict_lufs(e: np.ndarray, g: np.ndarray, pre_lin: float, hop: int) -> float | None:
    return integrated_lufs(e * (pre_lin ** 2) * _hop_gain_sq(g, len(e), hop))


def _apply(out: np.ndarray, pre_lin: float, g: np.ndarray | None, ceiling: float, buf=None) -> dict:
    """In place: out *= pre_lin * interpolated gain, per-sample clamp at ``ceiling`` (linear). Returns clamp stats."""
    n, nb = len(out), (-(-len(out) // BLOCK))
    clamped = 0
    for i, a in enumerate(range(0, n, CHUNK)):
        b = min(n, a + CHUNK)
        seg = out[a:b]
        if g is not None:
            x = (np.arange(a, b) + 0.5) / BLOCK - 0.5
            gf = np.interp(x, np.arange(nb), g).astype(np.float32) * np.float32(pre_lin)
        else:
            gf = np.full(b - a, pre_lin, np.float32)
        pk = np.abs(seg).max(axis=1) * gf
        over = pk > ceiling
        if over.any():
            gf[over] *= ceiling / pk[over]
            clamped += int(over.sum())
        seg *= gf[:, None]
        if buf is not None and i % 16 == 15:
            buf.drop()
    if buf is not None:
        buf.drop()
    return {"frames_clamped": clamped}


def _true_peak_db(out: np.ndarray, buf=None) -> float:
    best = 0.0
    for i, a in enumerate(range(0, len(out), CHUNK)):
        best = max(best, float(_chunk_tp(out, a, min(len(out), a + CHUNK)).max(initial=0.0)))
        if buf is not None and i % 16 == 15:
            buf.drop()
    return _db(best)


def measure(out: np.ndarray, rate: int, buf=None) -> dict:
    """True peak, integrated LUFS, max short-term LUFS and PLR of ``out`` (frames x channels)."""
    e = hop_energy(out, rate)
    tp = _true_peak_db(out, buf)
    integ, st = integrated_lufs(e), max_short_term_lufs(e)
    return {"true_peak_dbtp": round(float(tp), 2),
            "integrated_lufs": None if integ is None else round(integ, 2),
            "max_short_term_lufs": None if st is None else round(st, 2),
            "plr_db": None if integ is None else round(float(tp - integ), 2)}


# ---- gentle compressor ---------------------------------------------------------------------------------------------

def compressor_gains(peaks: np.ndarray, depth_db: float, rate: int) -> tuple[np.ndarray, dict]:
    """Slow, gentle downward compressor on the block peak curve (the part of the chain that lowers PLR).

    The level detector follows the true-peak blocks with attack ``COMP_ATTACK_MS`` (25 ms, so a kick or snare
    attack passes before the gain moves) and release ``COMP_RELEASE_MS``; the threshold sits ``depth_db`` under
    the 90th percentile of that level; ratio ``COMP_RATIO``; gain reduction capped at ``COMP_MAX_GR_DB``. Returns the
    linear gain per block (<= 1) and its statistics. ``depth_db`` 0 means almost no compression."""
    lvl = 20 * np.log10(np.maximum(peaks.astype(np.float64), 1e-6))
    att = float(np.exp(-BLOCK / (COMP_ATTACK_MS * rate / 1000)))
    rel = float(np.exp(-BLOCK / (COMP_RELEASE_MS * rate / 1000)))
    d = np.empty(len(lvl))
    cur = float(lvl[0]) if len(lvl) else 0.0
    for k, v in enumerate(lvl.tolist()):
        c = att if v > cur else rel
        cur = v + (cur - v) * c
        d[k] = cur
    thr = float(np.percentile(d, 90)) - depth_db
    gr = np.minimum(COMP_MAX_GR_DB, (1.0 - 1.0 / COMP_RATIO) * np.maximum(0.0, d - thr))
    return (10 ** (-gr / 20)).astype(np.float32), {
        "ratio": COMP_RATIO, "attack_ms": COMP_ATTACK_MS, "release_ms": COMP_RELEASE_MS, "depth_db": round(depth_db, 2),
        "threshold_dbfs": round(thr, 2), "max_gain_reduction_db": round(float(gr.max(initial=0.0)), 2),
        "mean_gain_reduction_db": round(float(gr.mean()) if len(gr) else 0.0, 2)}


# ---- transient preservation (heuristic) -------------------------------------------------------------------------------

def _env_1ms(out: np.ndarray, rate: int) -> np.ndarray:
    """Peak magnitude per 1 ms bin (max over channels), chunked."""
    w = max(1, int(round(rate / 1000)))
    nb = len(out) // w
    env = np.empty(nb, np.float32)
    step = (CHUNK // w) * w
    for a in range(0, nb * w, step):
        b = min(nb * w, a + step)
        env[a // w:b // w] = np.abs(np.asarray(out[a:b])).max(axis=1).reshape(-1, w).max(axis=1)
    return env


def find_onsets(env: np.ndarray) -> np.ndarray:
    """Drum-hit-like onsets on a 1 ms peak envelope: a bin at least 3x (9.5 dB) the mean of the 60 ms before it, above
    -40 dBFS and the local maximum of +-30 ms; at most one per 80 ms."""
    n = len(env)
    if n < 400:
        return np.empty(0, int)
    c = np.concatenate([[0.0], np.cumsum(env.astype(np.float64))])
    k = np.arange(80, n - 130)
    before = (c[k - 10] - c[k - 70]) / 60.0
    cand = k[(env[k] > 3.0 * np.maximum(before, 1e-5)) & (env[k] > 0.01)
             & (env[k] >= maximum_filter1d(env, size=61, mode="nearest")[k])]
    keep, last = [], -10 ** 9
    for x in cand.tolist():
        if x - last >= 80:
            keep.append(x)
            last = x
    return np.asarray(keep, int)


def attack_crest_db(env: np.ndarray, onsets: np.ndarray) -> np.ndarray:
    """Per onset: the attack peak (10 ms from the onset) over the RMS of the following body (20-120 ms), in dB."""
    out = np.empty(len(onsets))
    sq = np.concatenate([[0.0], np.cumsum(env.astype(np.float64) ** 2)])
    for i, k in enumerate(onsets.tolist()):
        peak = float(env[max(0, k - 5):k + 11].max())
        body = np.sqrt(max((sq[k + 121] - sq[k + 21]) / 100.0, 1e-12))
        out[i] = 20 * np.log10(max(peak, 1e-6) / body)
    return out


TRANSIENT_MEDIAN_MIN_DB = -1.0   # heuristic thresholds, the author's, not validated by listening:
TRANSIENT_P10_MIN_DB = -2.5      # ~1 dB of attack-to-body ratio is near what a listener notices as a duller hit


def transient_row(before_crest: np.ndarray, onsets: np.ndarray, after_env: np.ndarray) -> dict:
    """Attack-to-body crest change over the same drum hits before and after the master (after - before, dB)."""
    if len(onsets) < 5:
        return {"hits": int(len(onsets)), "checked": False, "ok": True, "reason": "fewer than 5 drum-like onsets found"}
    d = attack_crest_db(after_env, onsets) - before_crest
    med, p10 = float(np.median(d)), float(np.percentile(d, 10))
    return {"hits": int(len(onsets)), "checked": True, "median_crest_change_db": round(med, 2),
            "p10_crest_change_db": round(p10, 2), "thresholds_db": [TRANSIENT_MEDIAN_MIN_DB, TRANSIENT_P10_MIN_DB],
            "ok": bool(med >= TRANSIENT_MEDIAN_MIN_DB and p10 >= TRANSIENT_P10_MIN_DB),
            "method": "attack peak (10 ms) over body RMS (20-120 ms) on 1 ms peak bins, same onsets before and after",
            "limits": "heuristic: thresholds are the author's judgement; onset finder is a simple envelope rule"}


# ---- spectral balance and matched-loudness A/B (automated acceptance) ---------------------------------------------

BAND_EDGES_HZ = (20, 60, 120, 250, 500, 1000, 2000, 4000, 8000, 16000)
SPECTRAL_DRIFT_MAX_DB = 1.5      # heuristic, the author's: octave-band balance moving more than this is audible as a tone change
AB_SECONDS = 20.0                # the loudest stretch compared at matched loudness
AB_PEAK_REDUCTION_MAX_DB = 6.0   # heuristic: net crest reduction by the processing, at equal loudness, in that stretch


def band_levels_db(pcm: np.ndarray, rate: int, buf=None) -> np.ndarray:
    """Long-term power per octave-ish band (``BAND_EDGES_HZ``), dB, from Hann-windowed 32768-frame mono blocks."""
    win = np.hanning(32768)
    freqs = np.fft.rfftfreq(32768, 1.0 / rate)
    acc = np.zeros(len(freqs))
    for i, a in enumerate(range(0, len(pcm) - 32768 + 1, 32768)):
        x = np.asarray(pcm[a:a + 32768], np.float64).mean(axis=1) * win
        acc += np.abs(np.fft.rfft(x)) ** 2
        if buf is not None and i % 64 == 63:
            buf.drop()
    out = []
    for lo, hi in zip(BAND_EDGES_HZ[:-1], BAND_EDGES_HZ[1:]):
        m = (freqs >= lo) & (freqs < hi)
        out.append(10 * np.log10(max(float(acc[m].sum()), 1e-20)))
    return np.asarray(out)


def spectral_row(before: np.ndarray, after: np.ndarray) -> dict:
    """Band balance change after removing the overall level change (the median band difference): per band dB."""
    if not np.isfinite(before).all() or before.max() < -150:
        return {"checked": False, "ok": True, "reason": "audio too short or silent for a spectrum"}
    d = after - before
    drift = d - float(np.median(d))
    worst = float(np.abs(drift).max())
    return {"checked": True, "bands_hz": list(BAND_EDGES_HZ), "drift_db": [round(float(x), 2) for x in drift],
            "max_abs_drift_db": round(worst, 2), "threshold_db": SPECTRAL_DRIFT_MAX_DB, "ok": bool(worst <= SPECTRAL_DRIFT_MAX_DB),
            "method": "long-term octave-band power before vs after, level change removed (median band difference)",
            "limits": "heuristic threshold; whole-track average, so a change confined to a few seconds can hide in it"}


def loudest_section(e: np.ndarray, rate: int, seconds: float = AB_SECONDS) -> tuple[int, int] | None:
    """Frame range of the loudest ``seconds`` (by the summed K-weighted energy per 100 ms hop); None if too short."""
    hop = int(round(HOP_S * rate))
    k = int(round(seconds / HOP_S))
    if len(e) < k:
        return None
    c = np.concatenate([[0.0], np.cumsum(e)])
    i = int(np.argmax(c[k:] - c[:-k]))
    return i * hop, (i + k) * hop


def ab_row(section_before: np.ndarray, section_after: np.ndarray, rate: int) -> dict:
    """The processing change at equal loudness: the original section scaled to the mastered section's loudness against
    the mastered section. ``peak_reduction_db`` > 0: the processing took that much off the peaks (crest reduction)."""
    ea, eb = hop_energy(section_before, rate), hop_energy(section_after, rate)
    la, lb = integrated_lufs(ea), integrated_lufs(eb)
    if la is None or lb is None:
        return {"checked": False, "ok": True, "reason": "section silent or too short"}
    m = lb - la
    a = section_before * np.float32(10 ** (m / 20))
    tpa, tpb = _db(float(_chunk_tp(a, 0, len(a)).max())), _db(float(_chunk_tp(section_after, 0, len(section_after)).max()))
    red = float(tpa - tpb)
    crest_a = onset_crest_median(section_before, rate)
    return {"checked": True, "matched_gain_db": round(float(m), 2), "original_peak_at_matched_loudness_dbtp": round(float(tpa), 2),
            "mastered_peak_dbtp": round(float(tpb), 2), "peak_reduction_db": round(red, 2),
            "loudness_lufs": round(float(lb), 2), "max_allowed_db": AB_PEAK_REDUCTION_MAX_DB,
            "ok": bool(red <= AB_PEAK_REDUCTION_MAX_DB),
            "method": f"loudest {AB_SECONDS:g} s: original scaled to the mastered section's integrated LUFS vs the mastered section",
            "limits": "heuristic threshold; one section, not the whole track"} | ({"original_attack_crest_db": crest_a} if crest_a is not None else {})


def onset_crest_median(pcm: np.ndarray, rate: int) -> float | None:
    env = _env_1ms(pcm, rate)
    on = find_onsets(env)
    return round(float(np.median(attack_crest_db(env, on))), 2) if len(on) >= 5 else None


# ---- the master -----------------------------------------------------------------------------------------------------

def sanitize(out: np.ndarray, buf=None) -> dict:
    """Stage guard, in place: NaN and +-inf become 0 and clamp to +-1e3 (so the loudness maths cannot poison), then any
    static DC offset (per-channel mean over 1e-4 of full scale) is removed. Returns what it did."""
    bad, n = 0, len(out)
    total = np.zeros(out.shape[1])
    for a in range(0, n, CHUNK):
        seg = out[a:a + CHUNK]
        nb = int(np.count_nonzero(~np.isfinite(seg)))
        if nb:
            seg[:] = np.nan_to_num(seg, nan=0.0, posinf=0.0, neginf=0.0)
            bad += nb
        total += np.asarray(seg, np.float64).sum(axis=0)
    dc = total / max(n, 1)
    removed = bool(np.abs(dc).max(initial=0.0) > 1e-4)
    if removed:
        for a in range(0, n, CHUNK):
            out[a:a + CHUNK] -= dc.astype(np.float32)
    if buf is not None:
        buf.drop()
    return {"non_finite_samples": bad, "dc_offset": [round(float(x), 6) for x in dc], "dc_removed": removed}


def clip_count(out: np.ndarray, buf=None) -> int:
    """Samples at or over full scale (|x| >= 0.9999)."""
    n = 0
    for i, a in enumerate(range(0, len(out), CHUNK)):
        n += int(np.count_nonzero(np.abs(np.asarray(out[a:a + CHUNK])) >= 0.9999))
        if buf is not None and i % 16 == 15:
            buf.drop()
    return n


def _evaluate(e, peaks, comp, depth, pre_db, work_lin, rate, hop):
    """Block gains and the predicted (true peak dB, LUFS) for compressor depth ``depth`` and pre-gain ``pre_db``."""
    gc, crow = comp(depth)
    pre_lin = float(10 ** (pre_db / 20))
    g = limiter_gains(peaks * gc * pre_lin, work_lin, rate)
    tot = (gc * g).astype(np.float32)
    return tot, g, crow, _predict_lufs(e, tot, pre_lin, hop)


def master_buffer(out: np.ndarray, rate: int, family: str | None = None, ceiling_dbtp: float = MASTER_CEILING_DBTP,
                  buf=None) -> dict:
    """Master ``out`` (float32, frames x channels) in place to the ceiling and the PLR band of ``family``.

    Gain and a gentle compressor do the work; the limiter is a safety catch capped at ``LIMITER_CAP_DB`` of gain
    reduction at the peak. When the band cannot be reached inside those caps the PLR stays higher and the report
    says ``plr_met: false`` (never passed). Returns the report row."""
    tgt = plr_target(family)
    lo, hi, aim = tgt["plr_lo_db"], tgt["plr_hi_db"], tgt["aim_db"]
    guard = sanitize(out, buf)
    work = ceiling_dbtp - MARGIN_DB                      # the limiter's ceiling; the check below uses the real one
    work_lin = float(10 ** (work / 20))
    hop = int(round(HOP_S * rate))
    e = hop_energy(out, rate)
    l_in = integrated_lufs(e)
    peaks = _peaks(out)
    tp_in = _db(float(peaks.max(initial=0.0)))
    env_b = _env_1ms(out, rate)
    onsets = find_onsets(env_b)
    crest_b = attack_crest_db(env_b, onsets) if len(onsets) else np.empty(0)
    del env_b
    clips_in = clip_count(out, buf)
    bands_b = band_levels_db(out, rate, buf)
    sec = loudest_section(e, rate)
    sec_before = np.array(out[sec[0]:sec[1]], np.float32) if sec else None
    row = {"target": tgt, "ceiling_dbtp": ceiling_dbtp, "guard": guard, "input": {
        "true_peak_dbtp": round(float(tp_in), 2), "integrated_lufs": None if l_in is None else round(l_in, 2),
        "plr_db": None if l_in is None else round(float(tp_in - l_in), 2), "clip_count": clips_in},
        "method": ("BS.1770 K-weighted loudness; PLR = true peak - integrated LUFS (not the TT DR meter); gain, then a "
                   f"{COMP_RATIO:g}:1 compressor (attack {COMP_ATTACK_MS:g} ms, release {COMP_RELEASE_MS:g} ms), then a "
                   f"safety limiter (look-ahead {LOOKAHEAD_MS:g} ms ramp, release {RELEASE_MS:g} ms) capped at "
                   f"{LIMITER_CAP_DB:g} dB of reduction; bisection on compressor depth, then on pre-gain"),
        "limits": ("loudness is predicted from the energy per 100 ms and the mean squared gain, then measured again; "
                   "genre family -> band is the author's mapping; transient thresholds are heuristic; "
                   "not validated by listening")}
    if l_in is None or tp_in < -90.0:
        row.update(mode="none", plr_met=False, ceiling_met=True, clip_count=clips_in, automated_checks_passed=False,
                   failed_checks=["nothing to master: silent or under 400 ms"],
                   reasons=["silent or under 400 ms: nothing to master"], **measure(out, rate, buf))
        return row
    plr_in = tp_in - l_in
    reasons: list[str] = []
    g = None
    crow = {"max_gain_reduction_db": 0.0, "mean_gain_reduction_db": 0.0}
    passes, depth = 0, 0.0
    pre_db = work - tp_in                                # the pure gain that puts the peak at the working ceiling
    if plr_in <= aim + TOLERANCE_DB:                     # inside or below the band: one gain, nothing else
        mode = "gain"
    else:
        mode = "dynamics"
        gc_cache: dict[float, tuple] = {}

        def comp(dep):
            if dep not in gc_cache:
                gc_cache[dep] = compressor_gains(peaks, dep, rate)
            return gc_cache[dep]

        def run(dep, pre):
            nonlocal passes
            passes += 1
            return _evaluate(e, peaks, comp, dep, pre, work_lin, rate, hop)

        def pre_cap(dep):                                # the pre-gain at which the limiter takes exactly the cap
            gc, _ = comp(dep)
            return work - _db(float((peaks * gc).max(initial=1e-9))) + LIMITER_CAP_DB

        def plr_of(res):
            return None if res[3] is None else work - res[3]

        # 1. as much pre-gain as the limiter cap allows, compressor off: is the band already reached?
        pre_db = pre_cap(0.0)
        res = run(0.0, pre_db)
        if plr_of(res) is not None and plr_of(res) > aim:
            # 2. more compression (depth) at the capped pre-gain, bisection on a monotone curve
            a, b = 0.0, COMP_MAX_DEPTH_DB
            best = res
            for _ in range(MAX_PASSES):
                depth = (a + b) / 2
                pre_db = pre_cap(depth)
                r = run(depth, pre_db)
                if plr_of(r) is None:
                    break
                best = r
                if abs(plr_of(r) - aim) <= TOLERANCE_DB / 2:
                    break
                a, b = (depth, b) if plr_of(r) > aim else (a, depth)
            res = best
        elif plr_of(res) is not None:
            # 3. already denser than the aim at the cap: back the pre-gain off until PLR = aim (less limiting)
            a, b = work - _db(float(peaks.max(initial=1e-9))), pre_db
            depth = 0.0
            for _ in range(MAX_PASSES):
                pre_db = (a + b) / 2
                r = run(0.0, pre_db)
                if plr_of(r) is None:
                    break
                res = r
                if abs(plr_of(r) - aim) <= TOLERANCE_DB / 2:
                    break
                a, b = (a, pre_db) if plr_of(r) < aim else (pre_db, b)
        tot, g, crow, _ = res
        pre_db = float(pre_db)
        if res[3] is None:
            mode = "gain"
            g = None
            pre_db = work - tp_in
    pre_lin = float(10 ** (pre_db / 20))
    stats = _apply(out, pre_lin, tot if mode == "dynamics" else None, work_lin, buf)
    after = measure(out, rate, buf)
    if after["true_peak_dbtp"] > ceiling_dbtp:           # inter-sample overshoot between the blocks: trim, never exceed
        trim = ceiling_dbtp - 0.02 - after["true_peak_dbtp"]
        _apply(out, float(10 ** (trim / 20)), None, work_lin, buf)
        after = measure(out, rate, buf)
    plr = after["plr_db"]
    clips = clip_count(out, buf)
    trow = transient_row(crest_b, onsets, _env_1ms(out, rate)) if len(onsets) else \
        {"hits": 0, "checked": False, "ok": True, "reason": "no drum-like onsets found"}
    if mode == "gain" and plr is not None and plr < lo:
        reasons.append(f"the mix arrives with PLR {plr:.1f} dB, already under the {lo:g} dB floor; not expanded")
    if plr is not None and plr > hi:
        reasons.append(f"target not met: PLR {plr:.1f} dB is over the {hi:g} dB top of the band; reaching it would need "
                       f"more than {LIMITER_CAP_DB:g} dB of limiting or {COMP_MAX_GR_DB:g} dB of compression, which "
                       "would flatten the transients, so the PLR stays higher")
    if not trow["ok"]:
        reasons.append("transients: the attack-to-body ratio of drum hits fell past the heuristic threshold")
    lim = {} if g is None else {"cap_db": LIMITER_CAP_DB, "max_gain_reduction_db": round(float(-_db(float(g.min(initial=1.0)))), 2),
                                "mean_gain_reduction_db": round(float(np.mean(-20 * np.log10(np.maximum(g, 1e-6)))), 3),
                                "fraction_limited": round(float(np.mean(g < 0.999)), 5)}
    spec = spectral_row(bands_b, band_levels_db(out, rate, buf))
    ab = ab_row(sec_before, np.array(out[sec[0]:sec[1]], np.float32), rate) if sec else \
        {"checked": False, "ok": True, "reason": f"under {AB_SECONDS:g} s"}
    limiter_ok = bool(g is None or lim["max_gain_reduction_db"] <= LIMITER_CAP_DB + 0.05)
    checks = {"clip_count_zero": clips == 0, "true_peak_under_ceiling": bool(after["true_peak_dbtp"] <= ceiling_dbtp),
              "plr_in_band": bool(plr is not None and lo <= plr <= hi), "limiter_within_cap": limiter_ok,
              "transients_preserved": bool(trow["ok"]), "spectral_balance_kept": bool(spec["ok"]),
              "matched_loudness_ab_ok": bool(ab["ok"])}
    gates = ("clip_count_zero", "true_peak_under_ceiling", "transients_preserved")   # delivery gates; the rest are targets
    row.update(gates_passed=all(checks[k] for k in gates), gates=list(gates),
               targets_met=all(v for k, v in checks.items() if k not in gates),
               mode=mode, passes=passes, pre_gain_db=round(float(pre_db), 2), **after,
               ceiling_met=bool(after["true_peak_dbtp"] <= ceiling_dbtp and clips == 0),
               plr_met=bool(plr is not None and lo <= plr <= hi), clip_count=clips,
               compressor=crow if mode == "dynamics" else None, limiter=lim or None,
               max_gain_reduction_db=lim.get("max_gain_reduction_db", 0.0),
               fraction_limited=lim.get("fraction_limited", 0.0),
               frames_clamped=stats["frames_clamped"], transients=trow, spectral=spec, matched_loudness_ab=ab,
               checks=checks, automated_checks_passed=all(checks.values()),
               failed_checks=[k for k, v in checks.items() if not v], reasons=reasons,
               loudness_note="loudness is a result of the ceiling and the PLR band, not a target")
    return row
