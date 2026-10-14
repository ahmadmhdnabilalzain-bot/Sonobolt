"""Reusable experimental neutral-loop, switch-cue and persistent-kick rules."""
import numpy as np


def choose_quiet(rows):
    if not rows:
        raise ValueError('Measured phrase candidates required.')
    strongest = max(r['drums_rms'] for r in rows)
    if strongest <= 1e-6:
        raise ValueError('No real rhythmic donor.')
    scores = []
    for row in rows:
        rhythm = np.hypot(row['drums_rms'], row['bass_rms'])
        eligible = row['drums_rms'] >= strongest * .25 and rhythm > 1e-6
        scores.append(row['melody_rms'] / rhythm if eligible else float('inf'))
    index = int(np.argmin(scores))
    if not np.isfinite(scores[index]):
        raise ValueError('No supported energetic low-melody phrase.')
    return index, scores


def repeat_phrase(phrase):
    if len(phrase) < 2 or not np.isfinite(phrase).all():
        raise ValueError('Finite complete four-bar PCM required.')
    return np.concatenate((phrase, phrase), axis=0)


def filtered(audio, rate, low, high):
    frequencies = np.fft.rfftfreq(len(audio), 1 / rate)
    mask = ((frequencies >= low) & (frequencies <= high)).astype(float)
    return np.fft.irfft(np.fft.rfft(audio, axis=0) * mask[:, None], n=len(audio), axis=0)


def synth_kick(rate):
    count = round(rate * .26)
    t = np.arange(count) / rate
    # Descending sine body plus a short audible attack; no source recording.
    frequency = 52 + 100 * np.exp(-t / .018)
    phase = 2 * np.pi * np.cumsum(frequency) / rate
    body = np.sin(phase) * (1 - np.exp(-t / .0015)) * np.exp(-t / .075)
    noise = np.random.default_rng(31013).normal(size=(count, 2))
    noise[:, 1] = noise[:, 0]
    attack = filtered(noise, rate, 2000, min(5000, rate * .45))[:, 0]
    attack /= max(float(np.max(np.abs(attack))), 1e-12)
    attack *= .42 * (1 - np.exp(-t / .0003)) * np.exp(-t / .007)
    mono = np.tanh(1.3 * (body + attack))
    mono *= .68 / float(np.max(np.abs(mono)))
    edge = min(32, count // 4)
    mono[:edge] *= np.linspace(0, 1, edge)
    mono[-edge:] *= np.linspace(1, 0, edge)
    return np.column_stack((mono, mono))


def pulse_schedule(observed, frames, period):
    observed = [int(v) for v in observed if 0 <= v < frames]
    if not observed or period <= 0 or any(a >= b for a, b in zip(observed, observed[1:])):
        raise ValueError('Actual increasing rhythm anchors required.')
    events = []
    for index, frame in enumerate(observed):
        if index:
            gap = frame - observed[index - 1]
            multiple = round(gap / period)
            if multiple >= 2 and abs(gap - multiple * period) <= .25 * period:
                for part in range(1, multiple):
                    events.append({'frame': observed[index - 1] + round(gap * part / multiple), 'basis': 'inferred_gap'})
        events.append({'frame': frame, 'basis': 'observed'})
    last = observed[-1]
    while last + period < frames:
        last += period
        events.append({'frame': round(last), 'basis': 'extrapolated_tail'})
    return events


def pulse_train(template, events, frames):
    layer = np.zeros((frames, 2), dtype='float64')
    for event in events:
        first = event['frame']
        count = min(len(template), frames - first)
        if count > 0:
            layer[first:first + count] += template[:count]
    return layer


def audit_kicks(layer, events, template, master_gain):
    values = []
    missing = []
    for index, event in enumerate(events):
        first = event['frame']
        count = min(len(template), len(layer) - first)
        audio = layer[first:first + count] * master_gain
        peak = float(np.max(np.abs(audio))) if count else 0
        if peak < .28:
            missing.append(index)
        values.append({'frame': first, 'basis': event['basis'], 'post_master_peak': peak})
    return {'pulse_count': len(events), 'missing_pulses': missing,
            'minimum_post_master_peak': min(v['post_master_peak'] for v in values),
            'required_post_master_peak': .28, 'pulses': values,
            'interpretation': 'Component attack floor; not perceptual audibility certification.'}


def final_bar_cue(frames, start, rate):
    if not 0 <= start < frames:
        raise ValueError('A final-bar interval is required.')
    result = np.zeros((frames, 2), dtype='float64')
    count = frames - start
    duration = count / rate
    hit_count = max(16, round(rate * .12))
    t = np.arange(hit_count) / rate
    rng = np.random.default_rng(71013)
    noise = rng.normal(size=(hit_count, 2)); noise[:, 1] = noise[:, 0]
    upper = min(rate * .45, 6500)
    lower = min(700, rate * .15)
    noise = filtered(noise, rate, lower, upper)
    noise /= max(float(np.max(np.abs(noise))), 1e-12)
    snare = (noise * .85 + np.sin(2 * np.pi * 185 * t)[:, None] * .15) * np.exp(-t / .035)[:, None]
    offsets = [0, .5, 1, 1.5, 2, 2.25, 2.5, 2.75, 3, 3.125, 3.25, 3.375, 3.5, 3.625, 3.75, 3.875]
    for beat in offsets:
        first = start + round(count * beat / 4)
        size = min(len(snare), frames - first)
        result[first:first + size] += snare[:size] * (.025 + .055 * beat / 4)
    sweep = rng.normal(size=(count, 2)); sweep[:, 1] = sweep[:, 0]
    sweep = filtered(sweep, rate, min(350, rate * .1), min(5000, rate * .45))
    sweep /= max(float(np.max(np.abs(sweep))), 1e-12)
    progress = np.linspace(0, 1, count)
    sweep *= (.025 * progress ** 2)[:, None]
    sweep[-min(64, count):] *= np.linspace(1, 0, min(64, count))[:, None]
    result[start:] += sweep
    return result
