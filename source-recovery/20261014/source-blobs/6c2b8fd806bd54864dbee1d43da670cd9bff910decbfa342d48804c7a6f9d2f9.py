"""Source-derived kick view and groove clocks; no synthesized/quantized kicks."""
import numpy as np
from scipy.ndimage import uniform_filter1d
from scipy.signal import butter, sosfiltfilt, find_peaks


def copy_groove(source, first, last):
    if not 0 <= first < last <= len(source) or not np.isfinite(source).all():
        raise ValueError('Finite nonempty source interval required.')
    return source[first:last].copy()


def map_events(events, source_knots, target_knots):
    x, y = np.asarray(source_knots, dtype=float), np.asarray(target_knots, dtype=float)
    if (len(x) < 2 or len(x) != len(y) or not np.isfinite(x).all() or not np.isfinite(y).all()
            or np.any(np.diff(x) <= 0) or np.any(np.diff(y) <= 0)):
        raise ValueError('Complete increasing source and target clocks required.')
    events = np.asarray(events, dtype=float)
    if not np.isfinite(events).all() or np.any(events < x[0]) or np.any(events > x[-1]):
        raise ValueError('Events must be inside their source clock.')
    return np.rint(np.interp(events, x, y)).astype(int).tolist()


def band(audio, rate, low, high):
    if len(audio) < 32:
        raise ValueError('A complete PCM interval is required.')
    sos = butter(4, (low, min(high, .45 * rate)), btype='bandpass', fs=rate, output='sos')
    return sosfiltfilt(sos, audio, axis=0)


def extract_kick(drums, rate):
    """Keep original low-body/attack PCM at its original clock, with possible bleed.

    Low-band peaks locate candidates; they are not beat anchors. Attack gates
    use original higher-band audio. Neither filter generates or moves a hit.
    This is a heuristic kick-focused view, not a certified kick-only stem.
    """
    if drums.ndim != 2 or drums.shape[1] != 2 or not np.isfinite(drums).all():
        raise ValueError('Finite stereo source drums required.')
    low = band(drums, rate, 25, 130)
    # Resolve an envelope, not individual low-tone cycles or ringing tails.
    energy = uniform_filter1d(np.mean(low ** 2, axis=1), max(1, round(rate * .015)))
    strongest = float(np.max(energy))
    threshold = max(1e-4, strongest * .075)
    peaks, _ = find_peaks(energy, height=threshold, prominence=max(1e-4, strongest * .035),
                          distance=max(1, round(rate * .09)))
    low_gate = np.zeros(len(drums))
    attack_gate = np.zeros(len(drums))
    events = []
    for peak in peaks:
        first = max(0, int(peak) - round(rate * .055))
        below = np.flatnonzero(energy[first:peak + 1] <= .10 * energy[peak])
        onset = first + int(below[-1]) if len(below) else first
        start = max(0, onset - round(rate * .003))
        end = min(len(drums), onset + round(rate * .26))
        size = end - start
        window = np.ones(size)
        fade = min(size // 2, max(1, round(rate * .025)))
        window[-fade:] = np.linspace(1, 0, fade)
        head = min(size, max(1, round(rate * .002)))
        window[:head] *= np.linspace(0, 1, head)
        low_gate[start:end] = np.maximum(low_gate[start:end], window)
        end_attack = min(len(drums), onset + round(rate * .028))
        attack = np.ones(end_attack - start)
        tail = min(len(attack), max(1, round(rate * .010)))
        attack[-tail:] = np.linspace(1, 0, tail)
        head = min(len(attack), max(1, round(rate * .001)))
        attack[:head] *= np.linspace(0, 1, head)
        attack_gate[start:end_attack] = np.maximum(attack_gate[start:end_attack], attack)
        events.append({'frame': int(onset), 'low_energy_peak_frame': int(peak),
                       'source_attack_start_frame': start, 'source_tail_end_frame': end,
                       'basis': 'source-drum-lowband-transient', 'low_energy': float(energy[peak])})
    high = band(drums, rate, 130, 6000)
    layer = low * low_gate[:, None] + high * attack_gate[:, None]
    return layer, {'method': 'zero-phase source lowbody and source transient-gated attack',
                   'generated_samples': False, 'quantized_events': False, 'events': events,
                   'body_band_hz': [25, 130], 'attack_band_hz': [130, min(6000, .45 * rate)],
                   'envelope_seconds': .015,
                   'limits': 'Heuristic view; low snare, hats or other drum bleed can remain.'}
