"""V2 job acceptance and execution-manifest integrity at real source seams.

These tests substitute expensive analysis and rendering, not control validation.
Negative tests temporarily widen only the old schema check in a private clone
so the RED cannot pass merely because the legacy job rejects every v2 plan.
The substitution becomes a no-op once the shared supported-schema guard exists.
"""
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
from types import ModuleType
import uuid

import numpy as np
import pytest
import soundfile as sf

from djai.cache import file_hash
from djai.scheduled_render import _validate_plan
from djai.technique_controls import POLICY


RATE = 44100
V1 = 'scheduled-performance-plan-v1'
V2 = 'scheduled-performance-plan-v2'


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
        ensure_ascii=False, allow_nan=False).encode('utf-8')).hexdigest()


def clone_job(monkeypatch, *, schema_acceptance_only=False):
    spec = importlib.util.find_spec('djai.mix_job')
    path = Path(spec.origin)
    source = path.read_text(encoding='utf-8')
    if schema_acceptance_only:
        old = "plan.get('plan_schema_version') != 'scheduled-performance-plan-v1'"
        if old in source:
            assert source.count(old) == 1
            source = source.replace(old,
                "plan.get('plan_schema_version') not in ('scheduled-performance-plan-v1', 'scheduled-performance-plan-v2')")
        else:
            assert 'SUPPORTED_SCHEMAS' in source, 'Review changed schema seam before running this private-clone regression.'
    name = 'djai._performance_contract_job_'+uuid.uuid4().hex
    module = ModuleType(name)
    module.__package__ = 'djai'
    module.__file__ = str(path)
    monkeypatch.setitem(sys.modules, name, module)
    exec(compile(source, str(path), 'exec'), module.__dict__)
    return module


@pytest.fixture
def recordings(tmp_path):
    paths = [tmp_path/'مصدر-a.wav', tmp_path/'source-b.wav']
    time = np.arange(2*RATE)/RATE
    for path, frequency in zip(paths, (220, 330)):
        sf.write(path, np.column_stack((.1*np.sin(2*np.pi*frequency*time),
                                      .07*np.cos(2*np.pi*frequency*time))), RATE, subtype='FLOAT')
    return paths


def make_controls(plan, kind):
    transition = plan['transitions'][0]
    if kind == 'cut':
        transition.update(technique='cut_exchange', cut_start_frame=33075, cut_frames=8)
    controls = []
    common = {'transition_index': 0, 'track_id': 'track-001',
              'source_sha256': plan['tracks'][0]['source_sha256']}
    if kind == 'echo':
        controls = [{**common, 'kind': 'echo', 'prepared_start_frame': 44000,
            'source_frames': 16, 'start_frame': 44000, 'delay_frames': 128,
            'decays': [.5, .25], 'wet_gain': .5, 'output_end_frame': 44272}]
    if kind == 'scratch':
        controls = [{**common, 'kind': 'scratch', 'prepared_start_frame': 128,
            'source_frames': 128, 'start_frame': 22050, 'frames': 64,
            'wet_gain': .5, 'half_width': 32, 'output_end_frame': 22114,
            'position_knots': [{'frame': 0, 'value': 60.}, {'frame': 31, 'value': 29.}, {'frame': 63, 'value': 61.}],
            'gain_knots': [{'frame': 0, 'value': 0.}, {'frame': 8, 'value': 1.}, {'frame': 55, 'value': 1.}, {'frame': 63, 'value': 0.}],
            'dry_gain_knots': [{'frame': 0, 'value': 1.}, {'frame': 8, 'value': .5}, {'frame': 55, 'value': .5}, {'frame': 63, 'value': 1.}]}]
    if plan['plan_schema_version'] == V2:
        plan['effect_automation'] = controls


def setup_job(monkeypatch, *, schema=V2, kind='scratch', schema_acceptance_only=False,
              mutate_render=None, mutate_plan=None):
    module = clone_job(monkeypatch, schema_acceptance_only=schema_acceptance_only)
    from djai.word_execution import observe_word_plan
    calls = {'render': [], 'validated_fixture': 0, 'output': None}
    def analyze(path, **kwargs):
        info = sf.info(path)
        return {'schema_version': '0.2.0',
            'source': {'sha256': file_hash(path), 'duration_seconds': info.duration},
            'analysis': {'rhythm': {'status': 'estimated', 'bpm': 120,
                         'beats_seconds': [0, .5, 1, 1.5]},
                         'timbre': {'frames': []}, 'structure': {'boundary_candidates': []}},
            'evidence': [], 'capabilities': [], 'warnings': [], 'processing': {}}
    def planner(request, reports):
        tracks = [{
            'track_id': row['track_id'], 'source_path': row['source_path'],
            'source_sha256': row['source_sha256'], 'source_start_seconds': 0.,
            'tempo_multiplier': 1., 'start_frame': index*22050, 'frames': 44100,
        } for index, row in enumerate(request['tracks'])]
        plan = {'plan_schema_version': schema, 'sample_rate_hz': RATE,
            'request_sha256': request['request_sha256'], 'target_frames': request['target_frames'],
            'tracks': tracks, 'transitions': [{
                'outgoing_track_id': 'track-001', 'incoming_track_id': 'track-002',
                'start_frame': 22050, 'frames': 22050, 'technique': 'bass_exchange'}]}
        make_controls(plan, kind)
        # Real source hashes, audio headers and normalized geometry/controls
        # establish this fixture is valid before any deliberate damage.
        target, normalized, edges, fades, controls = _validate_plan(plan)
        assert target == 66150 and len(normalized) == 2
        calls['validated_fixture'] += 1
        calls['execution'] = {'transitions': edges, 'effect_execution_policy': POLICY,
            'effect_automation': [{**item, 'prepared_return_sha256': 'a'*64} for item in controls]}
        # Real observations bind the valid fixture before deliberate damage.
        # The actual execution audit remains active for both v1 and v2.
        plan['planning_evidence'] = {
            'observed_word_boundaries': observe_word_plan(request, reports, plan)}
        if mutate_plan:
            mutate_plan(plan)
        return {'status': 'planned', 'request_sha256': request['request_sha256'],
            'instructions': module.parse_mix_instructions(request['instructions']['text']),
            'limitations': ['Fixture checks control publication, not musical execution.'],
            'plan': plan, 'plan_sha256': digest(plan)}
    def renderer(plan, output_root):
        calls['render'].append(deepcopy(plan))
        root = Path(output_root); root.mkdir(parents=True)
        path = root/'mix.wav'
        sf.write(path, np.zeros((plan['target_frames'], 2), dtype=np.float32), RATE, subtype='FLOAT')
        calls['output'] = path
        rendered = {'status': 'complete', 'path': str(path), 'frames': plan['target_frames'],
            'sample_rate_hz': RATE, 'plan_sha256': digest(plan), 'output_sha256': file_hash(path)}
        # Legacy baseline stubs intentionally lack the new optional manifest.
        if schema == V2:
            rendered.update(deepcopy(calls['execution']))
        if mutate_render:
            mutate_render(rendered)
        return rendered
    monkeypatch.setattr(module, 'analyze', analyze)
    monkeypatch.setattr(module, 'plan_mix', planner)
    monkeypatch.setattr(module, 'render_scheduled_plan', renderer)
    return module, calls


@pytest.mark.parametrize('kind', ['bass', 'cut', 'echo', 'scratch'])
def test_valid_v2_job_accepts_the_bound_execution_manifest(recordings, tmp_path, monkeypatch, kind):
    module, calls = setup_job(monkeypatch, kind=kind)
    result = module.create_mix(recordings, duration_seconds=1.5, output_root=tmp_path/'jobs')
    assert calls['validated_fixture'] == 1
    assert result['status'] == 'complete', result.get('error')
    assert len(calls['render']) == 1
    assert json.loads(Path(result['manifest_path']).read_text(encoding='utf-8')) == result
    assert Path(result['render']['path']).is_file()


def test_baseline_v1_keeps_existing_minimal_renderer_contract(recordings, tmp_path, monkeypatch):
    module, calls = setup_job(monkeypatch, schema=V1, kind='bass')
    result = module.create_mix(recordings, duration_seconds=1.5, output_root=tmp_path/'jobs')
    assert result['status'] == 'complete', result.get('error')
    assert len(calls['render']) == 1 and 'effect_automation' not in result['render']


@pytest.mark.parametrize('damage', [
    'missing_effects', 'empty_effects', 'extra_effect', 'wet_gain', 'dry_gain',
    'source_identity', 'source_window', 'source_motion', 'tail', 'missing_return_hash',
    'bad_return_hash', 'unknown_field', 'missing_policy', 'wrong_policy',
    'missing_transitions', 'changed_transition',
])
def test_v2_execution_damage_fails_after_render_and_removes_owned_output(recordings, tmp_path, monkeypatch, damage):
    def corrupt(rendered):
        effects = rendered['effect_automation']
        if damage == 'missing_effects': rendered.pop('effect_automation')
        if damage == 'empty_effects': rendered['effect_automation'] = []
        if damage == 'extra_effect': effects.append(deepcopy(effects[0]))
        if damage == 'wet_gain': effects[0]['wet_gain'] = .25
        if damage == 'dry_gain': effects[0]['dry_gain_knots'][1]['value'] = .4
        if damage == 'source_identity': effects[0]['source_sha256'] = '0'*64
        if damage == 'source_window': effects[0]['source_end_seconds'] += .01
        if damage == 'source_motion': effects[0]['original_source_position_knots'][1]['source_seconds'] += .01
        if damage == 'tail': effects[0]['output_end_frame'] += 1
        if damage == 'missing_return_hash': effects[0].pop('prepared_return_sha256')
        if damage == 'bad_return_hash': effects[0]['prepared_return_sha256'] = 'not-a-digest'
        if damage == 'unknown_field': effects[0]['ignored_extra_control'] = 1
        if damage == 'missing_policy': rendered.pop('effect_execution_policy')
        if damage == 'wrong_policy': rendered['effect_execution_policy'] = 'unexecuted-policy'
        if damage == 'missing_transitions': rendered.pop('transitions')
        if damage == 'changed_transition': rendered['transitions'][0]['frames'] -= 1
    module, calls = setup_job(monkeypatch, schema_acceptance_only=True, mutate_render=corrupt)
    result = module.create_mix(recordings, duration_seconds=1.5, output_root=tmp_path/'jobs')
    assert calls['validated_fixture'] == 1
    assert len(calls['render']) == 1, 'An early schema rejection must not count as control enforcement.'
    assert result['status'] == 'failed', 'The job accepted altered or missing executed control evidence.'
    assert result['failed_at_stage'] == 'rendering'
    assert not calls['output'].exists()
    assert json.loads(Path(result['manifest_path']).read_text(encoding='utf-8')) == result


def test_v2_cut_control_change_is_rejected_after_render(recordings, tmp_path, monkeypatch):
    def corrupt(rendered):
        rendered['transitions'][0]['cut_start_frame'] += 1
    module, calls = setup_job(monkeypatch, kind='cut', schema_acceptance_only=True, mutate_render=corrupt)
    result = module.create_mix(recordings, duration_seconds=1.5, output_root=tmp_path/'jobs')
    assert len(calls['render']) == 1
    assert result['status'] == 'failed'
    assert result['failed_at_stage'] == 'rendering'
    assert not calls['output'].exists()


@pytest.mark.parametrize('damage', ['empty_effect_field', 'cut_knots', 'cut_technique'])
def test_v1_cannot_silently_ignore_v2_plan_controls(recordings, tmp_path, monkeypatch, damage):
    def corrupt(plan):
        if damage == 'empty_effect_field': plan['effect_automation'] = []
        if damage == 'cut_knots': plan['transitions'][0].update(cut_start_frame=33075, cut_frames=8)
        if damage == 'cut_technique': plan['transitions'][0].update(technique='cut_exchange', cut_start_frame=33075, cut_frames=8)
    module, calls = setup_job(monkeypatch, schema=V1, kind='bass', mutate_plan=corrupt)
    result = module.create_mix(recordings, duration_seconds=1.5, output_root=tmp_path/'jobs')
    assert calls['validated_fixture'] == 1
    assert result['status'] == 'failed', 'V1 controls were silently ignored by a success-shaped renderer.'
    if calls['output'] is not None:
        assert not calls['output'].exists()
