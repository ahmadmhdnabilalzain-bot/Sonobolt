"""Five fixed arithmetic boundaries for the new feature-clock adapter."""
from copy import deepcopy
from feature_assessor import score_feature_reference, parse_reference


def run_controls():
    counts = (3, 4, 3, 4, 3, 4, 3, 4)
    rows = []; tick = 0
    for count in counts:
        for position in range(1, count+1):
            rows.append({'seconds': tick*.5, 'position': position}); tick += 1
    rows.append({'seconds': tick*.5, 'position': 1})
    raw = ''.join(str(r['seconds'])+'\t'+str(r['position'])+'\n' for r in rows).encode()
    assert parse_reference(raw) == rows
    truth = [r['seconds'] for r in rows]
    down = [r['seconds'] for r in rows if r['position']==1]
    prediction = {'beats_seconds': truth, 'downbeats_seconds': down}
    measurement = {'cycles': 8, 'beat_tolerance_seconds': .07, 'downbeat_tolerance_seconds': .07, 'feature_fps': 50}
    result = score_feature_reference(rows, prediction, 750, measurement)
    assert result['window_denominator']==1 and result['development_windows_passing']==1
    assert [c['explicit_pulse_intervals'] for c in result['windows'][0]['cycles']]==list(counts)
    assert result['native_audio_header'] is None and result['beat_unit'] is None
    outcomes = ['F1_exact_mixed_position_cycles_without_fabricated_units']
    wrong = deepcopy(prediction); wrong['beats_seconds']=truth[:8]; wrong['downbeats_seconds']=down[:2]
    assert score_feature_reference(rows, wrong, 750, measurement)['development_windows_passing']==0
    # A short original reference has no ninth endpoint and no eligible window.
    assert score_feature_reference(rows[:8], wrong, 750, measurement)['window_denominator']==0
    outcomes.append('F2_eight_pulses_and_short_reference_are_not_eight_cycles')
    wrong = deepcopy(prediction); wrong['downbeats_seconds']=down[:-1]
    assert score_feature_reference(rows, wrong, 750, measurement)['development_windows_passing']==0
    outcomes.append('F3_missing_ninth_predicted_boundary_refuses')
    gap = deepcopy(rows); del gap[1]
    result = score_feature_reference(gap, prediction, 750, measurement)
    assert result['window_denominator']==0 and result['unavailable_reference_windows']==1 and result['development_windows_passing']==0
    outcomes.append('F4_missing_interior_reference_position_is_unavailable')
    wrong = deepcopy(prediction); wrong['beats_seconds']=sorted(truth+[.25])
    assert score_feature_reference(rows, wrong, 750, measurement)['development_windows_passing']==0
    # Keep the strict original70ms limit; do not relax to fit a feature grid.
    wrong = {'beats_seconds': [t+.071 for t in truth], 'downbeats_seconds': [t+.071 for t in down]}
    assert score_feature_reference(rows, wrong, 750, measurement)['beat_score']['matches']==0
    outcomes.append('F5_extra_prediction_and_outside70ms_refuse')
    return {'schema': 'gtzan-feature-assessor-controls-v1', 'passed': 5, 'case_names': outcomes,
        'model_or_audio_calls': 0, 'scope': 'Independent arithmetic only; no GTZAN labels or natural meter truth.'}
