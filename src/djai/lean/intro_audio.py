"""Source-derived intro PCM assembly; musical labels remain caller estimates.

These functions do not detect beats, certify vocal removal or evaluate taste.
They retain a supplied four-bar groove and build a frame-exact pickup handoff.
File/source binding and bounded execution belong to the calling workflow.
"""
from __future__ import annotations

import hashlib

import numpy as np


def _pcm(value, label, *, empty=False):
    if (not isinstance(value, np.ndarray) or value.ndim != 2
            or value.shape[1] != 2 or value.dtype.kind != 'f'
            or (not empty and not len(value))):
        raise ValueError(f'{label} must be a floating stereo PCM array.')
    if not np.isfinite(value).all() or np.max(np.abs(value), initial=0) > 1e6:
        raise ValueError(f'{label} contains invalid or excessive PCM samples.')
    return value


def _frame(value, label, *, minimum=0, maximum=None):
    if (isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, np.integer))
            or value < minimum or maximum is not None and value > maximum):
        raise ValueError(f'Invalid {label}.')
    return int(value)


def _pcm_hash(value):
    return hashlib.sha256(np.asarray(value, dtype='<f4').tobytes(order='C')).hexdigest()


def apply_uniform_output_gain(pcm, gain, *, allow_boost=False):
    """One linked constant gain; boost requires an explicit opt-in."""
    if type(allow_boost) is not bool:
        raise ValueError('allow_boost must be an explicit boolean.')
    pcm = _pcm(pcm, 'uniform output source')
    if (type(gain) not in (int, float) or not np.isfinite(gain) or gain <= 0 or (gain > 1 and not allow_boost)
            or pcm.dtype != np.float32):
        raise ValueError('Uniform output gain requires FLOAT32 PCM and a finite permitted constant gain.')
    if gain == 1:
        return pcm.copy()
    transformed = (pcm.astype(np.float64) * gain).astype(np.float32)
    if not np.isfinite(transformed).all():
        raise ValueError('Uniform output gain produced nonfinite PCM.')
    return transformed


def fade_melody_preroll(original, other, rate, *, protected_tail_frames=0):
    """Admit broad OTHER smoothly, retaining the canonical separation residual."""
    _frame(rate, 'sample rate', minimum=8000, maximum=192000)
    original, other = _pcm(original, 'source pickup'), _pcm(other, 'other pickup')
    if original.shape != other.shape or original.dtype != np.float32 or other.dtype != np.float32:
        raise ValueError('Melody fade requires aligned FLOAT32 stereo pickups.')
    tail = _frame(protected_tail_frames, 'protected pickup tail', maximum=len(original))
    count = len(original)-tail
    gains = np.ones(len(original), dtype=np.float64)
    if count > 1:
        gains[:count] = .5-.5*np.cos(np.linspace(0., np.pi, count))
    elif count == 1:
        gains[0] = 0.
    shaped = (original.astype(np.float64)-(1-gains[:, None])*other.astype(np.float64)).astype(np.float32)
    # Unity regions retain the exact original decoded samples.
    shaped[gains == 1] = original[gains == 1]
    return shaped, {'method': 'raised_cosine_broad_other_admission_retaining_canonical_residual',
                    'fade_frames': count, 'protected_tail_frames': tail,
                    'melody_gain_start': float(gains[0]), 'melody_gain_end': float(gains[-1]),
                    'limitations': ['OTHER is broad accompaniment, not exact isolated melody.',
                                    'Separation leakage can affect apparent voice or percussion.']}


def source_drum_sweep(drums, rate, output_frames, final_bar_start):
    """A restrained bandpass drum lift; no synthetic noise or replacement kick."""
    rate = _frame(rate, 'sample rate', minimum=8000, maximum=192000)
    drums = _pcm(drums, 'source drums')
    frames = _frame(output_frames, 'effect output frames', minimum=1, maximum=rate*240)
    start = _frame(final_bar_start, 'effect final bar', maximum=frames-1)
    width = frames-start
    if width > len(drums):
        raise ValueError('Source drum texture cannot cover the supplied final bar.')
    sweep = np.zeros((frames, 2), dtype=np.float32)
    texture = drums[-width:].astype(np.float64)
    texture -= np.mean(texture, axis=0)
    from scipy.signal import butter, sosfilt
    band = sosfilt(butter(2, [min(1500., .18*rate), min(9000., .45*rate)],
                          btype='bandpass', fs=rate, output='sos'), texture, axis=0)
    source_rms = float(np.sqrt(np.mean(texture*texture)))
    band_rms = float(np.sqrt(np.mean(band*band)))
    admitted = source_rms > 1e-8 and band_rms >= .01*source_rms
    if admitted:
        # The lift rises and returns to zero inside the existing final bar.
        t = np.linspace(0., 1., width)
        lift = band*(np.sin(np.pi*t)**2*np.sqrt(t))[:, None]
        peak = float(np.max(np.abs(lift), initial=0))
        if peak > 1e-8:
            lift *= min(1., .025/peak)
            sweep[start:] = lift.astype(np.float32)
            sweep[start] = sweep[-1] = 0.
    return sweep, {'effect_source': 'same_song_drums',
                   'effect_method': 'bandpass_source_drum_final_bar_lift',
                   'admitted': bool(np.any(sweep)), 'sample_peak_limit': .025,
                   'limitations': ['Filtered drum texture is not a certified isolated cymbal or snare.',
                                   'Musical suitability remains unqualified.']}


def _mid_weights(frames, rate):
    """Smooth, zero-phase midband on a periodically repeated source phrase."""
    frequencies = np.fft.rfftfreq(frames, 1./rate)
    low_start, low_end = 300., 600.
    high_start, high_end = min(3500., .3*rate), min(6000., .45*rate)
    rise = np.clip((frequencies-low_start)/(low_end-low_start), 0., 1.)
    fall = np.clip((high_end-frequencies)/(high_end-high_start), 0., 1.)
    return (.5-.5*np.cos(np.pi*rise))*(.5-.5*np.cos(np.pi*fall))


def restrain_accompaniment(other, rhythm, rate):
    """Limit a dominant OTHER midband without suppressing its whole spectrum.

    Frequency regions do not identify instruments. Six dB is a conservative
    processing ceiling for this version, not a professional quality criterion.
    A quiet donor remains necessary; this cannot repair separation artifacts.
    """
    rate = _frame(rate, 'sample rate', minimum=8000, maximum=192000)
    other, rhythm = _pcm(other, 'other'), _pcm(rhythm, 'rhythm')
    if other.shape != rhythm.shape:
        raise ValueError('Accompaniment treatment requires aligned stereo PCM.')
    weights = _mid_weights(len(other), rate)
    other_spectrum = np.fft.rfft(other.astype(np.float64), axis=0)
    middle = np.fft.irfft(other_spectrum*weights[:, None], n=len(other), axis=0)
    rhythm_middle = np.fft.irfft(
        np.fft.rfft(rhythm.astype(np.float64), axis=0)*weights[:, None],
        n=len(other), axis=0)
    other_rms = float(np.sqrt(np.mean(middle*middle)))
    rhythm_rms = float(np.sqrt(np.mean(rhythm_middle*rhythm_middle)))
    floor = 10**(-6./20.)
    gain = float(np.clip(rhythm_rms/other_rms, floor, 1.)) if other_rms > 1e-12 else 1.
    shaped = (other.astype(np.float64)-(1.-gain)*middle).astype(np.float32)
    if gain == 1.:
        shaped = other.astype(np.float32, copy=True)
    return shaped, {
        'method': 'periodic_zero_phase_linked_stereo_adaptive_midband',
        'scope': 'broad_other_midband_not_isolated_melody',
        'mid_gain': gain, 'mid_gain_db': float(20*np.log10(gain)),
        'maximum_mid_attenuation_db': 6.,
        'other_mid_rms': other_rms, 'rhythm_mid_rms': rhythm_rms,
        'low_transition_hz': [300., 600.],
        'high_transition_hz': [min(3500., .3*rate), min(6000., .45*rate)],
        'limitations': ['Six dB is a versioned engineering ceiling, not a taste gate.',
                        'A frequency band is not an isolated instrument.',
                        'Periodic filtering assumes the supplied phrase is loopable.',
                        'This does not certify vocal removal or separation fidelity.'],
    }


def instrumental_band_changes(reference, rendered, rate):
    """Gain-aligned band energy change; no claim of perceptual qualification."""
    rate = _frame(rate, 'sample rate', minimum=8000, maximum=192000)
    reference, rendered = _pcm(reference, 'instrumental control'), _pcm(rendered, 'rendered phrase')
    if reference.shape != rendered.shape:
        raise ValueError('Band comparison requires aligned stereo PCM.')
    frequencies = np.fft.rfftfreq(len(reference), 1./rate)
    spectra = [np.fft.rfft(value.astype(np.float64), axis=0) for value in (reference, rendered)]
    changes = {}
    for low, high in ((20, 160), (160, 1000), (1000, 5000), (5000, 16000)):
        mask = (frequencies >= low) & (frequencies < high)
        energies = [float(np.sum(np.abs(value[mask])**2)) for value in spectra]
        changes[f'{low}_{high}_hz'] = (
            float(10*np.log10(energies[1]/energies[0]))
            if energies[0] > 1e-18 and energies[1] > 1e-18 else None)
    return {'method': 'stereo_periodic_phrase_spectral_energy_ratio',
            'band_changes_db': changes,
            'limitations': ['Reference is the same separated instrumental, not an artifact-free master.',
                            'Band changes do not measure taste or residual vocal presence.']}


def make_intro(drums, bass, other, rate, bar_offsets_frames, *, transition_lift=True,
               accompaniment_policy='restrained_midband_v2'):
    """Repeat the same source four-bar phrase, then make a final-bar drum fill.

    Full supplied drum samples and hit positions survive in the repeated base.
    The fill uses differentiated source drums, not a synthesized kick or noise.
    Broad-stem leakage and whether the fill fits the song require review.
    """
    rate = _frame(rate, 'sample rate', minimum=8000, maximum=192000)
    if type(transition_lift) is not bool:
        raise ValueError('Transition lift must be an explicit boolean.')
    if not isinstance(accompaniment_policy, str) or accompaniment_policy not in (
            'restrained_midband_v2', 'legacy_broad_gain_v1'):
        raise ValueError('Unknown accompaniment policy.')
    stems = [_pcm(value, label) for value, label in
             ((drums, 'drums'), (bass, 'bass'), (other, 'other'))]
    frames = len(drums)
    if any(value.shape != drums.shape for value in stems):
        raise ValueError('All supplied stem phrases must be aligned.')
    if not isinstance(bar_offsets_frames, (list, tuple)) or len(bar_offsets_frames) != 5:
        raise ValueError('Four source bars require five frame offsets.')
    offsets = [_frame(value, 'bar frame offset', maximum=frames)
               for value in bar_offsets_frames]
    if (offsets[0] != 0 or offsets[-1] != frames
            or any(b <= a for a, b in zip(offsets, offsets[1:]))):
        raise ValueError('Source bars must span the complete ordered phrase.')
    reference = drums.astype(np.float64)+bass.astype(np.float64)+other.astype(np.float64)
    if accompaniment_policy == 'legacy_broad_gain_v1':
        # Explicit replay of a previously accepted artifact; never a fallback.
        phrase = (.8*drums.astype(np.float64)+bass.astype(np.float64)+.08*other.astype(np.float64))
        treatment = {'method': 'historical_broad_other_gain', 'mid_gain': .08,
                     'limitations': ['Historical replay only; broad suppression can damage source texture.']}
        stem_gains = {'drums': .8, 'bass': 1., 'other': .08}
    else:
        rhythm = drums.astype(np.float64)+bass.astype(np.float64)
        shaped_other, treatment = restrain_accompaniment(other, rhythm, rate)
        phrase = rhythm+shaped_other.astype(np.float64)
        stem_gains = {'drums': 1., 'bass': 1., 'other': None}
    peak = float(np.max(np.abs(phrase), initial=0))
    gain = min(1., .8 / peak) if peak else 1.
    phrase = (phrase * gain).astype(np.float32)
    base = np.concatenate((phrase, phrase))
    final_bar = frames + offsets[-2]
    effect = np.zeros_like(base)
    # First difference suppresses sustained bass in the drum stem. This is a
    # source-derived transient texture, not a certified isolated snare.
    high = np.diff(drums.astype(np.float64), axis=0, prepend=drums[:1])
    attack = int(np.argmax(np.sum(high * high, axis=1)))
    size = min(frames - attack, max(2, round(.03 * rate)))
    burst = high[attack:attack + size].copy()
    if len(burst) > 1:
        # Preserve its attack while smoothly tapering the copied texture.
        burst *= np.linspace(1., 0., len(burst))[:, None]
    width = len(base) - final_bar
    if np.any(burst):
        # A restrained accelerating roll stays wholly inside the last bar.
        for position in (0., .25, .5, .625, .75, .8125, .875, .9375):
            start = final_bar + min(width - 1, round(position * width))
            count = min(len(burst), len(base) - start)
            effect[start:start + count] += (burst[:count] * (.025 + .075 * position)).astype(np.float32)
        effect_peak = float(np.max(np.abs(effect), initial=0))
        if effect_peak > .08:
            effect *= np.float32(.08 / effect_peak)
        # Fade out completely at the cue; no fill tail is added to the body.
        effect[final_bar:] *= np.sin(np.linspace(0., np.pi, width))[:, None].astype(np.float32)
    lift_info = {'admitted': False, 'reason': 'explicitly disabled'}
    if transition_lift:
        lift, lift_info = source_drum_sweep(drums, rate, len(base), final_bar)
        effect += lift
        combined_peak = float(np.max(np.abs(effect), initial=0))
        if combined_peak > .08:
            effect *= np.float32(.08/combined_peak)
    info = {
        'phrase_frames': frames, 'intro_frames': len(base),
        'sample_rate_hz': rate, 'source_bar_offsets_frames': offsets,
        'final_bar_start_frame': final_bar, 'intro_gain': gain,
        'stem_gains': stem_gains,
        'accompaniment_policy': accompaniment_policy,
        'accompaniment_treatment': treatment,
        'gain_aligned_instrumental_comparison': instrumental_band_changes(
            reference*gain, phrase, rate),
        'repeated_phrase_sample_identity': bool(np.array_equal(base[:frames], base[frames:])),
        'effect_source': 'same_song_drums',
        'effect_method': 'differentiated_source_drum_texture_final_bar_roll',
        'transition_lift': lift_info,
        'limitations': ['Bar and cue labels are supplied estimates.',
                        'Broad stems may contain vocal leakage and artifacts.',
                        'Fill instrument identity and musical suitability are unverified.'],
    }
    return base, effect, info


def assemble_prefix(base, effect, preroll, final_bar_start, *, base_fade_frames=None):
    """Assemble only the intro, allowing a caller to stream the original body.

    If the source pickup exceeds the final bar, retain its last bar. The caller
    must append original PCM starting at its recorded source cue immediately.
    No body gain, EQ, compression or timing modification is applied here.
    """
    base = _pcm(base, 'intro base')
    effect = _pcm(effect, 'intro effect')
    preroll = _pcm(preroll, 'source pickup', empty=True)
    if base.shape != effect.shape:
        raise ValueError('Intro base and effect must have the same frame timeline.')
    final_bar_start = _frame(final_bar_start, 'final bar start', maximum=len(base)-1)
    if np.any(effect[:final_bar_start]):
        raise ValueError('Transition effect must stay within the final intro bar.')
    width = len(base) - final_bar_start
    fade_frames = width if base_fade_frames is None else _frame(
        base_fade_frames, 'base fade frames', minimum=1, maximum=width)
    retained = min(len(preroll), width)
    pickup = preroll[len(preroll)-retained:] if retained else preroll[:0]
    start = len(base) - retained
    prefix = base.astype(np.float64, copy=True)
    # End the outgoing instrumental exactly at the incoming counted downbeat.
    fade = np.cos(np.linspace(0., np.pi / 2, fade_frames)) if fade_frames > 1 else np.zeros(1)
    fade[-1] = 0.
    prefix[len(base)-fade_frames:] *= fade[:, None]
    prefix += effect.astype(np.float64)
    if retained:
        pickup = pickup.astype(np.float64, copy=True)
        head = min(128, retained)
        if head > 1:
            pickup[:head] *= (.5 - .5 * np.cos(np.linspace(0., np.pi, head)))[:, None]
        prefix[start:] += pickup
    prefix = prefix.astype(np.float32)
    return prefix, {
        'intro_frames': len(base), 'cue_output_frame': len(base),
        'final_bar_start_frame': final_bar_start,
        'base_fade_frames': fade_frames, 'base_fade_start_frame': len(base)-fade_frames,
        'preroll_frames': retained, 'trimmed_preroll_frames': len(preroll)-retained,
        'preroll_start_output_frame': start,
        'source_pickup_head_fade_frames': min(128, retained) if retained > 1 else 0,
        'inserted_gap_frames': 0,
        'prefix_peak': float(np.max(np.abs(prefix), initial=0)),
        'base_before_final_bar_sample_identity': bool(np.array_equal(prefix[:final_bar_start],
                                                                    base[:final_bar_start].astype(np.float32))),
    }


def join_on_cue(base, effect, original, source_entry, final_bar_start):
    """Join a small in-memory source; large-file callers should stream its body."""
    original = _pcm(original, 'original source')
    if original.dtype.itemsize != 4:
        raise ValueError('A bit-identical FLOAT32 body requires FLOAT32 original PCM.')
    source_entry = _frame(source_entry, 'source cue', maximum=len(original)-1)
    prefix, info = assemble_prefix(base, effect, original[:source_entry], final_bar_start)
    body = original[source_entry:].astype(np.float32, copy=True)
    output = np.concatenate((prefix, body))
    source_hash = _pcm_hash(body)
    rendered_hash = _pcm_hash(output[len(prefix):])
    info.update(source_entry_frame=source_entry,
                preroll_source_start_frame=source_entry-info['preroll_frames'],
                source_post_cue_float32_pcm_sha256=source_hash,
                output_post_cue_float32_pcm_sha256=rendered_hash,
                post_cue_sample_identity=source_hash == rendered_hash,
                output_frames=len(output), post_cue_gain=1.)
    return output, info
