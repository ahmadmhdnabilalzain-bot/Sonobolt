"""Real earned runner publication, controlled numerics; late launcher callbacks.

The admission and import facade isolate launcher post-return ordering. The
facade invokes genuine run_pair with existing explicit NumericalAdapters and
original render lifecycle fixtures. No original JAM media/gold/model is opened.
"""
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import uuid

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def _load(path, label):
    spec = importlib.util.spec_from_file_location(label + uuid.uuid4().hex, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _connected(tmp_path, monkeypatch, *, target=None, timing='supervisor', clock_cost=None):
    # Reuse the earned legacy derived-reference runner, not a synthetic result.
    origin = ROOT / 'development/jam-alt-transition-diagnostic-candidate'
    harness = _load(origin / 'harness.py', '_jam_terminal_real_harness_')
    private = tmp_path / 'private-earned-driver'
    private.mkdir()
    for name in ('driver_candidate.py', 'scorer_candidate.py', 'SOURCE-PINS.json', 'FIXED-PROTOCOL.json'):
        shutil.copyfile(origin / name, private / name)
    monkeypatch.setattr(harness, 'HERE', private)
    driver, protocol, context, adapters, reader, state = harness.connected(tmp_path, monkeypatch)
    driver.ROOT = ROOT
    launcher_copy = tmp_path / 'private-launcher.py'
    shutil.copyfile(HERE / 'launcher_candidate.py', launcher_copy)
    launcher = _load(launcher_copy, '_jam_terminal_launcher_')
    authorities = {}
    for row in protocol['source_rows']:
        identity, _ = launcher._verify(Path(row['path']), (row['bytes'], row['sha256']))
        authorities[row['path']] = identity
    ref = protocol['reference']
    identity, _ = launcher._verify(Path(ref['path']), (ref['bytes'], ref['sha256']))
    authorities[ref['path']] = identity
    admitted = {'protocol': deepcopy(protocol), 'authorities': authorities,
        # This is the legacy already-derived synthetic route, not raw gold.
        'raw_reference': {'hash_verified': False}}
    monkeypatch.setattr(launcher, 'admit_fixed_pair', lambda root: deepcopy(admitted))
    observed = {'finished': False, 'mutations': [], 'late_clocks': 0,
                'late_guards': 0, 'returned': None, 'saved_result': None}
    original_clock = context.clock

    def corrupt():
        if target is None or observed['mutations']: return
        result = observed['returned']
        path = {
            'render': lambda: Path(state['render'][0]['value']['path']),
            'prediction': lambda: Path(result['prediction_references']['baseline']['path']),
            'summary': lambda: Path(result['summary_path']),
            'automatic-map': lambda: Path(result['analysis_paths'][0]),
        }[target]()
        before = hashlib.sha256(path.read_bytes()).hexdigest()
        with path.open('ab') as stream: stream.write(b'\n')
        after = hashlib.sha256(path.read_bytes()).hexdigest()
        assert before != after
        observed['mutations'].append({'target': target, 'path': str(path),
            'before_sha256': before, 'after_sha256': after})

    def clock():
        if observed['finished']:
            observed['late_clocks'] += 1
            # context.guard calls the clock twice; the third is launch's final
            # explicit caller-clock observation after the genuine driver returns.
            if observed['late_clocks'] == 3:
                if timing == 'final-clock': corrupt()
                if clock_cost is not None: clock_cost['now'] += 601.
        return original_clock()

    def supervisor():
        if observed['finished']:
            observed['late_guards'] += 1
            if timing == 'supervisor': corrupt()
    context.clock = clock
    context._supervisor_guard = supervisor

    class GenuineDriverFacade:
        @staticmethod
        def run_pair(p, output_root, *, execution_context, adapters=None, reference_reader=None):
            assert p == protocol and execution_context is context
            assert adapters is None and reference_reader is None, 'Launcher must pass defaults.'
            result = driver.run_pair(p, output_root, execution_context=context,
                adapters=fixture_adapters, reference_reader=reader)
            assert result['status'] == 'complete_technical_diagnostic', result.get('error')
            assert result['evaluated_transitions'] == 1 and set(result['scores']) == {'baseline', 'candidate'}
            assert len(state['analysis']) == len(state['render']) == 2
            assert len(state['plan']) == len(state['select']) == state['reference_open'] == 1
            assert json.loads(Path(result['summary_path']).read_bytes()) == result
            for row in result['prediction_references'].values():
                assert harness.identity(row['path']) == row
            observed['saved_result'] = deepcopy(result)
            observed['returned'] = result
            observed['finished'] = True
            return result
    fixture_adapters = adapters
    monkeypatch.setattr(launcher, '_driver', lambda: GenuineDriverFacade)
    return launcher, protocol, context, state, observed


@pytest.mark.parametrize('target,timing', [
    ('render', 'supervisor'),
    ('prediction', 'final-clock'),
    ('summary', 'supervisor'),
    ('automatic-map', 'final-clock'),
])
def test_post_runner_launcher_callbacks_cannot_keep_complete_scores_or_summary(tmp_path, monkeypatch, target, timing):
    from djai.jobs import WorkerFatalError
    launcher, protocol, context, state, observed = _connected(tmp_path, monkeypatch, target=target, timing=timing)
    try:
        result = launcher.launch(tmp_path, tmp_path / 'diagnostic', execution_context=context)
    except (WorkerFatalError, ValueError):
        # Propagation is permitted only if the owned saved complete summary is
        # independently retracted; mere early exceptions cannot pass this case.
        result = {'status': 'failed', 'evaluated_transitions': 0, 'scores': {}}
    assert observed['finished'] and len(state['render']) == len(state['analysis']) == 2
    assert observed['mutations'] and observed['mutations'][0]['target'] == target
    assert result['status'] != 'complete_technical_diagnostic'
    assert result['evaluated_transitions'] == 0 and result['scores'] == {}
    summary = json.loads(Path(observed['saved_result']['summary_path']).read_bytes())
    assert summary['status'] != 'complete_technical_diagnostic'
    assert summary['evaluated_transitions'] == 0 and summary['scores'] == {}


def test_unchanged_post_runner_callbacks_keep_genuine_complete_publication(tmp_path, monkeypatch):
    launcher, _, context, state, observed = _connected(tmp_path, monkeypatch)
    result = launcher.launch(tmp_path, tmp_path / 'diagnostic', execution_context=context)
    assert observed['finished'] and observed['late_guards'] >= 1 and observed['late_clocks'] >= 3
    assert observed['mutations'] == []
    assert result['status'] == 'complete_technical_diagnostic' and result['evaluated_transitions'] == 1
    assert set(result['scores']) == {'baseline', 'candidate'}
    assert len(state['analysis']) == len(state['render']) == 2
    assert json.loads(Path(result['summary_path']).read_bytes()) == result


def test_final_caller_clock_cost_counts_against_original_deadline_and_retracts_summary(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from djai.jobs import WorkerFatalError
    elapsed = {'now': 0.}
    launcher, _, context, state, observed = _connected(tmp_path, monkeypatch, clock_cost=elapsed)
    # Private launcher timer boundary only: no global time mutation, no actual
    # sleep. The 601-second advance occurs solely inside its last caller clock.
    monkeypatch.setattr(launcher, 'time', SimpleNamespace(monotonic=lambda: elapsed['now']))
    try:
        result = launcher.launch(tmp_path, tmp_path / 'diagnostic', execution_context=context)
    except (WorkerFatalError, ValueError):
        result = {'status': 'incomplete', 'evaluated_transitions': 0, 'scores': {}}
    assert observed['finished'] and observed['late_clocks'] >= 3 and elapsed['now'] == 601.
    assert len(state['analysis']) == len(state['render']) == 2 and observed['mutations'] == []
    assert context.started == 0. and context.deadline == 600.
    assert result['status'] != 'complete_technical_diagnostic'
    assert result['evaluated_transitions'] == 0 and result['scores'] == {}
    summary = json.loads(Path(observed['saved_result']['summary_path']).read_bytes())
    assert summary['status'] != 'complete_technical_diagnostic'
    assert summary['evaluated_transitions'] == 0 and summary['scores'] == {}
