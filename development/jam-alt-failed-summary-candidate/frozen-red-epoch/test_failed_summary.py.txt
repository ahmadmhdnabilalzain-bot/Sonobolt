"""Actual runner exception journal and launcher return-boundary acceptance.

Reuse earned forty-second synthetic sources and controlled numerical adapters.
No authentic audio, lyric metadata, voice network, cloud job or model is read.
"""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import uuid

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def load(path, label):
    spec = importlib.util.spec_from_file_location(label + uuid.uuid4().hex, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def connected(tmp_path, monkeypatch, *, fail_analysis=False):
    harness = load(ROOT / 'development/jam-alt-publisher-reference-candidate/harness.py', '_failed_summary_fixture_')
    monkeypatch.setattr(harness, 'HERE', HERE)
    driver, protocol, context, adapters, reader, state = harness.connected(tmp_path, monkeypatch)
    driver.ROOT = ROOT
    launcher = load(HERE / 'launcher_candidate.py', '_failed_summary_launcher_')
    reached = []
    if fail_analysis:
        from djai.automatic_analysis import FatalAnalysisError
        def failure(*args, **kwargs):
            # Deliberate model boundary only; real request and original runner
            # exception/persistence path have already been reached.
            assert (tmp_path / 'diagnostic/request.json').is_file()
            reached.append(str(args[0]))
            raise FatalAnalysisError('Invalid voice activity canonical timeline.')
        monkeypatch.setattr(driver, 'analyze_automatic', failure)
    result = driver.run_pair(protocol, tmp_path / 'diagnostic', execution_context=context,
                             adapters=adapters, reference_reader=reader)
    return driver, launcher, context, result, state, reached


def intended_summary(launcher, result):
    original = json.loads(launcher._canonical(result))
    return json.dumps(original, ensure_ascii=False, allow_nan=False, indent=2).replace('\n', os.linesep).encode('utf-8')


def assert_primary(result, state, reached):
    assert len(reached) == 1 and not state['render'] and not state['reference_open']
    assert result['status'] == 'failed' and result['evaluated_transitions'] == 0
    assert result['scores'] == result['prediction_references'] == {}
    assert result['error'] == {'type': 'FatalAnalysisError', 'message': 'Invalid voice activity canonical timeline.'}
    assert 'persistence_error' not in result


def test_actual_exception_journal_uses_same_intended_canonical_bytes_as_complete(tmp_path, monkeypatch):
    driver, launcher, context, result, state, reached = connected(tmp_path, monkeypatch, fail_analysis=True)
    assert_primary(result, state, reached)
    path = Path(result['summary_path'])
    assert json.loads(path.read_bytes()) == result
    assert path.read_bytes() == intended_summary(launcher, result), 'The real exception path must retain the same intended serialization contract.'


def test_actual_failed_runner_is_accepted_at_launcher_boundary_without_masking_primary(tmp_path, monkeypatch):
    driver, launcher, context, result, state, reached = connected(tmp_path, monkeypatch, fail_analysis=True)
    assert_primary(result, state, reached)
    produced = launcher._capture_produced(result, tmp_path / 'diagnostic', context)
    launcher._proof_produced(produced, result, context)
    assert produced['summary_row']['sha256'] == hashlib.sha256(intended_summary(launcher, result)).hexdigest()
    assert json.loads(produced['result_buffer'])['error'] == result['error']


def test_complete_original_two_render_publication_still_matches_launcher_contract(tmp_path, monkeypatch):
    driver, launcher, context, result, state, reached = connected(tmp_path, monkeypatch)
    assert result['status'] == 'complete_technical_diagnostic', result.get('error')
    assert len(state['analysis']) == len(state['render']) == 2 and state['reference_open'] == 1
    assert not reached and result['evaluated_transitions'] == 1
    produced = launcher._capture_produced(result, tmp_path / 'diagnostic', context)
    launcher._proof_produced(produced, result, context)
    assert Path(result['summary_path']).read_bytes() == intended_summary(launcher, result)


def test_complete_original_output_mutation_remains_rejected_after_capture(tmp_path, monkeypatch):
    driver, launcher, context, result, state, reached = connected(tmp_path, monkeypatch)
    assert result['status'] == 'complete_technical_diagnostic', result.get('error')
    assert len(state['render']) == 2
    produced = launcher._capture_produced(result, tmp_path / 'diagnostic', context)
    launcher._proof_produced(produced, result, context)
    path = Path(state['render'][0]['value']['path'])
    with path.open('ab') as stream:
        stream.write(b'\nchanged after original complete proof')
    with pytest.raises(ValueError):
        launcher._proof_produced(produced, result, context)


def test_failed_writer_error_preserves_primary_and_records_persistence_failure(tmp_path, monkeypatch):
    harness = load(ROOT / 'development/jam-alt-publisher-reference-candidate/harness.py', '_failed_writer_fixture_')
    monkeypatch.setattr(harness, 'HERE', HERE)
    driver, protocol, context, adapters, reader, state = harness.connected(tmp_path, monkeypatch)
    driver.ROOT = ROOT
    from djai.automatic_analysis import FatalAnalysisError
    def failure(*args, **kwargs):
        assert (tmp_path / 'diagnostic/request.json').is_file()
        raise FatalAnalysisError('Invalid voice activity canonical timeline.')
    monkeypatch.setattr(driver, 'analyze_automatic', failure)
    original = driver.atomic_json
    def writer(path, value):
        if Path(path).name == 'summary.json':
            raise OSError('controlled failed-journal writer error')
        return original(path, value)
    monkeypatch.setattr(driver, 'atomic_json', writer)
    result = driver.run_pair(protocol, tmp_path / 'diagnostic', execution_context=context,
                             adapters=adapters, reference_reader=reader)
    assert result['status'] == 'failed' and result['scores'] == {} and result['evaluated_transitions'] == 0
    assert result['error'] == {'type': 'FatalAnalysisError', 'message': 'Invalid voice activity canonical timeline.'}
    assert result['persistence_error'] == {'type': 'OSError', 'message': 'controlled failed-journal writer error'}
    assert not Path(result['summary_path']).exists() and not state['render']
