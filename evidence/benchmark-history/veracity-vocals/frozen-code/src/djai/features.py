"""Bounded-memory baseline descriptors; estimates are not musical ground truth.

No network access, model downloads, genre labels, or section labels occur here.
The 12-bin chroma representation uses equal temperament and is not a key or
maqam estimate. Beat and novelty evidence is deliberately allowed to abstain.
"""

from __future__ import annotations

import numpy as np
import librosa
from scipy.fft import rfft
from scipy.ndimage import uniform_filter1d
from scipy.signal import correlate, find_peaks


_FFT = 2048
_HOP = 512
_FLOOR = 1e-12


def _rhythm(onsets: np.ndarray, sr: int, duration: float) -> dict:
    result = {
        "status": "unavailable", "bpm": None, "alternatives_bpm": [],
        "beats_seconds": [], "periodicity_score": None,
        "score_kind": "uncalibrated_heuristic",
        "method": (
            "Positive magnitude spectral flux; centered onset autocorrelation "
            "over 55-210 BPM with a weak 120 BPM preference; librosa dynamic "
            "programming beat tracking at the selected global tempo."
        ),
        "limitations": [
            "Global tempo only; changing tempo, swing and irregular meter can fail.",
            "Beat positions are hypotheses, not downbeats or bar boundaries.",
            "Half/double tempo alternatives are arithmetic hypotheses, not independently verified.",
            "Periodicity score is normalized onset autocorrelation, not confidence or probability.",
            "Conservative onset gates can omit genuine soft or weakly percussive rhythms.",
        ],
    }
    if duration < 3.0 or len(onsets) < 4:
        return result
    # Ignore FFT boundary artifacts and measure whether there are salient attacks.
    envelope = onsets.astype(np.float64, copy=True)
    envelope[:3] = 0
    envelope[-3:] = 0
    background = float(np.median(envelope))
    attack = float(np.percentile(envelope, 99))
    contrast = (attack - background) / max(attack, _FLOOR)
    if attack < 0.05 or contrast < 0.25:
        return result
    envelope = np.maximum(envelope - background, 0)
    peaks, _ = find_peaks(
        envelope, prominence=max(0.025, 0.25 * attack),
        distance=max(1, int(0.15 * sr / _HOP)),
    )
    if len(peaks) < 4:
        return result
    centered = envelope - np.mean(envelope)
    ac = correlate(centered, centered, mode="full", method="fft")[len(centered) - 1:]
    if ac[0] <= _FLOOR:
        return result
    ac /= ac[0]
    lo = max(2, int(np.ceil(60 * sr / (_HOP * 210))))
    hi = min(len(ac) - 2, int(np.floor(60 * sr / (_HOP * 55))))
    if hi <= lo:
        return result
    lags = np.arange(lo, hi + 1)
    bpms = 60.0 * sr / (_HOP * lags)
    preference = np.exp(-0.5 * (np.log2(bpms / 120.0) / 1.5) ** 2)
    lag = int(lags[np.argmax(ac[lags] * preference)])
    score = float(np.clip(ac[lag], 0, 1))
    result["periodicity_score"] = round(score, 5)
    if score < 0.18:
        return result
    # Sub-frame interpolation avoids a coarse integer-lag BPM display.
    denominator = ac[lag - 1] - 2 * ac[lag] + ac[lag + 1]
    offset = 0.0
    if abs(denominator) > _FLOOR:
        offset = float(np.clip(0.5 * (ac[lag - 1] - ac[lag + 1]) / denominator, -0.5, 0.5))
    bpm = float(60 * sr / (_HOP * (lag + offset)))
    _, beat_frames = librosa.beat.beat_track(
        onset_envelope=envelope, sr=sr, hop_length=_HOP,
        bpm=bpm, trim=True, units="frames",
    )
    beats = np.asarray(beat_frames, dtype=float) * _HOP / sr
    beats = beats[(beats >= 0) & (beats <= duration)]
    if len(beats) < 4:
        return result
    result.update(
        status="estimated", bpm=round(bpm, 3),
        alternatives_bpm=[round(b, 3) for b in (bpm / 2, bpm * 2) if 30 <= b <= 300],
        beats_seconds=[round(float(t), 6) for t in beats],
    )
    return result


def _structure(times: np.ndarray, chroma: np.ndarray, rms_db: np.ndarray,
               centroid: np.ndarray, low_ratio: np.ndarray, sr: int) -> dict:
    result = {
        "status": "unavailable", "boundary_candidates": [],
        "method": (
            "Contrasts between adjacent approximately one-second windows of "
            "normalized chroma, RMS level, spectral centroid and low-band power; "
            "peak candidates at least three seconds apart."
        ),
        "limitations": [
            "Candidates indicate acoustic change only; they are not verses, choruses or phrases.",
            "Strength is relative to this recording and is not a calibrated probability.",
            "Quiet, gradual or repeated sections can be missed; fills and recording changes can create false candidates.",
            "Chroma assumes 12-tone equal temperament and does not describe all tuning systems.",
        ],
    }
    if len(times) < 3 or times[-1] < 4 or np.max(rms_db) <= -90:
        return result
    width = max(1, int(round(sr / _HOP)))
    # Descriptor averages before and after each frame, using cumulative sums.
    descriptor = np.column_stack((
        chroma.T, np.clip(rms_db / 30, -4, 1),
        np.log2(1 + centroid / 250) / 4, low_ratio,
    ))
    cumulative = np.vstack((np.zeros((1, descriptor.shape[1])), np.cumsum(descriptor, axis=0)))
    indices = np.arange(len(times))
    left = np.maximum(0, indices - width)
    right = np.minimum(len(times), indices + width)
    before = (cumulative[indices] - cumulative[left]) / np.maximum(indices - left, 1)[:, None]
    after = (cumulative[right] - cumulative[indices]) / np.maximum(right - indices, 1)[:, None]
    novelty = np.sqrt(np.sum((after - before) ** 2, axis=1))
    novelty = uniform_filter1d(novelty, size=max(1, int(0.15 * sr / _HOP)))
    novelty[:width] = 0
    novelty[-width:] = 0
    top = float(np.max(novelty))
    if top < 0.15:
        return result
    median = float(np.median(novelty))
    mad = float(np.median(np.abs(novelty - median)))
    threshold = max(0.15, median + 3 * mad, 0.25 * top)
    peaks, properties = find_peaks(
        novelty, height=threshold, prominence=max(0.08, 0.1 * top),
        distance=max(1, int(3 * sr / _HOP)),
    )
    if len(peaks):
        result["status"] = "candidates"
        result["boundary_candidates"] = [
            {"time_seconds": round(float(times[index]), 6),
             "strength": round(float(np.clip(strength / top, 0, 1)), 5)}
            for index, strength in zip(peaks, properties["peak_heights"])
        ]
    return result


def analyze_features(y: np.ndarray, sr: int) -> dict:
    """Return finite JSON-compatible descriptors for mono normalized PCM.

    FFT batches cap working spectrogram memory; report values average about
    0.35 seconds each. Frames are centered on their reported analysis times.
    Non-finite or multi-channel input is rejected rather than silently repaired.
    """
    y = np.asarray(y, dtype=np.float32)
    if y.ndim != 1 or not isinstance(sr, (int, np.integer)) or sr <= 0:
        raise ValueError("Expected mono audio and a positive integer sample rate.")
    if not np.all(np.isfinite(y)):
        raise ValueError("Audio contains non-finite samples.")
    if len(y) and np.max(np.abs(y)) > 1e6:
        raise ValueError("Audio sample magnitude exceeds 1,000,000; unsupported numeric range.")
    duration = len(y) / sr
    timbre = {
        "method": (
            "2048-sample Hann FFT, 512-sample hop, ~0.35-second display means; "
            "magnitude centroid, FFT power fraction below 250 Hz, normalized "
            "positive spectral flux. RMS floor -120 dBFS. Chroma is a normalized "
            "12-tone equal-tempered C-first summary, not a key or maqam estimate."
        ),
        "frames": [], "chroma_mean": [0.0] * 12,
    }
    if not len(y):
        empty = np.zeros(0)
        return {"rhythm": _rhythm(empty, sr, duration), "timbre": timbre,
                "structure": _structure(empty, np.zeros((12, 0)), empty, empty, empty, sr)}

    padded = np.pad(y, (_FFT // 2, _FFT // 2), mode="constant")
    framed = librosa.util.frame(padded, frame_length=_FFT, hop_length=_HOP)
    count = framed.shape[1]
    times = np.arange(count, dtype=np.float64) * _HOP / sr
    window = np.hanning(_FFT).astype(np.float32)
    frequencies = np.fft.rfftfreq(_FFT, 1 / sr).astype(np.float32)
    chroma_filter = librosa.filters.chroma(sr=sr, n_fft=_FFT, tuning=0.0)
    rms = np.zeros(count, dtype=np.float32)
    centroid = np.zeros(count, dtype=np.float32)
    low_ratio = np.zeros(count, dtype=np.float32)
    onsets = np.zeros(count, dtype=np.float32)
    chroma = np.zeros((12, count), dtype=np.float32)
    previous_magnitude = np.zeros(len(frequencies), dtype=np.float32)
    for first in range(0, count, 256):
        last = min(count, first + 256)
        samples = framed[:, first:last]
        rms[first:last] = np.sqrt(np.mean(samples * samples, axis=0))
        magnitude = np.abs(rfft(samples * window[:, None], axis=0))
        power = magnitude * magnitude
        totals = np.sum(magnitude, axis=0)
        centroid[first:last] = np.sum(magnitude * frequencies[:, None], axis=0) / np.maximum(totals, _FLOOR)
        low_ratio[first:last] = np.sum(power[frequencies < 250], axis=0) / np.maximum(np.sum(power, axis=0), _FLOOR)
        previous = np.column_stack((previous_magnitude, magnitude[:, :-1]))
        flux = np.sum(np.maximum(magnitude - previous, 0), axis=0)
        onsets[first:last] = flux / np.maximum(np.maximum(totals, np.sum(previous, axis=0)), _FLOOR)
        previous_magnitude = magnitude[:, -1].copy()
        raw_chroma = chroma_filter @ power
        chroma[:, first:last] = raw_chroma / np.maximum(np.sum(raw_chroma, axis=0), _FLOOR)
    rms_db = np.maximum(-120, 20 * np.log10(np.maximum(rms, 1e-6)))
    onsets[0] = 0
    valid_audio = rms > 1e-5
    if np.any(valid_audio):
        mean_chroma = np.mean(chroma[:, valid_audio], axis=1)
        mean_chroma /= max(float(np.sum(mean_chroma)), _FLOOR)
        timbre["chroma_mean"] = [round(float(value), 6) for value in mean_chroma]

    step = max(1, int(round(0.35 * sr / _HOP)))
    scale = max(float(np.max(onsets)), _FLOOR)
    for first in range(0, count, step):
        last = min(count, first + step)
        selection = slice(first, last)
        timbre["frames"].append({
            "time_seconds": round(min(duration, float(np.mean(times[selection]))), 6),
            "rms_dbfs": round(float(np.mean(rms_db[selection])), 4),
            "spectral_centroid_hz": round(float(np.mean(centroid[selection])), 3),
            "low_band_ratio": round(float(np.mean(low_ratio[selection])), 6),
            "onset_strength": round(float(np.max(onsets[selection]) / scale), 6),
        })
    from .timing import attack_candidates,observe_timing
    rhythm=_rhythm(onsets,sr,duration)
    attacks=attack_candidates(onsets,rms_db,sr,_HOP,duration)
    timing=observe_timing([r['time_seconds'] for r in attacks['events']],rhythm['beats_seconds'])
    timing['beat_reference']='Baseline estimated global beat sequence'
    from .repetition import repeated_passages
    from .harmony import harmonic_candidates
    structure = _structure(times, chroma, rms_db, centroid, low_ratio, sr)
    structure['repetition'] = repeated_passages(times, chroma, rms_db)
    return {
        "rhythm": rhythm, "timbre": timbre, "attacks":attacks,"timing":timing,
        "structure": structure,
        "harmony": harmonic_candidates(times, chroma, rms_db),
    }
