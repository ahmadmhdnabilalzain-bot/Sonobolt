"""Reached terminal-clock corruption of an external retained context leaf.

Original earned runner, genuine two analysis/render/prediction/score publication;
numerical boundaries remain those explicitly controlled in the original harness.
A synthetic opaque model/support dependency uses the real closure schema and
real verifier. No model, original JAM audio, publisher annotation, or OS process
boundary is exercised. Neither context verifier nor original file digest is
replaced by a permissive stub: the digest observer delegates every original read.
"""
import hashlib
import importlib.util
import json
from pathlib import Path
import uuid

import pytest

HERE = Path(__file__).resolve().parent


def _load(path, label):
    spec = importlib.util.spec_from_file_location(label + uuid.uuid4().hex, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _external_case(tmp_path, monkeypatch, *, mutate):
    from djai import automatic_analysis
    original = _load(HERE / 'test_terminal_publication.py', '_original_terminal_harness_')
    launcher, protocol, context, state, observed = original._connected(tmp_path, monkeypatch)
    external = tmp_path / 'installed-support' / 'model-support.bin'
    external.parent.mkdir()
    external.write_bytes(b'opaque-original-support-bytes-not-an-actual-model')
    identity = {'path': str(external.resolve()), 'bytes': external.stat().st_size,
                'sha256': hashlib.sha256(external.read_bytes()).hexdigest(),
                'role': 'model_asset_sound'}
    closure = {'policy_version': automatic_analysis.POLICY,
        'source_sha256': protocol['source_rows'][0]['sha256'],
        'full_music_understanding': False, 'dependencies': [identity]}
    # Explicit synthetic producer boundary only. The original schema validator
    # and genuine ExecutionContext method accept and hash this retained closure.
    automatic_analysis.verify_dependency_closure(closure)
    context._closures.append(closure)
    assert not external.is_relative_to(tmp_path / 'diagnostic')
    actual_digest = automatic_analysis.file_digest
    caller_clock = context.clock
    late = {'verified_reads': 0, 'clock_after_verified_read': 0, 'mutations': []}

    def observe_digest(path):
        value = actual_digest(path)
        if Path(path) == external and observed['finished']:
            if not late['mutations']:
                assert value == identity['sha256'], 'Original verifier must reach unchanged external bytes.'
            late['verified_reads'] += 1
        return value

    def final_clock():
        # Only the final clock INSIDE the genuine context file-verifier can
        # trigger this corruption: no external read occurs in the late guard,
        # and produced/admission snapshots have already been retained.
        if observed['finished'] and late['verified_reads'] and not late['clock_after_verified_read']:
            late['clock_after_verified_read'] += 1
            assert len(state['analysis']) == len(state['render']) == 2
            assert closure in context._closures
            if mutate:
                before = hashlib.sha256(external.read_bytes()).hexdigest()
                with external.open('ab') as stream:
                    stream.write(b'\n')
                after = hashlib.sha256(external.read_bytes()).hexdigest()
                assert before == identity['sha256'] and after != before
                late['mutations'].append({'path': str(external), 'before': before, 'after': after})
        return caller_clock()

    monkeypatch.setattr(automatic_analysis, 'file_digest', observe_digest)
    context.clock = final_clock
    return launcher, context, state, observed, external, late


def test_external_retained_leaf_changed_by_last_dependency_clock_retracts_complete_summary(tmp_path, monkeypatch):
    from djai.jobs import WorkerFatalError
    launcher, context, state, observed, external, late = _external_case(tmp_path, monkeypatch, mutate=True)
    try:
        result = launcher.launch(tmp_path, tmp_path / 'diagnostic', execution_context=context)
    except (WorkerFatalError, ValueError):
        result = {'status': 'failed', 'evaluated_transitions': 0, 'scores': {}}
    assert observed['finished'] and len(state['analysis']) == len(state['render']) == 2
    assert late['verified_reads'] >= 1 and late['clock_after_verified_read'] == 1
    assert len(late['mutations']) == 1 and late['mutations'][0]['path'] == str(external)
    assert result['status'] != 'complete_technical_diagnostic'
    assert result['evaluated_transitions'] == 0 and result['scores'] == {}
    saved = json.loads(Path(observed['saved_result']['summary_path']).read_bytes())
    assert saved['status'] != 'complete_technical_diagnostic'
    assert saved['evaluated_transitions'] == 0 and saved['scores'] == {}


def test_unchanged_external_retained_leaf_keeps_genuine_complete_summary(tmp_path, monkeypatch):
    launcher, context, state, observed, external, late = _external_case(tmp_path, monkeypatch, mutate=False)
    result = launcher.launch(tmp_path, tmp_path / 'diagnostic', execution_context=context)
    assert observed['finished'] and len(state['analysis']) == len(state['render']) == 2
    assert late['verified_reads'] >= 1 and late['clock_after_verified_read'] == 1
    assert late['mutations'] == [] and external.read_bytes() == b'opaque-original-support-bytes-not-an-actual-model'
    assert result['status'] == 'complete_technical_diagnostic' and result['evaluated_transitions'] == 1
    assert set(result['scores']) == {'baseline', 'candidate'}
    assert json.loads(Path(observed['saved_result']['summary_path']).read_bytes()) == result
