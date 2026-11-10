"""Stem-quality judge: is a drums / vocals / melody separation of a song clean?

``python -m djai.lean.ears.stemcheck MIX DRUMS VOCALS MELODY [--asr asr.json]``
``check(mix, drums, vocals, melody, rate, words=None)`` -> report (verdict, score, findings, numbers).

Works on any separator's output with no reference stems and no services. Same finding style as the other
critics (severity, confidence, timestamp, plain note); both are heuristic scales, not probabilities.

* **Sum and time**: residual of the stems' sum against the mix; lag of the set and of each stem; drift.
* **Leak matrix** (``coherent_leak``): how much of each stem is inside each other stem, as a level.
* **Voice in drums, no waveform match**: louder on the vocal's partials (``ridge_contrast``); drum stem
  quiet frames sung vs unsung, from word timings or the vocal stem's ridges (``sung_vs_unsung``).
* **Melody in drums**: sustained partials and between-hit tonal share (``tonal_in_drums``).
* **Drums in melody**: energy the melody gains on the drum hits (``hit_leak``).
* **Vocal stem**: floor in unsung parts (``vocal_floor``), musical noise (``musical_noise``).
* **Artefacts**: chopped hits, pre-echo, gating on and off.

Thresholds and their calibration against known truth: ``THRESHOLDS`` and ``tools/qa/stembench``.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from scipy.ndimage import binary_dilation, binary_opening, maximum_filter, uniform_filter, uniform_filter1d
from scipy.signal import find_peaks, stft

from .. import SAMPLE_RATE
from ..audio_io import load
from .common import SR, Finding, band, resample, to_mono
from .report import BLOCK, effective, score_of

N_FFT, HOP = 2048, 512         # 93 ms / 23 ms at the 22.05 kHz analysis rate
FPS = SR / HOP


def power_db(p, floor=1e-14):
    """Power (mean square) to dB, 10 log10, floored so silence stays finite. Amplitude levels are 20 log10."""
    return 10.0 * np.log10(np.maximum(p, floor))


def _p(x) -> float:
    return float(np.mean(np.square(x, dtype=np.float64))) if len(x) else 0.0


def _r(v, k=2):
    return None if v is None or not np.isfinite(v) else round(float(v), k)


# --------------------------------------------------------------------------- alignment and sum
def lag_of(ref: np.ndarray, y: np.ndarray, rate: int, max_lag: int = 8192) -> tuple[int, float]:
    """Samples ``y`` is late against ``ref`` (partially whitened xcorr, so the peak is sharp),
    and the waveform correlation at that lag."""
    n = min(len(ref), len(y))
    if n < 64:
        return 0, 0.0
    a, b = np.asarray(ref[:n], np.float64), np.asarray(y[:n], np.float64)
    size = 1 << int(np.ceil(np.log2(2 * n)))
    C = np.fft.rfft(b, size) * np.conj(np.fft.rfft(a, size))
    xc = np.fft.irfft(C / (np.abs(C) ** 0.7 + 1e-12), size)
    max_lag = min(max_lag, n // 2)
    lags = np.concatenate((np.arange(0, max_lag + 1), np.arange(-max_lag, 0)))
    L = int(lags[np.argmax(np.concatenate((xc[:max_lag + 1], xc[-max_lag:])))])
    a2, b2 = (a[:n - L], b[L:]) if L >= 0 else (a[-L:], b[:n + L])
    return L, float(np.dot(a2, b2) / (np.sqrt(np.dot(a2, a2) * np.dot(b2, b2)) + 1e-20))


def _shift(y: np.ndarray, L: int, n: int) -> np.ndarray:
    """``y`` with its lag ``L`` removed, exactly ``n`` frames."""
    z = np.zeros(n, y.dtype)
    src = y[L:] if L >= 0 else y
    at = 0 if L >= 0 else -L
    m = max(0, min(len(src), n - at))
    z[at:at + m] = src[:m]
    return z


def alignment(mix, stems: dict, rate: int) -> dict:
    """Lag of the stem sum and of each stem against the mix, on the middle minute, and the sum's lag
    near the start and the end of the song (a difference = drift, wrong rate or stretched stems)."""
    n = min(len(mix), *(len(v) for v in stems.values()))
    w = min(n, 60 * rate)
    a = (n - w) // 2
    s = sum(v[:n] for v in stems.values())
    L, corr = lag_of(mix[a:a + w], s[a:a + w], rate)
    per = {k: lag_of(mix[a:a + w], v[a:a + w], rate) for k, v in stems.items()}
    w2 = min(n // 3, 30 * rate)
    drift = None
    if w2 > 5 * rate:
        drift = lag_of(mix[n - w2:n], s[n - w2:n], rate)[0] - lag_of(mix[:w2], s[:w2], rate)[0]
    return {"sum_lag": L, "sum_corr": corr, "drift": drift,
            "stem_lag": {k: v[0] for k, v in per.items()}, "stem_corr": {k: v[1] for k, v in per.items()}}


def sum_check(mix, stems: dict, rate: int) -> dict:
    """Residual of (stems - mix) re the mix, whole song and worst 5 s; level ratio of the sum."""
    n = min(len(mix), *(len(v) for v in stems.values()))
    s = sum(v[:n] for v in stems.values())
    r = s - mix[:n]
    b = 5 * rate
    edges = range(0, max(1, n - b + 1), b)
    worst = max(((_p(r[i:i + b]) / (_p(mix[i:i + b]) + 1e-14), i) for i in edges if _p(mix[i:i + b]) > 1e-7),
                default=(0.0, 0))
    return {"residual_db": power_db(_p(r) / (_p(mix[:n]) + 1e-14)), "worst_5s_db": power_db(worst[0]), "worst_s": worst[1] / rate,
            "gain_db": power_db(_p(s) / (_p(mix[:n]) + 1e-14))}


# --------------------------------------------------------------------------- TF helpers
def _tf(x):
    return stft(np.asarray(x, np.float32), SR, nperseg=N_FFT, noverlap=N_FFT - HOP, boundary=None, padded=False)[2]


def _bin(hz, n_fft=N_FFT):
    return int(round(hz * n_fft / SR))


def hits_of(x: np.ndarray, rate: int, min_gap_s: float = 0.06, rel: float = 0.05) -> np.ndarray:
    """Attack sample positions of a drum stem: peaks in the rise of a 5 ms energy envelope (1 ms hop)
    at least ``rel`` of the strong-hit rise."""
    x = np.asarray(x, np.float64)
    if len(x) < rate // 4:
        return np.zeros(0, int)
    h, w = max(1, rate // 1000), max(1, rate // 200)
    c = np.concatenate(([0.0], np.cumsum(x * x)))
    i = np.arange(0, len(x) - w, h)
    e = (c[i + w] - c[i]) / w
    rise = np.maximum(e[5:] - e[:-5], 0.0)
    ref = np.percentile(rise, 99.8)
    if ref <= 1e-10:
        return np.zeros(0, int)
    pk = find_peaks(rise, height=rel * ref, distance=max(1, int(min_gap_s * 1000)))[0]
    return i[pk] + w


def _gap_frames(hits_s: np.ndarray, frames: int) -> np.ndarray:
    """Frames of a (93 ms) STFT with no attack inside the window nor just before it."""
    m = np.ones(frames, bool)
    for t in hits_s:
        a, b = int((t - N_FFT / SR) * FPS), int((t + 0.08) * FPS) + 1
        m[max(a, 0):max(b, 0)] = False
    return m


def _ridges(logp: np.ndarray, prom_db: float = 10.0) -> np.ndarray:
    """Spectral peaks standing ``prom_db`` over their +-8 bin neighbourhood (log power, bins x frames)."""
    base = uniform_filter1d(logp, 17, axis=0, mode="nearest")
    return (logp - base >= prom_db) & (logp >= maximum_filter(logp, size=(3, 1)))


def coherent_leak(A, B, PA=None, PB=None, shifts=(5, 13, 29, 47)) -> dict:
    """How much of B's signal is inside A: the power of A explained by B, per octave-ish band from 60 Hz and 10 s block,
    only in cells where B is the louder of the two (there the projection reads A's leak, not B's own
    leak of A). What a time-shifted B explains is the null and is subtracted. Works because a mask
    separator's leak is in phase with the source, so only the in-phase part counts (loops locked to each
    other in time correlate at random phases); a phase-altered leak reads low (``ridge_contrast`` covers
    that). Reads injected leaks back within about 4 dB, noise floor about -42 dB re the stem. Returns level re the whole of A, re the selected part of B, and the worst time."""
    PA = np.abs(A) ** 2 if PA is None else PA
    PB = np.abs(B) ** 2 if PB is None else PB
    floor = np.percentile(PB, 99.9) * 1e-5
    edges = np.unique(np.round(np.geomspace(60, 8000, 10) * N_FFT / SR).astype(int))
    blocks = np.arange(0, A.shape[1], 430)

    def explained(Bk, Pk):
        sel = (Pk > PA) & (Pk > floor)
        c = A * np.conj(Bk) * sel
        pb = Pk * sel
        out = np.zeros(len(blocks))
        for lo, hi in zip(edges[:-1], edges[1:]):
            cb = np.add.reduceat(c[lo:hi].sum(axis=0), blocks)
            pp = np.add.reduceat(pb[lo:hi].sum(axis=0), blocks)
            out += np.maximum(cb.real, 0.0) ** 2 / (pp + 1e-20)
        return out, float(pb[edges[0]:edges[-1]].sum())

    e, pb = explained(B, PB)
    null = np.mean([explained(np.roll(B, s, axis=1), np.roll(PB, s, axis=1))[0] for s in shifts], axis=0)
    leak = e - null
    total = max(float(leak.sum()), 0.0)
    pa = float(PA.sum()) + 1e-20
    worst = float(blocks[int(np.argmax(leak))] / FPS) if len(leak) else None
    return {"re_stem_db": power_db(total / pa, 1e-9), "re_source_db": power_db(total / (pb + 1e-20), 1e-9), "time_s": worst}


def ridge_contrast(A, B, frames: np.ndarray | None = None, lo=200.0, hi=4000.0) -> dict:
    """Phase-free: how much louder A is exactly on B's spectral ridges (its harmonics, its formant-shaped
    partials) than 4-5 bins beside them, in the frames given. 0 dB for independent sources."""
    a, b = _bin(lo), _bin(hi)
    la = power_db(np.abs(A[a - 6:b + 6]) ** 2)
    lb = power_db(np.abs(B[a - 6:b + 6]) ** 2)
    active = lb.max(axis=0) > np.percentile(lb.max(axis=0), 95) - 30
    use = active if frames is None else active & frames[:A.shape[1]]
    if use.sum() < FPS:
        return {"contrast_db": None, "time_s": None}
    r = _ridges(lb, 12.0) & use[None, :]
    r[:6] = r[-6:] = False
    fi, ti = np.nonzero(r)
    if len(fi) < 50:
        return {"contrast_db": None, "time_s": None}
    d = la[fi, ti] - 0.25 * (la[fi - 4, ti] + la[fi + 4, ti] + la[fi - 5, ti] + la[fi + 5, ti])
    per = np.bincount(ti // 215, weights=d, minlength=1) / np.maximum(np.bincount(ti // 215, minlength=1), 1)
    cnt = np.bincount(ti // 215, minlength=1)
    per = np.where(cnt >= 30, per, -99.0)
    return {"contrast_db": float(np.mean(d)), "time_s": float(np.argmax(per) * 215 / FPS)}


def tonal_in_drums(D, gaps: np.ndarray) -> dict:
    """Sustained partials and tonal share of the drum stem. Drum bodies ring short and low, cymbals are
    above the band or too dense to form ridges, so stable ridges at 250-2000 Hz lasting >= 325 ms and
    the ridge share of the between-hit energy read melody leak (or tuned percussion: see limits)."""
    a, b = _bin(250), _bin(2000)
    P = np.abs(D[a - 8:b + 8]) ** 2
    r = _ridges(power_db(P), 10.0)
    r[:8] = r[-8:] = False
    wide = binary_dilation(r, structure=np.ones((3, 1), bool))
    long = binary_opening(wide, structure=np.ones((1, 14), bool))
    total = float((np.abs(D) ** 2).sum()) + 1e-20
    per = (P * long).sum(axis=0)
    blk = np.add.reduceat(per, np.arange(0, len(per), 215)) if len(per) else np.zeros(1)
    gp = gaps[:P.shape[1]]
    pg = float(P[:, gp].sum()) + 1e-20
    voice = (np.abs(D[_bin(300):_bin(3400)]) ** 2).sum(axis=0)
    return {"sustained_db": power_db(float((P * long).sum()) / total, 1e-9),
            "gap_tonal_db": power_db(float((P * wide)[:, gp].sum()) / pg, 1e-9),
            "gap_voice_band_db": power_db(float(voice[gp].sum()) / max(int(gp.sum()), 1) * D.shape[1] / total, 1e-9),
            "gap_share": float(gp.mean()), "time_s": float(np.argmax(blk) * 215 / FPS)}


# --------------------------------------------------------------------------- sung mask
def sung_mask(words, n_frames: int, fps: float, V):
    """(sung, unsung, source) frame masks. Sung: word timings if given, or harmonic ridges in the vocal stem,
    which also overrule a word gap (transcribers miss sung passages). Unsung: gaps of >= 2 s with 0.5 s guards
    (reverb tails, word timing error) and no ridges. Melody leaked into the vocal stem therefore counts as
    sung: ``coherent_leak`` reads that one."""
    a, b = _bin(150), _bin(3000)
    P = np.abs(V[a:b]) ** 2
    lvl = power_db(P.sum(axis=0))
    voiced = ((P * _ridges(power_db(P), 12.0)).sum(axis=0) > 0.25 * P.sum(axis=0)) & (lvl > np.percentile(lvl, 95) - 30)
    if words is not None:
        src = "word timings and vocal stem harmonic ridges"
        spans = sorted((float(w["start"]), float(w["end"])) for w in words)
    else:
        src = "vocal stem harmonic ridges (no word timings)"
        spans = [(float(x) / fps, (float(x) + 1) / fps) for x in np.nonzero(voiced)[0]]
    voiced = binary_dilation(voiced[:n_frames], iterations=max(1, int(0.25 * fps)))
    sung = np.zeros(n_frames, bool)
    unsung = np.zeros(n_frames, bool)
    p = 0.0
    for s, e in spans + [(n_frames / fps + 2.5, 0.0)]:
        if s - p >= 2.0:
            unsung[int((p + 0.5) * fps):max(0, int((s - 0.5) * fps))] = True
        p = max(p, e)
    for s, e in spans:
        sung[int(s * fps):int(e * fps) + 1] = True
    sung = binary_dilation(sung, iterations=max(1, int(0.25 * fps))) | voiced
    return sung, unsung & ~sung, src


def vocal_floor(v, sung, unsung, fps: float) -> dict:
    """Vocal stem level in unsung passages re its sung p95, from 0.5 s windows. The quieter quartile, so
    that singing the word timings missed does not count as floor."""
    w = int(0.5 * SR)
    lv = np.array([_p(v[i:i + w]) for i in range(0, max(0, len(v) - w), w)])
    k = (np.arange(len(lv)) * 0.5 * fps).astype(int)
    k = k[k + int(0.5 * fps) < len(unsung)]
    lv = lv[:len(k)]
    un, su = lv[unsung[k] & unsung[k + int(0.5 * fps)]], lv[sung[k]]
    if un.size < 8 or su.size < 8:
        return {"floor_db": None, "unsung_s": float(un.size * 0.5), "time_s": None}
    ref = float(np.percentile(su, 95)) + 1e-14
    q = float(np.percentile(un, 25))
    j = np.nonzero(unsung[k])[0]
    return {"floor_db": power_db(q / ref), "unsung_s": float(un.size * 0.5), "time_s": float(j[int(np.argmax(un))] * 0.5)}


def sung_vs_unsung(D, sung, unsung) -> dict:
    """Drum stem's voice band in its quiet quarter re its loud frames, sung minus unsung. Drums do not know
    when the singer sings: a positive difference is the voice in the drums. Needs no vocal stem waveform, but
    arrangement moves it, so it never blocks a verdict alone (see CONF)."""
    e = (np.abs(D[_bin(300):_bin(3400)]) ** 2).sum(axis=0)
    n = min(len(e), len(sung))
    playing = uniform_filter1d(e, int(FPS))[:n] > np.percentile(e, 95) * 1e-5   # a bar with no drums is arrangement
    vals = {}
    for k, m in (("sung", sung[:n]), ("unsung", unsung[:n])):
        sec = e[:n][m & playing]
        if sec.size < 4 * FPS:
            return {"delta_db": None}
        vals[k] = power_db(float(np.percentile(sec, 25))) - power_db(float(np.percentile(sec, 90)))
    return {"delta_db": vals["sung"] - vals["unsung"]}


# --------------------------------------------------------------------------- hits, artefacts
def _env(x, win_ms: float, hop=SR / 1000.0):
    w = max(1, int(win_ms * SR / 1000))
    c = np.concatenate(([0.0], np.cumsum(np.square(x, dtype=np.float64))))
    i = (np.arange(int(len(x) / hop)) * hop).astype(int)
    return (c[np.minimum(i + w, len(x))] - c[i]) / w


def hit_leak(y_hf, d_hf, hits) -> float | None:
    """How loud the drum stem's high-frequency hits are in ``y``, phase-free: the energy ``y`` gains in the
    25 ms after each hit over the 30 ms ending 15 ms before it, re the drum stem's own 25 ms, median over
    hits. Reads a leak's level directly; on-grid plucks add to it."""
    ey, ed = _env(y_hf, 1.0), _env(d_hf, 1.0)
    gain, ref = [], []
    for h in hits:
        t = int(h * 1000 / SR)
        if t < 50 or t + 30 >= len(ey):
            continue
        dp, dq = ed[t:t + 25].mean(), ed[t - 45:t - 15].mean()
        if power_db(dp) - power_db(dq) < 6.0:
            continue
        gain.append(ey[t:t + 25].mean() - ey[t - 45:t - 15].mean())
        ref.append(dp)
    return power_db(max(float(np.median(gain)), 0.0) / (float(np.median(ref)) + 1e-14), 1e-9) if len(gain) >= 8 else None


def chopped_hits(d, hits) -> dict:
    """Hits whose decay is cut: a >= 24 dB fall within 10 ms, within 30 dB of the hit's peak, not
    recovering for 30 ms. The fastest natural decays here (closed hats) fall about 5 dB in 10 ms."""
    x = band(d, SR, 200.0, None, order=2)
    e = power_db(_env(x, 5.0))
    n, bad, first = 0, 0, None
    ts = (np.asarray(hits) * 1000 // SR).astype(int)
    for k, t in enumerate(ts):
        end = min(t + 250, ts[k + 1] - 2 if k + 1 < len(ts) else t + 250, len(e) - 45)
        if end - t < 15:
            continue
        n += 1
        pk = e[t:t + 15].max()
        seg = e[t + 2:end]
        after = maximum_filter(e, size=30, origin=-15)[t + 2 + 10:end + 10]
        if len(seg) and np.any((seg >= pk - 30) & (seg - after >= 24)):
            bad += 1
            first = first if first is not None else t / 1000.0
    return {"share": bad / n if n else None, "hits": n, "time_s": first}


def pre_echo(d, mix) -> dict:
    """Energy rising into hits, located in the band measured (above 3 kHz: a kick's slope peaks after its
    click): the 10 ms ending 4 ms before the attack re the 20 ms ending 25 ms before it, lower quartile
    over hits (a flammed clap's first burst rises on its own; a smeared stem rises on all of them). A decay
    reads below 0 dB; a long-window mask spreads the attack backwards. MP3 sources have their own
    pre-echo: the mix's rise at the same hits is reported beside it."""
    hd, hm = band(d, SR, 3000.0, None, order=2), band(mix, SR, 3000.0, None, order=2)
    ed, em = _env(hd, 3.0), _env(hm, 3.0)
    ts = (hits_of(hd, SR) * 1000 // SR).astype(int)
    rd, rm = [], []
    for t in ts:
        if t < 80 or t + 10 >= len(ed):
            continue
        pk = ed[t:t + 10].max()
        floor = pk * 1e-6                       # a gated silence before the hit must not read as a rise
        base, pre = max(ed[t - 45:t - 25].mean(), floor), max(ed[t - 14:t - 4].mean(), floor)
        if power_db(pk) - power_db(base) < 15.0:          # needs a clear HF attack over what precedes it
            continue
        rd.append(power_db(pre) - power_db(base))
        rm.append(power_db(max(em[t - 14:t - 4].mean(), floor)) - power_db(max(em[t - 45:t - 25].mean(), floor)))
    if len(rd) < 8:
        return {"rise_db": None, "mix_rise_db": None, "hits": len(rd)}
    return {"rise_db": float(np.percentile(rd, 25)), "mix_rise_db": float(np.percentile(rm, 25)), "hits": len(rd)}


def gating(x, mix) -> dict:
    """Stem chopped on and off while the mix goes on: >= 30 dB falls within 20 ms from within 35 dB of the
    stem's loud level with the mix within 10 dB, per minute, and the share of playing time at digital
    silence (< -90 dBFS with the mix within 30 dB of its median)."""
    e, m = power_db(_env(x, 10.0, SR / 200.0), 1e-12), power_db(_env(mix, 10.0, SR / 200.0), 1e-12)
    n = min(len(e), len(m))
    if n < 200:
        return {"steps_per_min": None, "silent_share": None, "time_s": None}
    e, m = e[:n], m[:n]
    ref = np.percentile(e, 95)
    steps = np.nonzero((e[:-4] - e[4:] >= 30.0) & (e[:-4] >= ref - 35.0) & (m[:-4] - m[4:] < 10.0))[0]
    ev = [s for i, s in enumerate(steps) if i == 0 or s - steps[i - 1] > 20]
    playing = m > np.median(m) - 30.0
    return {"steps_per_min": len(ev) / (n / 200.0 / 60.0),
            "silent_share": float(np.mean(e[playing] < -90.0)) if playing.any() else 0.0,
            "time_s": ev[len(ev) // 2] / 200.0 if ev else None}


def musical_noise(x) -> dict:
    """Spottiness of the quiet parts of a stem, 1.5-9 kHz: std (dB) of each 46 ms STFT cell against its
    local mean, for cells 25-55 dB under the stem's p99.9. Noise-like signal reads about 5.6 dB (exponential
    power); random holes and blips left by a mask read higher. MP3 sources do this too, so the mix is measured."""
    Z = stft(np.asarray(x, np.float32), SR, nperseg=1024, noverlap=768, boundary=None, padded=False)[2]
    P = np.abs(Z[int(1500 * 1024 / SR):int(9000 * 1024 / SR)]) ** 2
    if P.shape[1] < 16:
        return {"spottiness_db": None}
    top = np.percentile(P, 99.9)
    if top <= 1e-14:
        return {"spottiness_db": None}
    L = power_db(P / top, 1e-11)
    mean = uniform_filter(L, size=(5, 9), mode="nearest")
    use = (mean > -55.0) & (mean < -25.0)
    return {"spottiness_db": float(np.std((L - mean)[use])) if use.mean() > 0.01 else None}


# --------------------------------------------------------------------------- all numbers
def measure(mix, drums, vocals, melody, rate: int = SAMPLE_RATE, words=None) -> dict:
    """Every number, no judgement. Inputs: mono or stereo arrays at ``rate``."""
    words = words or None                 # an empty transcript is not evidence of an unsung song
    mix, st = to_mono(mix), {"drums": to_mono(drums), "vocals": to_mono(vocals), "melody": to_mono(melody)}
    al = alignment(mix, st, rate)
    # later measures are made on stems lined up with the mix: a misalignment is reported once, here
    n = min(len(mix), *(len(v) for v in st.values()))
    fixed = {k: _shift(v, al["stem_lag"][k] if al["stem_corr"][k] >= 0.1 else al["sum_lag"], n) for k, v in st.items()}
    sm = sum_check(mix, {k: _shift(v, al["sum_lag"], n) for k, v in st.items()}, rate)
    x = resample(mix[:n], rate, SR)
    d, v, m = (resample(fixed[k], rate, SR) for k in ("drums", "vocals", "melody"))
    Zd, Zv, Zm = _tf(d), _tf(v), _tf(m)
    Pd, Pv, Pm = np.abs(Zd) ** 2, np.abs(Zv) ** 2, np.abs(Zm) ** 2
    hits = hits_of(d, SR)
    hits_s = hits / SR
    frames = Zd.shape[1]
    gaps = _gap_frames(hits_s, frames)
    sung, unsung, sung_src = sung_mask(words, frames, FPS, Zv)
    dhf = band(d, SR, 6000.0, 10500.0, order=2)
    return {
        "duration_s": n / rate,
        "level_re_mix_db": {k: power_db(_p(fixed[k]) / (_p(mix[:n]) + 1e-14)) for k in fixed},
        "alignment": al, "sum": sm,
        "leak": {"vocals_in_drums": coherent_leak(Zd, Zv, Pd, Pv), "vocals_in_melody": coherent_leak(Zm, Zv, Pm, Pv),
                 "melody_in_drums": coherent_leak(Zd, Zm, Pd, Pm), "drums_in_melody": coherent_leak(Zm, Zd, Pm, Pd),
                 "drums_in_vocals": coherent_leak(Zv, Zd, Pv, Pd), "melody_in_vocals": coherent_leak(Zv, Zm, Pv, Pm)},
        "ridge": {"vocals_in_drums": ridge_contrast(Zd, Zv, gaps), "vocals_in_melody": ridge_contrast(Zm, Zv)},
        "drums_tonal": tonal_in_drums(Zd, gaps),
        "drums_sung_vs_unsung": {**sung_vs_unsung(Zd, sung, unsung), "sung_source": sung_src},
        "melody_hit_db": hit_leak(band(m, SR, 6000.0, 10500.0, order=2), dhf, hits),
        "vocal_hit_db": hit_leak(band(v, SR, 6000.0, 10500.0, order=2), dhf, hits),
        "vocal_floor": {**vocal_floor(v, sung, unsung, FPS), "sung_source": sung_src},
        "chopped": chopped_hits(d, hits), "pre_echo": pre_echo(d, x),
        "gating": {"vocals": gating(v, x), "melody": gating(m, x)},
        "musical_noise": {"vocals": musical_noise(v), "melody": musical_noise(m), "mix": musical_noise(x)},
        "hits": len(hits),
    }


# --------------------------------------------------------------------------- judgement
# (warn, fail) with the reason; values from tools/qa/stembench, table in its README. Not validated by
# listening tests. A stem is judged by how it gets used: drums play solo in intros, so nothing
# masks what leaks into them; melody and vocals play under or over other music.
THRESHOLDS = {
    "sum_residual_db": (-30.0, -20.0),
    "lag_ms": (0.5, 5.0),
    "vocals_in_drums_db": (-38.0, -28.0),
    "vocals_ridge_in_drums_db": (5.0, 8.0),
    "melody_in_drums_db": (-38.0, -28.0),
    "drums_sustained_db": (-40.0, -30.0),
    "drums_sung_vs_unsung_db": (6.0, 12.0),
    "vocals_in_melody_db": (-30.0, -20.0),
    "drums_in_melody_db": (-30.0, -20.0),
    "melody_hit_db": (-15.0, -8.0),
    "drums_in_vocals_db": (-30.0, -20.0),
    "melody_in_vocals_db": (-30.0, -20.0),
    "vocal_floor_db": (-40.0, -30.0),
    "chopped_share": (0.05, 0.2),
    "pre_echo_rise_db": (6.0, 12.0),
    "gating_per_min": (5.0, 20.0),
    "musical_noise_db": (8.0, 9.5),
}
CONF = {"sum_residual": 1.0, "misaligned": 1.0, "drift": 1.0, "stem_silent": 1.0,
        "vocals_in_drums": 0.8, "melody_in_drums": 0.8, "drums_in_melody": 0.8, "vocals_in_melody": 0.8,
        "drums_in_vocals": 0.8, "melody_in_vocals": 0.8,
        "vocals_ridge_in_drums": 0.7, "drums_sustained_partials": 0.7, "drums_sung_vs_unsung": 0.4,
        "melody_hit": 0.6, "vocal_floor": 0.6, "chopped_hits": 0.8, "pre_echo": 0.5,
        "gating": 0.8, "musical_noise": 0.5}


def _sev(v, warn, fail) -> float:
    """0.25 at warn, 0.7 at fail, 1.0 one warn-to-fail step past it."""
    if v < warn:
        return 0.0
    return float(min(1.0, 0.25 + 0.45 * (v - warn) / (fail - warn))) if v <= fail else \
        float(min(1.0, 0.7 + 0.3 * (v - fail) / (fail - warn)))


def judge(nums: dict) -> list[Finding]:
    F: list[Finding] = []

    def add(code, key, v, t, title, note, ev=None):
        if v is None:
            return
        s = _sev(v, *THRESHOLDS[key])
        if s > 0:
            F.append(Finding("stems", code, t, s, title, note, {key: _r(v), **(ev or {})}, confidence=CONF[code]))

    al, sm, lk = nums["alignment"], nums["sum"], nums["leak"]
    add("sum_residual", "sum_residual_db", sm["residual_db"], sm["worst_s"], "Stems do not add back to the mix",
        f"The stems' sum differs from the song by {sm['residual_db']:.0f} dB re the song (worst 5 s {sm['worst_5s_db']:.0f} "
        f"dB, sum level {sm['gain_db']:+.1f} dB): something was lost or added, and what plays when the stems are "
        "ducked is not the song.", {"worst_5s_db": _r(sm["worst_5s_db"]), "gain_db": _r(sm["gain_db"])})
    rate_ms = 1000.0 / SAMPLE_RATE
    for k, L in {"sum": al["sum_lag"], **al["stem_lag"]}.items():
        c = al["sum_corr"] if k == "sum" else al["stem_corr"][k]
        if c < 0.1 or (k != "sum" and L == al["sum_lag"]):     # the whole set late is one finding
            continue
        add("misaligned", "lag_ms", abs(L) * rate_ms, None, f"{k} is out of time with the mix",
            f"{k} sits {L * rate_ms:+.1f} ms from the song ({L:+d} samples): against the song it combs below "
            "about 1 ms and flams above about 5 ms. MP3 encoder delay (25 ms) is the usual cause.", {"lag_samples": L})
    if al["drift"]:
        add("drift", "lag_ms", abs(al["drift"]) * rate_ms, None, "Stems drift against the mix",
            f"The stems' lag changes by {al['drift'] * rate_ms:.1f} ms between the start and the end of the song: wrong "
            "sample rate or a stretched file.", {"drift_samples": al["drift"]})
    lv = nums["level_re_mix_db"]
    for k in ("drums", "melody", "vocals"):
        if lv[k] < -45.0 and (k != "vocals" or nums["drums_sung_vs_unsung"]["sung_source"] == "word timings"):
            F.append(Finding("stems", "stem_silent", None, 0.8, f"{k} stem is nearly empty",
                             f"The {k} stem sits {lv[k]:.0f} dB below the song. An empty stem scores clean on every "
                             "leak measure, so this set says nothing about quality.", {"level_re_mix_db": _r(lv[k])},
                             confidence=1.0))
    add("vocals_in_drums", "vocals_in_drums_db", lk["vocals_in_drums"]["re_stem_db"], lk["vocals_in_drums"]["time_s"],
        "Ghost vocal in the drum stem", f"The singer is in the drums at {lk['vocals_in_drums']['re_stem_db']:.0f} dB re the "
        "drums, measured by projecting the drum stem on the vocal stem. Intros are built from this stem and play it "
        "alone, so nothing masks the ghost between the hits.")
    rg = nums["ridge"]["vocals_in_drums"]
    add("vocals_ridge_in_drums", "vocals_ridge_in_drums_db", rg["contrast_db"], rg["time_s"],
        "The drums follow the singer's harmonics", f"Between the hits the drum stem is {rg['contrast_db'] or 0:.1f} dB louder "
        "exactly on the vocal's partials than beside them. Independent drums read 0 dB. This one needs no phase "
        "match, so it also sees a phase-altered ghost.")
    su = nums["drums_sung_vs_unsung"]
    add("drums_sung_vs_unsung", "drums_sung_vs_unsung_db", su["delta_db"], None, "Drums get louder between the hits when the vocal sings",
        f"Between the hits the drum stem's voice band is {su['delta_db'] or 0:+.1f} dB (re its hits) when singing vs when not "
        f"({su['sung_source']}). Drums should not know the singer is there; arrangement can also move this.")
    add("melody_in_drums", "melody_in_drums_db", lk["melody_in_drums"]["re_stem_db"], lk["melody_in_drums"]["time_s"],
        "Melody in the drum stem", f"Melody is in the drums at {lk['melody_in_drums']['re_stem_db']:.0f} dB re the drums, so "
        "a drum-only intro carries a key and clashes under the outgoing song.")
    tn = nums["drums_tonal"]
    add("drums_sustained_partials", "drums_sustained_db", tn["sustained_db"], tn["time_s"], "Sustained partials in the drum stem",
        f"Stable notes lasting over 325 ms at 250-2000 Hz hold {tn['sustained_db']:.0f} dB of the drum stem. A clean loop has "
        "only short drum bodies here; tuned percussion can also read this way.", {"gap_tonal_db": _r(tn["gap_tonal_db"])})
    add("vocals_in_melody", "vocals_in_melody_db", lk["vocals_in_melody"]["re_stem_db"], lk["vocals_in_melody"]["time_s"],
        "Ghost vocal in the melody stem", f"The singer is in the melody at {lk['vocals_in_melody']['re_stem_db']:.0f} dB re the "
        "melody. In an overlap that is a second vocal under the other song's singer.")
    add("drums_in_melody", "drums_in_melody_db", lk["drums_in_melody"]["re_stem_db"], lk["drums_in_melody"]["time_s"],
        "Drums in the melody stem", f"Drum hits are in the melody at {lk['drums_in_melody']['re_stem_db']:.0f} dB re the melody: "
        "in an overlap they flam against the other song's kit.")
    add("melody_hit", "melody_hit_db", nums["melody_hit_db"], None, "Melody stem jumps on the drum hits",
        f"Above 6 kHz the melody stem gains {nums['melody_hit_db'] or 0:.0f} dB re the drum hits, on those hits: drums left in "
        "the melody. Plucks on the grid can do this too.")
    add("drums_in_vocals", "drums_in_vocals_db", lk["drums_in_vocals"]["re_stem_db"], lk["drums_in_vocals"]["time_s"],
        "Drums in the vocal stem", f"Drums are in the vocal at {lk['drums_in_vocals']['re_stem_db']:.0f} dB re the vocal.")
    add("melody_in_vocals", "melody_in_vocals_db", lk["melody_in_vocals"]["re_stem_db"], lk["melody_in_vocals"]["time_s"],
        "Melody in the vocal stem", f"Melody is in the vocal at {lk['melody_in_vocals']['re_stem_db']:.0f} dB re the vocal.")
    fl = nums["vocal_floor"]
    add("vocal_floor", "vocal_floor_db", fl["floor_db"], fl["time_s"], "Vocal stem does not go quiet between phrases",
        f"In unsung parts ({fl['sung_source']}) the vocal stem stays at {fl['floor_db'] or 0:.0f} dB re the singing: that "
        "residue sounds under whatever the vocal is used over.", {"unsung_s": fl["unsung_s"]})
    ch = nums["chopped"]
    add("chopped_hits", "chopped_share", ch["share"], ch["time_s"], "Drum hits with chopped tails",
        f"{100 * (ch['share'] or 0):.0f}% of {ch['hits']} hits have a decay cut by 24 dB or more within 10 ms: a gate or mask "
        "ending the tail, audible in a solo intro.")
    pe = nums["pre_echo"]
    if pe["rise_db"] is not None:
        add("pre_echo", "pre_echo_rise_db", pe["rise_db"] - max(pe["mix_rise_db"], 0.0), None, "Pre-echo before the drum hits",
            f"Above 3 kHz energy rises {pe['rise_db']:.1f} dB just before the hits, against {pe['mix_rise_db']:.1f} dB in the "
            "song: the attack is smeared backwards.", {"hits": pe["hits"]})
    for k, g in nums["gating"].items():
        add("gating", "gating_per_min", g["steps_per_min"], g["time_s"], f"{k} stem gated on and off",
            f"The {k} stem drops by 30 dB or more within 20 ms {g['steps_per_min'] or 0:.0f} times a minute while the song plays "
            "on: audible chatter.", {"silent_share": _r(g["silent_share"], 3)})
    mn = nums["musical_noise"]
    add("musical_noise", "musical_noise_db", mn["vocals"]["spottiness_db"], None, "Musical noise in the vocal stem",
        f"The quiet parts of the vocal stem are spotty above 1.5 kHz ({mn['vocals']['spottiness_db'] or 0:.1f} dB; noise-like signal "
        f"reads 5.6, the song itself {mn['mix']['spottiness_db'] or 0:.1f}): isolated blips and holes left by a mask (birdies).")
    return F


LIMITS = [
    "Thresholds are calibrated on synthetic mixes with known stems (tools/qa/stembench), not on listening tests. "
    "Severity and confidence are heuristic scales, not probabilities.",
    "Leak measures read what is coherent with another stem, so a backing vocal or effect that went to the drums "
    "and is in no other stem shows only in the partial and sung/unsung checks; a source lost by every stem shows only in the sum.",
    "A vocal that went entirely to the melody stem reads as a quiet vocal stem, not as a leak.",
    "Words missed by the transcriber are recovered from harmonic ridges, so a floor made of melody reads as singing.",
    "Mono mid-channel analysis: side-only leakage is not seen.",
    "Tuned percussion can read as sustained partials; on-grid plucks can read as a melody hit rise.",
    "It cannot hear overall timbre damage: a thin vocal that still sums to the song passes. SDR against truth "
    "(tools/qa/stembench) covers that on the benchmark only.",
]


def report_of(nums: dict) -> dict:
    fd = sorted((f.to_dict() for f in judge(nums)), key=lambda d: -d["effective_severity"])
    score = score_of(fd)
    block = any(effective(f) >= BLOCK for f in fd)
    return {"verdict": "pass" if score >= 8.0 and not block else ("reject" if score < 4.0 else "revise"),
            "score": score, "findings": fd, "numbers": _clean(nums), "limits": LIMITS}


def _clean(x):
    if isinstance(x, dict):
        return {k: _clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_clean(v) for v in x]
    if isinstance(x, (float, np.floating)):
        return _r(x)
    if isinstance(x, np.integer):
        return int(x)
    return x


def check(mix, drums, vocals, melody, rate: int = SAMPLE_RATE, words=None) -> dict:
    return report_of(measure(mix, drums, vocals, melody, rate, words))


def _load_sum(paths, rate: int) -> np.ndarray:
    parts = [load(p, rate) for p in ([paths] if isinstance(paths, (str, Path)) else paths)]
    n = min(len(p) for p in parts)
    return sum(p[:n] for p in parts)


def load_words(path, offset: float = 0.0, duration: float | None = None) -> list[dict]:
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    out = []
    for w in d["words"] if isinstance(d, dict) else d:
        s, e = float(w["start"]) - offset, float(w["end"]) - offset
        if e > 0 and (duration is None or s < duration):
            out.append({"start": max(s, 0.0), "end": e})
    return out


def check_files(mix, drums, vocals, melody, asr=None, asr_offset: float = 0.0) -> dict:
    """``melody``: one path, or a list of paths to be summed (bass, other, guitar, piano)."""
    m = _load_sum(mix, SAMPLE_RATE)
    words = load_words(asr, asr_offset, len(m) / SAMPLE_RATE) if asr else None
    return check(m, _load_sum(drums, SAMPLE_RATE), _load_sum(vocals, SAMPLE_RATE), _load_sum(melody, SAMPLE_RATE),
                 SAMPLE_RATE, words)


def stem_check_record(mix: np.ndarray, stems: dict[str, np.ndarray], rate: int = SAMPLE_RATE, words=None) -> dict:
    """Short form for the engine's analysis record: drums, vocals, melody = the rest. A failure is
    reported, never raised: the judge must not stop an analysis."""
    try:
        rest = [v for k, v in stems.items() if k not in ("drums", "vocals")]
        rep = check(mix, stems["drums"], stems["vocals"], sum(rest), rate, words)
    except Exception as e:                  # noqa: BLE001 -- reported in the record
        return {"verdict": "error", "error": f"{type(e).__name__}: {e}"}
    return {"verdict": rep["verdict"], "score": rep["score"],
            "findings": [{k: f.get(k) for k in ("code", "timestamp", "severity", "confidence", "title")} for f in rep["findings"]]}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m djai.lean.ears.stemcheck", description=__doc__.split("\n")[0])
    ap.add_argument("mix")
    ap.add_argument("drums")
    ap.add_argument("vocals")
    ap.add_argument("melody", nargs="+", help="one file, or several to be summed (bass other guitar piano)")
    ap.add_argument("--asr", help="word timings: JSON with words[].start/end")
    ap.add_argument("--asr-offset", type=float, default=0.0, help="seconds of the song where these files begin")
    ap.add_argument("--json", help="write the full report here")
    a = ap.parse_args(argv)
    rep = check_files(a.mix, a.drums, a.vocals, a.melody, a.asr, a.asr_offset)
    n = rep["numbers"]
    print(f"{rep['verdict'].upper()}  score {rep['score']}/10  findings {len(rep['findings'])}")
    for f in rep["findings"]:
        print(f"  {f.get('timestamp', '-'):>8}  sev {f['severity']:.2f} conf {f['confidence']:.2f}  {f['title']}: {f['note']}")
    lk = n["leak"]
    print("numbers: sum residual {} dB; leak re stem (dB): vocals>drums {} melody>drums {} vocals>melody {} drums>melody {} "
          "drums>vocals {} melody>vocals {}; drums sustained {} dB; vocal floor {} dB".format(
              n["sum"]["residual_db"], lk["vocals_in_drums"]["re_stem_db"], lk["melody_in_drums"]["re_stem_db"],
              lk["vocals_in_melody"]["re_stem_db"], lk["drums_in_melody"]["re_stem_db"], lk["drums_in_vocals"]["re_stem_db"],
              lk["melody_in_vocals"]["re_stem_db"], n["drums_tonal"]["sustained_db"], n["vocal_floor"]["floor_db"]))
    if a.json:
        Path(a.json).write_text(json.dumps(rep, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
