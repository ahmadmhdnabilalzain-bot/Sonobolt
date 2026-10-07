"""Deterministic stereo effect primitives with explicit control trajectories.

These execute controls, not musical decisions or a learned turntablist style.
"""
import math
import numpy as np

# About 109 seconds at 44.1 kHz, or 40 MiB per float32 stereo array.
MAX_OUTPUT_FRAMES = 4_800_000


def _audio(audio: np.ndarray) -> np.ndarray:
    source = np.asarray(audio)
    if source.ndim != 2 or source.shape[1] != 2 or not len(source):
        raise ValueError('Audio must be a nonempty frames-by-two stereo array')
    if len(source) > MAX_OUTPUT_FRAMES or not np.issubdtype(source.dtype, np.number) or np.iscomplexobj(source):
        raise ValueError('Audio must be real numeric samples within the frame limit')
    if not np.isfinite(source).all():
        raise ValueError('Audio must contain only finite samples')
    return source.astype(np.float64, copy=False)


def beat_delay_samples(sample_rate: int, bpm: float, beats: float = 1.0) -> int:
    """Round a supplied beat interval to the nearest sample; no tempo inference."""
    if isinstance(sample_rate, bool) or not isinstance(sample_rate, (int, np.integer)) or sample_rate <= 0:
        raise ValueError('sample_rate must be a positive integer')
    if not math.isfinite(bpm) or bpm <= 0 or not math.isfinite(beats) or beats <= 0:
        raise ValueError('bpm and beats must be finite and positive')
    interval = sample_rate * 60.0 / bpm * beats
    if not math.isfinite(interval) or interval < 1 or interval > MAX_OUTPUT_FRAMES:
        raise ValueError('Beat interval exceeds supported sample bounds')
    return int(round(interval))


def feedforward_echo(audio: np.ndarray, delay_samples: int,
                     decays: tuple[float, ...] = (.5, .25)) -> np.ndarray:
    """Return dry signal plus up to four delayed copies, retaining the full tail.

    decays[k] is the gain of the copy at (k+1)*delay_samples. Gains must lie
    in [0,1] and be nonincreasing. No feedback, normalization or clipping occurs.
    Use beat_delay_samples to derive the explicit delay from tempo.
    """
    source = _audio(audio)
    if isinstance(delay_samples, bool) or not isinstance(delay_samples, (int, np.integer)) or delay_samples <= 0:
        raise ValueError('delay_samples must be a positive integer')
    gains = np.asarray(decays, dtype=np.float64)
    if gains.ndim != 1 or not 1 <= len(gains) <= 4:
        raise ValueError('Provide one to four decay gains')
    if not np.isfinite(gains).all() or np.any((gains < 0) | (gains > 1)) or np.any(np.diff(gains) > 0):
        raise ValueError('Decay gains must be finite, in [0,1], and nonincreasing')
    frames = len(source) + int(delay_samples)*len(gains)
    if frames > MAX_OUTPUT_FRAMES:
        raise ValueError('Echo output exceeds the frame limit')
    output = np.zeros((frames, 2), dtype=np.float64)
    output[:len(source)] = source
    with np.errstate(over='ignore', invalid='ignore'):
        for index, gain in enumerate(gains, start=1):
            offset = index*int(delay_samples)
            output[offset:offset+len(source)] += source*gain
    if not np.isfinite(output).all():
        raise ValueError('Echo arithmetic produced nonfinite samples')
    return output


def sample_cue_trajectory(audio: np.ndarray, positions: np.ndarray,
                          gain_envelope: np.ndarray) -> np.ndarray:
    """Sample explicit fractional frame positions with linear interpolation.

    Backward/repeated positions execute reversal/holding; gains in [0,1] execute
    crossfader cuts. This is not an anti-aliased variable-speed resampler, and fast
    or discontinuous trajectories can alias/click. No extrapolation is allowed.
    """
    source = _audio(audio)
    positions = np.asarray(positions, dtype=np.float64)
    gains = np.asarray(gain_envelope, dtype=np.float64)
    if positions.ndim != 1 or not 1 <= len(positions) <= MAX_OUTPUT_FRAMES:
        raise ValueError('Positions must be a nonempty bounded one-dimensional array')
    if gains.shape != positions.shape:
        raise ValueError('Gain envelope must match positions')
    if not np.isfinite(positions).all() or np.any((positions < 0) | (positions > len(source)-1)):
        raise ValueError('Positions must be finite and within source frame bounds')
    if not np.isfinite(gains).all() or np.any((gains < 0) | (gains > 1)):
        raise ValueError('Gain envelope must be finite and within [0,1]')
    output = np.empty((len(positions), 2), dtype=np.float64)
    for start in range(0, len(positions), 16384):
        p = positions[start:start+16384]
        lower = np.floor(p).astype(np.int64)
        upper = np.minimum(lower+1, len(source)-1)
        fraction = (p-lower)[:, None]
        # Weighted sum avoids overflow from subtracting opposite extreme values.
        with np.errstate(over='ignore', invalid='ignore'):
            block = (source[lower]*(1-fraction) + source[upper]*fraction)*gains[start:start+len(p),None]
        if not np.isfinite(block).all():
            raise ValueError('Trajectory arithmetic produced nonfinite samples')
        output[start:start+len(p)] = block
    return output
