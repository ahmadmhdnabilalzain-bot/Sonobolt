"""Prospective controlled metadata tests; no natural labels or model calls."""
from copy import deepcopy
import importlib.util
from pathlib import Path
import pytest

SUBJECT = Path(__file__).resolve().parents[1] / 'src/djai/pulse_lattice.py'
spec = importlib.util.spec_from_file_location('inactive_pulse_lattice_subject', SUBJECT)
pulse = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pulse)
assert Path(pulse.__file__).resolve() == SUBJECT


def case():
    source = {'path': '/controlled/source.wav', 'bytes': 1000, 'sha256': 'a' * 64}
    logits = {'path': '/controlled/logits.npz', 'bytes': 1000, 'sha256': 'b' * 64}
    beats = [.5 + i * .5 for i in range(33)]
    observation = {'schema': 'official-dual-pulse-observation-v1', 'source_reference': source,
        'logits_reference': logits, 'frame_clock': {'fps': 50, 'frames': 900},
        'producer': {'implementation_sha256': pulse.OFFICIAL_IMPLEMENTATION_SHA256,
                     'method_parameters': deepcopy(pulse.METHOD_PARAMETERS)},
        'methods': {name: {'method': name, 'source_reference': deepcopy(source),
                          'logits_reference': deepcopy(logits), 'beats_seconds': list(beats),
                          'downbeats_seconds': beats[::4]} for name in ('minimal', 'dbn')}}
    return observation


def candidate(observation, cycles=8):
    return {'schema': 'pulse-lattice-candidate-v1', 'source_reference': deepcopy(observation['source_reference']),
        'logits_reference': deepcopy(observation['logits_reference']),
        'prediction_sha256': pulse.prediction_digest(observation), 'dbn_start_downbeat_index': 0,
        'observed_cycles': cycles, 'endpoint_seconds': [.5, .5 + 2 * cycles]}


def assess(observation, selected=None, **expected):
    selected = candidate(observation) if selected is None else selected
    return pulse.assess_pulse_lattice(observation, selected,
        expected_source=expected.get('source', deepcopy(observation['source_reference'])),
        expected_logits=expected.get('logits', deepcopy(observation['logits_reference'])),
        expected_prediction_sha256=expected.get('seal', pulse.prediction_digest(observation)))


def change_minimal(observation, beats):
    observation['methods']['minimal']['beats_seconds'] = beats
    observation['methods']['minimal']['downbeats_seconds'] = [beats[i] for i in range(0, len(beats), 4)]


def test_consistent_four_and_eight_cycles_preserve_inputs_without_bar_authority():
    observation = case(); original = deepcopy(observation)
    for cycles in (4, 8):
        result = assess(observation, candidate(observation, cycles))
        assert result['pulse_lattice_consistent'] is True
        assert result['matching_event_indices'] == [[i, i] for i in range(4 * cycles + 1)]
        assert all(result[key] is False for key in ('independent_witnesses', 'confidence_calibrated',
            'rhythm_qualified', 'entry_eligible', 'render_authorized', 'reference_annotations_used'))
        assert result['meter'] is result['beat_unit'] is result['bar_count'] is None
    assert observation == original


def test_fixed_offset_inside_bound_consistent_outside_bound_unresolved():
    for offset, expected in ((.02, True), (.08, False)):
        observation = case()
        change_minimal(observation, [t + offset for t in observation['methods']['minimal']['beats_seconds']])
        result = assess(observation)
        assert result['pulse_lattice_consistent'] is expected
        if not expected:
            assert result['unmatched_dbn_indices'] == list(range(33))


def test_cumulative_drift_refuses_complete_interval_even_with_good_opening():
    observation = case()
    change_minimal(observation, [t + i * .005 for i, t in enumerate(observation['methods']['minimal']['beats_seconds'])])
    result = assess(observation)
    assert result['pulse_lattice_consistent'] is False
    assert result['matching_event_indices'][0] == [0, 0]
    assert 32 in result['unmatched_dbn_indices']


def test_extra_interior_pulse_is_not_hidden_by_matching_all_dbn_events():
    observation = case(); method = observation['methods']['minimal']
    method['beats_seconds'].insert(2, 1.25)
    result = assess(observation)
    assert result['unmatched_dbn_indices'] == []
    assert result['unmatched_minimal_inside_indices'] == [2]
    assert result['pulse_lattice_consistent'] is False


def test_missing_interior_pulse_is_retained_as_missing():
    observation = case(); del observation['methods']['minimal']['beats_seconds'][1]
    result = assess(observation)
    assert result['unmatched_dbn_indices'] == [1]
    assert result['pulse_lattice_consistent'] is False


def test_edges_do_not_crop_away_missing_endpoints_or_close_competitors():
    observation = case(); method = observation['methods']['minimal']
    method['beats_seconds'] = [.2] + method['beats_seconds'] + [16.8]
    assert assess(observation)['pulse_lattice_consistent'] is True
    method['beats_seconds'].insert(1, .46)
    result = assess(observation)
    assert result['status'] == 'unresolved_ambiguous_pulse_matches'
    assert result['ambiguous_dbn_matches'][0] == {'dbn_index': 0, 'minimal_indices': [1, 2]}
    observation = case(); method = observation['methods']['minimal']
    method['beats_seconds'].pop(); method['downbeats_seconds'].pop()
    assert 32 in assess(observation)['unmatched_dbn_indices']


def test_half_and_double_pulse_sequences_do_not_pass():
    observation = case(); method = observation['methods']['minimal']
    method['beats_seconds'] = method['beats_seconds'][::2]
    result = assess(observation)
    assert result['unmatched_dbn_indices'] == list(range(1, 33, 2))
    assert result['pulse_lattice_consistent'] is False
    observation = case(); method = observation['methods']['minimal']
    method['beats_seconds'] = [.5 + i * .25 for i in range(65)]
    result = assess(observation)
    assert result['unmatched_minimal_inside_indices'] == list(range(1, 65, 2))
    assert result['pulse_lattice_consistent'] is False


def test_downbeat_regularization_does_not_require_equal_downbeat_lists():
    observation = case(); method = observation['methods']['minimal']
    method['downbeats_seconds'] = method['beats_seconds'][::2]
    result = assess(observation)
    assert result['pulse_lattice_consistent'] is True
    assert result['downbeat_lists_required_equal'] is False
    assert result['rhythm_qualified'] is False


def test_ambiguous_reverse_match_stays_unresolved():
    observation = case(); method = observation['methods']['dbn']
    method['beats_seconds'].insert(2, 1.04)
    result = assess(observation)
    assert result['status'] == 'unresolved_ambiguous_pulse_matches'
    assert {'minimal_index': 1, 'dbn_indices': [1, 2]} in result['ambiguous_minimal_matches']


def test_source_logits_prediction_and_method_substitutions_refuse():
    original = case(); selected = candidate(original); seal = pulse.prediction_digest(original)
    for field in ('source_reference', 'logits_reference'):
        changed = deepcopy(original); changed['methods']['minimal'][field]['sha256'] = 'c' * 64
        with pytest.raises(ValueError):
            assess(changed, candidate(changed))
    changed = deepcopy(original); changed['methods']['minimal']['beats_seconds'][1] += .02
    with pytest.raises(ValueError, match='prediction seal'):
        assess(changed, selected, seal=seal)
    changed = deepcopy(original); changed['producer']['method_parameters']['dbn']['beats_per_bar'] = [4]
    with pytest.raises(ValueError, match='method binding'):
        assess(changed)
    with pytest.raises(ValueError, match='source or logits'):
        assess(original, source={'path': '/controlled/other.wav', 'bytes': 1000, 'sha256': 'c' * 64})


def test_window_extent_order_and_unknown_caller_flags_refuse():
    observation = case(); selected = candidate(observation); selected['endpoint_seconds'][1] -= .1
    with pytest.raises(ValueError, match='endpoints'):
        assess(observation, selected)
    selected = candidate(observation); selected['observed_cycles'] = 9
    with pytest.raises(ValueError):
        assess(observation, selected)
    changed = case(); changed['frame_clock']['frames'] = 825
    with pytest.raises(ValueError, match='extent'):
        assess(changed)
    changed = case(); changed['methods']['minimal']['beats_seconds'][2] = 1.0
    with pytest.raises(ValueError, match='chronological'):
        assess(changed)
    selected = candidate(observation); selected['qualified'] = True
    with pytest.raises(ValueError, match='fields'):
        assess(observation, selected)


def test_shared_wrong_grid_still_never_becomes_truth_or_eligibility():
    # Both methods share a model: identical observations cannot reveal common error.
    observation = case()
    for method in observation['methods'].values():
        method['beats_seconds'] = [t + .3 for t in method['beats_seconds']]
        method['downbeats_seconds'] = [t + .3 for t in method['downbeats_seconds']]
    selected = candidate(observation); selected['endpoint_seconds'] = [.8, 16.8]
    result = assess(observation, selected)
    assert result['pulse_lattice_consistent'] is True
    assert result['entry_eligible'] is False and result['rhythm_qualified'] is False
    assert result['confidence_calibrated'] is False and result['independent_witnesses'] is False
