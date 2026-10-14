"""Current Jam-ALT connection software controls; numerical/provider seams controlled.

Seven original reached cases and two terminal case bodies are preserved. New
controls delegate canonical word verifiers. No authentic data/model/DSP quality
or separate controller-worker launch is represented by these in-process tests.
"""
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import stat

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
spec = importlib.util.spec_from_file_location('_jam_current_word_fixture', HERE / 'harness.py')
f = importlib.util.module_from_spec(spec); spec.loader.exec_module(f)


def physical(path):
    rows = []
    for parent in reversed(path.parents):
        s = parent.lstat()
        assert stat.S_ISDIR(s.st_mode) and not stat.S_ISLNK(s.st_mode)
        assert not getattr(s, 'st_file_attributes', 0) & 0x400
        rows.append((str(parent), s.st_dev, s.st_ino, s.st_mode))
    s = path.lstat()
    assert stat.S_ISREG(s.st_mode) and s.st_nlink == 1
    assert not getattr(s, 'st_file_attributes', 0) & 0x400
    return (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size,
            s.st_mtime_ns, s.st_ctime_ns, tuple(rows))


@pytest.fixture(scope='module', autouse=True)
def source_epoch():
    path = HERE / 'SOURCE-PINS.json'
    before = physical(path); raw = path.read_bytes()
    assert physical(path) == before
    origin = json.loads(raw)
    def membership():
        assert sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').glob('*.py')) == origin['production_source_members']
        assert sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py')) == origin['permanent_test_members']
        assert len(origin['production_source_members']) == 114
        assert len(origin['permanent_test_members']) == 125
    membership()
    retained = []
    for name, row in origin['files'].items():
        target = ROOT / name
        assert target.resolve() == target and row['path'] == name
        prior = physical(target); buffer = target.read_bytes()
        assert (len(buffer), hashlib.sha256(buffer).hexdigest()) == (row['bytes'], row['sha256'])
        assert physical(target) == prior
        retained.append((target, prior, buffer))
    required = {'development/jamalt-current-word-controls-candidate/harness.py',
        'development/jamalt-current-word-controls-candidate/test_connected_word.py',
        'development/jamalt-current-word-connection-candidate/driver_candidate.py'}
    assert required <= set(origin['files'])
    assert set(origin['production_source_members']+origin['permanent_test_members']) <= set(origin['files'])
    yield
    membership()
    for target, prior, buffer in retained:
        assert physical(target) == prior and target.read_bytes() == buffer
        assert physical(target) == prior
    assert physical(path) == before and path.read_bytes() == raw
    assert physical(path) == before


@pytest.fixture
def case(tmp_path, monkeypatch, source_epoch):
    return f.connected(tmp_path, monkeypatch)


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


def test_genuine_selected_cut_refreshes_observation_and_both_original_word_guards(case, tmp_path):
    module, _, _, _, _, state = case
    state['profile'] = 'cut'
    result = f.run(case, tmp_path)
    assert result['status'] == 'complete_technical_diagnostic', result.get('error')
    assert len(state['analysis']) == len(state['render']) == 2 and state['reference_open'] == 1
    original = json.loads((tmp_path/'diagnostic/original-word-decision.json').read_bytes())
    predictions = {label: json.loads(Path(row['path']).read_bytes())
                   for label, row in result['prediction_references'].items()}
    baseline = predictions['baseline']['plan']
    candidate = predictions['candidate']['plan']
    assert baseline['transitions'][0]['technique'] == 'bass_exchange'
    assert candidate['transitions'][0]['technique'] == 'cut_exchange'
    assert baseline['tracks'] == candidate['tracks']
    before = original['paired_overlaps']['transitions'][0]
    after = candidate['planning_evidence']['observed_word_boundaries']['paired_overlaps']['transitions'][0]
    assert before['technique'] == 'bass_exchange' and 'paired_duration_frames' in before
    assert after['status'] == 'unassessed_technique' and 'paired_duration_frames' not in after
    assert predictions['candidate']['plan_sha256'] == f.digest(candidate)
    # Initial per-render verification plus pregold, postreference and final
    # verification all delegate to the actual canonical functions.
    assert len(state['word_calls']) >= 8 and len(state['paired_calls']) >= 8
    expected_outputs = {value['rendered']['path'] for value in predictions.values()}
    for name in ('word_calls', 'paired_calls'):
        assert {row['rendered']['path'] for row in state[name]} == expected_outputs
        for row in state[name]:
            assert row['reports'] == [analysis['value'] for analysis in state['analysis']]
            assert row['plan']['planning_evidence']['observed_word_boundaries'] == module.observe_word_plan(
                row['request'], row['reports'], row['plan'])
    assert all(row['original_paired_decision'] == original['paired_overlaps']
               for row in state['paired_calls'])
    assert original['baseline_plan_sha256'] == predictions['baseline']['plan_sha256']
    assert original['input_sha256'] == f.digest({'request': state['paired_calls'][0]['request'],
                                                'reports': state['paired_calls'][0]['reports']})
    assert result['evidence_of_artistic_improvement'] is False


@pytest.mark.parametrize('damage,expected', [
    ('stale-hash', 'Selected complete plan identity changed'),
    ('forged-observation', 'Selector returned a forged observed-word record'),
], ids=['stale-hash', 'forged-observation'])
def test_selected_authority_corruption_reaches_genuine_cut_then_refuses(case, tmp_path, damage, expected):
    _, _, _, _, _, state = case
    state['profile'] = 'cut'
    reached = []
    def change(candidate):
        assert candidate['plan']['transitions'][0]['technique'] == 'cut_exchange'
        reached.append(damage)
        if damage == 'stale-hash':
            candidate['plan_sha256'] = '0'*64
        else:
            candidate['plan']['planning_evidence']['observed_word_boundaries'][
                'protection_status'] = 'caller_forged_record'
            candidate['plan_sha256'] = f.digest(candidate['plan'])
    state['after_select'] = change
    result = f.run(case, tmp_path)
    assert reached == [damage] and len(state['analysis']) == 2 and len(state['select']) == 1
    assert result['status'] == 'failed' and expected in result['error']['message']
    assert state['render'] == [] and state['reference_open'] == 0 and result['scores'] == {}


def test_forged_baseline_word_record_refuses_before_selector(case, tmp_path):
    _, _, _, _, _, state = case
    reached = []
    def change(planning):
        assert planning['status'] == 'planned'
        planning['plan']['planning_evidence']['observed_word_boundaries'][
            'protection_status'] = 'forged_before_selection'
        planning['plan_sha256'] = f.digest(planning['plan'])
        reached.append(True)
    state['after_plan'] = change
    result = f.run(case, tmp_path)
    assert reached == [True] and result['status'] == 'failed'
    assert 'Original complete word observation differs' in result['error']['message']
    assert state['select'] == state['render'] == [] and state['reference_open'] == 0


def test_real_word_verifier_rejects_hostile_fade_after_actual_render(case, tmp_path):
    module, _, _, _, _, state = case
    state['reported_words'] = [[(.02, .04)], [(.02, .04)]]
    reached = []
    def hostile(planning):
        assert planning['status'] == 'planned'
        request, reports = state['plan'][0]['args']
        plan = planning['plan']
        assert plan['tracks'][0]['source_start_seconds'] == 0.
        plan['master_fade_in_frames'] = f.RATE // 2
        # This malicious but internally consistent planner output preserves
        # genuine original reports and a genuine re-observation. The final
        # canonical verifier, not an artificial rejection, must stop it.
        plan['planning_evidence']['observed_word_boundaries'] = module.observe_word_plan(request, reports, plan)
        assert plan['planning_evidence']['observed_word_boundaries']['tracks'][0][
            'fade_regions'][0]['intersection_count'] > 0
        planning['plan_sha256'] = f.digest(plan)
        reached.append(True)
    state['after_plan'] = hostile
    result = f.run(case, tmp_path)
    assert reached == [True] and len(state['select']) == len(state['render']) == 1
    assert result['status'] == 'failed' and 'Master fade intersects' in result['error']['message']
    assert state['word_calls'] == []  # Only successful genuine verifier returns are logged.
    assert state['reference_open'] == 0 and result['scores'] == {}
    assert state['render'][0]['value']['status'] == 'complete'


def test_genuine_paired_verifier_rejects_increased_overlap_against_separate_original(case, tmp_path):
    # A separate six-second control exercises the paired verifier itself.
    # It is not a third render inside the fixed 60-second driver comparison.
    module, protocol, _, adapters, _, state = case
    paths = [Path(row['path']) for row in protocol['source_rows']]
    request = module.prepare_mix_request(paths, duration_seconds=6.)
    reports = [adapters.baseline(path, tmp_path/'unused') for path in paths]
    reports[0]['analysis']['lyrics'] = f.words_branch(protocol['source_rows'][0]['sha256'], [(4., 4.25)])
    reports[1]['analysis']['lyrics'] = f.words_branch(protocol['source_rows'][1]['sha256'], [(.32, .48)])
    original_plan = f.manual_plan(paths)
    original_plan['request_sha256'] = request['request_sha256']
    original_plan['tracks'][1]['source_start_seconds'] = 1.
    original_plan['planning_evidence'] = {'observed_word_boundaries':
        module.observe_word_plan(request, reports, original_plan)}
    original = deepcopy(original_plan['planning_evidence']['observed_word_boundaries']['paired_overlaps'])
    retained = f.digest(original)
    assert original['transitions'][0]['paired_duration_frames'] == {'numerator': 0, 'denominator': 1}
    baseline = module.render_scheduled_plan(original_plan, tmp_path/'pair-baseline')
    assert baseline['status'] == 'complete'
    module.verify_observed_word_execution(original_plan, baseline, request=request, reports=reports)
    module.verify_paired_word_execution(original_plan, baseline, request=request, reports=reports,
                                         original_paired_decision=deepcopy(original))
    changed = deepcopy(original_plan)
    changed['tracks'][1]['source_start_seconds'] = 0.
    changed['planning_evidence']['observed_word_boundaries'] = module.observe_word_plan(request, reports, changed)
    assert changed['planning_evidence']['observed_word_boundaries']['paired_overlaps'][
        'transitions'][0]['paired_duration_frames']['numerator'] > 0
    rendered = module.render_scheduled_plan(changed, tmp_path/'pair-increased')
    assert rendered['status'] == 'complete' and len(state['render']) == 2
    module.verify_performance_execution(changed, rendered)
    module.verify_observed_word_execution(changed, rendered, request=request, reports=reports)
    with pytest.raises(ValueError, match='Paired accepted-word overlap increased'):
        module.verify_paired_word_execution(changed, rendered, request=request, reports=reports,
                                             original_paired_decision=deepcopy(original))
    assert f.digest(original) == retained and state['reference_open'] == 0


def test_byte_identical_foreign_summary_survives_but_cannot_be_blessed(case, tmp_path):
    _, _, _, _, _, state = case
    reached = []
    foreign = {}
    def replace(path, value):
        import os
        raw = path.read_bytes(); before = path.stat()
        replacement = path.with_name('foreign-summary.json')
        with replacement.open('xb') as stream:
            stream.write(raw)
        new = replacement.stat()
        assert (new.st_dev, new.st_ino) != (before.st_dev, before.st_ino)
        os.replace(replacement, path)
        foreign.update(raw=raw, identity=(new.st_dev, new.st_ino))
        reached.append(value['status'])
    state['after_publication'] = replace
    result = f.run(case, tmp_path)
    assert reached == ['complete_technical_diagnostic'] and state['reference_open'] == 1
    assert result['status'] == 'failed' and result['scores'] == {} and result['evaluated_transitions'] == 0
    path = Path(result['summary_path']); current = path.stat()
    assert path.read_bytes() == foreign['raw']
    assert (current.st_dev, current.st_ino) == foreign['identity']
    assert 'Foreign replacement summary preserved' in result['persistence_error']['message']
    # Retained foreign bytes may say complete, but they are explicitly not an
    # accepted driver completion. The original inode is never rolled back.


def test_original_resource_floor_refuses_before_numerical_baseline_or_reference(case, tmp_path):
    _, _, context, _, _, state = case
    state['resources']['available_mib'] = 255.
    result = f.run(case, tmp_path)
    assert result['status'] == 'incomplete' and result['error']['type'] == 'BudgetExceeded'
    assert 'memory policy' in result['error']['message']
    assert state['baseline'] == state['analysis'] == state['plan'] == state['render'] == []
    assert state['reference_open'] == 0 and result['scores'] == {} and result['evaluated_transitions'] == 0
    assert context.deadline == 600. and context.memory_mib == 3072 and context.available_floor_mib == 256
