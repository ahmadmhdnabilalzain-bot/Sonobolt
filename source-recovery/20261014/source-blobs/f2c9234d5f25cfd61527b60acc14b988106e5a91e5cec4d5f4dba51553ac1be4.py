"""Experimental stem ownership and harmonic matching; no music-quality claim."""
import numpy as np


def balance_bass(audio, target_rms):
    rms = float(np.sqrt(np.mean(audio ** 2)))
    if not np.isfinite(rms) or rms <= 1e-8 or not np.isfinite(target_rms) or target_rms <= 0:
        raise ValueError('Real nonzero bass and finite energy target required.')
    gain = min(2.5, target_rms / rms)
    return audio * gain, gain


def ownership(native_rms, reference_rms):
    if not np.isfinite(reference_rms) or reference_rms <= 0:
        raise ValueError('Positive real donor energy required.')
    native = np.asarray(native_rms, dtype='float64')
    if not np.isfinite(native).all() or np.any(native < 0):
        raise ValueError('Finite nonnegative native energy required.')
    ratio = np.clip(native / reference_rms, 0, 1)
    own = ratio * ratio * (3 - 2 * ratio)
    return own, 1 - own


def band(audio, rate, low, high):
    data = np.asarray(audio, dtype='float64')
    frequencies = np.fft.rfftfreq(len(data), 1 / rate)
    spectrum = np.fft.rfft(data, axis=0)
    mask = (frequencies >= low) & (frequencies <= high)
    spectrum *= mask[:, None]
    return np.fft.irfft(spectrum, n=len(data), axis=0)


def intro_eq(audio, rate):
    frequencies = np.fft.rfftfreq(len(audio), 1 / rate)
    # Short raised-cosine crossover shoulders avoid abrupt spectral cutoffs.
    transition = np.clip((frequencies - 140) / 100, 0, 1)
    mid = 0.5 - 0.5 * np.cos(np.pi * transition)
    transition = np.clip((frequencies - 3500) / 1000, 0, 1)
    high = 0.5 - 0.5 * np.cos(np.pi * transition)
    gain = 1 + (10 ** (-6 / 20) - 1) * mid
    gain += (10 ** (-3 / 20) - 10 ** (-6 / 20)) * high
    return np.fft.irfft(np.fft.rfft(audio, axis=0) * gain[:, None], n=len(audio), axis=0)


def chroma(audio, rate, low=45, high=1600):
    data = np.mean(audio, axis=1)
    spectrum = np.abs(np.fft.rfft(data * np.hanning(len(data))))
    frequencies = np.fft.rfftfreq(len(data), 1 / rate)
    selected = (frequencies >= low) & (frequencies <= high)
    midi = np.rint(69 + 12 * np.log2(frequencies[selected] / 440)).astype(int)
    values = spectrum[selected] / np.sqrt(frequencies[selected])
    result = np.bincount(midi % 12, weights=values, minlength=12).astype('float64')
    norm = float(np.linalg.norm(result))
    return result / norm if norm else result


def choose_harmonic(candidates, target):
    scores = []
    for candidate in candidates:
        count = min(len(candidate), len(target))
        a = np.asarray(candidate[:count], dtype='float64')
        b = np.asarray(target[:count], dtype='float64')
        an = np.linalg.norm(a, axis=1)
        bn = np.linalg.norm(b, axis=1)
        scores.append(float(np.mean(np.sum(a * b, axis=1) / np.maximum(an * bn, 1e-12))))
    if not scores:
        raise ValueError('Actual donor harmonic observations required.')
    choice = int(np.argmax(scores))
    return choice, scores[choice]


def smooth_gain(anchors, values, count):
    anchors = np.asarray(anchors, dtype=int)
    values = np.asarray(values, dtype='float64')
    if len(anchors) != len(values) or len(anchors) < 2 or np.any(np.diff(anchors) <= 0):
        raise ValueError('Increasing gain anchors required.')
    output = np.empty(count, dtype='float64')
    output[:max(0, min(count, anchors[0]))] = values[0]
    for left, right, first, last in zip(anchors[:-1], anchors[1:], values[:-1], values[1:]):
        lo, hi = max(0, left), min(count, right)
        if hi <= lo:
            continue
        p = (np.arange(lo, hi) - left) / (right - left)
        p = 0.5 - 0.5 * np.cos(np.pi * p)
        output[lo:hi] = first + (last - first) * p
    output[max(0, min(count, anchors[-1])):] = values[-1]
    return output


def edge_fade(audio, frames=128):
    result = np.asarray(audio, dtype='float64').copy()
    count = min(frames, len(result) // 2)
    if count:
        fade = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, count))
        result[:count] *= fade[:, None]
        result[-count:] *= fade[::-1, None]
    return result


def combine(original, intro, ingress, native_low, native_bass, native_other,
            kick, bass, other, own_kick, own_bass, other_gain,
            handoff_start, handoff_end, release_start):
    count = len(kick)
    if any(len(x) != count for x in (native_low, native_bass, native_other, bass, other, own_kick, own_bass, other_gain)):
        raise ValueError('All support components must share the original source clock.')
    release = smooth_gain([0, release_start, count - 1], [1, 1, 0], count)
    fade = smooth_gain([0, handoff_start, handoff_end, count - 1], [0, 0, 1, 1], count)
    altered = original.copy()
    p_kick = (1 - own_kick) * release
    p_bass = (1 - own_bass) * release
    p_other = other_gain * (1 - fade)
    altered[:count] += (kick - native_low) * p_kick[:, None]
    altered[:count] += (bass - native_bass) * p_bass[:, None]
    altered[:count] += (other - native_other) * p_other[:, None]
    output = np.zeros((ingress + len(original), 2), dtype='float64')
    output[ingress:] = altered
    # Preserve the instrumental prefix; only the original pickup overlaps it.
    prefix = intro.copy()
    if len(prefix) > ingress:
        overlap = len(prefix) - ingress
        p = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, overlap))
        prefix[ingress:] *= (1 - p)[:, None]
        output[ingress:len(prefix)] *= p[:, None]
    output[:len(prefix)] += prefix
    if not np.isfinite(output).all():
        raise ValueError('Remake contains nonfinite samples.')
    return output
