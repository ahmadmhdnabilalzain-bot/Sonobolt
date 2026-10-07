"""Final sealed-tree membership regression; existing14 cases stay untouched.

Uses the original genuine orchestration/bridge fixture, with its explicitly
synthetic model-supervisor and preflight boundaries. No inference is simulated
as real audio accuracy. Only a late diagnostic-writer callback adds a member.
"""
import importlib.util
import json
from pathlib import Path

import pytest

from djai import automatic_analysis as automatic
from djai import jobs


_spec = importlib.util.spec_from_file_location('_connected_tree_membership_cases',
    Path(__file__).with_name('test_evaluate_connected.py'))
connected = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(connected)
subject = connected.subject


@pytest.fixture
def harness(tmp_path, monkeypatch):
    # Invoke the existing declared fixture factory; its implementation and
    # all14 original test function bodies remain unchanged.
    return connected.harness.__wrapped__(tmp_path, monkeypatch)


@pytest.mark.parametrize('tree', ['runtime', 'model'])
def test_added_sealed_tree_member_after_summary_writer_cannot_publish_completion(harness, monkeypatch, tree):
    selection = json.loads(subject._contract._json(harness.authority['runtime_selection']))
    assets = selection['local_assets']
    original = subject.publish_summary
    callback_calls = []
    added = getattr(harness, tree)/'unexpected-final-member.dat'
    assert not added.exists()

    def changed(path, value, owned):
        result = original(path, value, owned)
        if value.get('status') == 'complete_technical_execution_only':
            added.write_bytes(b'Added after the final diagnostic publication callback.')
            callback_calls.append(str(added))
            # Isolate exact membership: every existing frozen byte authority
            # still agrees. No original model/runtime file is corrupted.
            for row in assets:
                subject._contract._file(row['path'], row)
        return result

    monkeypatch.setattr(subject, 'publish_summary', changed)
    with pytest.raises((jobs.WorkerFatalError, automatic.FatalAnalysisError)):
        connected.run(harness)
    assert callback_calls == [str(added)]
    assert added.is_file()
    for path in harness.diagnostic_root.glob('evaluation-*/results.json'):
        assert json.loads(path.read_text())['status'] != 'complete_technical_execution_only'


def test_late_unrelated_file_addition_keeps_valid_original_sealed_tree_completion(harness, monkeypatch):
    selection = json.loads(subject._contract._json(harness.authority['runtime_selection']))
    original = subject.publish_summary
    added = harness.root/'unrelated-final-observation.dat'
    callback_calls = []

    def changed(path, value, owned):
        result = original(path, value, owned)
        if value.get('status') == 'complete_technical_execution_only':
            added.write_bytes(b'Unrelated observation outside both selected physical trees.')
            callback_calls.append(str(added))
        return result

    monkeypatch.setattr(subject, 'publish_summary', changed)
    result = connected.run(harness)
    assert callback_calls == [str(added)] and added.is_file()
    assert result['status'] == 'complete_technical_execution_only'
    subject._contract.assert_frozen(selection)
    path, saved = connected.summary(harness)
    assert saved == result and path.is_file()
    automatic.verify_dependency_closure(saved['dependency_closure'])
