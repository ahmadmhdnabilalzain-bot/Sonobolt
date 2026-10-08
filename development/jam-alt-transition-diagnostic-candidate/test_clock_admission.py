"""Reached caller-clock observations and genuine absolute-deadline admission."""
import importlib.util
import json
from pathlib import Path
import sys

import pytest

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('_jam_clock_fixture', HERE / 'harness.py')
f = importlib.util.module_from_spec(spec)
spec.loader.exec_module(f)


def clock_case(tmp_path, monkeypatch, *, damage=None):
    case = f.connected(tmp_path, monkeypatch)
    module, protocol, old_context, adapters, reader, state = case
    from djai.mix_execution import ExecutionContext
    observations = []
    original_clock = state['clock']

    def observed_clock():
        # Reach only the explicit boundary clock, not an earlier resource or
        # dependency observer. This keeps the same callback relevant when the
        # boundary clock moves before the final file proof. No production
        # validator or byte reader is patched, bypassed or replaced.
        frame = sys._getframe(1)
        while frame is not None:
            if frame.f_code.co_name in {'guard', 'observer_checks', 'verify_dependencies'}:
                return original_clock()
            frame = frame.f_back
        predictions = tmp_path / 'diagnostic' / 'predictions'
        if len(state['render']) != 2 or not all((predictions / (name + '.json')).is_file()
                                               for name in ('baseline', 'candidate')):
            return original_clock()
        summary = tmp_path / 'diagnostic' / 'summary.json'
        if state['reference_open'] == 0:
            phase = 'before-reference'
        elif summary.is_file() and json.loads(summary.read_bytes()).get('status') == 'complete_technical_diagnostic':
            phase = 'terminal'
        else:
            return original_clock()
        if phase in [row['phase'] for row in observations]:
            return original_clock()
        assert len(state['analysis']) == 2 and len(state['plan']) == len(state['select']) == 1
        rendered = state['render'][0]['value']
        output_identity = f.identity(rendered['path'])
        assert output_identity['sha256'] == rendered['output_sha256']
        prediction_path = predictions / 'baseline.json'
        prediction_identity = f.identity(prediction_path)
        prediction = json.loads(prediction_path.read_bytes())
        assert prediction['plan_sha256'] == f.digest(prediction['plan'])
        assert prediction['plan_sha256'] == state['plan'][0]['value']['plan_sha256']
        assert prediction['rendered']['output_sha256'] == output_identity['sha256']
        observations.append({'phase': phase, 'output': output_identity, 'prediction': prediction_identity})
        if damage == phase:
            target = Path(rendered['path']) if phase == 'terminal' else prediction_path
            target.write_bytes(target.read_bytes() + b' ')
        return original_clock()

    context = ExecutionContext(started_monotonic=old_context.started,
        deadline_monotonic=old_context.deadline, supervisor_guard=lambda: None, clock=observed_clock)
    return (module, protocol, context, adapters, reader, state), observations


@pytest.mark.parametrize('phase', ['terminal', 'before-reference'])
def test_caller_clock_mutation_cannot_follow_the_last_authority_proof(tmp_path, monkeypatch, phase):
    case, observations = clock_case(tmp_path, monkeypatch, damage=phase)
    result = f.run(case, tmp_path)
    state = case[-1]
    assert phase in [row['phase'] for row in observations]
    assert len(state['render']) == 2 and len(state['analysis']) == 2
    if phase == 'before-reference':
        assert state['reference_open'] == 0
    else:
        assert state['reference_open'] == 1
    assert result['status'] == 'failed'
    assert result['evaluated_transitions'] == 0 and result['scores'] == {}
    assert json.loads(Path(result['summary_path']).read_bytes())['status'] == 'failed'


def test_unchanged_boundary_clock_preserves_both_genuine_outputs_and_reference_order(tmp_path, monkeypatch):
    case, observations = clock_case(tmp_path, monkeypatch)
    result = f.run(case, tmp_path)
    assert [row['phase'] for row in observations] == ['before-reference', 'terminal']
    assert result['status'] == 'complete_technical_diagnostic' and result['evaluated_transitions'] == 1
    assert case[-1]['reference_open'] == 1 and set(result['scores']) == {'baseline', 'candidate'}
    for row in observations:
        assert f.identity(row['output']['path']) == row['output']
        assert f.identity(row['prediction']['path']) == row['prediction']
    assert json.loads(Path(result['summary_path']).read_bytes()) == result


def test_valid_absolute_600_second_context_survives_subtraction_rounding(tmp_path, monkeypatch):
    case = f.connected(tmp_path, monkeypatch)
    module, protocol, _, adapters, reader, state = case
    from djai.mix_execution import ExecutionContext
    started = 1514.177478542
    deadline = 2114.1774785420002
    assert deadline == started + 600 and deadline - started > 600
    state['clock'].now = started
    context = ExecutionContext(started_monotonic=started, deadline_monotonic=deadline,
        supervisor_guard=lambda: None, clock=state['clock'])
    result = f.run((module, protocol, context, adapters, reader, state), tmp_path)
    assert result['status'] == 'complete_technical_diagnostic' and result['evaluated_transitions'] == 1
    assert len(state['analysis']) == len(state['render']) == 2 and state['reference_open'] == 1
    assert context.deadline == deadline and context.started == started
    assert state['analysis'][0]['kwargs']['budget'] is state['analysis'][1]['kwargs']['budget']
    assert context.analysis_budget().deadline == deadline


def test_context_exceeding_original_absolute_600_seconds_is_rejected_before_work(tmp_path, monkeypatch):
    case = f.connected(tmp_path, monkeypatch)
    module, protocol, context, adapters, reader, state = case
    context.deadline = context.started + 600.000001
    with pytest.raises(ValueError, match='limits|deadline|600'):
        f.run(case, tmp_path)
    assert state['analysis'] == state['plan'] == state['select'] == state['render'] == []
    assert state['reference_open'] == 0 and not (tmp_path / 'diagnostic').exists()
