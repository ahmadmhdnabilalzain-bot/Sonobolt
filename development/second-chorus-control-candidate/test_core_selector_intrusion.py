"""Three connected TEST-ONLY selector perturbations after the actual selector.

The unchanged fixed19 fixture provides genuine basic analysis, explicit pulse
substitution, owned functional labels and private candidate identity. This file
does not replace planning, selection, rendering, performance or control audits.
The unsafe-return case necessarily also changes overlap geometry: the genuine
scratch grammar requires its entire return to remain inside that overlap. It
does not claim to isolate a return-only protection branch.
"""
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FIXTURE_PIN = (25641, '7fc9a1520f5a720c9aea339682e90d05d23022ac404bf133ceec1b698bd9d642')
SOURCE_GREEN_PIN = (26478, 'e7b2e1a55445872a85c3f5b4f291ed28f7884f23be2b95c297c1102947b9c0d7')


def identity(path):
    raw = path.read_bytes()
    return len(raw), hashlib.sha256(raw).hexdigest()


_fixture_path = HERE/'test_second_chorus_control.py'
assert identity(_fixture_path) == FIXTURE_PIN
_spec = importlib.util.spec_from_file_location('_second_chorus_core_original_fixture', _fixture_path)
f = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = f
_spec.loader.exec_module(f)

# Re-export only genuine fixture functions, not the original19 test functions.
source_epoch = f.source_epoch
basic_sources = f.basic_sources
modules = f.modules


@pytest.fixture(scope='module', autouse=True)
def unchanged_fixed19_source_epoch():
    path = HERE/'SOURCE-GREEN-FREEZE.json'
    assert identity(path) == SOURCE_GREEN_PIN
    original = path.read_bytes()
    frozen = json.loads(original)
    assert len(frozen['files']) == 36 and len(frozen['external_files']) == 134
    def verify():
        assert path.read_bytes() == original
        for base, rows in ((HERE, frozen['files']), (ROOT, frozen['external_files'])):
            for name, row in rows.items():
                assert identity(base/name) == (row['bytes'], row['sha256']), name
    verify()
    yield
    verify()


@pytest.mark.parametrize('mode', ['unsafe_source', 'unsafe_return', 'safe'])
def test_real_core_selector_effect_is_audited_before_completion(
        tmp_path, basic_sources, modules, monkeypatch, mode):
    from djai.cache import file_hash
    from djai.performance_contract import verify_performance_execution
    from djai.scheduled_render import _validate_plan, render_scheduled_plan
    from djai.technique_selection import select_techniques

    value = f.case(tmp_path, basic_sources, modules)
    analyzed = f.job_analysis_boundary(tmp_path, monkeypatch, modules)
    assert modules.mix_job.select_techniques is select_techniques
    assert modules.mix_job.render_scheduled_plan is render_scheduled_plan
    original_audit = modules.control_execution.verify_control_execution
    selections, completed_renders, audit_calls, failures, notifications = [], [], [], [], []

    def selected_then_perturbed(planning, reports):
        # Invoke the actual selector exactly once before the test-only mutation.
        actual = select_techniques(planning, reports)
        assert actual['status'] == 'planned'
        assert actual['plan_sha256'] == f.digest(actual['plan'])
        assert 'technique_selection' in actual['plan']['planning_evidence']
        assert actual['plan']['request_sha256'] == value.request['request_sha256']
        assert actual['plan']['control_protection']['qualification']['status'] == 'eligible_control_fixture'
        selected_before = deepcopy(actual)
        changed = deepcopy(actual)
        plan = changed['plan']
        outgoing, incoming = plan['tracks']
        edge = plan['transitions'][0]
        assert all(t['tempo_multiplier'] == 1 and t['source_start_seconds'] == 0 for t in plan['tracks'])
        assert edge['start_frame'] >= 12*f.RATE
        assert plan['target_frames'] == 30*f.RATE
        assert not plan.get('effect_automation')

        if mode == 'unsafe_return':
            # Valid media geometry, deliberately unsafe protected geometry.
            # Safe read at1s is returned inside chorus2 at10-12s. Because
            # scratch must finish within its overlap, this also moves overlap.
            outgoing['frames'] = 12*f.RATE
            incoming.update(start_frame=10*f.RATE, frames=20*f.RATE)
            edge.update(start_frame=10*f.RATE, frames=2*f.RATE)
        length = 1024
        cue = round((10.5 if mode == 'unsafe_source' else 1.)*f.RATE)
        plan['plan_schema_version'] = 'scheduled-performance-plan-v2'
        plan['effect_automation'] = [{
            'kind': 'scratch', 'transition_index': 0, 'track_id': outgoing['track_id'],
            'source_sha256': outgoing['source_sha256'], 'prepared_start_frame': cue,
            'source_frames': length, 'start_frame': edge['start_frame'], 'wet_gain': .25,
            'output_end_frame': edge['start_frame']+length, 'frames': length, 'half_width': 32,
            'position_knots': [{'frame': 0, 'value': length-1}, {'frame': length-1, 'value': 0}],
            'gain_knots': [{'frame': 0, 'value': 1}, {'frame': length-1, 'value': 1}],
            'dry_gain_knots': [{'frame': 0, 'value': .5}, {'frame': length-1, 'value': .5}]
        }]
        changed['plan_sha256'] = f.digest(plan)
        assert actual == selected_before  # Actual selector result is retained.
        assert changed['plan_sha256'] != actual['plan_sha256']
        # Genuine normalization proves this is not an early effect-grammar case.
        target, tracks, transitions, fades, effects = _validate_plan(plan)
        assert target == 30*f.RATE and len(effects) == 1
        effect = effects[0]
        assert effect['source_start_seconds'] == cue/f.RATE
        assert effect['source_end_seconds'] == (cue+length)/f.RATE
        if mode == 'unsafe_source':
            assert 10 < effect['source_start_seconds'] < effect['source_end_seconds'] < 12
            assert effect['start_frame'] >= 12*f.RATE
        elif mode == 'unsafe_return':
            assert effect['source_end_seconds'] < 3
            assert 10*f.RATE <= effect['start_frame'] < effect['output_end_frame'] <= 12*f.RATE
        else:
            assert effect['source_end_seconds'] < 3 and effect['start_frame'] >= 12*f.RATE
        selections.append({'original': selected_before, 'perturbed': deepcopy(changed)})
        return changed

    def actual_render_observed(plan, destination):
        assert len(selections) == 1 and not completed_renders
        assert f.digest(plan) == selections[0]['perturbed']['plan_sha256']
        rendered = render_scheduled_plan(plan, destination)
        verify_performance_execution(plan, rendered)
        assert rendered['status'] == 'complete' and rendered['frames'] == 30*f.RATE
        assert rendered['plan_sha256'] == f.digest(plan)
        assert rendered['completed_preparations'] == 2
        output = Path(rendered['path'])
        assert output.is_file() and file_hash(output) == rendered['output_sha256']
        assert len(rendered['effect_automation']) == 1
        assert len(rendered['effect_automation'][0]['prepared_return_sha256']) == 64
        status = json.loads((Path(rendered['output_directory'])/'status.json').read_bytes())
        assert status['status'] == 'complete' and status['output_sha256'] == rendered['output_sha256']
        completed_renders.append(deepcopy(rendered))
        return rendered

    def actual_audit_observed(plan, rendered, authority):
        assert authority is value.authority and len(completed_renders) == 1
        assert Path(rendered['path']).is_file()
        audit_calls.append(f.digest(plan))
        try:
            return original_audit(plan, rendered, authority)
        except ValueError as error:
            failures.append(str(error))
            raise

    def progress(state):
        notifications.append((state['status'], state['stage']))

    monkeypatch.setattr(modules.mix_job, 'select_techniques', selected_then_perturbed)
    monkeypatch.setattr(modules.mix_job, 'render_scheduled_plan', actual_render_observed)
    monkeypatch.setattr(modules.control_execution, 'verify_control_execution', actual_audit_observed)
    result = modules.mix_job.create_mix([r['path'] for r in value.source_rows],
        duration_seconds=30, instructions=f.CLAUSE, output_root=tmp_path/'job',
        progress=progress, control_reference=value.authority)

    assert analyzed == [r['sha256'] for r in value.source_rows]
    assert len(selections) == 1 and len(completed_renders) == 1
    rendered = completed_renders[0]
    assert result['render'] == rendered
    assert json.loads(Path(result['manifest_path']).read_bytes()) == result
    assert json.loads(Path(result['planning_path']).read_bytes()) == selections[0]['perturbed']
    request = json.loads(Path(result['request_path']).read_bytes())
    assert request['request_sha256'] == value.request['request_sha256']
    assert request['instructions']['text'] == f.CLAUSE
    saved_reports = [json.loads(Path(path).read_bytes()) for path in result['map_paths']]
    resolved = value.authority.resolve(request, saved_reports)
    assert resolved['report_sha256'] == [f.digest(report) for report in saved_reports]
    assert [file_hash(Path(r['path'])) for r in value.source_rows] == [r['sha256'] for r in value.source_rows]
    value.authority.verify()
    if mode == 'safe':
        assert result['status'] == 'complete' and not failures and len(audit_calls) == 2
        assert notifications.count(('complete', 'complete')) == 1
        assert Path(rendered['path']).is_file() and file_hash(Path(rendered['path'])) == rendered['output_sha256']
        assert 'output_cleanup' not in result
    else:
        assert result['status'] == 'failed' and result['failed_at_stage'] == 'rendering'
        assert result['error']['type'] == 'ValueError' and len(failures) == len(audit_calls) == 1
        assert result['error']['message'] == failures[0]
        expected = 'Prepared effect source read' if mode == 'unsafe_source' else 'Transition overlap'
        assert expected in failures[0] and 'chorus' in failures[0].lower()
        assert result['output_cleanup'] == {'status': 'removed'}
        assert not Path(rendered['path']).exists()
        assert not any(status == 'complete' for status, stage in notifications)
        assert notifications[-1] == ('failed', 'failed')
