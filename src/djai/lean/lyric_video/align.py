"""Word onsets measured on the isolated vocal, because Whisper's word edges alone are not good enough to move with it.

Method: log-mel flux at 5 ms on the vocal stem. A word's onset is the first flux peak between Whisper's start and end
where the voice is sounding (within ``VOICED_DB`` of the song's loud level) and rises (``RISE_DB`` in ``RISE_S``) and that
reaches ``FIRST_STRONG`` of the strongest such peak. Whisper starts words early, so the voice attacks after its start. With
no such peak the word starts where the voice first sounds in its span, and failing that it keeps its estimate and says so.
Words stay in order.

Word ends: where the voice falls ``END_DROP_DB`` under the word's peak, or at the next word's onset.

Any vocal stem will do; this file holds no model.

Limits: the flux finds attacks, and the listener's sense of "the word starts here" can differ on soft consonants. A
strong peak from a backing voice or stem bleed can win. Constants were fitted and scored as the Progress log says.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

HOP_S = 0.005
RATE = 16000
FIRST_STRONG = 0.6       # the onset is the first peak in the word this strong against the word's strongest
MIN_PEAK = 0.12          # flux at or under this share of the song's strong level (95th percentile of peaks): no onset
MIN_GAP_S = 0.03
RISE_DB = 6.0
RISE_S = 0.03
VOICED_DB = 30.0
END_DROP_DB = 18.0
ONSET_BIAS_S = -0.025    # the flux peak sits this late against people's marks (median, 5 songs; held out on 5 others)


@dataclass(slots=True)
class VocalTrack:
    flux: np.ndarray     # 5 ms hops, onset strength, 1 = the song's strong attack
    db: np.ndarray       # 5 ms hops, frame level in dB


def analyse_vocal(audio: np.ndarray) -> VocalTrack:
    """``audio``: mono float at ``RATE``. Memory stays at one spectrogram of the song, freed on return."""
    from librosa.filters import mel
    from scipy.signal import stft
    hop = int(HOP_S * RATE)
    _, _, z = stft(audio, fs=RATE, nperseg=512, noverlap=512 - hop, boundary="zeros", padded=True)
    power = (np.abs(z) ** 2).astype(np.float32)
    bands = mel(sr=RATE, n_fft=512, n_mels=40, fmin=80, fmax=7600).astype(np.float32) @ power
    log = np.log1p(bands * 1e4)
    lag = 3
    diff = np.maximum(0.0, log[:, lag:] - log[:, :-lag]).sum(axis=0)
    flux = np.concatenate((np.zeros(lag // 2 + 1, np.float32), diff))[:log.shape[1]]
    flux = np.convolve(flux, np.ones(3) / 3, mode="same").astype(np.float32)
    peaks = flux[1:-1][(flux[1:-1] >= flux[:-2]) & (flux[1:-1] > flux[2:])]
    scale = float(np.percentile(peaks, 95)) if len(peaks) else 1.0
    db = 10 * np.log10(power.sum(axis=0) + 1e-12).astype(np.float32)
    return VocalTrack(flux / max(scale, 1e-9), db)


def refine_starts(starts: list[float], ends: list[float], track: VocalTrack,
                  fallback_bias_s: float = 0.08) -> tuple[list[float], list[bool]]:
    """Measured onsets for Whisper's word spans, in order. Returns (times, measured)."""
    f, db = track.flux, track.db
    audible = db[db > -90]
    voiced = (float(np.percentile(audible, 95)) if len(audible) else -30.0) - VOICED_DB
    back, ahead = int(RISE_S / HOP_S), 4       # the level 30 ms before the peak against 20 ms after
    out, measured = [], []
    prev = -1.0
    for s, e in zip(starts, ends):
        lo = max(s, prev + MIN_GAP_S)
        a = max(int(lo / HOP_S), back + 1)
        b = min(int(max(e, lo + 0.02) / HOP_S) + 1, len(f) - 1)
        peaks = [i for i in range(a, b) if f[i] >= f[i - 1] and f[i] > f[i + 1] and f[i] > MIN_PEAK
                 and db[min(i + ahead, len(db) - 1)] > voiced]
        if peaks:
            attacks = [i for i in peaks if db[min(i + ahead, len(db) - 1)] - db[i - back] >= RISE_DB] or peaks
            top = max(f[i] for i in attacks)
            t, ok = next(i for i in attacks if f[i] >= FIRST_STRONG * top) * HOP_S + ONSET_BIAS_S, True
        else:
            sounding = np.nonzero(db[a:b] > voiced)[0]
            t, ok = ((a + int(sounding[0])) * HOP_S, True) if len(sounding) else (max(s + fallback_bias_s, prev + MIN_GAP_S), False)
        out.append(float(t))
        measured.append(ok)
        prev = t
    return out, measured


def refine_ends(starts: list[float], ends: list[float], track: VocalTrack) -> list[float]:
    """Where each word's voice falls away, never past the next word's onset."""
    out = []
    for k, (s, e) in enumerate(zip(starts, ends)):
        limit = starts[k + 1] if k + 1 < len(starts) else e + 0.5
        a, b = int(s / HOP_S), max(int(min(max(e, s + 0.05) + 0.25, limit) / HOP_S), int(s / HOP_S) + 2)
        seg = track.db[a:b]
        if not len(seg):
            out.append(min(e, limit))
            continue
        under = np.nonzero(seg[int(np.argmax(seg)):] < float(seg.max()) - END_DROP_DB)[0]
        t = (a + int(np.argmax(seg)) + int(under[0])) * HOP_S if len(under) else b * HOP_S
        out.append(float(min(max(t, s + 0.05), limit)))
    return out
