"""Real analysis/planner/selector/render lifecycle; only numeric work controlled."""
import importlib.util
import json
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('_jam_connected_fixture', HERE / 'harness.py')
f = importlib.util.module_from_spec(spec); spec.loader.exec_module(f)


@pytest.fixture
def case(tmp_path, monkeypatch):
    return f.connected(tmp_path, monkeypatch)


def test_real_fixture_reaches_planner_selector_control_and_two_render_publications(case, tmp_path):
    module, protocol, context, adapters, _, state = case
    request = module.prepare_mix_request([row['path'] for row in protocol['source_rows']], duration_seconds=60.)
    reports = []
    for index, row in enumerate(request['tracks']):
        report = module.analyze_automatic(row['source_path'], output_root=tmp_path / 'control-analysis',
            budget=context.analysis_budget(), remaining_tracks=1-index, adapters=adapters)
        context.retain_analysis(report, source_path=row['source_path'], owned_root=tmp_path)
        reports.append(report)
    baseline = module.plan_mix(request, reports)
    assert baseline['status'] == 'planned'
    candidate = module.select_techniques(baseline,
        {row['track_id']: report for row, report in zip(request['tracks'], reports)})
    for label, planned in [('baseline', baseline), ('candidate', candidate)]:
        plan = planned['plan']
        target, tracks, transitions, fades, effects = module._validate_plan(plan)
        result = module.render_scheduled_plan(plan, tmp_path / ('control-' + label))
        module.verify_performance_execution(plan, result)
        assert target == result['frames'] == 60 * f.RATE
        assert result['status'] == 'complete' and len(tracks) == 2
        assert f.identity(result['path'])['sha256'] == result['output_sha256']
    context.verify_dependencies()
    assert len(state['analysis']) == len(state['render']) == 2
    assert state['reference_open'] == 0


def test_one_shared_pair_is_frozen_after_genuine_execution_before_reference_open(case, tmp_path):
    _, protocol, context, _, _, state = case
    result = f.run(case, tmp_path)
    assert result['status'] == 'complete_technical_diagnostic'
    assert result['evaluated_transitions'] == 1
    assert state['reference_open'] == 1
    assert [row['args'][0] for row in state['analysis']] == [row['path'] for row in protocol['source_rows']]
    assert len(state['baseline']) == 2 and len(state['plan']) == len(state['select']) == 1
    budgets = [row['kwargs']['budget'] for row in state['analysis']]
    assert budgets[0] is budgets[1] is context.analysis_budget()
    assert budgets[0].deadline == 600. and budgets[0].memory_mib == 3072
    assert [row['kwargs']['remaining_tracks'] for row in state['analysis']] == [1, 0]
    assert len(state['render']) == 2
    assert [row['value']['frames'] for row in state['render']] == [60 * f.RATE, 60 * f.RATE]
    assert state['render'][0]['args'][0]['tracks'] == state['render'][1]['args'][0]['tracks']
    for label in ('baseline', 'candidate'):
        ref = result['prediction_references'][label]
        assert f.identity(ref['path']) == ref
        frozen = json.loads(Path(ref['path']).read_bytes())
        assert frozen['label'] == label and frozen['plan_sha256'] == f.digest(frozen['plan'])
        assert frozen['rendered']['output_sha256'] == f.identity(frozen['rendered']['path'])['sha256']
        assert result['scores'][label]['artistic_quality_established'] is False
    assert result['reference_scope']['development_reuse'] is True
    assert result['reference_scope']['pretraining_overlap'] == 'unknown'
    assert result['reference_scope']['population_acceptance'] is False
    assert json.loads(Path(result['summary_path']).read_bytes()) == result


def test_unavailable_optional_evidence_remains_unknown_in_both_saved_predictions(case, tmp_path):
    *_, state = case
    result = f.run(case, tmp_path)
    assert result['status'] == 'complete_technical_diagnostic'
    for row in state['analysis']:
        report = row['value']
        assert report['processing']['full_music_understanding'] is False
        assert all(branch['status'] != 'complete' for branch in report['processing']['automatic_branches'])
        assert report['analysis'].get('lyrics') is None
    candidate = json.loads(Path(result['prediction_references']['candidate']['path']).read_bytes())
    assert all(edge['technique'] == 'bass_exchange' for edge in candidate['normalized']['transitions'])
    assert candidate['normalized']['effect_automation'] == []
    assert result['evidence_of_artistic_improvement'] is False


def test_real_unsupported_clock_returns_zero_without_pair_substitution_or_reference_read(case, tmp_path):
    _, protocol, _, _, _, state = case
    state['unsupported'] = True
    result = f.run(case, tmp_path)
    assert result['status'] == 'unsupported' and result['evaluated_transitions'] == 0
    assert result['source_rows'] == protocol['source_rows']
    assert len(state['analysis']) == 2 and len(state['plan']) == 1
    assert state['select'] == state['render'] == [] and state['reference_open'] == 0
    assert result['scores'] == {}


def test_expired_original_deadline_never_gets_a_fresh_second_analysis_or_render_budget(case, tmp_path):
    _, _, context, _, _, state = case
    def expire(_): state['clock'].now = 600.
    state['after_analysis'] = expire
    result = f.run(case, tmp_path)
    assert result['status'] == 'incomplete' and result['evaluated_transitions'] == 0
    assert len(state['analysis']) == 1 and state['baseline']
    assert state['plan'] == state['select'] == state['render'] == []
    assert state['reference_open'] == 0 and context.deadline == 600.
    assert result['scores'] == {}


@pytest.mark.parametrize('damage', ['frozen-prediction', 'reference-buffer'])
def test_reference_callback_cannot_rebase_frozen_prediction_or_parsed_gold(case, tmp_path, damage):
    *_, state = case
    reached = []
    def change(reference):
        reached.append(damage)
        if damage == 'frozen-prediction':
            target = tmp_path / 'diagnostic' / 'predictions' / 'baseline.json'
            target.write_bytes(target.read_bytes() + b' ')
        else:
            reference['sources'][0]['lines'][0]['start_seconds'] += 1.
    state['after_reference'] = change
    result = f.run(case, tmp_path)
    assert reached == [damage] and state['reference_open'] == 1
    assert result['status'] == 'failed' and result['evaluated_transitions'] == 0
    assert result['scores'] == {}
    assert json.loads(Path(result['summary_path']).read_bytes())['status'] == 'failed'


def test_second_render_cannot_change_earlier_retained_automatic_map(case, tmp_path):
    *_, state = case
    reached = []
    def change(_):
        if len(state['render']) == 2:
            manifest = Path(state['analysis'][0]['value']['processing']['automatic_manifest_path'])
            target = manifest.parent / 'analysis.json'
            target.write_bytes(target.read_bytes() + b' ')
            reached.append('earlier-map')
    state['after_render'] = change
    result = f.run(case, tmp_path)
    assert reached == ['earlier-map'] and len(state['render']) == 2
    assert state['reference_open'] == 0
    assert result['status'] == 'failed' and result['evaluated_transitions'] == 0 and result['scores'] == {}


def test_terminal_writer_cannot_change_an_already_scored_first_render(case, tmp_path):
    *_, state = case
    reached = []
    def change(path, value):
        reached.append('terminal')
        target = Path(state['render'][0]['value']['path'])
        target.write_bytes(target.read_bytes() + b' ')
    state['after_publication'] = change
    result = f.run(case, tmp_path)
    assert reached == ['terminal'] and state['reference_open'] == 1
    assert result['status'] == 'failed' and result['evaluated_transitions'] == 0 and result['scores'] == {}
    assert json.loads(Path(result['summary_path']).read_bytes())['status'] == 'failed'


def test_terminal_deadline_failure_does_not_publish_completed_scores(case, tmp_path):
    *_, state = case
    reached = []
    def expire(path, value):
        reached.append('terminal'); state['clock'].now = 600.
    state['after_publication'] = expire
    result = f.run(case, tmp_path)
    assert reached == ['terminal'] and state['reference_open'] == 1
    assert result['status'] == 'incomplete' and result['evaluated_transitions'] == 0 and result['scores'] == {}
    assert json.loads(Path(result['summary_path']).read_bytes())['status'] == 'incomplete'
