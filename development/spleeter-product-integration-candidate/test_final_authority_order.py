"""Late selected observations must precede every final core authority proof.

Real copied create_mix/context, genuine orchestration and selected full-byte
verifier run. Only the existing fixture's documented model/process/render
boundaries are controlled. The new observer invokes the original bound verifier
before damaging the core-owned output or terminal authority.
"""
import importlib.util
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('_product_final_order_fixture', HERE/'harness.py')
fixture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)
case = fixture.connected.case
parent = fixture.connected.parent


@pytest.fixture
def product(parent, tmp_path, monkeypatch):
    return fixture.ProductCase(parent, tmp_path, monkeypatch)


def final_observation(product, monkeypatch, role):
    state = {'completed': None, 'armed': False, 'hook': False, 'selected_proof': False}
    original_factory = product.adapter.make_adapters
    original_performance = product.job.verify_performance_execution

    def completed(record):
        assert record['status'] == record['stage'] == 'complete'
        state['completed'] = record
    product.on_complete = completed

    def performance(plan, rendered):
        # Preserve actual v1/v2 performance validation. Arm only the final
        # core call AFTER complete progress and its stage-owned context audit.
        original_performance(plan, rendered)
        if state['completed'] is not None:
            assert state['completed']['render'] == rendered
            state['armed'] = True
    monkeypatch.setattr(product.job, 'verify_performance_execution', performance)

    def factory():
        adapter = original_factory()
        original_discover = adapter.discover
        installed = False
        def discover(branch):
            nonlocal installed
            value = original_discover(branch)
            if branch.name == 'stems' and adapter._verify_selected is not None and not installed:
                original_bound = adapter._verify_selected
                def selected(selection):
                    if not state['armed'] or state['hook']:
                        original_bound(selection)
                        return
                    # Only the reached final selected audit is observed. Do not
                    # profile either numerical/process-facade child pipeline.
                    with fixture.connected.Trace() as observed:
                        original_bound(selection)
                    if state['armed'] and not state['hook']:
                        assert len(product.calls) == len(product.sections) == 2
                        assert len(product.renders) == 1
                        assert all('result' in row for row in product.calls)
                        assert state['completed']['status'] == 'complete'
                        wanted = {row['path']: row['bytes'] for row in product.selected['local_assets']}
                        proof = observed.repeats[-1]
                        assert proof['object'] is adapter._verifier
                        assert wanted.keys() <= proof['files']
                        assert all(proof['bytes'][path] == size for path, size in wanted.items())
                        state['selected_proof'] = True
                        state['hook'] = True
                        state['armed'] = False
                        if role is not None:
                            record = state['completed']
                            names = {'output': record['render']['path'],
                                     'planning': record['planning_path'],
                                     'request': record['request_path'],
                                     'terminal': record['manifest_path']}
                            target = Path(names[role])
                            original = target.read_bytes()
                            assert original
                            # Whitespace keeps each JSON semantically valid;
                            # the original byte authority must still reject it.
                            if role == 'output':
                                target.write_bytes(original[:-1] + bytes([original[-1] ^ 1]))
                            else:
                                target.write_bytes(original + b' ')
                            assert target.read_bytes() != original
                adapter._verify_selected = selected
                installed = True
            return value
        adapter.discover = discover
        return adapter
    monkeypatch.setattr(product.adapter, 'make_adapters', factory)
    result = product.run()
    assert state['hook'] and state['selected_proof'], 'Final core phase and original full selected proof must be reached.'
    return result, state


@pytest.mark.parametrize('role', ['output', 'planning', 'request', 'terminal'])
def test_final_selected_observer_cannot_stale_core_publication(product, monkeypatch, role):
    result, state = final_observation(product, monkeypatch, role)
    assert result['status'] == 'failed', 'A changed core authority after final selected proof cannot return complete.'
    assert fixture.read(result['manifest_path']) == result
    assert result['output_cleanup']['status'] == 'removed'
    assert not list(Path(result['output_directory']).rglob('mix.wav'))
    for path in product.sources:
        assert fixture.identity(path) == product.original_sources[str(path)]


def test_final_selected_observer_unchanged_control_keeps_complete_publication(product, monkeypatch):
    result, state = final_observation(product, monkeypatch, None)
    assert result['status'] == 'complete', result.get('error')
    assert fixture.read(result['manifest_path']) == result
    assert Path(result['render']['path']).is_file()
    assert fixture.identity(result['render']['path'])['sha256'] == result['render']['output_sha256']
    assert fixture.header(result['render']['path'])['frames'] == 110250
