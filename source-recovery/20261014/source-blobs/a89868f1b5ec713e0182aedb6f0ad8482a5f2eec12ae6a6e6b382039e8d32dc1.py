"""Reached inherited-clock/fatal/final-proof controls; fake decoder transport."""
import importlib.util
from pathlib import Path

import pytest


_spec = importlib.util.spec_from_file_location('_held_decoded_bundle23_controls',
    Path(__file__).with_name('test_decoded_mix_inputs.py'))
_held = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_held)


@pytest.mark.parametrize('access', ('verify', 'analysis_request', 'snapshot'))
def test_expired_original_clock_refuses_bound_input_reuse(tmp_path, monkeypatch, access):
    from djai.prepared_set import decoded_mix_inputs as module, authority as a
    from djai.jobs import WorkerResourceError
    request, context, calls = _held.setup(tmp_path, monkeypatch)
    now = {'value': 10.}
    original_clock = lambda: now['value']
    context.clock = original_clock
    bound = module.prepare_decoded_mix_inputs(request, tmp_path / 'decoded', context)
    before = bound.snapshot(request, context)
    now['value'] = 601.
    with pytest.raises(WorkerResourceError, match='original whole mix-job deadline expired'):
        getattr(bound, access)(request, context)
    assert context.clock is original_clock and context.started == 0. and context.deadline == 600.
    assert len(calls) == 2
    a.verify(before['retained_dependencies'])


@pytest.mark.parametrize('access', ('verify', 'analysis_request', 'snapshot'))
def test_original_fatal_state_is_rethrown_on_bound_input_reuse(tmp_path, monkeypatch, access):
    from djai.prepared_set import decoded_mix_inputs as module, authority as a
    from djai.jobs import WorkerCleanupError
    request, context, calls = _held.setup(tmp_path, monkeypatch)
    bound = module.prepare_decoded_mix_inputs(request, tmp_path / 'decoded', context)
    before = bound.snapshot(request, context)
    original = WorkerCleanupError('Reached original fatal supervision state')
    context._fatal = original
    with pytest.raises(WorkerCleanupError) as raised:
        getattr(bound, access)(request, context)
    assert raised.value is original and context._fatal is original
    assert context.started == 0. and context.deadline == 600. and len(calls) == 2
    a.verify(before['retained_dependencies'])


def test_callback_free_final_proof_cost_is_charged_before_snapshot_return(tmp_path, monkeypatch):
    from djai.prepared_set import decoded_mix_inputs as module, authority as a
    request, context, calls = _held.setup(tmp_path, monkeypatch)
    state = {'armed': False, 'native': 0., 'proofs': 0}
    genuine_verify = a.verify
    def verify(rows):
        genuine_verify(rows)
        if state['armed']:
            state['proofs'] += 1
            state['native'] = 600.
    native_clock = lambda: state['native']
    monkeypatch.setattr(a, 'verify', verify)
    monkeypatch.setattr(module, 'NATIVE_CLOCK', native_clock)
    bound = module.prepare_decoded_mix_inputs(request, tmp_path / 'decoded', context)
    before = bound.snapshot(request, context)
    state['armed'] = True
    with pytest.raises(TimeoutError, match='grant expired during its final proof'):
        bound.snapshot(request, context)
    assert state['proofs'] == 1
    assert module.NATIVE_CLOCK is native_clock and context.clock() == 10.
    assert context.started == 0. and context.deadline == 600. and len(calls) == 2
    genuine_verify(before['retained_dependencies'])


def test_factory_final_owner_proof_overrun_cannot_return_a_bundle(tmp_path, monkeypatch):
    from djai.prepared_set import decoded_mix_inputs as module, authority as a
    request, context, calls = _held.setup(tmp_path, monkeypatch)
    state = {'measuring': False, 'native': 0., 'proofs': 0}
    genuine_verify = a.verify
    def verify(rows):
        genuine_verify(rows)
        if state['measuring']:
            state['proofs'] += 1
            state['native'] = 600.
    def native_clock():
        state['measuring'] = True
        return state['native']
    monkeypatch.setattr(a, 'verify', verify)
    monkeypatch.setattr(module, 'NATIVE_CLOCK', native_clock)
    with pytest.raises(TimeoutError, match='grant expired during its final proof'):
        module.prepare_decoded_mix_inputs(request, tmp_path / 'decoded', context)
    assert state['proofs'] == 1 and len(calls) == 2
    assert context.started == 0. and context.deadline == 600. and context.clock() == 10.


def test_replaced_supervisor_callback_cannot_authorize_existing_bundle(tmp_path, monkeypatch):
    from djai.prepared_set import decoded_mix_inputs as module
    request, context, calls = _held.setup(tmp_path, monkeypatch)
    bound = module.prepare_decoded_mix_inputs(request, tmp_path / 'decoded', context)
    context._supervisor_guard = lambda: None
    with pytest.raises(ValueError, match='binding or grant changed'):
        bound.analysis_request(request, context)
    assert context.started == 0. and context.deadline == 600. and len(calls) == 2


def test_fatal_state_during_final_proof_preserves_original_exception(tmp_path, monkeypatch):
    from djai.prepared_set import decoded_mix_inputs as module, authority as a
    from djai.jobs import WorkerCleanupError
    request, context, calls = _held.setup(tmp_path, monkeypatch)
    original = WorkerCleanupError('Reached original fatal state during owner proof')
    state = {'armed': False, 'proofs': 0}
    genuine_verify = a.verify
    def verify(rows):
        genuine_verify(rows)
        if state['armed']:
            state['proofs'] += 1
            context._fatal = original
    monkeypatch.setattr(a, 'verify', verify)
    bound = module.prepare_decoded_mix_inputs(request, tmp_path / 'decoded', context)
    state['armed'] = True
    with pytest.raises(WorkerCleanupError) as raised:
        bound.snapshot(request, context)
    assert raised.value is original and context._fatal is original
    assert state['proofs'] == 1 and context.started == 0. and context.deadline == 600. and len(calls) == 2
