"""Meter-style measurements: loudness, peaks, dynamics, spectral balance, stereo, noise floor. No model needed.

Every function here is plain DSP on a ``Clip``. ``METHODS`` says, for each reported field, how it is measured and
where it stops being reliable; ``describe`` copies those strings into its output so an agent never sees a bare number.
"""
from __future__ import annotations

import numpy as np
from scipy.signal import resample_poly, welch

from ..loudness import k_filters, k_weight
from .audio import RATE, Clip
from .words import r

SUB_S = 0.1                               # loudness sub-block: BS.1770 400 ms blocks and 3 s windows are sums of these
BANDS = (("sub", 20, 60), ("bass", 60, 250), ("low_mid", 250, 500), ("mid", 500, 2000),
         ("upper_mid", 2000, 4000), ("presence", 4000, 6000), ("brilliance", 6000, 12000), ("air", 12000, 20000))
EMPTY_LEVEL_DBFS = -95.0                  # a band whose power is below this reads as empty
EMPTY_SHARE_DB = -75.0                    # ... or whose share of the total power is below this
WEAK_SHARE_DB = -60.0

METHODS = {
    "loudness.integrated_lufs": {
        "method": "ITU-R BS.1770 K-weighting (lean.loudness filters), 400 ms blocks, absolute gate -70 LUFS and "
                  "relative gate -10 LU",
        "limits": "mono input is counted as the same signal on both speakers (about +3 LU over a single-channel "
                  "reading); below 0.4 s there is no reading"},
    "loudness.lra_lu": {
        "method": "EBU R128 loudness range: 10th to 95th percentile of 3 s short-term loudness above a -20 LU gate",
        "limits": "needs at least 3 s; speech-oriented gate, so it understates swings in very sparse music"},
    "loudness.true_peak_dbtp": {
        "method": "4x oversampling (polyphase) around the 64 highest sample peaks of each channel",
        "limits": "a lossy file decoded here includes the codec overshoot; the value is from our own decode"},
    "dynamics.crest_db": {
        "method": "sample peak minus RMS of the whole clip, in dB",
        "limits": "one number for the whole clip; a single click can dominate it"},
    "dynamics.plr_db": {
        "method": "true peak minus integrated loudness (peak-to-loudness ratio)",
        "limits": "low (under about 8) usually means heavy limiting; depends on the mastering target"},
    "balance.bands": {
        "method": "Welch power spectrum of the mono mix (8192-point Hann), power summed in 8 bands from 20 Hz to 20 kHz; "
                  "share_db is the band's power relative to the total",
        "limits": "bands have different widths, so a falling share with frequency is normal for music; the 'empty' "
                  "and 'weak' labels use first-guess thresholds (below -95 dBFS or -75 dB share is empty, "
                  "below -60 dB share is weak), not calibrated ones"},
    "balance.bandwidth_hz": {
        "method": "highest 1/3-octave band whose level is within 70 dB of the loudest 1/3-octave band",
        "limits": "dither or codec noise can lift it; a hard stop near 16 kHz usually means a lossy source"},
    "balance.spectral_centre_hz": {
        "method": "power-weighted mean of log2(frequency) over active frames (above -50 dB of the loudest), "
                  "converted back to Hz",
        "limits": "a brightness centre of mass, not a pitch; a loud bass line pulls it down"},
    "stereo": {
        "method": "mid = (L+R)/2, side = (L-R)/2; side-to-mid power ratio and L/R correlation",
        "limits": "a mono file was duplicated to two channels here, so it reads as mono by construction"},
    "noise_floor": {
        "method": "10th percentile of 50 ms frame levels, and the share of frames that are exact digital silence",
        "limits": "in dense music there are no gaps, so the 10th percentile is the quietest passage, not a room floor"},
}


# --------------------------------------------------------------------------------------------- loudness
class LoudnessTrack:
    """K-weighted power per 100 ms sub-block; any BS.1770 window is a mean of consecutive sub-blocks."""

    def __init__(self, power: np.ndarray):
        self.power = power                # channel-summed mean square per sub-block (float64)

    def lufs_of(self, mean_power) -> np.ndarray | float:
        return -0.691 + 10.0 * np.log10(np.maximum(mean_power, 1e-12))

    def windowed(self, sub_blocks: int) -> np.ndarray:
        """Mean power of every ``sub_blocks`` consecutive sub-blocks, hop one sub-block."""
        p = self.power
        if len(p) < sub_blocks:
            return np.empty(0)
        c = np.concatenate(([0.0], np.cumsum(p)))
        return (c[sub_blocks:] - c[:-sub_blocks]) / sub_blocks

    def over(self, t0: float, t1: float) -> float | None:
        """Mean-power loudness of [t0, t1) in LUFS (ungated), None for an empty span."""
        a, b = int(t0 / SUB_S), max(int(t0 / SUB_S) + 1, int(round(t1 / SUB_S)))
        seg = self.power[a:b]
        return float(self.lufs_of(seg.mean())) if len(seg) else None

    def integrated(self) -> float | None:
        blocks = self.windowed(4)
        if not len(blocks):
            return None
        loud = self.lufs_of(blocks)
        keep = blocks[loud > -70.0]
        if not len(keep):
            return None
        gate = self.lufs_of(keep.mean()) - 10.0
        keep = blocks[loud > max(-70.0, gate)]
        return float(self.lufs_of(keep.mean())) if len(keep) else None

    def short_term(self) -> np.ndarray:
        return self.lufs_of(self.windowed(30))

    def lra(self) -> float | None:
        st = self.short_term()
        st = st[st > -70.0]
        if len(st) < 2:
            return None
        gate = self.lufs_of(np.mean(10 ** ((st + 0.691) / 10))) - 20.0
        st = st[st > gate]
        return float(np.percentile(st, 95) - np.percentile(st, 10)) if len(st) >= 2 else None


def loudness_track(clip: Clip) -> LoudnessTrack:
    if "loud" in clip.cache:
        return clip.cache["loud"]
    sub = int(round(SUB_S * RATE))
    chunk = sub * 300                     # 30 s
    zi: list = [None] * len(k_filters(RATE))
    out = []
    x = clip.stereo.astype(np.float64)
    for a in range(0, len(x), chunk):
        y = k_weight(x[a:a + chunk], RATE, zi)
        n = len(y) // sub
        if n:
            out.append((y[:n * sub] ** 2).reshape(n, sub, 2).mean(axis=1).sum(axis=1))
        if len(y) % sub and a + chunk >= len(x):          # keep the last partial sub-block, scaled to a mean
            tail = y[n * sub:]
            out.append(np.array([(tail ** 2).mean(axis=0).sum()]))
    track = LoudnessTrack(np.concatenate(out) if out else np.empty(0))
    clip.cache["loud"] = track
    return track


def true_peak_dbtp(stereo: np.ndarray, n_peaks: int = 64, half: int = 64) -> float:
    best = 0.0
    for ch in range(stereo.shape[1]):
        x = stereo[:, ch]
        top = np.argpartition(np.abs(x), -min(n_peaks, len(x)))[-min(n_peaks, len(x)):]
        for i in top:
            seg = x[max(0, i - half):i + half]
            if len(seg) > 8:
                best = max(best, float(np.abs(resample_poly(seg.astype(np.float64), 4, 1)).max()))
    best = max(best, float(np.abs(stereo).max()))
    return 20.0 * np.log10(max(best, 1e-9))


def levels(clip: Clip) -> dict:
    x = clip.stereo
    peak = float(np.abs(x).max())
    rms = float(np.sqrt(np.mean(np.square(x, dtype=np.float64))))
    track = loudness_track(clip)
    integ = track.integrated()
    tp = true_peak_dbtp(x)
    peak_db = 20 * np.log10(max(peak, 1e-9))
    rms_db = 20 * np.log10(max(rms, 1e-9))
    return {
        "loudness": {"integrated_lufs": r(integ), "lra_lu": r(track.lra()),
                     "short_term_max_lufs": r(float(track.short_term().max())) if len(track.short_term()) else None,
                     "true_peak_dbtp": r(tp), "sample_peak_dbfs": r(peak_db), "rms_dbfs": r(rms_db)},
        "dynamics": {"crest_db": r(peak_db - rms_db), "plr_db": r(tp - integ) if integ is not None else None,
                     "clipped_sample_share": r(float(np.mean(np.abs(x) >= 0.999)), 6)},
    }


# --------------------------------------------------------------------------------------------- spectrum
def spectro(clip: Clip, n_fft: int = 2048, hop: int = 1024) -> dict:
    """Power spectrogram of the mono mix (frames, bins), cached on the clip."""
    key = ("spectro", n_fft, hop)
    if key not in clip.cache:
        x = clip.mono
        if len(x) < n_fft:
            x = np.pad(x, (0, n_fft - len(x)))
        n = 1 + (len(x) - n_fft) // hop
        win = np.hanning(n_fft).astype(np.float32)
        idx = np.arange(n_fft)[None, :] + hop * np.arange(n)[:, None]
        # frame in blocks of 512 so a long clip never builds one huge (n, n_fft) float64 array
        power = np.empty((n, n_fft // 2 + 1), np.float32)
        for a in range(0, n, 512):
            fr = x[idx[a:a + 512]] * win
            power[a:a + 512] = (np.abs(np.fft.rfft(fr, axis=1)) ** 2).astype(np.float32)
        power /= (win ** 2).sum()
        clip.cache[key] = {"power": power, "freqs": np.fft.rfftfreq(n_fft, 1.0 / RATE),
                           "times": (np.arange(n) * hop + n_fft / 2) / RATE, "hop": hop}
    return clip.cache[key]


def band_masks(freqs: np.ndarray) -> dict[str, np.ndarray]:
    return {name: (freqs >= lo) & (freqs < hi) for name, lo, hi in BANDS}


def balance(clip: Clip) -> dict:
    x = clip.mono.astype(np.float64)
    nper = min(8192, len(x))
    f, psd = welch(x, RATE, window="hann", nperseg=nper, noverlap=nper // 2, scaling="density")
    df = f[1] - f[0]
    total = float(psd[1:].sum() * df) + 1e-30
    rows, empty, weak = [], [], []
    for name, lo, hi in BANDS:
        m = (f >= lo) & (f < hi)
        p = float(psd[m].sum() * df) + 1e-30
        level, share = 10 * np.log10(p), 10 * np.log10(p / total)
        status = "empty" if (level < EMPTY_LEVEL_DBFS or share < EMPTY_SHARE_DB) else \
            "weak" if share < WEAK_SHARE_DB else "present"
        (empty if status == "empty" else weak if status == "weak" else []).append(name)
        rows.append({"name": name, "range_hz": [lo, hi], "level_dbfs": r(level), "share_db": r(share), "status": status})
    # 1/3-octave levels for the bandwidth reading
    centres = 1000.0 * 2.0 ** (np.arange(-17, 14) / 3.0)             # 31 Hz .. 20 kHz
    third = []
    for c in centres:
        m = (f >= c / 2 ** (1 / 6)) & (f < c * 2 ** (1 / 6))
        third.append(10 * np.log10(float(psd[m].sum() * df) + 1e-30) if m.any() else -300.0)
    third = np.array(third)
    ok = np.where(third >= third.max() - 70.0)[0]
    bandwidth = float(centres[ok[-1]] * 2 ** (1 / 6)) if len(ok) else None
    bandwidth = min(bandwidth, RATE / 2) if bandwidth else None
    # brightness: log-frequency centre of mass over active frames
    sp = spectro(clip)
    fr_pow = sp["power"][:, 1:].sum(axis=1)
    active = fr_pow > fr_pow.max() * 1e-5
    lf = np.log2(np.maximum(sp["freqs"][1:], 1.0))
    w = sp["power"][active][:, 1:].astype(np.float64)
    centre = float(2 ** ((w * lf).sum() / max(w.sum(), 1e-30))) if active.any() else None
    return {"bands": rows, "empty_bands": empty, "weak_bands": weak, "bandwidth_hz": r(bandwidth, 0),
            "spectral_centre_hz": r(centre, 0), "total_power_dbfs": r(10 * np.log10(total))}


# --------------------------------------------------------------------------------------------- stereo, floor
def stereo(clip: Clip) -> dict:
    left, right = clip.stereo[:, 0].astype(np.float64), clip.stereo[:, 1].astype(np.float64)
    mid, side = (left + right) / 2, (left - right) / 2
    pm, ps = float(np.mean(mid ** 2)) + 1e-30, float(np.mean(side ** 2)) + 1e-30
    s2m = 10 * np.log10(ps / pm)
    corr = float(np.corrcoef(left, right)[0, 1]) if left.std() > 1e-9 and right.std() > 1e-9 else 1.0
    return {"side_to_mid_db": r(max(s2m, -120.0)), "lr_correlation": r(corr, 3), "mono": bool(s2m < -60.0),
            "source_channels": clip.source_channels}


def noise_floor(clip: Clip, frame_s: float = 0.05) -> dict:
    n = int(frame_s * RATE)
    x = clip.mono
    k = len(x) // n
    if k < 2:
        return {"quiet_frames_dbfs": None, "digital_silence_frame_share": None, "informative": False}
    fr = x[:k * n].reshape(k, n).astype(np.float64)
    rms = 20 * np.log10(np.sqrt(np.mean(fr ** 2, axis=1)) + 1e-9)
    digital = float(np.mean(np.abs(fr).max(axis=1) < 1e-6))
    p10 = float(np.percentile(rms, 10))
    median = float(np.median(rms))
    return {"quiet_frames_dbfs": r(p10), "digital_silence_frame_share": r(digital, 3),
            "informative": bool(median - p10 > 12.0 or digital > 0.01)}


def measure_all(clip: Clip) -> dict:
    out = levels(clip)
    out["balance"] = balance(clip)
    out["stereo"] = stereo(clip)
    out["noise_floor"] = noise_floor(clip)
    return out
