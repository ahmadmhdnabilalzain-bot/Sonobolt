"""Actual parent receipt/control validation; no process or model execution.

The controller consumes a real create_mix publication, not a hand-authored v2
success receipt. Process sampling/archive checks are explicitly outside this
boundary fixture; existing lifecycle tests retain that separate authority.
"""
from pathlib import Path
import json

import pytest

from djai import mix_controller
from djai.cache import atomic_json, file_hash

from _djai_technique_integration_harness import make_case, assert_selected_publication


def parent_case(tmp_path, monkeypatch, *, count=2, profile='scratch'):
    job, paths, duration, ctx, calls = make_case(tmp_path, monkeypatch, count=count, profile=profile)
    controller = mix_controller.MixController(paths, duration_seconds=duration,
        instructions='keep upload order', output_root=tmp_path/'controller')
    controller._sources = [{'path': str(path), 'sha256': file_hash(path), 'size': path.stat().st_size} for path in paths]
    # Genuine original installed-source capture; keep mandatory terminal proof active.
    from djai.pyin_frontend import capture_implementation_sources
    pitch_sources = capture_implementation_sources()
    controller._pitch_implementation_authority = json.dumps(pitch_sources, sort_keys=True,
        separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode('utf-8')
    controller._state.setdefault('implementation', {})['pitch_implementation_sources'] = (
        json.loads(controller._pitch_implementation_authority))
    controller._started = 100.
    controller._clock = lambda: 100.
    monkeypatch.setattr(controller, '_guard', lambda: None)
    monkeypatch.setattr(controller, '_sample', lambda: None)
    monkeypatch.setattr(controller, '_verify_provenance', lambda: None)
    monkeypatch.setattr(controller, '_verify_provenance_files', lambda **kwargs: None)
    result = job.create_mix(paths, duration_seconds=duration, instructions='keep upload order',
                            output_root=controller.worker_root, execution_context=ctx)
    return controller, result, calls


@pytest.mark.parametrize('count,profile,expected', [(2, 'scratch', ['scratch']),
                                                  (3, 'cut', ['cut_exchange', 'echo'])])
def test_parent_accepts_actual_selected_core_receipt_and_retains_all_publication_authorities(
        tmp_path, monkeypatch, count, profile, expected):
    controller, result, calls = parent_case(tmp_path, monkeypatch, count=count, profile=profile)
    assert_selected_publication(result, calls, expected)
    atomic_json(Path(controller.snapshot()['stdout_path']), result)
    assert controller._result(0) == 'complete'
    pending = controller._pending_authorities
    assert Path(result['planning_path']) in pending
    assert all(Path(path) in pending for path in result['map_paths'])
    assert Path(result['render']['path']) in pending
    assert controller.snapshot().get('output_path') is None
    controller._publish_verified_complete()
    state = controller.snapshot()
    assert state['status'] == 'complete' and state['cleanup_complete'] is True
    assert state['output_path'] == result['render']['path']
    assert state['output_sha256'] == result['render']['output_sha256']


@pytest.mark.parametrize('damage', ['execution_control', 'saved_planning'])
def test_parent_rejects_damaged_selected_execution_or_saved_planning(tmp_path, monkeypatch, damage):
    controller, result, calls = parent_case(tmp_path, monkeypatch)
    assert_selected_publication(result, calls, ['scratch'])
    if damage == 'execution_control':
        result['render']['effect_automation'][0]['wet_gain'] = .01
        atomic_json(Path(result['manifest_path']), result)
    else:
        with Path(result['planning_path']).open('ab') as stream:
            stream.write(b'changed selected planning authority')
    atomic_json(Path(controller.snapshot()['stdout_path']), result)
    with pytest.raises(ValueError):
        controller._result(0)
    assert controller.snapshot().get('output_path') is None
    assert controller.snapshot()['status'] != 'complete'


def test_parent_terminal_writer_cannot_expose_changed_selected_planning(tmp_path, monkeypatch):
    controller, result, calls = parent_case(tmp_path, monkeypatch)
    assert_selected_publication(result, calls, ['scratch'])
    atomic_json(Path(controller.snapshot()['stdout_path']), result)
    assert controller._result(0) == 'complete'
    target = Path(controller.snapshot()['manifest_path'])
    original = mix_controller.atomic_json
    changed = []
    def write(path, value):
        original(path, value)
        if Path(path) == target and value.get('status') == 'complete':
            changed.append(True)
            with Path(result['planning_path']).open('ab') as stream:
                stream.write(b'terminal publication mutation')
    monkeypatch.setattr(mix_controller, 'atomic_json', write)
    with pytest.raises(ValueError, match='authority changed'):
        controller._publish_verified_complete()
    assert changed == [True]
    assert controller.snapshot()['status'] != 'complete'
    assert controller.snapshot().get('output_path') is None
