"""Connected whole-set v3 handoff RED; no model or artistic acceptance.

Private source copies retain the actual core, ExecutionContext, automatic bridge,
planner, report fusion, output validator and dependency checks. See harness.py
for the precise numerical/process boundary substitutions and real byte proofs.
"""
from copy import deepcopy
import hashlib
import importlib.util
import inspect
import json
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('_product_handoff_fixture', HERE/'harness.py')
fixture = importlib.util.module_from_spec(spec); spec.loader.exec_module(fixture)
case = fixture.connected.case
parent = fixture.connected.parent


@pytest.fixture
def product(parent, tmp_path, monkeypatch):
    return fixture.ProductCase(parent, tmp_path, monkeypatch)


def complete(product, result):
    assert result['status'] == 'complete', result.get('error')
    assert fixture.read(result['manifest_path']) == result
    assert len(result['map_paths']) == 2
    plan = result['planning']['plan']
    assert len(plan['tracks']) == 2
    assert {row['source_path'] for row in plan['tracks']} == {str(p) for p in product.sources}
    assert len({row['track_id'] for row in plan['tracks']}) == 2
    assert result['render']['frames'] == round(2.5*44100)
    assert fixture.header(result['render']['path'])['frames'] == round(2.5*44100)


def require_v3_calls(product):
    assert len(product.calls) == 2, 'Both actual automatic maps must use the installed v3 path.'
    assert len(product.sections) == 2, 'Both existing section consumers must reuse their v3 stems.'


def test_current_context_free_default_remains_baseline_compatible(product):
    result = product.run(supervised=False)
    complete(product, result)
    assert not product.calls and not product.sections and not product.analyses
    assert 'automatic_analysis' not in result


def test_missing_v3_installation_keeps_explicit_unavailable_optional_evidence(product):
    (product.parent.case.runtime/'runtime-manifest.json').unlink()
    result = product.run()
    complete(product, result)
    assert not product.calls and not product.sections
    for path in result['map_paths']:
        report = fixture.read(path); states = fixture.branches(report)
        assert states['stems']['status'] == 'unavailable'
        assert states['sections']['status'] == 'dependency_unavailable'
        assert report['processing']['full_music_understanding'] is False
        assert 'sources' not in report['analysis']


def test_genuine_original_tiny_installed_selection_control(product):
    actual = product.parent.case.contract.installed_selection(
        product.parent.case.model, product.parent.case.runtime)
    assert actual == product.selected
    assert actual['local_assets']
    product.parent.case.contract.assert_frozen(actual)


def test_default_selected_supervisor_is_the_earned_context_aware_source():
    # The connected fixture substitutes its numerical/process boundary. Inspect
    # the real unpatched callable separately so that cannot hide an old default
    # loader whose actual signature cannot receive the earned context.
    adapter = fixture.load('djai._product_unpatched_adapter', HERE/'spleeter_product.py')
    operation = adapter._run_isolated_worker
    assert '_verifier' in inspect.signature(operation).parameters
    source = Path(inspect.getsourcefile(operation)).read_bytes()
    assert hashlib.sha256(source).hexdigest() == '8df2fc25c157747727fba1f34d357a625cf333cbb8a1c54f2f469e5589b9b695'


def test_supervised_real_orchestrator_selects_exact_v3_and_reuses_stems_for_sections(product):
    result = product.run()
    complete(product, result); require_v3_calls(product)
    for call, section, path in zip(product.calls, product.sections, result['map_paths']):
        assert call['selection'] == product.selected
        report = fixture.read(path); branches = fixture.branches(report)
        assert branches['stems']['status'] == branches['sections']['status'] == 'complete'
        source = report['analysis']['sources']
        assert source == call['result'] == section['separation']
        assert section['parameters']['separation_path'] == source['result_path']
        assert source['canonical_frames'] == 88200
        assert all(row['frames'] == 88200 for row in source['stems'])
        assert source['outside_model_band'] == 'unknown'
        assert source['isolated_execution']['separation_accuracy_verified'] is False
        assert report['analysis']['semantic_structure']['separation_model'] == source['model']
        assert report['processing']['full_music_understanding'] is False
        assert report['analysis']['lyric_recurrence']['status'] == 'unavailable'
    assert len(product.parent.commands) == 2
    assert all('-I' in cmd and '-B' in cmd for cmd in product.parent.commands)
    assert product.parent.unrelated.kill_calls == 0


def test_one_original_parent_context_is_handed_to_both_workers_and_keeps_full_byte_proofs(product):
    with fixture.connected.Trace() as observed:
        result = product.run()
    complete(product, result); require_v3_calls(product)
    original = product.calls[0]['context']
    assert original is not None and product.calls[1]['context'] is original
    # Genuine binder rejects arbitrary callbacks or unbound look-alike objects.
    product.parent.case.entry._BACKEND.bind_verifier(original, product.selected)(product.selected)
    assert len(observed.constructors) == 3, 'One whole-job parent plus independent child baselines.'
    assert original in observed.constructors
    wanted = {row['path']:row['bytes'] for row in product.selected['local_assets']}
    parent_reads = [row for row in observed.repeats if row['object'] is original]
    assert parent_reads
    for read in parent_reads:
        assert wanted.keys() <= read['files']
        assert all(read['bytes'][path] == size for path, size in wanted.items())


def test_whole_job_retains_full_isolated_derivative_request_status_and_selected_closure(product):
    result = product.run()
    complete(product, result); require_v3_calls(product)
    for call, row in zip(product.calls, result['automatic_analysis']):
        sep = call['result']; dependencies = {item['path']:item for item in row['closure']['dependencies']}
        paths = {str(Path(sep['result_path']).with_name(name)) for name in ('job.json','job-status.json')}
        paths |= {sep['result_path'], sep['canonical_path'], *(stem['path'] for stem in sep['stems'])}
        paths |= {item['path'] for item in product.selected['local_assets']}
        assert paths <= dependencies.keys(), 'Generic branch JSON/model-only closure is insufficient.'
        for path in paths:
            actual = fixture.identity(path)
            assert all(actual[key] == dependencies[path][key] for key in ('bytes','sha256'))


def test_elapsed_first_track_and_later_baseline_do_not_restart_the_whole_budget(product):
    def delay(path):
        if Path(path) == product.sources[1]: product.parent.clock += 300.
    product.on_baseline = delay
    result = product.run()
    complete(product, result); require_v3_calls(product)
    assert [row['remaining_tracks'] for row in product.analyses] == [1, 0]
    assert product.analyses[0]['budget'] is product.analyses[1]['budget']
    assert product.analyses[0]['budget'].deadline == 700.
    assert 0 < product.calls[1]['timeout'] < product.calls[0]['timeout'] < 600.
    assert all(row['memory'] == 3072 for row in product.calls)


def test_adapter_preflight_consumes_original_deadline_before_any_worker(product, monkeypatch):
    original = product.adapter.make_adapters
    def delayed():
        value = original(); product.parent.clock = 700.; product.hook = True
        return value
    monkeypatch.setattr(product.adapter, 'make_adapters', delayed)
    result = product.run()
    assert product.hook, 'The genuine whole-job adapter factory must be reached.'
    assert result['status'] == 'failed'
    assert not product.calls and not product.renders


def test_present_but_changed_v3_receipt_fails_before_optional_execution(product):
    path = product.parent.case.runtime/'runtime-manifest.json'
    path.write_bytes(path.read_bytes()+b' ')
    result = product.run()
    assert result['status'] == 'failed', 'Existing changed installation must not become mere absence.'
    assert not product.calls and not product.renders


@pytest.mark.parametrize('phase,role', [
    ('later-track','stem'), ('later-track','request'), ('later-track','source'),
    ('render','canonical'), ('render','runtime'), ('render','external'),
    ('render','model'), ('render','runtime-tree'),
    ('terminal','stem'), ('terminal','status'), ('terminal','result'), ('terminal','helper')])
def test_earlier_isolated_authority_cannot_change_during_later_product_stages(product, phase, role):
    def damage(*unused):
        if product.calls and 'result' in product.calls[0] and not product.hook:
            product.damage(role)
    if phase == 'later-track':
        product.on_baseline = lambda path: damage() if Path(path) == product.sources[1] else None
    elif phase == 'render': product.on_render = damage
    else: product.on_complete = damage
    result = product.run()
    assert product.hook, 'The actual completed v3 result and intended late observer must both be reached.'
    assert result['status'] == 'failed'
    assert fixture.read(result['manifest_path']) == result
    assert not list(Path(result['output_directory']).rglob('mix.wav'))
    if phase != 'later-track':
        assert product.renders and result['output_cleanup']['status'] == 'removed'


def test_unverified_second_chorus_instruction_remains_unsupported(product):
    result = product.run(instructions='switch after the second chorus')
    assert result['status'] == 'unsupported'
    assert 'chorus' in result['planning']['reason'].lower()
    assert not product.renders
