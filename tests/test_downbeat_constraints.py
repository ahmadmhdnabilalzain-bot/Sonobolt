import json
import importlib.util
import io
from pathlib import Path
import zipfile

import numpy as np
import pytest

from djai.downbeat_constraints import MAX_FRAMES, postprocess_downbeats


def heads(beats=(), downbeats=(), frames=160):
    beat, downbeat = np.full(frames, -2.), np.full(frames, -2.)
    beat[list(beats)] = 2
    downbeat[list(downbeats)] = 2
    return beat, downbeat


def test_known_aligned_cycles_preserve_variable_counts_without_meter():
    result = postprocess_downbeats(*heads(range(0, 151, 10), (0, 30, 70, 100, 150)))
    assert result['downbeats_seconds'] == [0, .6, 1.4, 2, 3]
    assert result['configuration']['meter_constraint'] is None
    assert result['configuration']['physical_beat_unit'] == 'unknown'
    assert np.diff([row['beat_index'] for row in result['accepted_targets']]).tolist() == [3, 4, 3, 5]


def test_distance_exclusion_preserves_raw_observations_and_baseline():
    result = postprocess_downbeats(*heads((10, 50), (13, 30, 55)))
    assert result['downbeats_seconds'] == [.2]
    assert result['baseline_downbeats_seconds'] == [.2, 1]
    assert [row['status'] for row in result['observations']] == ['accepted', 'unmatched_distance_exceeded', 'unmatched_distance_exceeded']
    assert result['observations'][1]['equidistant_tie'] is True
    assert result['observations'][1]['target_beat_index'] == 0


def test_distance_boundary_uses_half_frame_plateau_centroid():
    result = postprocess_downbeats(*heads((10,), (13, 14)))
    assert result['raw_downbeat_frames'] == [13.5]
    assert result['downbeats_seconds'] == [.2]
    assert result['observations'][0]['snap_offset_seconds'] == -.07
    assert postprocess_downbeats(*heads((10,), (14,)))['downbeats_seconds'] == []


def test_duplicate_targets_retain_all_accepted_support():
    result = postprocess_downbeats(*heads((10,), (7, 13)))
    assert result['downbeats_seconds'] == [.2]
    assert result['accepted_targets'][0]['supporting_raw_peak_indices'] == [0, 1]
    assert result['summary']['merged_accepted_peaks'] == 1


def test_no_beats_means_unavailable_alignment_not_invented_beats():
    result = postprocess_downbeats(*heads((), (20, 50)))
    assert result['beats_seconds'] == result['downbeats_seconds'] == []
    assert result['baseline_downbeats_seconds'] == [.4, 1]
    assert result['status'] == 'unavailable'
    assert result['summary']['unmatched_no_beats'] == 2


def test_empty_or_nonpositive_heads_are_unavailable():
    for beat, downbeat in (([], []), ([-1, 0, -1], [0, -1, 0])):
        result = postprocess_downbeats(beat, downbeat)
        assert result['downbeats_seconds'] == result['beats_seconds'] == []
        assert result['status'] == 'unavailable'


def test_peak_threshold_and_window_suppress_lower_nearby_peak():
    beat, downbeat = heads((0, 159), ())
    downbeat[50:54] = [1, -2, 2, 0]
    result = postprocess_downbeats(beat, downbeat)
    assert result['raw_beat_frames'] == [0, 159]
    assert result['raw_downbeat_frames'] == [52]


def test_running_centroid_dedup_matches_upstream_quirk():
    beat, downbeat = heads((10, 11, 12), (10, 11, 12))
    result = postprocess_downbeats(beat, downbeat)
    assert result['raw_beat_frames'] == [10.5, 12]
    assert result['raw_downbeat_frames'] == [10.5, 12]


def test_missing_every_other_beat_does_not_repair_half_tempo():
    result = postprocess_downbeats(*heads((0, 50, 100), (25, 75, 125)))
    assert result['beats_seconds'] == [0, 1, 2]
    assert result['downbeats_seconds'] == []
    assert result['summary']['unmatched_distance'] == 3


def test_wrong_but_nearby_downbeat_is_not_claimed_fixed():
    result = postprocess_downbeats(*heads((0, 25, 50, 75), (25, 50, 75)))
    assert result['downbeats_seconds'] == [.5, 1, 1.5]
    assert result['configuration']['score_kind'] == 'uncalibrated_logits'


def test_inputs_not_mutated_and_digest_binds_configuration_and_values():
    beat, downbeat = heads((10,), (13,))
    original = beat.copy(), downbeat.copy()
    result = postprocess_downbeats(beat, downbeat)
    assert np.array_equal(beat, original[0]) and np.array_equal(downbeat, original[1])
    assert result == postprocess_downbeats(beat, downbeat)
    changed = postprocess_downbeats(beat, downbeat, max_snap_seconds=.06)
    assert result['inputs_and_configuration_sha256'] != changed['inputs_and_configuration_sha256']
    downbeat[13] = 3
    assert result['inputs_and_configuration_sha256'] != postprocess_downbeats(beat, downbeat)['inputs_and_configuration_sha256']
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize('bad', [None, '1', [True], [complex(1)], ['1'], [[1]], [float('nan')], [float('inf')], [1e6 + 1]])
def test_invalid_heads_rejected(bad):
    with pytest.raises((ValueError, TypeError)):
        postprocess_downbeats(bad, [1])


@pytest.mark.parametrize('bad', [True, None, '0.07', -.01, 1.01, float('inf'), float('nan')])
def test_invalid_cap_rejected(bad):
    with pytest.raises(ValueError):
        postprocess_downbeats([1], [1], max_snap_seconds=bad)


def test_frame_cap_and_mismatched_lengths():
    with pytest.raises(ValueError):
        postprocess_downbeats([1], [1, 1])
    with pytest.raises(ValueError):
        postprocess_downbeats(np.zeros(MAX_FRAMES + 1), np.zeros(MAX_FRAMES + 1))
    result = postprocess_downbeats(np.zeros(MAX_FRAMES), np.zeros(MAX_FRAMES))
    assert result['frame_time_extent_seconds'] == 1200


def test_short_random_replay_matches_literal_upstream_minimal_oracle():
    # The oracle uses scalar windows and a full distance search. It independently
    # checks the optimized neighbor search, floating ties and peak extraction.
    def peaks(values):
        raw = [index for index, value in enumerate(values)
               if value > 0 and value == max(values[max(0, index - 3):index + 4])]
        output = []
        if raw:
            position, count = raw[0], 1
            for next_position in raw[1:]:
                if next_position - position <= 1:
                    count += 1
                    position += (next_position - position) / count
                else:
                    output.append(position / 50)
                    position, count = next_position, 1
            output.append(position / 50)
        return np.asarray(output)
    rng = np.random.default_rng(811)
    for _ in range(100):
        beat, downbeat = rng.integers(-2, 3, size=(2, 80)).astype(float)
        expected_beat, raw_downbeat = peaks(beat), peaks(downbeat)
        expected_downbeat = np.unique([expected_beat[np.argmin(abs(expected_beat - value))]
            for value in raw_downbeat] if len(expected_beat) else raw_downbeat)
        result = postprocess_downbeats(beat, downbeat)
        assert result['beats_seconds'] == expected_beat.tolist()
        assert result['baseline_downbeats_seconds'] == expected_downbeat.tolist()


def test_worst_case_plateaus_keep_bounded_duplicate_accounting():
    result = postprocess_downbeats(np.ones(1600), np.ones(1600))
    assert result['summary']['raw_downbeat_peaks'] == 800
    assert result['summary']['emitted_downbeats'] == 800
    assert sum(len(row['supporting_raw_peak_indices']) for row in result['accepted_targets']) == 800


@pytest.mark.parametrize('shape,dtype,payload', [((10**10,), '<f8', b''),
    ((1, 2), '<f8', b'\0' * 16), ((1,), '|O', b''), ((1,), '<f8', b''),
    ((1,), '<f8', b'\0' * 9)])
def test_logit_archive_header_rejected_before_numpy_allocation(tmp_path, monkeypatch, shape, dtype, payload):
    scripts = Path(__file__).resolve().parents[1] / 'scripts'
    monkeypatch.syspath_prepend(str(scripts))
    spec = importlib.util.spec_from_file_location('constraints_eval_test', scripts / 'evaluate_downbeat_constraints.py')
    driver = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(driver)
    raw = io.BytesIO()
    np.lib.format.write_array_header_1_0(raw, {'descr': dtype, 'fortran_order': False, 'shape': shape})
    raw.write(payload)
    path = tmp_path / 'bad.npz'
    with zipfile.ZipFile(path, 'w') as archive:
        for key in ('beat', 'downbeat'):
            archive.writestr(key + '.npy', raw.getvalue())
    def forbid_load(*args, **kwargs):
        raise AssertionError('Invalid header reached array allocation.')
    monkeypatch.setattr(driver.np, 'load', forbid_load)
    with pytest.raises(ValueError):
        driver.logits(path, ('beat', 'downbeat'))
