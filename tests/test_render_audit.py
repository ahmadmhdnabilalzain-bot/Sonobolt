import copy
import json

import numpy as np
import pytest
import soundfile as sf

from djai.cache import file_hash
from djai.render_audit import audit_rendered_candidate, render_audit_input_digest


def fixture(tmp_path, data=None, *, rate=8000, first=100, second=100, overlap=40, subtype='FLOAT'):
    if data is None:
        data = np.zeros((first + second - overlap, 2))
    path = tmp_path / 'render.wav'
    sf.write(path, data, rate, subtype=subtype)
    record = {'status': 'complete', 'output_sha256': file_hash(path),
        'configuration': {'overlap': overlap / 8000},
        'decks': [{'frames': first, 'sample_rate_hz': 8000}, {'frames': second, 'sample_rate_hz': 8000}],
        'render': {'status': 'complete', 'path': str(path), 'frames': first + second - overlap,
            'sample_rate': 8000, 'channels': 2, 'duration_seconds': (first + second - overlap) / 8000,
            'overlap_frames': overlap, 'second_start_frame': first - overlap,
            'method': 'complementary-residual-two-band-bass-exchange-v1',
            'sample_peak_upper_estimate': 0.0, 'sample_headroom_db': None}}
    return path, record


def codes(result):
    return {row['code'] for row in result['contract_errors']}


def test_silence_reports_zero_amplitude_and_undefined_db_without_quality_score(tmp_path):
    path, record = fixture(tmp_path)
    before = path.read_bytes()
    result = audit_rendered_candidate(record, path)
    assert result['contract_status'] == 'consistent'
    assert result['measurements']['sample_peak'] == 0
    assert result['measurements']['sample_peak_dbfs'] is None
    assert result['measurements']['finite_sample_count_per_channel'] == [160, 160]
    assert result['measurements']['samples_at_or_above_full_scale_per_channel'] == [0, 0]
    for boundary in result['measurements']['overlap_boundaries']:
        assert boundary['seam_rms_across_channels'] == 0
        assert boundary['seam_to_neighbor_derivative_rms_ratio_per_channel'] == [None, None]
        assert boundary['low_information']['zero_context_per_channel'] == [True, True]
    assert 'score' not in result and 'true_peak' not in result['measurements']
    assert before == path.read_bytes()
    json.dumps(result, allow_nan=False)


def test_full_scale_counts_and_declared_peak_difference_are_diagnostics(tmp_path):
    data = np.zeros((160, 2))
    data[:3] = [[1, -1], [1.25, -1.5], [.5, 0]]
    path, record = fixture(tmp_path, data)
    record['render']['sample_peak_upper_estimate'] = .25
    result = audit_rendered_candidate(record, path)
    assert result['contract_status'] == 'consistent'
    measured = result['measurements']
    assert measured['sample_peak'] == 1.5
    assert measured['finite_only_peak_per_channel'] == [1.25, 1.5]
    assert measured['samples_at_or_above_full_scale_per_channel'] == [2, 2]
    assert measured['samples_above_full_scale_per_channel'] == [1, 1]
    assert measured['declared_level_comparisons'][0]['measured_minus_declared'] == 1.25
    assert measured['declared_level_comparisons'][0]['pass_threshold'] is None


def test_opposite_phase_step_does_not_cancel_stereo_seam(tmp_path):
    data = np.zeros((160, 2))
    data[60:] = [.5, -.5]
    path, record = fixture(tmp_path, data)
    result = audit_rendered_candidate(record, path, boundary_window_frames=8)
    incoming, outgoing = result['measurements']['overlap_boundaries']
    assert incoming['frame'] == 60 and outgoing['frame'] == 100
    assert incoming['seam_signed_difference_per_channel'] == [.5, -.5]
    assert incoming['seam_rms_across_channels'] == .5
    assert incoming['neighbor_derivative_rms_per_channel'] == [0, 0]
    assert incoming['seam_to_neighbor_derivative_rms_ratio_per_channel'] == [None, None]
    assert outgoing['seam_rms_across_channels'] == 0


def test_linear_ramp_seam_matches_independent_neighbor_derivatives(tmp_path):
    ramp = np.arange(160, dtype=float) / 1024
    path, record = fixture(tmp_path, np.column_stack((ramp, -ramp)))
    result = audit_rendered_candidate(record, path, boundary_window_frames=5)
    boundary = result['measurements']['overlap_boundaries'][0]
    assert boundary['seam_rms_across_channels'] == 1 / 1024
    assert boundary['neighbor_derivative_count_per_channel'] == 8
    assert boundary['neighbor_derivative_rms_per_channel'] == [1 / 1024, 1 / 1024]
    assert boundary['seam_to_neighbor_derivative_rms_ratio_per_channel'] == [1, 1]


def test_outgoing_end_uses_first_sample_after_end_exclusive_boundary(tmp_path):
    data = np.zeros((160, 2))
    data[100:] = .75
    path, record = fixture(tmp_path, data)
    boundary = audit_rendered_candidate(record, path, boundary_window_frames=4)['measurements']['overlap_boundaries'][1]
    assert boundary['frame'] == 100
    assert boundary['seam_absolute_difference_per_channel'] == [.75, .75]


def test_shifted_declared_start_is_contract_error_and_measured_at_declared_frame(tmp_path):
    data = np.zeros((160, 2))
    data[60:] = .5
    path, record = fixture(tmp_path, data)
    record['render']['second_start_frame'] = 59
    result = audit_rendered_candidate(record, path, boundary_window_frames=4)
    assert 'declared_second_start_frame_accounting' in codes(result)
    assert result['measurements']['overlap_boundaries'][0]['seam_rms_across_channels'] == 0
    assert result['derived_timeline']['second_start_frame'] == 60


def test_entire_input_overlap_marks_file_edges_unavailable(tmp_path):
    path, record = fixture(tmp_path, first=100, second=100, overlap=100)
    result = audit_rendered_candidate(record, path)
    assert result['contract_status'] == 'consistent'
    assert [b['status'] for b in result['measurements']['overlap_boundaries']] == ['unavailable', 'unavailable']
    assert all(b['reason'] == 'no_sample_on_both_sides_of_file_edge' for b in result['measurements']['overlap_boundaries'])


def test_nonfinite_audio_is_contract_failure_not_nan_peak(tmp_path):
    data = np.zeros((160, 2))
    data[60, 0], data[60, 1] = np.nan, np.inf
    data[70, 0] = -.5
    path, record = fixture(tmp_path, data)
    result = audit_rendered_candidate(record, path)
    assert 'output_nonfinite_samples' in codes(result)
    assert result['measurements']['sample_peak'] is None
    assert result['measurements']['finite_only_peak_per_channel'] == [.5, 0]
    assert result['measurements']['nan_sample_count_per_channel'] == [1, 0]
    assert result['measurements']['infinite_sample_count_per_channel'] == [0, 1]
    assert all(row['status'] == 'unavailable' for row in result['measurements']['overlap_boundaries'])
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize('data,rate,code', [
    (np.zeros((161, 2)), 8000, 'output_frames_mismatch'),
    (np.zeros((160, 1)), 8000, 'output_channels_mismatch'),
    (np.zeros((160, 2)), 16000, 'output_sample_rate_mismatch')])
def test_exact_output_dimensions_report_contract_errors(tmp_path, data, rate, code):
    path, record = fixture(tmp_path, data, rate=rate)
    result = audit_rendered_candidate(record, path)
    assert code in codes(result)
    assert result['measurements']['read_frames'] == len(data)


def test_expected_hash_mismatch_keeps_measurements_bound_to_actual_file(tmp_path):
    path, record = fixture(tmp_path)
    record['output_sha256'] = '0' * 64
    result = audit_rendered_candidate(record, path)
    assert 'output_sha256_mismatch' in codes(result)
    assert result['source_sha256'] == file_hash(path)
    assert result['measurement_validity'] == 'source_stable_before_after'


def test_frame_duration_overlap_accounting_checked_independently(tmp_path):
    path, record = fixture(tmp_path)
    record['render']['frames'] += 1
    record['render']['duration_seconds'] = 99
    record['configuration']['overlap'] += 1 / 8000
    result = audit_rendered_candidate(record, path)
    assert {'declared_frames_accounting', 'declared_duration_accounting', 'requested_overlap_accounting'} <= codes(result)


def test_changed_file_invalidates_measurements(tmp_path, monkeypatch):
    import djai.render_audit as module
    path, record = fixture(tmp_path)
    original, calls = module.file_hash, 0
    def changing_hash(target):
        nonlocal calls
        if target == path:
            calls += 1
            if calls == 2:
                sf.write(path, np.full((160, 2), .25), 8000, subtype='FLOAT')
        return original(target)
    monkeypatch.setattr(module, 'file_hash', changing_hash)
    result = audit_rendered_candidate(record, path)
    assert 'output_changed_during_audit' in codes(result)
    assert result['measurement_validity'] == 'invalidated_input_changed'


def test_digest_tracks_consumed_inputs_and_excludes_attached_audit(tmp_path):
    _, record = fixture(tmp_path)
    identity = render_audit_input_digest(record)
    record['technical_audit'] = {'old': 'unrelated'}
    assert render_audit_input_digest(record) == identity
    record['render']['sample_peak_upper_estimate'] = .2
    assert render_audit_input_digest(record) != identity


def test_stream_block_size_does_not_change_measurements(tmp_path):
    data = np.column_stack((np.sin(np.arange(160)), np.cos(np.arange(160)))) / 4
    path, record = fixture(tmp_path, data)
    small = audit_rendered_candidate(record, path, block_frames=7)
    large = audit_rendered_candidate(record, path, block_frames=16384)
    assert small['measurements'] == large['measurements']


@pytest.mark.parametrize('mutate', [
    lambda r:r.update(status='failed'), lambda r:r.pop('decks'),
    lambda r:r['render'].update(frames=True), lambda r:r['render'].update(overlap_frames=1),
    lambda r:r['render'].update(duration_seconds=float('nan')),
    lambda r:r.update(output_sha256='bad'), lambda r:r['decks'][0].update(frames=-1)])
def test_malformed_records_rejected(tmp_path, mutate):
    path, record = fixture(tmp_path)
    mutate(record)
    with pytest.raises(ValueError):
        audit_rendered_candidate(record, path)


@pytest.mark.parametrize('argument,value', [('block_frames', 1), ('block_frames', 65537),
                                          ('boundary_window_frames', True), ('boundary_window_frames', 65537)])
def test_processing_bounds_rejected(tmp_path, argument, value):
    path, record = fixture(tmp_path)
    with pytest.raises(ValueError):
        audit_rendered_candidate(record, path, **{argument: value})


def test_file_and_time_budgets(tmp_path, monkeypatch):
    import djai.render_audit as module
    path, record = fixture(tmp_path)
    monkeypatch.setattr(module, 'MAX_BYTES', path.stat().st_size - 1)
    with pytest.raises(ValueError, match='two GiB'):
        audit_rendered_candidate(record, path)
    monkeypatch.setattr(module, 'MAX_BYTES', 2 * 1024 ** 3)
    times = iter([0, 181])
    monkeypatch.setattr(module.time, 'monotonic', lambda: next(times))
    with pytest.raises(ValueError, match='deadline'):
        audit_rendered_candidate(record, path)


def test_large_finite_samples_keep_peak_but_boundary_metrics_unavailable(tmp_path):
    path, record = fixture(tmp_path, np.full((160, 2), 1e100), subtype='DOUBLE')
    result = audit_rendered_candidate(record, path)
    assert result['measurements']['sample_peak'] == 1e100
    assert all(b['reason'] == 'boundary_amplitude_exceeds_supported_numeric_range'
               for b in result['measurements']['overlap_boundaries'])
    json.dumps(result, allow_nan=False)


def test_tiny_double_boundary_rms_retains_nonzero_value(tmp_path):
    data = np.full((160, 2), 1e-300)
    data[60:] = 2e-300
    path, record = fixture(tmp_path, data, subtype='DOUBLE')
    boundary = audit_rendered_candidate(record, path, boundary_window_frames=8)['measurements']['overlap_boundaries'][0]
    assert boundary['left_rms_per_channel'] == [1e-300, 1e-300]
    assert boundary['right_rms_per_channel'] == [2e-300, 2e-300]
    assert boundary['right_minus_left_level_db_per_channel'] == pytest.approx([6.020599913, 6.020599913])


def test_actual_small_renderer_output_matches_audit(tmp_path):
    from djai.render import render_transition
    a, b, output = tmp_path / 'a.wav', tmp_path / 'b.wav', tmp_path / 'output.wav'
    t = np.arange(8000) / 8000
    sf.write(a, np.column_stack((.1 * np.sin(2*np.pi*100*t), np.zeros(8000))), 8000, subtype='FLOAT')
    sf.write(b, np.column_stack((np.zeros(8000), .1 * np.sin(2*np.pi*500*t))), 8000, subtype='FLOAT')
    rendered = render_transition(a, b, output, .25)
    record = {'status': 'complete', 'render': rendered, 'output_sha256': file_hash(output),
        'decks': [{'frames': 8000, 'sample_rate_hz': 8000}] * 2, 'configuration': {'overlap': .25}}
    result = audit_rendered_candidate(record, output)
    assert result['contract_status'] == 'consistent'
    assert result['actual']['frames'] == 14000
    assert result['measurements']['sample_peak'] <= 10 ** (-1 / 20)
    assert [row['frame'] for row in result['measurements']['overlap_boundaries']] == [6000, 8000]
