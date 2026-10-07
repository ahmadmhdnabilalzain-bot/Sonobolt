from copy import deepcopy
import json

import pytest

from djai.pulse_cycles import MAX_EVENTS, observe_pulse_cycles, validate_pulse_cycles


def reference(count, cycles=3, step=.5):
    return {'beats_seconds': [i * step for i in range(count * cycles + 1)],
            'downbeats_seconds': [i * count * step for i in range(cycles + 1)],
            'method': 'independent event fixture', 'status': 'estimated'}


@pytest.mark.parametrize('count', [3, 4])
def test_regular_count_cycles_remain_pulse_observations(count):
    rhythm = reference(count)
    result = observe_pulse_cycles(rhythm, 10.)
    assert result['status'] == 'measured_relative_to_reference'
    assert [row['pulse_count'] for row in result['cycles']] == [count] * 3
    assert result['dominant_pulse_count'] == count and result['dominant_count_fraction'] == 1.
    assert result['interval_summary']['pulses_per_minute_from_median_interval'] == 120.
    assert all(row['duration_seconds'] == .5 and row['pulses_per_minute'] == 120.
               for row in result['intervals'])
    assert 'time_signature' not in result and 'meter' not in result
    json.dumps(result, allow_nan=False)
    validate_pulse_cycles(result, rhythm, 10.)


def test_changing_counts_and_tied_dominance():
    rhythm = {'beats_seconds': [i*.5 for i in range(15)],
              'downbeats_seconds': [0.,1.5,3.5,5.,7.]}
    result = observe_pulse_cycles(rhythm, 7.)
    assert [row['pulse_count'] for row in result['cycles']] == [3,4,3,4]
    assert result['dominant_pulse_count'] is None and result['dominant_count_fraction'] is None
    assert result['tied_dominant_pulse_counts'] == [3,4]
    assert [row['fraction'] for row in result['pulse_count_hypotheses']] == [.5,.5]
    assert all('meter_change' not in row for row in result['cycles'])


def test_variable_intervals_are_retained_without_quantization():
    rhythm = {'beats_seconds':[0.,.5,1.1,1.8,2.6], 'downbeats_seconds':[0.,2.6]}
    result = observe_pulse_cycles(rhythm,3.)
    cycle = result['cycles'][0]
    assert cycle['pulse_intervals_seconds'] == pytest.approx([.5,.6,.7,.8])
    assert cycle['duration_seconds'] == 2.6 and cycle['pulse_count'] == 4
    assert result['interval_summary']['median_interval_seconds'] == pytest.approx(.65)
    assert result['interval_summary']['pulses_per_minute_from_median_interval'] == pytest.approx(60/.65)


def test_downbeats_match_with_tolerance_and_offsets_remain_observed():
    rhythm = reference(4,2)
    rhythm['downbeats_seconds'] = [.01, 2.01,4.01]
    result = observe_pulse_cycles(rhythm,5.)
    assert [row['pulse_index'] for row in result['downbeat_anchors']] == [0,4,8]
    assert [row['offset_seconds'] for row in result['downbeat_anchors']] == pytest.approx([.01]*3)
    assert result['cycles'][0]['start_seconds'] == 0.
    assert result['cycles'][0]['end_seconds'] == 2.


def test_unmatched_downbeats_are_never_bridged():
    rhythm = reference(3,3)
    rhythm['downbeats_seconds'] = [0.,1.511,3.,4.5]
    result = observe_pulse_cycles(rhythm,5.)
    assert result['downbeat_anchors'][1]['reason'] == 'outside_match_tolerance'
    assert len(result['skipped_cycles']) == 2
    assert len(result['cycles']) == 1
    assert result['cycles'][0]['start_downbeat_index'] == 2


def test_duplicate_closest_anchor_remains_unmatched():
    rhythm = reference(3,2)
    rhythm['downbeats_seconds'] = [0.,.006,1.5,3.]
    result = observe_pulse_cycles(rhythm,4.)
    assert [row['pulse_index'] for row in result['downbeat_anchors']] == [0,None,3,6]
    assert result['downbeat_anchors'][1]['reason'] == 'pulse_already_assigned_or_not_increasing'
    assert len(result['cycles']) == 1 and len(result['skipped_cycles']) == 2


def test_equidistant_nearest_pulses_are_ambiguous():
    rhythm = {'beats_seconds':[0.,.016,1.,2.], 'downbeats_seconds':[.008,1.,2.]}
    result = observe_pulse_cycles(rhythm,3.)
    assert result['downbeat_anchors'][0]['reason'] == 'ambiguous_nearest_pulse'
    assert result['downbeat_anchors'][0]['pulse_index'] is None
    assert len(result['cycles']) == 1


def test_missing_beat_is_not_called_a_meter_change():
    rhythm = reference(4,2)
    rhythm['beats_seconds'].remove(1.)
    result = observe_pulse_cycles(rhythm,5.)
    assert [row['pulse_count'] for row in result['cycles']] == [3,4]
    assert any(row['duration_seconds'] == 1. for row in result['intervals'])
    assert not any('change' in key for key in result)


def test_doubled_pulse_grid_changes_count_and_keeps_rate_ambiguity():
    coarse = observe_pulse_cycles(reference(4,2),5.)
    fine_reference = {'beats_seconds':[i*.25 for i in range(17)],'downbeats_seconds':[0.,2.,4.]}
    fine = observe_pulse_cycles(fine_reference,5.)
    assert coarse['dominant_pulse_count'] == 4 and fine['dominant_pulse_count'] == 8
    assert [item['pulses_per_minute'] for item in coarse['tempo_interpretations']] == [60.,120.,240.]
    assert [item['pulses_per_minute'] for item in fine['tempo_interpretations']] == [120.,240.,480.]


@pytest.mark.parametrize('rhythm', [{}, {'beats_seconds':[0.,1.,2.]},
    {'beats_seconds':[0.],'downbeats_seconds':[0.]}, {'downbeats_seconds':[0.,1.]}])
def test_insufficient_cycles_explicitly_unavailable(rhythm):
    result = observe_pulse_cycles(rhythm,3.)
    assert result['status'] == 'unavailable'
    assert result['cycles'] == [] and result['pulse_count_hypotheses'] == []
    assert result['dominant_pulse_count'] is None and result['unavailable_reasons']
    expected = 'measured_relative_to_reference' if len(rhythm.get('beats_seconds',[])) >= 2 else 'unavailable'
    assert result['interval_status'] == expected


@pytest.mark.parametrize('field', ['beats_seconds','downbeats_seconds'])
@pytest.mark.parametrize('values', [[0.,1.,1.], [1.,0.], [0.,float('nan')], [0.,float('inf')],
                                   [-.001,1.], [0.,True], [0.,3.002], 'invalid'])
def test_invalid_timestamps(field,values):
    rhythm = reference(3,1)
    rhythm[field] = values
    with pytest.raises(ValueError):
        observe_pulse_cycles(rhythm,3.)


@pytest.mark.parametrize('duration', [0.,-1.,1200.01,float('inf'),float('nan'),True])
def test_invalid_duration(duration):
    with pytest.raises(ValueError):
        observe_pulse_cycles({},duration)


def test_caps_and_tiny_intervals_are_rejected():
    with pytest.raises(ValueError,match='bounded'):
        observe_pulse_cycles({'beats_seconds':[0.]*(MAX_EVENTS+1)},1200.)
    with pytest.raises(ValueError,match='finite tempo'):
        observe_pulse_cycles({'beats_seconds':[0.,1e-320]},1.)


def test_one_millisecond_overhang_is_preserved():
    rhythm = {'beats_seconds':[0.,.5,1.001], 'downbeats_seconds':[0.,1.001]}
    result = observe_pulse_cycles(rhythm,1.)
    assert result['cycles'][0]['end_seconds'] == 1.001
    assert result['reference_overhang_seconds'] == pytest.approx(.001)
    validate_pulse_cycles(result,rhythm,1.)


@pytest.mark.parametrize('change',['hash','cycle_count','interval','anchor','fraction','bool'])
def test_validator_detects_corrupted_accounting(change):
    rhythm = reference(3)
    result = observe_pulse_cycles(rhythm,5.)
    if change == 'hash': result['input_sha256'] = 'a'*64
    elif change == 'cycle_count': result['cycles'][0]['pulse_count'] = 4
    elif change == 'interval': result['intervals'][0]['duration_seconds'] = .6
    elif change == 'anchor': result['downbeat_anchors'][1]['pulse_index'] += 1
    elif change == 'fraction': result['pulse_count_hypotheses'][0]['fraction'] = .2
    else: result['cycles'][0]['start_pulse_index'] = False
    with pytest.raises(ValueError):
        validate_pulse_cycles(result,rhythm,5.)


def test_input_identity_tracks_method_and_events_without_mutating_reference():
    rhythm = reference(3)
    original = deepcopy(rhythm)
    result = observe_pulse_cycles(rhythm,5.)
    assert rhythm == original
    rhythm['method'] = 'different estimate'
    assert observe_pulse_cycles(rhythm,5.)['input_sha256'] != result['input_sha256']
    with pytest.raises(ValueError):
        validate_pulse_cycles(result,rhythm,5.)
    rhythm = original
    rhythm['downbeats_seconds'][1] += .005
    assert observe_pulse_cycles(rhythm,5.)['input_sha256'] != result['input_sha256']
