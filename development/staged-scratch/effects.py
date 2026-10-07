"""Deterministic stereo effect primitives with explicit control trajectories.

These execute controls, not musical decisions or a learned turntablist style.
"""
import math
import numpy as np

# About 109 seconds at 44.1 kHz, or 40 MiB per float32 stereo array.
MAX_OUTPUT_FRAMES = 4_800_000
BANDLIMIT_CHUNK_FRAMES = 8
BANDLIMIT_MAX_SPEED = 4.
BANDLIMIT_HALF_WIDTHS = (32, 64)
# Conservative array-workspace estimate: <=128 bytes/tap plus small vectors.
# Input conversion, returned stereo audio and interpreter overhead are separate.
BANDLIMIT_WORKSPACE_ESTIMATE_BYTES = 8*(2*64+1)*128+4096


def sample_bandlimited_cue_trajectory(audio: np.ndarray, positions: np.ndarray,
                                     gain_envelope: np.ndarray, *, half_width=32) -> np.ndarray:
    """Execute explicit source-frame motion through a finite windowed-sinc filter.

    Supports forward/backward/held positions, with at most four source frames
    per output frame. The source-Nyquist-relative cutoff is min(1,1/speed),
    where speed includes both adjacent absolute position increments. The
    Hann-windowed sinc uses half-width 32 or 64 source frames and normalizes
    each available-source kernel to unit DC gain. It never extrapolates source
    samples; edge kernels are truncated and renormalized.

    Finite support has a transition band, edge distortion and residual alias;
    abrupt motion or gain changes can still click. This executes supplied
    controls, not learned/expert turntablism or musical cue interpretation.
    Chunk workspace is conservatively estimated below 256 KiB, separately
    from input conversion and the bounded returned float64 stereo array.
    """
    source = _audio(audio)
    if not np.isfinite(source).all():
        raise ValueError('Source conversion produced nonfinite samples')
    if (isinstance(half_width, bool) or not isinstance(half_width, (int, np.integer))
            or half_width not in BANDLIMIT_HALF_WIDTHS):
        raise ValueError('Kernel half_width must be the declared integer 32 or 64')
    half_width = int(half_width)
    vectors = []
    for value, label in ((positions, 'Positions'), (gain_envelope, 'Gain envelope')):
        vector = np.asarray(value)
        if (vector.ndim != 1 or not np.issubdtype(vector.dtype, np.number)
                or np.iscomplexobj(vector)):
            raise ValueError(f'{label} must be a one-dimensional real numeric array')
        with np.errstate(over='ignore', invalid='ignore'):
            vectors.append(vector.astype(np.float64, copy=False))
    positions, gains = vectors
    if not 1 <= len(positions) <= MAX_OUTPUT_FRAMES or gains.shape != positions.shape:
        raise ValueError('Positions need a nonempty bounded matching gain envelope')
    output = np.empty((len(positions), 2), dtype=np.float64)
    offsets = np.arange(-half_width, half_width+1, dtype=np.int64)
    for start in range(0, len(positions), min(8, BANDLIMIT_CHUNK_FRAMES)):
        end = min(len(positions), start+min(8, BANDLIMIT_CHUNK_FRAMES))
        p, gain = positions[start:end], gains[start:end]
        if not np.isfinite(p).all() or np.any((p < 0) | (p > len(source)-1)):
            raise ValueError('Positions must be finite and within source frame bounds')
        if not np.isfinite(gain).all() or np.any((gain < 0) | (gain > 1)):
            raise ValueError('Gain envelope must be finite and within [0,1]')
        speed = np.zeros(len(p), dtype=np.float64)
        if start:
            speed[:] = np.abs(p-positions[start-1:end-1])
        elif len(p) > 1:
            speed[1:] = np.abs(p[1:]-p[:-1])
        until = min(end, len(positions)-1)
        if until > start:
            speed[:until-start] = np.maximum(speed[:until-start],
                np.abs(positions[start+1:until+1]-positions[start:until]))
        if not np.isfinite(speed).all():
            raise ValueError('Trajectory speed must be finite')
        context = positions[max(0, start-1):min(len(positions), end+1)]
        # Fractional positions at exactly speed4 can differ by a few ULPs
        # across exponent boundaries. This covers subtraction roundoff only.
        speed_tolerance = 4*np.spacing(max(1., float(np.max(np.abs(context)))))
        if np.any(speed > BANDLIMIT_MAX_SPEED+speed_tolerance):
            raise ValueError('Trajectory speed must not exceed four source frames per output frame')
        np.minimum(speed, BANDLIMIT_MAX_SPEED, out=speed)
        cutoff = 1/np.maximum(1., speed)
        indices = np.floor(p).astype(np.int64)[:, None]+offsets
        distance = p[:, None]-indices
        window = .5*(1+np.cos(np.pi*distance/half_width))
        window[np.abs(distance) >= half_width] = 0.
        weights = np.sinc(distance*cutoff[:, None])
        weights *= cutoff[:, None]
        weights *= window
        del window
        available = (indices >= 0) & (indices < len(source))
        weights[~available] = 0.
        # Clipped gather indexes have exactly zero weight; no outside sample
        # enters the filter, including at the first and last source frame.
        np.clip(indices, 0, len(source)-1, out=indices)
        normalizer = np.sum(weights, axis=1)
        if not np.isfinite(normalizer).all() or np.any(np.abs(normalizer) < 1e-12):
            raise ValueError('Finite filter kernel cannot be safely DC-normalized')
        weights /= normalizer[:, None]
        with np.errstate(over='ignore', invalid='ignore'):
            for channel in range(2):
                output[start:end, channel] = np.sum(source[indices, channel]*weights, axis=1)*gain
        if not np.isfinite(output[start:end]).all():
            raise ValueError('Trajectory arithmetic produced nonfinite samples')
    return output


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
