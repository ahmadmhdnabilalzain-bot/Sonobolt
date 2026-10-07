"""Source-bound technical observations for one explicit two-deck render.

No rendering, decoding subprocess, inference, source modification, artistic
rating, calibrated artifact threshold, or intersample/true-peak measurement.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
import re
import time

import numpy as np
import soundfile as sf

from .cache import file_hash


MAX_SECONDS = 2700
MAX_BYTES = 2 * 1024 ** 3
DEADLINE_SECONDS = 180
BOUNDARY_AMPLITUDE_LIMIT = 1e6
METHOD = 'two-deck-rendered-wav-technical-audit-v1'


def _integer(value, name, low=1, high=518400000):
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise ValueError(f'{name} must be an integer in [{low}, {high}]')
    return value


def _number(value, name, *, nullable=False):
    if nullable and value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f'{name} must be finite')
    return value


def _projection(performance):
    if not isinstance(performance, dict) or performance.get('status') != 'complete':
        raise ValueError('Audit requires a complete two-deck performance record')
    render, decks = performance.get('render'), performance.get('decks')
    if not isinstance(render, dict) or render.get('status') != 'complete' or not isinstance(decks, list) or len(decks) != 2:
        raise ValueError('Only complete two-deck transition records are supported')
    expected = {key: _integer(render.get(key), 'render.' + key, low, high)
                for key, low, high in [('frames', 1, 518400000), ('sample_rate', 8000, 192000),
                                       ('channels', 1, 8), ('overlap_frames', 2, 518400000),
                                       ('second_start_frame', 0, 518400000)]}
    expected['duration_seconds'] = _number(render.get('duration_seconds'), 'render.duration_seconds')
    expected['method'] = render.get('method')
    if not isinstance(expected['method'], str) or not expected['method'] or len(expected['method']) > 256:
        raise ValueError('Missing or invalid renderer method')
    if not isinstance(render.get('path'), str) or not render['path'] or len(render['path']) > 32768:
        raise ValueError('Missing or invalid rendered file path')
    expected['path'] = render['path']
    if expected['frames'] / expected['sample_rate'] > MAX_SECONDS:
        raise ValueError('Declared render exceeds the 2700-second audit limit')
    digest = performance.get('output_sha256')
    if not isinstance(digest, str) or not re.fullmatch('[0-9a-f]{64}', digest):
        raise ValueError('Performance output_sha256 must be a lowercase SHA256 digest')
    deck_dimensions = []
    for deck in decks:
        if not isinstance(deck, dict):
            raise ValueError('Malformed prepared deck record')
        deck_dimensions.append({'frames': _integer(deck.get('frames'), 'deck.frames'),
            'sample_rate_hz': _integer(deck.get('sample_rate_hz'), 'deck.sample_rate_hz', 8000, 192000)})
    peaks = {key: _number(render[key], 'render.' + key, nullable=key == 'sample_headroom_db')
             for key in ('sample_peak_upper_estimate', 'sample_headroom_db', 'gain', 'unscaled_sample_peak') if key in render}
    configuration = performance.get('configuration')
    overlap_seconds = configuration.get('overlap') if isinstance(configuration, dict) else None
    if overlap_seconds is not None:
        overlap_seconds = _number(overlap_seconds, 'configuration.overlap')
    return {'render': expected, 'decks': deck_dimensions, 'output_sha256': digest,
            'declared_peak_fields': peaks, 'requested_overlap_seconds': overlap_seconds}


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                     ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def render_audit_input_digest(performance):
    """Hash consumed dimensions/timeline/level declarations, excluding attached audits."""
    return _digest(_projection(performance))


def _error(errors, code, expected, measured):
    errors.append({'code': code, 'expected': expected, 'measured': measured})


def _declared_contract(declared, errors):
    render, decks = declared['render'], declared['decks']
    overlap = render['overlap_frames']
    frames = [row['frames'] for row in decks]
    derived = {'frames': sum(frames) - overlap, 'second_start_frame': frames[0] - overlap,
               'outgoing_end_frame': frames[0]}
    if overlap > min(frames):
        _error(errors, 'declared_overlap_exceeds_deck', {'maximum': min(frames)}, overlap)
    for key in ('frames', 'second_start_frame'):
        if render[key] != derived[key]:
            _error(errors, 'declared_' + key + '_accounting', derived[key], render[key])
    if render['channels'] != 2:
        _error(errors, 'declared_channels_outside_two_deck_contract', 2, render['channels'])
    if any(row['sample_rate_hz'] != render['sample_rate'] for row in decks):
        _error(errors, 'declared_deck_rate_mismatch', render['sample_rate'], [row['sample_rate_hz'] for row in decks])
    expected_duration = render['frames'] / render['sample_rate']
    if abs(render['duration_seconds'] - expected_duration) > 1e-9:
        _error(errors, 'declared_duration_accounting', expected_duration, render['duration_seconds'])
    seconds = declared['requested_overlap_seconds']
    if seconds is not None and round(seconds * render['sample_rate']) != overlap:
        _error(errors, 'requested_overlap_accounting', round(seconds * render['sample_rate']), overlap)
    return derived


def _db(amplitude):
    return 20 * math.log10(amplitude) if amplitude > 0 else None


def _rms(values, axis):
    # Scaling also preserves very small finite DOUBLE samples without squaring
    # them into zero. The boundary amplitude guard separately limits the top end.
    scale = np.max(np.abs(values), axis=axis, keepdims=True)
    normalized = np.divide(values, scale, out=np.zeros_like(values), where=scale > 0)
    return np.squeeze(scale, axis=axis) * np.sqrt(np.mean(normalized ** 2, axis=axis))


def _ratio(numerator, denominator):
    if denominator <= 0:
        return None
    value = float(numerator) / float(denominator)
    return value if math.isfinite(value) else None


def _boundary(reader, frame, name, window):
    frames, rate, channels = len(reader), reader.samplerate, reader.channels
    row = {'name': name, 'frame': frame, 'time_seconds_on_actual_file': frame / rate,
           'status': 'unavailable', 'channel_count': channels,
           'left_frames': 0, 'right_frames': 0}
    if not 0 <= frame <= frames:
        row['reason'] = 'declared_boundary_outside_actual_file'
        return row
    start, end = max(0, frame - window), min(frames, frame + window)
    reader.seek(start)
    samples = reader.read(end - start, dtype='float64', always_2d=True)
    left, right = samples[:frame - start], samples[frame - start:]
    row.update(left_frames=len(left), right_frames=len(right))
    if len(samples) != end - start:
        row['reason'] = 'truncated_boundary_read'
        return row
    if not len(left) or not len(right):
        row['reason'] = 'no_sample_on_both_sides_of_file_edge'
        return row
    if not np.isfinite(samples).all():
        row['reason'] = 'nonfinite_samples_in_boundary_context'
        return row
    if np.max(np.abs(samples)) > BOUNDARY_AMPLITUDE_LIMIT:
        row['reason'] = 'boundary_amplitude_exceeds_supported_numeric_range'
        return row
    jump = right[0] - left[-1]
    derivatives = np.concatenate((np.diff(left, axis=0), np.diff(right, axis=0)), axis=0)
    # The seam itself is deliberately excluded from the comparison derivative set.
    derivative_rms = _rms(derivatives, axis=0) if len(derivatives) else None
    left_rms = _rms(left, axis=0)
    right_rms = _rms(right, axis=0)
    row.update(status='measured', seam_signed_difference_per_channel=jump.tolist(),
        seam_absolute_difference_per_channel=np.abs(jump).tolist(),
        seam_rms_across_channels=float(_rms(jump, axis=0)),
        neighbor_derivative_count_per_channel=len(derivatives),
        neighbor_derivative_rms_per_channel=derivative_rms.tolist() if derivative_rms is not None else None,
        seam_to_neighbor_derivative_rms_ratio_per_channel=[_ratio(abs(value), reference)
            for value, reference in zip(jump, derivative_rms)] if derivative_rms is not None else None,
        left_rms_per_channel=left_rms.tolist(), right_rms_per_channel=right_rms.tolist(),
        right_minus_left_level_db_per_channel=[float(20 * (math.log10(b) - math.log10(a))) if a > 0 and b > 0 else None
                                              for a, b in zip(left_rms, right_rms)],
        low_information={'constant_context_per_channel': (np.ptp(samples, axis=0) == 0).tolist(),
                         'zero_context_per_channel': np.all(samples == 0, axis=0).tolist(),
                         'zero_neighbor_derivative_per_channel': (derivative_rms == 0).tolist() if derivative_rms is not None else None})
    return row


def audit_rendered_candidate(performance: dict, rendered_wav: Path, *, boundary_window_frames=256,
                             block_frames=16384) -> dict:
    """Return diagnostics and explicit contract errors; never modify the WAV.

    Invalid/malformed inputs, unsupported container/resource limits or an elapsed
    deadline raise ValueError. Bounded hash/dimension/finite-audio mismatches are
    retained in contract_errors, independently of technical measurements.
    """
    window = _integer(boundary_window_frames, 'boundary_window_frames', 2, 65536)
    block = _integer(block_frames, 'block_frames', 2, 65536)
    declared = _projection(performance)
    source = Path(rendered_wav).resolve()
    if not source.is_file() or source.stat().st_size > MAX_BYTES:
        raise ValueError('Audit requires an existing file of at most two GiB')
    started = time.monotonic()
    before_stat = source.stat()
    before_hash = file_hash(source)
    errors = []
    derived = _declared_contract(declared, errors)
    if before_hash != declared['output_sha256']:
        _error(errors, 'output_sha256_mismatch', declared['output_sha256'], before_hash)
    with sf.SoundFile(source) as reader:
        rate, channels, frames = reader.samplerate, reader.channels, len(reader)
        if reader.format not in ('WAV', 'WAVEX'):
            raise ValueError('Rendered-candidate audit supports WAV/WAVEX only')
        if not 8000 <= rate <= 192000 or not 1 <= channels <= 8 or not 0 < frames <= MAX_SECONDS * rate:
            raise ValueError('Rendered WAV exceeds supported rate/channel/duration limits')
        actual = {'frames': frames, 'sample_rate': rate, 'channels': channels,
                  'duration_seconds': frames / rate, 'format': reader.format, 'subtype': reader.subtype}
        for key in ('frames', 'sample_rate', 'channels'):
            if actual[key] != declared['render'][key]:
                _error(errors, 'output_' + key + '_mismatch', declared['render'][key], actual[key])
        finite_count = np.zeros(channels, dtype=np.int64)
        nan_count, infinity_count = finite_count.copy(), finite_count.copy()
        at_or_above, above = finite_count.copy(), finite_count.copy()
        peak = np.zeros(channels, dtype=np.float64)
        read_frames = 0
        for samples in reader.blocks(blocksize=block, dtype='float64', always_2d=True):
            if time.monotonic() - started > DEADLINE_SECONDS:
                raise ValueError('Rendered-candidate audit exceeded its 180-second deadline')
            read_frames += len(samples)
            if read_frames > frames:
                raise ValueError('Audio read exceeded declared container frames')
            finite = np.isfinite(samples)
            finite_count += np.count_nonzero(finite, axis=0)
            nan_count += np.count_nonzero(np.isnan(samples), axis=0)
            infinity_count += np.count_nonzero(np.isinf(samples), axis=0)
            magnitude = np.abs(np.where(finite, samples, 0))
            peak = np.maximum(peak, np.max(magnitude, axis=0))
            at_or_above += np.count_nonzero(magnitude >= 1, axis=0)
            above += np.count_nonzero(magnitude > 1, axis=0)
        if read_frames != frames:
            _error(errors, 'output_truncated_sample_read', frames, read_frames)
        nonfinite = int(np.sum(nan_count + infinity_count))
        if nonfinite:
            _error(errors, 'output_nonfinite_samples', 0, nonfinite)
        start = declared['render']['second_start_frame']
        boundaries = [_boundary(reader, frame, name, window) for frame, name in (
            (start, 'incoming_deck_start'), (start + declared['render']['overlap_frames'], 'outgoing_deck_end'))]
    after_stat = source.stat()
    after_hash = file_hash(source)
    changed = before_hash != after_hash or (before_stat.st_size, before_stat.st_mtime_ns) != (after_stat.st_size, after_stat.st_mtime_ns)
    if changed:
        _error(errors, 'output_changed_during_audit', before_hash, after_hash)
    if _projection(performance) != declared:
        _error(errors, 'performance_changed_during_audit', _digest(declared), render_audit_input_digest(performance))
        changed = True
    if time.monotonic() - started > DEADLINE_SECONDS:
        raise ValueError('Rendered-candidate audit exceeded its 180-second deadline')
    finite_peaks = [float(value) if count else None for value, count in zip(peak, finite_count)]
    maximum = max((value for value in finite_peaks if value is not None), default=None)
    complete_peak = maximum if not nonfinite and read_frames == frames else None
    comparisons = []
    for key, value in declared['declared_peak_fields'].items():
        measured = complete_peak if key == 'sample_peak_upper_estimate' else -_db(complete_peak) if key == 'sample_headroom_db' and complete_peak else None
        if key in ('sample_peak_upper_estimate', 'sample_headroom_db'):
            comparisons.append({'declared_field': key, 'declared': value, 'measured': measured,
                'measured_minus_declared': measured - value if measured is not None and value is not None else None,
                'status': 'measured_difference' if measured is not None and value is not None else 'unavailable',
                'pass_threshold': None})
    configuration = {'boundary_window_frames': window, 'block_frames': block,
        'max_duration_seconds': MAX_SECONDS, 'max_file_bytes': MAX_BYTES,
        'deadline_seconds': DEADLINE_SECONDS, 'boundary_amplitude_limit': BOUNDARY_AMPLITUDE_LIMIT,
        'full_scale_reference': 1.0, 'derivative_comparison_excludes_seam': True}
    implementation = {'module_sha256': file_hash(Path(__file__)), 'numpy_version': np.__version__,
        'soundfile_version': sf.__version__, 'libsndfile_version': sf.__libsndfile_version__, 'configuration': configuration}
    return {'status': 'complete', 'method': METHOD, 'source_path': str(source),
        'source_sha256': before_hash, 'source_sha256_after': after_hash,
        'analysis_inputs_sha256': _digest(declared), 'declared': declared, 'derived_timeline': derived,
        'actual': actual, 'configuration': configuration, 'implementation': implementation,
        'implementation_fingerprint': _digest(implementation),
        'measurement_validity': 'invalidated_input_changed' if changed else 'source_stable_before_after',
        'contract_status': 'errors' if errors else 'consistent', 'contract_errors': errors,
        'measurements': {'read_frames': read_frames, 'finite_sample_count_per_channel': finite_count.tolist(),
            'nan_sample_count_per_channel': nan_count.tolist(), 'infinite_sample_count_per_channel': infinity_count.tolist(),
            'sample_peak': complete_peak, 'sample_peak_dbfs': _db(complete_peak) if complete_peak is not None else None,
            'sample_peak_status': 'measured' if complete_peak is not None else 'unavailable_nonfinite_or_incomplete_audio',
            'finite_only_peak_per_channel': finite_peaks,
            'samples_at_or_above_full_scale_per_channel': at_or_above.tolist(),
            'samples_above_full_scale_per_channel': above.tolist(),
            'declared_level_comparisons': comparisons, 'overlap_boundaries': boundaries},
        'limits': ['Technical measurements do not score artistic quality, transition suitability, beat/phrase alignment or DJ skill.',
            'Sample peaks are not intersample true peaks; no reconstructed-waveform clipping claim is made.',
            'Counts at or above nominal full scale describe samples and do not prove historical clipping or audible distortion.',
            'Boundary jumps and level changes may be intentional musical attacks; ratios are not calibrated artifact probabilities.',
            'Exact silence has undefined logarithmic level/headroom, represented as null; zero derivative denominators give null ratios.',
            'Level declarations are compared numerically without a calibrated pass threshold; float publication can change the estimated peak slightly.',
            'Only the output and consumed two-deck declarations are audited; source audio, effect trajectories, loudness and musical claims are not verified.',
            'A pre/post identity check detects observed input changes; an invalidated audit must not be used to assess the output.']}
