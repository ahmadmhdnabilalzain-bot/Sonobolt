"""Causal local-overlap planning gates; real tiny media and actual rendering.

Only the source analysis estimates are invented. No models, references or music
quality claims. Media and numerical work occur only when the parent runs tests.
"""
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
from statistics import median
import sys

import numpy as np
import pytest
import soundfile as sf

from djai.cache import atomic_json, file_hash
from djai.contracts import validate_report
from djai.mix_request import prepare_mix_request
from djai.performance_contract import verify_performance_execution
from djai.scheduled_render import render_scheduled_plan
from djai.technique_selection import select_techniques

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT/'src/djai'
RATE = 44100


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=False, allow_nan=False).encode('utf-8')


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


@pytest.fixture(scope='module')
def planner():
    # Snapshot the current production tree; historical release pins do not
    # constrain future legitimate source revisions or added modules in CI.
    pins = {path.relative_to(ROOT).as_posix(): {'bytes': len(raw),
        'sha256': hashlib.sha256(raw).hexdigest()}
        for path in sorted(HERE.glob('*.py')) for raw in [path.read_bytes()]}
    def verify():
        assert pins
        assert {path.relative_to(ROOT).as_posix() for path in HERE.glob('*.py')} == set(pins)
        for relative, expected in pins.items():
            raw = (ROOT/relative).read_bytes()
            assert {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()} == expected, relative
    verify()
    name = 'djai._local_pulse_planner_candidate'
    spec = importlib.util.spec_from_file_location(name, HERE/'set_planner.py')
    module = importlib.util.module_from_spec(spec)
    prior = sys.modules.get(name)
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
        yield module
    finally:
        if prior is None:
            sys.modules.pop(name, None)
        else:
            sys.modules[name] = prior
        verify()


def case(tmp_path, *, count=2, instructions='keep upload order'):
    paths = []
    for index in range(count):
        path = tmp_path/f'source-{index}.wav'
        # Distinct real sources: 24 s, 8 kHz mono FLOAT, below one MiB each.
        t = np.arange(24*8000)/8000
        sf.write(path, .08*np.sin(2*np.pi*(180+70*index)*t), 8000, subtype='FLOAT')
        paths.append(path)
    request = prepare_mix_request(paths, duration_seconds=12, instructions=instructions)
    reports = []
    for track in request['tracks']:
        reports.append({'schema_version': '0.2.0',
            'source': {'sha256': track['source_sha256'], 'duration_seconds': 24.0},
            'analysis': {'rhythm': {'status': 'estimated', 'bpm': 120,
                'beats_seconds': [j*.5 for j in range(49)], 'downbeats_seconds': []},
                'structure': {'boundary_candidates': []}, 'timbre': {'frames': []}},
            'evidence': [], 'capabilities': [],
            'warnings': ['Synthetic estimated pulses; no optional vocal or lyric coverage.'],
            'processing': {'fixture_scope': 'local pulse controls only'}})
    return request, reports


def freeze_inputs(tmp_path, request, reports):
    atomic_json(tmp_path/'prepared-request.json', request)
    for index, report in enumerate(reports):
        validate_report(report)
        atomic_json(tmp_path/f'report-{index}.json', report)
    return {str(path): file_hash(path) for path in sorted(tmp_path.glob('*.json'))}


def verify_input_files(identities):
    assert all(file_hash(Path(name)) == sha for name, sha in identities.items())


def check_original_geometry(request, reports, planning):
    """Independent source-index, local interval and integer placement oracle."""
    assert planning['status'] == 'planned', planning.get('reason')
    plan = planning['plan']
    assert digest(plan) == planning['plan_sha256']
    assert plan['target_frames'] == request['target_frames'] == 12*RATE
    assert plan['request_sha256'] == request['request_sha256']
    assert [row['track_id'] for row in plan['tracks']] == [row['track_id'] for row in request['tracks']]
    by_id = {track['track_id']: report for track, report in zip(request['tracks'], reports)}
    evidence = {row['track_id']: row for row in plan['planning_evidence']['tracks']}
    for track in plan['tracks']:
        report = by_id[track['track_id']]
        assert evidence[track['track_id']]['analysis_sha256'] == digest(report)
        assert track['source_sha256'] == report['source']['sha256']
        assert track['source_start_seconds'] == report['analysis']['rhythm']['beats_seconds'][0]
        assert .8 <= track['tempo_multiplier'] <= 1.25
        assert track['source_start_seconds']+track['frames']/RATE*track['tempo_multiplier'] <= 24+1e-6
    for index, edge in enumerate(plan['transitions']):
        outgoing, incoming = plan['tracks'][index:index+2]
        left = by_id[outgoing['track_id']]['analysis']['rhythm']['beats_seconds']
        right = by_id[incoming['track_id']]['analysis']['rhythm']['beats_seconds']
        k = evidence[outgoing['track_id']]['exit_source_pulse_index']
        assert isinstance(k, int) and 6 <= k < len(left)
        # Exactly the original four outgoing intervals and four incoming intervals.
        for beats, window, tempo in ((left, left[k-4:k+1], outgoing['tempo_multiplier']),
                                     (right, right[:5], incoming['tempo_multiplier'])):
            period = median(b-a for a, b in zip(beats, beats[1:]))
            assert len(window) == 5
            assert max(abs((b-a-period)/tempo) for a, b in zip(window, window[1:])) <= .08
        absolute_left = [outgoing['start_frame']/RATE+(b-left[0])/outgoing['tempo_multiplier']
                         for b in left[k-4:k+1]]
        absolute_right = [incoming['start_frame']/RATE+(b-right[0])/incoming['tempo_multiplier']
                          for b in right[:5]]
        maximum = max(abs(a-b) for a, b in zip(absolute_left, absolute_right))
        assert maximum <= .08
        assert abs(maximum-evidence[outgoing['track_id']]['transition_max_pulse_residual_seconds']) < 1e-9
        assert edge['start_frame'] == incoming['start_frame']
        assert edge['frames'] == outgoing['start_frame']+outgoing['frames']-incoming['start_frame']
    assert plan['tracks'][0]['start_frame'] == 0
    assert plan['tracks'][-1]['start_frame']+plan['tracks'][-1]['frames'] == 12*RATE
    assert all(plan['tracks'][i+2]['start_frame'] >= plan['tracks'][i]['start_frame']+plan['tracks'][i]['frames']
               for i in range(len(plan['tracks'])-2))


def run_connected(tmp_path, planner, request, reports):
    saved = freeze_inputs(tmp_path, request, reports)
    original_request, original_reports = canonical(request), canonical(reports)
    planning = planner.plan_mix(request, reports)
    check_original_geometry(request, reports, planning)
    assert canonical(request) == original_request and canonical(reports) == original_reports
    selected = select_techniques(planning, {track['track_id']: report
        for track, report in zip(request['tracks'], reports)})
    assert selected['status'] == 'planned'
    assert selected['plan']['tracks'] == planning['plan']['tracks']
    decisions = selected['plan']['planning_evidence']['technique_selection']
    assert decisions['artistic_quality_status'] == 'not_evaluated'
    assert all(row['selected_kind'] == 'bass_exchange' for row in decisions['decisions'])
    assert all(voice['status'] == 'unknown' for row in decisions['decisions'] for voice in row['voice_observations'])
    result = render_scheduled_plan(selected['plan'], tmp_path/'rendered')
    verify_performance_execution(selected['plan'], result)
    assert result['status'] == 'complete'
    assert result['frames'] == 12*RATE and result['sample_rate_hz'] == RATE
    assert result['plan_sha256'] == digest(selected['plan'])
    output, rate = sf.read(result['path'], dtype='float32', always_2d=True)
    assert rate == RATE and output.shape == (12*RATE, 2)
    assert np.isfinite(output).all() and np.max(np.abs(output)) > 0
    assert file_hash(Path(result['path'])) == result['output_sha256']
    assert all(file_hash(Path(track['source_path'])) == track['source_sha256'] for track in request['tracks'])
    assert canonical(request) == original_request and canonical(reports) == original_reports
    verify_input_files(saved)
    assert json.loads((Path(result['output_directory'])/'status.json').read_bytes())['status'] == 'complete'
    return planning, selected, result


@pytest.mark.parametrize('source_index', [0, 1])
def test_irregular_pulse_outside_overlap_keeps_original_map_and_renders(tmp_path, planner, source_index):
    request, reports = case(tmp_path)
    beats = reports[source_index]['analysis']['rhythm']['beats_seconds']
    beats[40] += .12  # 20.12 s: beyond every selected source interval in this 12 s case.
    assert max(abs(b-a-.5) for a, b in zip(beats, beats[1:])) > .08
    planning, _, _ = run_connected(tmp_path, planner, request, reports)
    assert all(t['source_start_seconds']+t['frames']/RATE*t['tempo_multiplier'] < 20
               for t in planning['plan']['tracks'])
    assert beats[40] == 20.12 and len(beats) == 49


def test_regular_owned_media_reaches_real_selector_and_renderer(tmp_path, planner):
    request, reports = case(tmp_path)
    run_connected(tmp_path, planner, request, reports)


def test_bad_near_fair_exit_is_skipped_without_rewriting_original_indices(tmp_path, planner):
    request, reports = case(tmp_path)
    beats = reports[0]['analysis']['rhythm']['beats_seconds']
    beats[15] += .12
    # k=16 is the fair regular-grid exit, but its four-interval window is unsafe.
    assert max(abs(beats[j+1]-beats[j]-.5) for j in range(12, 16)) > .08
    # A genuine nearby original window (k=14) remains stable and has enough content.
    assert beats[14]-beats[10] == 2 and beats[10] == 5
    planning, _, _ = run_connected(tmp_path, planner, request, reports)
    k = planning['plan']['planning_evidence']['tracks'][0]['exit_source_pulse_index']
    assert not 15 <= k <= 19
    assert beats[15] == 7.62


def test_alternating_jitter_remains_unsupported(tmp_path, planner):
    request, reports = case(tmp_path)
    reports[0]['analysis']['rhythm']['beats_seconds'] = [j*.5+(.15 if j%2 else 0) for j in range(49)]
    result = planner.plan_mix(request, reports)
    assert result['status'] == 'unsupported' and 'plan' not in result


def test_matching_irregular_windows_cannot_cancel_local_instability(tmp_path, planner):
    request, reports = case(tmp_path)
    beats = [j*.5+(.15 if j%2 else 0) for j in range(49)]
    for report in reports:
        report['analysis']['rhythm']['beats_seconds'] = list(beats)
    # Same-phase five-pulse windows match exactly despite .15 s interval deviations.
    assert max(abs((beats[12+j]-beats[12])-(beats[j]-beats[0])) for j in range(5)) < 1e-12
    assert max(abs(beats[j+1]-beats[j]-.5) for j in range(4)) > .08
    result = planner.plan_mix(request, reports)
    assert result['status'] == 'unsupported' and 'plan' not in result


def test_locally_stable_windows_still_reject_cumulative_pair_residual(tmp_path, planner):
    request, reports = case(tmp_path)
    incoming = [j*.56 for j in range(5)]+[2.24+(j-4)*.5 for j in range(5, 48)]
    reports[1]['analysis']['rhythm']['beats_seconds'] = incoming
    assert max(abs(incoming[j+1]-incoming[j]-.5) for j in range(4)) < .08
    assert max(abs(j*.5-incoming[j]) for j in range(5)) > .08
    assert median(b-a for a, b in zip(incoming, incoming[1:])) == .5
    result = planner.plan_mix(request, reports)
    assert result['status'] == 'unsupported' and 'plan' not in result


def test_changed_rhythm_after_planning_is_rejected_by_real_selector(tmp_path, planner):
    request, reports = case(tmp_path)
    planning = planner.plan_mix(request, reports)
    check_original_geometry(request, reports, planning)
    original = digest(reports[0])
    reports[0]['analysis']['rhythm']['beats_seconds'][40] += .01
    validate_report(reports[0])
    assert digest(reports[0]) != original
    assert planning['plan']['planning_evidence']['tracks'][0]['analysis_sha256'] == original
    with pytest.raises(ValueError, match='complete reports'):
        select_techniques(planning, {t['track_id']: r for t, r in zip(request['tracks'], reports)})


def test_changed_source_after_selection_is_rejected_by_real_renderer(tmp_path, planner):
    request, reports = case(tmp_path)
    planning = planner.plan_mix(request, reports)
    check_original_geometry(request, reports, planning)
    selected = select_techniques(planning, {t['track_id']: r for t, r in zip(request['tracks'], reports)})
    source = Path(request['tracks'][0]['source_path'])
    with source.open('ab') as stream:
        stream.write(b'changed after selected source authority')
    assert file_hash(source) != request['tracks'][0]['source_sha256']
    with pytest.raises(ValueError, match='[Ss]ource'):
        render_scheduled_plan(selected['plan'], tmp_path/'rendered')
    assert not list((tmp_path/'rendered').rglob('mix.wav'))
    statuses = list((tmp_path/'rendered').rglob('status.json'))
    assert len(statuses) == 1 and json.loads(statuses[0].read_bytes())['status'] == 'failed'


def test_all_three_sources_keep_exact_duration_and_no_three_decks(tmp_path, planner):
    request, reports = case(tmp_path, count=3)
    planning = planner.plan_mix(request, reports)
    check_original_geometry(request, reports, planning)
    assert len(planning['plan']['tracks']) == 3 and len(planning['plan']['transitions']) == 2


def test_chorus_instruction_remains_unsupported(tmp_path, planner):
    request, reports = case(tmp_path, instructions='switch after the 2nd chorus of each song')
    result = planner.plan_mix(request, reports)
    assert result['status'] == 'unsupported' and 'plan' not in result
    assert 'chorus' in result['reason'].lower()
