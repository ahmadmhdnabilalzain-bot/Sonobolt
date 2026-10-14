"""Feature-clock development scoring; no invented audio headers or beat units."""
import math
from assess_saved import events, event_score


def parse_reference(raw):
    rows = []
    for line in raw.decode('utf-8').splitlines():
        fields = line.split()
        if len(fields) != 2:
            raise ValueError('Original seconds/position annotation required.')
        seconds, position = float(fields[0]), int(fields[1])
        if not math.isfinite(seconds) or seconds < 0 or position <= 0:
            raise ValueError('Invalid original reference value.')
        rows.append({'seconds': seconds, 'position': position})
    events([row['seconds'] for row in rows])
    return rows


def score_feature_reference(rows, prediction, frames, measurement):
    if type(frames) is not int or not 1 <= frames <= 1600:
        raise ValueError('Bounded original feature extent required.')
    if measurement != {'cycles': 8, 'beat_tolerance_seconds': .07, 'downbeat_tolerance_seconds': .07, 'feature_fps': 50}:
        raise ValueError('Frozen original matching/cycle tolerances required.')
    limit = frames / 50
    times = events([row['seconds'] for row in rows])
    if any(type(row['position']) is not int or row['position'] <= 0 for row in rows):
        raise ValueError('Explicit positive annotation position required.')
    beats = events(prediction['beats_seconds'])
    down = events(prediction['downbeats_seconds'])
    if any(t >= limit for t in times + beats + down):
        raise ValueError('Event outside unchanged feature-frame clock extent.')
    indices = [i for i, row in enumerate(rows) if row['position'] == 1]
    bs = event_score(times, beats, .07)
    ds = event_score([times[i] for i in indices], down, .07)
    bm = dict(bs['matched_original_indices']); dm = dict(ds['matched_original_indices'])
    windows = []
    for first in range(max(0, len(indices) - 8)):
        start, end = indices[first], indices[first + 8]
        cycles = []
        for k in range(first, first + 8):
            begin, stop = indices[k], indices[k + 1]
            positions = [r['position'] for r in rows[begin:stop]]
            cycles.append({'first_reference_index': begin, 'next_position1_reference_index': stop,
                'observed_positions': positions, 'explicit_pulse_intervals': stop-begin,
                'consecutive_positions': positions == list(range(1, stop-begin+1)),
                'beat_unit': None, 'explicit_meter': None})
        paired = [bm.get(i) for i in range(start, end+1)]
        down_paired = [dm.get(i) for i in range(first, first+9)]
        bc = None not in paired and paired == list(range(paired[0], paired[0]+len(paired)))
        dc = None not in down_paired and down_paired == list(range(down_paired[0], down_paired[0]+len(down_paired)))
        geometry = all(c['consecutive_positions'] for c in cycles)
        windows.append({'reference_start_beat_index': start, 'reference_end_beat_index': end,
            'reference_endpoint_seconds': [times[start], times[end]], 'closed_position_cycles': 8,
            'cycles': cycles, 'reference_position_geometry_consecutive': geometry,
            'beat_correspondence_complete_no_extra_between_endpoints': bc,
            'downbeat_correspondence_complete_no_extra_between_endpoints': dc,
            'matching_predicted_beat_indices': paired, 'matching_predicted_downbeat_indices': down_paired,
            'annotated_cycle_correspondence': 'passed_development_window' if geometry and bc and dc else 'not_established',
            'meter_unit_qualified_bars': False, 'intro_eligibility': False})
    return {'schema': 'gtzan-feature-eight-position-cycle-assessment-v1', 'beat_score': bs,
        'downbeat_score': ds, 'windows': windows,
        'window_denominator': sum(w['reference_position_geometry_consecutive'] for w in windows),
        'unavailable_reference_windows': sum(not w['reference_position_geometry_consecutive'] for w in windows),
        'development_windows_passing': sum(w['annotated_cycle_correspondence']=='passed_development_window' for w in windows),
        'feature_frames': frames, 'feature_fps': 50, 'feature_clock_exclusive_end_seconds': limit,
        'reference_coverage_seconds': [times[0], times[-1]] if times else None,
        'native_audio_header': None, 'beat_unit': None, 'explicit_meter': None,
        'no_interpolated_gold_or_fitted_offset': True, 'heldout_generalization': False,
        'label_limit': 'Position cycles are not independently explicit meter/unit-qualified bars; a missing final pulse cannot be inferred from these two annotation columns.',
        'natural_phrase_vocal_absence_and_final_render': 'not_measured'}
