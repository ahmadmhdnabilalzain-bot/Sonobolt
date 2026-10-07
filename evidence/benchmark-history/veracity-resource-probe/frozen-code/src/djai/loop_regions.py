"""Bounded pulse-based loop regions with measured, non-artistic boundary evidence."""
import hashlib
import json
import math
from pathlib import Path
import re
import tempfile

import numpy as np
import soundfile as sf

from .audio import ROOT, decode_file
from .cache import file_hash, fingerprint
from .cut_boundaries import (MAX_PULSES, MAX_EVENTS, MAX_CROSSINGS, _number,
    _metadata, _analysis_inputs, _inputs_digest, _event_intervals, _crossings)

RATE = 44100
CONTEXT = 2205




def _integer(value, low, high, label):
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise ValueError(f'Invalid {label}.')
    return value


def _digest(value):
    if not isinstance(value, str) or not re.fullmatch('[0-9a-f]{64}', value):
        raise ValueError('Invalid source or analysis digest.')
    return value








def analysis_inputs_digest(report):
    """Digest consumed pulses, interval/coverage/text and provenance, excluding unused arrays."""
    return _inputs_digest(_analysis_inputs(report))






def _read(reader, start, count):
    if not 0 < count <= 2 * CONTEXT or start < 0 or start + count > reader.frames:
        raise ValueError('Boundary read exceeds declared limits.')
    reader.seek(start)
    samples = reader.read(count, dtype='float64', always_2d=True)
    if samples.shape != (count, 2) or not np.isfinite(samples).all() or np.max(np.abs(samples)) > 1e6:
        raise ValueError('Invalid or nonfinite boundary audio.')
    return samples


def _rms(samples):
    return float(np.sqrt(np.mean(samples * samples)))


def _spectrum(samples):
    # Average channel powers, not channel waveforms: opposite-phase stereo survives.
    spectrum = np.fft.rfft(samples * np.hanning(len(samples))[:, None], axis=0)
    return np.mean(np.abs(spectrum) ** 2, axis=1)


def _cosine(first, second):
    a, b = first.ravel(), second.ravel()
    denominator = float(np.linalg.norm(a) * np.linalg.norm(b))
    return float(np.clip(np.dot(a, b) / denominator, -1, 1)) if denominator else None


def _measure(reader, start, end):
    width = min(CONTEXT, (end - start) // 2)
    if width < 4:
        raise ValueError('Loop region is too short for boundary measurement.')
    head, tail = _read(reader, start, width), _read(reader, end - width, width)
    first_rms, last_rms = _rms(head), _rms(tail)
    jump = _rms(head[0] - tail[-1])
    derivative = _rms(np.concatenate((np.diff(head, axis=0), np.diff(tail, axis=0))))
    first_power, last_power = _spectrum(head), _spectrum(tail)
    spectral_similarity = _cosine(first_power, last_power)
    recurrence = None
    if start >= CONTEXT and end + CONTEXT <= reader.frames:
        recurrence = _cosine(_read(reader, start - CONTEXT, 2 * CONTEXT),
                             _read(reader, end - CONTEXT, 2 * CONTEXT))
    observations = []
    if max(first_rms, last_rms) <= 1e-6:
        observations.append('near_silent_boundaries')
    elif max(_rms(head - head.mean(axis=0)), _rms(tail - tail.mean(axis=0))) <= 1e-6:
        observations.append('near_constant_boundary_samples')
    else:
        concentrated = [float(np.sort(power)[-5:].sum() / power.sum()) if power.sum() else 0.
                        for power in (first_power, last_power)]
        if min(concentrated) >= .98:
            observations.append('spectrally_concentrated_boundaries')
    return {'seam': {'jump_rms': jump, 'nearby_derivative_rms': derivative,
                     'ratio': jump / derivative if derivative else None},
            'boundary': {'window_frames': width, 'head_rms': first_rms, 'tail_rms': last_rms,
                         'level_difference_db': 20 * math.log10(first_rms / last_rms)
                         if first_rms and last_rms else None,
                         'spectral_cosine_distance': 1 - spectral_similarity
                         if spectral_similarity is not None else None,
                         'neighborhood_cosine_similarity': recurrence},
            'low_information': observations}


def analyze_loop_regions(source: Path, report: dict, *, pulse_counts=(2, 4, 8, 16),
                         max_candidates=64, max_duration_seconds=20) -> dict:
    """Inspect bounded regions. Candidate order is chronological, never a quality rank."""
    source = Path(source).resolve()
    identity = _digest(report['source']['sha256'])
    duration = _number(report['source']['duration_seconds'], 'Source duration')
    if not 0 < duration <= 1200:
        raise ValueError('Source must be within 1200 seconds.')
    _integer(max_candidates, 1, 64, 'candidate cap')
    maximum = _number(max_duration_seconds, 'Maximum loop duration')
    if not 0 < maximum <= 20:
        raise ValueError('Loop duration cap must be at most 20 seconds.')
    if not isinstance(pulse_counts, (list, tuple)) or not 0 < len(pulse_counts) <= 16:
        raise ValueError('Invalid pulse counts.')
    counts = sorted({_integer(value, 1, 64, 'pulse count') for value in pulse_counts})
    inputs = _analysis_inputs(report)
    rhythm = inputs['rhythm'] or {}
    if not isinstance(rhythm, dict):
        raise ValueError('Invalid rhythm input.')
    beats = rhythm.get('beats_seconds', [])
    if not isinstance(beats, list) or len(beats) > MAX_PULSES:
        raise ValueError('Invalid or too many pulse timestamps.')
    beats = [_number(value, 'Pulse timestamp') for value in beats]
    if any(value < 0 or value > duration for value in beats) or any(b <= a for a, b in zip(beats, beats[1:])):
        raise ValueError('Pulse timestamps must be strictly increasing within source duration.')
    pulse_frames = [round(value * RATE) for value in beats]
    if any(b <= a for a, b in zip(pulse_frames, pulse_frames[1:])):
        raise ValueError('Pulse timestamps collapse on the canonical sample grid.')
    note_intervals = _event_intervals(inputs['polyphonic_notes'], 'notes', identity, duration)
    word_intervals = _event_intervals(inputs['lyrics'], 'words', identity, duration)
    inputs_hash = _inputs_digest(inputs)
    if file_hash(source) != identity:
        raise ValueError('Source identity does not match analysis.')
    configuration = {'pulse_counts': counts, 'max_candidates': max_candidates,
                     'max_duration_seconds': maximum, 'sample_rate_hz': RATE, 'channels': 2,
                     'context_frames': CONTEXT, 'max_pulse_timestamps': MAX_PULSES,
                     'max_absolute_sample_value': 1e6,
                     'analysis_inputs_sha256': inputs_hash,
                     'digest_scope': 'Pulse times, note intervals, word text/times/segment coverage and branch provenance; excludes bends, activations and worker resources.',
                     'selection': 'Evenly subsample eligible chronological proposals; no quality ranking.',
                     'frame_policy': 'Round seconds to nearest 44100 Hz sample; start inclusive, end exclusive.',
                     'crossing_policy': 'Strict interior crossing; words flattened windows/segments/words. Cuts outside word-aligned segment coverage are unknown. Counts describe observed predictions only.',
                     'decode_policy': 'Bounded FFmpeg float stereo WAV; multichannel sources use FFmpeg downmix.',
                     'information_policy': 'Boundary RMS/AC RMS <=1e-6; top five spectral bins >=0.98 on both boundaries.',
                     'temporary_pcm_max_bytes': 1200 * RATE * 2 * 4 + 4096}
    scratch_root = ROOT / '.runtime' / 'temporary'
    scratch_root.mkdir(parents=True, exist_ok=True)
    candidates = []
    with tempfile.TemporaryDirectory(prefix='loop-regions-', dir=scratch_root) as scratch:
        canonical = Path(scratch) / 'canonical.wav'
        decode_file(source, canonical, sample_rate=RATE, channels=2)
        with sf.SoundFile(canonical) as reader:
            frames = reader.frames
            if reader.samplerate != RATE or reader.channels != 2 or not 0 < frames <= RATE * 1200:
                raise ValueError('Invalid canonical loop audio.')
            if abs(frames / RATE - duration) > 2 / RATE + 1e-6:
                raise ValueError('Canonical audio timeline differs from analysis.')
            if pulse_frames and pulse_frames[-1] > frames:
                raise ValueError('Pulse is outside decoded audio.')
            def proposals():
                for first in range(len(beats)):
                    for count in counts:
                        last = first + count
                        if last < len(beats):
                            length = pulse_frames[last] - pulse_frames[first]
                            if 8 <= length <= math.floor(maximum * RATE):
                                yield first, last
            eligible = sum(1 for _ in proposals())
            selected = set(np.linspace(0, eligible - 1, min(eligible, max_candidates), dtype=int).tolist()) if eligible else set()
            for index, (first, last) in enumerate(proposals()):
                if index not in selected:
                    continue
                begin, finish = pulse_frames[first], pulse_frames[last]
                start, end = begin / RATE, finish / RATE
                first_interval = (pulse_frames[first + 1] - begin) / RATE
                last_interval = (finish - pulse_frames[last - 1]) / RATE
                candidates.append({'start_frame': begin, 'end_frame': finish,
                    'start_seconds': start, 'end_seconds': end, 'duration_seconds': end - start,
                    'start_pulse_index': first, 'end_pulse_index': last, 'pulse_count': last - first,
                    **_measure(reader, begin, finish),
                    'pulse_wrap': {'first_interval_seconds': first_interval,
                                   'last_interval_seconds': last_interval,
                                   'mismatch_seconds': first_interval - last_interval},
                    'crossings': {'notes': _crossings(note_intervals, start, end),
                                  'words': _crossings(word_intervals, start, end)}})
    if file_hash(source) != identity:
        raise ValueError('Source changed during loop-region analysis.')
    result = {'status': 'complete', 'capability_status': 'estimated', 'source_sha256': identity,
              'duration_seconds': duration, 'sample_rate_hz': RATE, 'canonical_frames': frames,
              'eligible_candidate_count': eligible, 'candidates': candidates,
              'configuration': configuration, 'implementation_fingerprint': fingerprint(configuration),
              'method': 'Pulse-bounded regions with stereo sample, derivative, RMS, spectrum and context recurrence diagnostics.',
              'score_kind': 'uncalibrated_heuristic',
              'limitations': ['No musical safety, phrase completeness, artistic suitability or bars are inferred.',
                 'Estimated beats, notes and words can be wrong. Missing word/note evidence remains unknown.',
                 'Only short boundary contexts are measured; region interiors are not certified or classified.',
                 'Boundary samples above absolute value 1,000,000 are rejected to keep numeric processing bounded; this is not a clipping threshold.',
                 'Natural attacks may have large sample jumps; silence and stationary tones can have small seams.',
                 'Context similarity is unavailable at recording edges and is not proof of a musical recurrence.',
                 'Crossings reference estimated intervals, not verified source identity or lyric accuracy.',
                 'Word boundary coverage requires word-aligned transcript segments; skipped windows and gaps remain unknown.',
                 'Candidate subsampling is chronological and may omit useful regions. No effects or fades are applied.']}
    validate_loop_regions(result, identity, duration)
    return result


def validate_loop_regions(evidence, source_sha256, duration_seconds):
    """Validate persisted candidate evidence without decoding or making quality claims."""
    if evidence.get('status') != 'complete' or _digest(evidence.get('source_sha256')) != source_sha256:
        raise ValueError('Loop-region evidence source/status mismatch.')
    duration = _number(evidence.get('duration_seconds'), 'Loop source duration')
    if not 0 < duration <= 1200 or abs(duration - _number(duration_seconds, 'Expected duration')) > 1e-6:
        raise ValueError('Loop-region duration mismatch.')
    if evidence.get('sample_rate_hz') != RATE:
        raise ValueError('Invalid loop sample rate.')
    frames = _integer(evidence.get('canonical_frames'), 1, RATE * 1200, 'canonical frames')
    if abs(frames / RATE - duration) > 2 / RATE + 1e-6:
        raise ValueError('Loop-region sample timeline mismatch.')
    config = evidence['configuration']
    if config.get('sample_rate_hz') != RATE or config.get('channels') != 2 or config.get('context_frames') != CONTEXT:
        raise ValueError('Invalid canonical loop configuration.')
    cap = _integer(config.get('max_candidates'), 1, 64, 'candidate cap')
    maximum = _number(config.get('max_duration_seconds'), 'Loop cap')
    if not 0 < maximum <= 20:
        raise ValueError('Invalid loop duration cap.')
    _digest(config.get('analysis_inputs_sha256'))
    _digest(evidence.get('implementation_fingerprint'))
    counts = config.get('pulse_counts')
    if not isinstance(counts, list) or not 0 < len(counts) <= 16:
        raise ValueError('Invalid stored pulse counts.')
    for count in counts:
        _integer(count, 1, 64, 'stored pulse count')
    if counts != sorted(set(counts)):
        raise ValueError('Stored pulse counts must be unique and ordered.')
    eligible = _integer(evidence.get('eligible_candidate_count'), 0, MAX_PULSES * 16, 'eligible count')
    rows = evidence['candidates']
    if not isinstance(rows, list) or len(rows) != min(eligible, cap):
        raise ValueError('Invalid loop candidate count.')
    seen = set()
    previous = (-1, -1)
    for row in rows:
        start = _integer(row.get('start_frame'), 0, frames - 1, 'loop start')
        end = _integer(row.get('end_frame'), start + 8, frames, 'loop end')
        pair = (start, end)
        if pair in seen or pair < previous or end - start > math.floor(maximum * RATE):
            raise ValueError('Invalid loop order, duplicate or duration.')
        seen.add(pair)
        previous = pair
        for name, expected in [('start_seconds', start / RATE), ('end_seconds', end / RATE),
                               ('duration_seconds', (end - start) / RATE)]:
            if abs(_number(row.get(name), name) - expected) > 1e-9:
                raise ValueError('Loop seconds do not match exact samples.')
        first = _integer(row.get('start_pulse_index'), 0, MAX_PULSES - 2, 'start pulse')
        last = _integer(row.get('end_pulse_index'), first + 1, MAX_PULSES - 1, 'end pulse')
        if _integer(row.get('pulse_count'), 1, 64, 'pulse count') != last - first or last - first not in counts:
            raise ValueError('Loop pulse count mismatch.')
        seam, boundary, wrap = row['seam'], row['boundary'], row['pulse_wrap']
        for name in ('jump_rms', 'nearby_derivative_rms'):
            if _number(seam.get(name), name) < 0:
                raise ValueError('Negative seam measurement.')
        if seam.get('ratio') is not None and _number(seam['ratio'], 'Seam ratio') < 0:
            raise ValueError('Negative seam ratio.')
        if (seam['nearby_derivative_rms'] == 0) != (seam.get('ratio') is None):
            raise ValueError('Seam ratio availability mismatch.')
        if seam['ratio'] is not None and not math.isclose(seam['ratio'],
                seam['jump_rms'] / seam['nearby_derivative_rms'], rel_tol=1e-9, abs_tol=1e-12):
            raise ValueError('Inconsistent seam ratio.')
        _integer(boundary.get('window_frames'), 4, min(CONTEXT, (end - start) // 2), 'boundary width')
        for name in ('head_rms', 'tail_rms'):
            if _number(boundary.get(name), name) < 0:
                raise ValueError('Negative boundary RMS.')
        for name, low, high in [('level_difference_db', -math.inf, math.inf),
                                ('spectral_cosine_distance', 0, 1),
                                ('neighborhood_cosine_similarity', -1, 1)]:
            value = boundary.get(name)
            if value is not None and not low <= _number(value, name) <= high:
                raise ValueError('Invalid boundary metric.')
        has_level = boundary['head_rms'] > 0 and boundary['tail_rms'] > 0
        if has_level != (boundary.get('level_difference_db') is not None):
            raise ValueError('Boundary level availability mismatch.')
        if has_level and not math.isclose(boundary['level_difference_db'],
                20 * math.log10(boundary['head_rms'] / boundary['tail_rms']), rel_tol=1e-9, abs_tol=1e-9):
            raise ValueError('Inconsistent boundary level difference.')
        if (start < CONTEXT or end + CONTEXT > frames) and boundary.get('neighborhood_cosine_similarity') is not None:
            raise ValueError('Boundary context is outside source audio.')
        for name in ('first_interval_seconds', 'last_interval_seconds'):
            if not 0 < _number(wrap.get(name), name) <= (end - start) / RATE:
                raise ValueError('Invalid wrap interval.')
        if abs(_number(wrap.get('mismatch_seconds'), 'Pulse mismatch') -
               (wrap['first_interval_seconds'] - wrap['last_interval_seconds'])) > 1e-9:
            raise ValueError('Inconsistent pulse mismatch.')
        labels = row.get('low_information')
        if not isinstance(labels, list) or any(label not in {
                'near_silent_boundaries', 'near_constant_boundary_samples',
                'spectrally_concentrated_boundaries'} for label in labels):
            raise ValueError('Invalid low-information observations.')
        if not isinstance(row.get('crossings'), dict) or set(row['crossings']) != {'notes', 'words'}:
            raise ValueError('Both note and word crossing states are required.')
        for item in row['crossings'].values():
            if item.get('status') not in {'unknown', 'estimated'} or item.get('reported_limit') != MAX_CROSSINGS:
                raise ValueError('Invalid crossing status.')
            for name in ('start', 'end'):
                indexes, count = item[name + '_event_indices'], item[name + '_count']
                state = item.get(name + '_status')
                if state not in {'unknown', 'estimated'} or (item['status'] == 'unknown' and state != 'unknown'):
                    raise ValueError('Invalid boundary crossing coverage.')
                if not isinstance(indexes, list) or len(indexes) > MAX_CROSSINGS:
                    raise ValueError('Invalid crossing indexes.')
                for index in indexes:
                    _integer(index, 0, MAX_EVENTS - 1, 'crossing index')
                if indexes != sorted(set(indexes)):
                    raise ValueError('Crossing indexes must be unique and ordered.')
                if state == 'unknown':
                    if count is not None or indexes:
                        raise ValueError('Unknown crossings cannot assert counts.')
                elif len(indexes) != min(_integer(count, 0, MAX_EVENTS, 'crossing count'), MAX_CROSSINGS):
                    raise ValueError('Invalid crossing count.')
