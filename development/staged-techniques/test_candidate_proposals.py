"""Pure source-evidence proposal tests; pending guarded execution."""
from copy import deepcopy
import importlib.util
import hashlib
import json
import math
from pathlib import Path
import sys

import pytest

RATE = 44100


@pytest.fixture
def proposals(monkeypatch):
    for name, filename in [('technique_effects_staged', 'effects.py'),
                           ('technique_controls_staged', 'technique_controls.py'),
                           ('technique_proposals_staged', 'candidate_proposals.py')]:
        spec = importlib.util.spec_from_file_location('djai.'+name, Path(__file__).with_name(filename))
        module = importlib.util.module_from_spec(spec)
        monkeypatch.setitem(sys.modules, 'djai.'+name, module)
        spec.loader.exec_module(module)
    return sys.modules['djai.technique_proposals_staged']


def inputs():
    tracks = [{'track_id': f't{i}', 'source_path': f'fixture-{i}.wav', 'source_sha256': digest*64,
        'source_start_seconds': 0., 'tempo_multiplier': 1., 'start_frame': start, 'frames': 8*RATE}
        for i, (digest, start) in enumerate([('a', 0), ('b', 6*RATE)])]
    plan = {'plan_schema_version': 'scheduled-performance-plan-v1', 'sample_rate_hz': RATE,
        'target_frames': 14*RATE, 'tracks': tracks, 'transitions': [
            {'outgoing_track_id': 't0', 'incoming_track_id': 't1', 'start_frame': 6*RATE,
             'frames': 2*RATE, 'technique': 'bass_exchange'}]}
    reports = {}
    for track in tracks:
        identity = track['source_sha256']
        reports[track['track_id']] = {'source': {'sha256': identity, 'duration_seconds': 12.}, 'analysis': {
            'rhythm': {'status': 'estimated', 'beats_seconds': [i*.5 for i in range(25)]},
            'polyphonic_notes': {'status': 'complete', 'source_sha256': identity, 'duration_seconds': 12.,
                                 'note_events': [{'start_seconds': .1, 'end_seconds': .2}]},
            'lyrics': {'status': 'complete', 'source_sha256': identity, 'duration_seconds': 12.,
                'windows': [{'start_seconds': 0., 'end_seconds': 12., 'status': 'transcribed_candidate',
                    'segments': [{'start_seconds': 0., 'end_seconds': 12., 'status': 'estimated',
                                 'words': [{'start_seconds': .1, 'end_seconds': .2, 'text': 'fixture'}]}]}]},
            'source_activity': {'status': 'complete', 'capability_status': 'measured', 'duration_seconds': 12.,
                'source_sha256': identity, 'separation_model_sha256': 'c'*64, 'separation_sha256': 'd'*64,
                'separation_path': 'fixture-separation.json', 'separation_model': {'sha256': 'c'*64},
                'implementation_fingerprint': 'e'*64, 'method': 'Fixture activity measurement',
                'configuration': {'sample_rate_hz': RATE, 'channels': 2, 'window_frames': RATE//4, 'window_seconds': .25},
                'windows': [
                {'start_seconds': j*.25, 'end_seconds': (j+1)*.25, 'frames': RATE//4, 'stems': {
                    name: {'rms': rms, 'sample_peak': rms, 'rms_dbfs': 20*math.log10(rms),
                           'sum_stem_energy_fraction': rms*rms/(.36+.01+.04+.0001)}
                    for name, rms in [('drums', .6), ('bass', .1), ('other', .2), ('vocals', .01)]}}
                for j in range(48)]}}}
    return plan, reports


def test_observed_pulse_event_and_stem_inputs_enable_bounded_controls(proposals):
    plan, reports = inputs()
    original = deepcopy((plan, reports))
    result = proposals.propose_technique_candidates(plan, reports)
    candidates = result['transitions'][0]['candidates']
    assert [row['kind'] for row in candidates] == ['bass_exchange', 'cut_exchange', 'echo', 'scratch']
    assert all(row['status'] == 'technical_candidate' for row in candidates)
    assert result['artistic_ranking'] == 'unavailable'
    assert result['default'] == 'bass_exchange'
    assert result['transitions'][0]['cut_observations'][0]['cuts'][0]['words']['status'] == 'estimated'
    assert (plan, reports) == original
    # Every generated control is independently accepted by the strict execution contract.
    validator = sys.modules['djai.technique_controls_staged'].validate_controls
    for candidate in candidates[1:]:
        trial = deepcopy(plan); trial['plan_schema_version'] = 'scheduled-performance-plan-v2'
        trial['transitions'][0] = candidate.get('transition', trial['transitions'][0])
        trial['effect_automation'] = candidate.get('effect_automation', [])
        validator(trial, trial['tracks'], trial['target_frames'])


def test_missing_word_or_note_evidence_stays_unknown_and_blocks_alternatives(proposals):
    plan, reports = inputs()
    del reports['t0']['analysis']['lyrics']
    result = proposals.propose_technique_candidates(plan, reports)
    row = result['transitions'][0]
    assert [item['kind'] for item in row['candidates']] == ['bass_exchange']
    assert row['cut_observations'][0]['cuts'][0]['words']['status'] == 'unknown'
    assert any('unknown' in item['reason'] for item in row['excluded'])


def test_crossing_observed_note_changes_proposals(proposals):
    plan, reports = inputs()
    reports['t0']['analysis']['polyphonic_notes']['note_events'] = [{'start_seconds': 6.9, 'end_seconds': 7.1}]
    result = proposals.propose_technique_candidates(plan, reports)
    row = result['transitions'][0]
    assert [item['kind'] for item in row['candidates']] == ['bass_exchange']
    assert row['cut_observations'][0]['cuts'][0]['notes']['count'] == 1


def test_missing_stems_does_not_become_voice_absence(proposals):
    plan, reports = inputs()
    del reports['t0']['analysis']['source_activity']
    row = proposals.propose_technique_candidates(plan, reports)['transitions'][0]
    assert [item['kind'] for item in row['candidates']] == ['bass_exchange', 'cut_exchange']
    assert row['stem_observation'] is None
    assert any(item['kind'] == 'scratch' and 'unknown' in item['reason'] for item in row['excluded'])


def test_high_estimated_vocal_fraction_excludes_effect_trials_without_absence_claim(proposals):
    plan, reports = inputs()
    for window in reports['t0']['analysis']['source_activity']['windows']:
        stems = window['stems']; stems['vocals']['rms'] = 1.
        total = sum(item['rms']**2 for item in stems.values())
        for item in stems.values():
            item.update(sample_peak=item['rms'], rms_dbfs=20*math.log10(item['rms']), sum_stem_energy_fraction=item['rms']**2/total)
    row = proposals.propose_technique_candidates(plan, reports)['transitions'][0]
    assert [item['kind'] for item in row['candidates']] == ['bass_exchange', 'cut_exchange']
    assert row['stem_observation']['stems']['vocals']['sum_stem_energy_fraction'] > .1


@pytest.mark.parametrize('corruption', ['source', 'branch_source', 'coverage', 'pulse', 'duration', 'track_bounds'])
def test_stale_or_malformed_evidence_does_not_create_proposals(proposals, corruption):
    plan, reports = inputs()
    if corruption == 'source': reports['t0']['source']['sha256'] = 'd'*64
    if corruption == 'branch_source': reports['t0']['analysis']['lyrics']['source_sha256'] = 'd'*64
    if corruption == 'coverage': reports['t0']['analysis']['source_activity']['windows'][0]['start_seconds'] = 1.
    if corruption == 'pulse': reports['t0']['analysis']['rhythm']['beats_seconds'][4] = .1
    if corruption == 'duration': reports['t0']['source']['duration_seconds'] = .5
    if corruption == 'track_bounds': plan['tracks'][0]['frames'] = 13*RATE
    with pytest.raises(ValueError):
        proposals.propose_technique_candidates(plan, reports)


@pytest.mark.parametrize('kind,start,end', [('echo', 7.4, 7.6), ('scratch', 5.9, 6.1), ('cut_exchange', 6.997, 6.999)])
def test_actual_trial_region_events_block_only_the_affected_candidate(proposals, kind, start, end):
    plan, reports = inputs()
    reports['t0']['analysis']['polyphonic_notes']['note_events'] = [{'start_seconds': start, 'end_seconds': end}]
    row = proposals.propose_technique_candidates(plan, reports)['transitions'][0]
    assert kind not in [candidate['kind'] for candidate in row['candidates']]
    excluded = next(item for item in row['excluded'] if item['kind'] == kind)
    assert excluded['region_observations']
    assert row['cut_observations'][0]['cuts'][0]['notes']['count'] == 0


def test_word_coverage_gap_inside_echo_window_stays_unknown(proposals):
    plan, reports = inputs()
    segments = reports['t0']['analysis']['lyrics']['windows'][0]['segments']
    segments[0]['end_seconds'] = 7.4
    segments.append({'start_seconds': 7.6, 'end_seconds': 12., 'status': 'estimated',
                     'words': [{'start_seconds': 11., 'end_seconds': 11.1, 'text': 'fixture2'}]})
    row = proposals.propose_technique_candidates(plan, reports)['transitions'][0]
    assert 'echo' not in [candidate['kind'] for candidate in row['candidates']]
    assert any(item['kind'] == 'echo' and 'unknown' in item['reason'] for item in row['excluded'])


@pytest.mark.parametrize('corruption', ['failed', 'duration', 'implementation', 'model', 'manifest'])
def test_invalid_activity_status_timeline_or_provenance_cannot_enable_effects(proposals, corruption):
    plan, reports = inputs()
    activity = reports['t0']['analysis']['source_activity']
    if corruption == 'failed': activity['status'] = 'failed'
    if corruption == 'duration': activity['duration_seconds'] = 10.
    if corruption == 'implementation': activity['implementation_fingerprint'] = 'invalid'
    if corruption == 'model': activity['separation_model']['sha256'] = 'f'*64
    if corruption == 'manifest': activity['separation_sha256'] = 'invalid'
    with pytest.raises(ValueError):
        proposals.propose_technique_candidates(plan, reports)


def test_stem_threshold_uses_actual_effect_window_not_unrelated_overlap(proposals):
    plan, reports = inputs()
    for window in reports['t0']['analysis']['source_activity']['windows'][24:26]:
        stems = window['stems']; stems['vocals']['rms'] = 1.
        total = sum(item['rms']**2 for item in stems.values())
        for item in stems.values():
            item.update(sample_peak=item['rms'], rms_dbfs=20*math.log10(item['rms']), sum_stem_energy_fraction=item['rms']**2/total)
    row = proposals.propose_technique_candidates(plan, reports)['transitions'][0]
    assert 'scratch' not in [candidate['kind'] for candidate in row['candidates']]
    echo = next(candidate for candidate in row['candidates'] if candidate['kind'] == 'echo')
    assert echo['stem_observation']['stems']['vocals']['sum_stem_energy_fraction'] < .1
    assert echo['stem_input_identity']['separation_model_sha256'] == 'c'*64


def test_unicode_plan_identity_uses_the_renderer_canonical_utf8_encoding(proposals):
    plan, reports = inputs()
    plan['tracks'][0]['source_path'] = 'موسيقى.wav'
    expected = hashlib.sha256(json.dumps(plan, sort_keys=True, separators=(',', ':'),
                                        ensure_ascii=False, allow_nan=False).encode('utf-8')).hexdigest()
    assert proposals.propose_technique_candidates(plan, reports)['plan_sha256'] == expected
