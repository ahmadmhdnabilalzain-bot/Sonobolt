"""Parent boundary RED; exact approved source files, no model or process run."""
from pathlib import Path

import pytest

from djai import automatic_analysis, mix_controller
from djai.cache import file_hash
from djai.jobs import WorkerIntegrityError

from _djai_recurrence_parent_harness import (
    IMPLEMENTATION_PATHS, ROOT, implementation_dependency, parent_case, republish,
)


@pytest.mark.parametrize('count', [2, 3])
@pytest.mark.parametrize('boundary', ['context', 'complete'])
def test_parent_accepts_exact_three_recurrence_policies_bound_to_its_source_inventory(
        tmp_path, monkeypatch, count, boundary):
    controller, result, calls = parent_case(tmp_path, monkeypatch, count=count)
    assert len(calls['analysis']) == count and len(calls['render']) == 1
    inventory = {Path(row['path']): row for row in controller._inventory}
    assert set(IMPLEMENTATION_PATHS) <= set(inventory)
    for path in IMPLEMENTATION_PATHS:
        assert inventory[path]['sha256'] == file_hash(path)
        assert file_hash(Path(inventory[path]['archive_path'])) == inventory[path]['sha256']
    if boundary == 'context':
        bound = controller._verify_context_publication(result, Path(result['manifest_path']))
        assert {path: file_hash(path) for path in IMPLEMENTATION_PATHS}.items() <= bound.items()
    else:
        assert controller._result(0) == 'complete'
        assert set(IMPLEMENTATION_PATHS) <= set(controller._pending_authorities)
        controller._publish_verified_complete()
        assert controller.snapshot()['status'] == 'complete'
        assert controller.public_result() == result


@pytest.mark.parametrize('damage', ['outside_path', 'copied_approved_basename', 'other_source_module',
                                  'wrong_role', 'role_prefix', 'wrong_dependency_hash'])
def test_parent_rejects_external_path_or_role_spoof_even_with_real_finite_closure(
        tmp_path, monkeypatch, damage):
    controller, result, calls = parent_case(tmp_path, monkeypatch)
    dependency = implementation_dependency(result)
    if damage in ('outside_path', 'copied_approved_basename'):
        external = tmp_path/(Path(dependency['path']).name if damage == 'copied_approved_basename'
                            else 'unapproved-policy.py')
        external.write_bytes(Path(dependency['path']).read_bytes())
        dependency.update(path=str(external.resolve()), sha256=file_hash(external),
                          bytes=external.stat().st_size)
    elif damage == 'other_source_module':
        external = (ROOT/'src/djai/mix_controller.py').resolve()
        assert external not in IMPLEMENTATION_PATHS
        assert any(row['path'] == str(external) for row in controller._inventory)
        dependency.update(path=str(external), sha256=file_hash(external), bytes=external.stat().st_size)
    elif damage == 'wrong_dependency_hash':
        dependency['sha256'] = '0'*64
    else:
        dependency['role'] = ('branch_lyrics' if damage == 'wrong_role'
                              else 'recurrence_implementation_unapproved')
    republish(controller, result)
    if damage != 'wrong_dependency_hash':
        automatic_analysis.verify_dependency_closure(result['automatic_analysis'][0]['closure'])
    with pytest.raises((ValueError, WorkerIntegrityError)):
        controller._verify_context_publication(result, Path(result['manifest_path']))
    assert controller.snapshot()['status'] != 'complete'
    assert controller.snapshot().get('output_path') is None


@pytest.mark.parametrize('damage', ['missing_private_inventory', 'wrong_private_inventory_hash',
                                  'missing_recorded_inventory', 'wrong_recorded_inventory_hash'])
def test_parent_requires_matching_original_controller_policy_inventory(tmp_path, monkeypatch, damage):
    controller, result, calls = parent_case(tmp_path, monkeypatch)
    target = str(IMPLEMENTATION_PATHS[0])
    # Private captured rows and displayed inventory must agree. Deliberately
    # separate their copies so a check of only one authority cannot pass both.
    from copy import deepcopy
    controller._state['implementation']['source_inventory'] = deepcopy(controller._inventory)
    rows = (controller._inventory if 'private' in damage else
            controller._state['implementation']['source_inventory'])
    if damage.startswith('missing'):
        rows[:] = [row for row in rows if row['path'] != target]
    else:
        next(row for row in rows if row['path'] == target)['sha256'] = '0'*64
    with pytest.raises(ValueError):
        controller._verify_context_publication(result, Path(result['manifest_path']))
    assert controller.snapshot()['status'] != 'complete'
    assert controller.snapshot().get('output_path') is None


def test_changed_recurrence_code_read_is_rejected_before_parent_publication(tmp_path, monkeypatch):
    controller, result, calls = parent_case(tmp_path, monkeypatch)
    target = IMPLEMENTATION_PATHS[0]
    original = automatic_analysis.file_digest
    observed = []
    def changed(path):
        if Path(path).resolve() == target:
            observed.append(target)
            return '0'*64
        return original(path)
    monkeypatch.setattr(automatic_analysis, 'file_digest', changed)
    with pytest.raises(WorkerIntegrityError, match='dependency changed'):
        controller._verify_context_publication(result, Path(result['manifest_path']))
    assert observed, 'Exercise a changed code-byte read, not an ownership error.'
    assert controller.snapshot().get('output_path') is None


@pytest.mark.parametrize('boundary', ['terminal_writer', 'public_return'])
def test_changed_policy_after_parent_validation_cannot_expose_terminal_success(
        tmp_path, monkeypatch, boundary):
    controller, result, calls = parent_case(tmp_path, monkeypatch)
    assert controller._result(0) == 'complete'
    target = IMPLEMENTATION_PATHS[0]
    original_hash = mix_controller.file_hash
    original_write = mix_controller.atomic_json
    changed = []
    def changed_hash(path):
        if changed and Path(path).resolve() == target:
            return '0'*64
        return original_hash(path)
    monkeypatch.setattr(mix_controller, 'file_hash', changed_hash)
    if boundary == 'terminal_writer':
        terminal = Path(controller.snapshot()['manifest_path'])
        def write(path, value):
            original_write(path, value)
            if Path(path) == terminal and value.get('status') == 'complete':
                changed.append(True)
        monkeypatch.setattr(mix_controller, 'atomic_json', write)
        with pytest.raises(ValueError, match='changed'):
            controller._publish_verified_complete()
        assert changed == [True]
        assert controller.snapshot()['status'] != 'complete'
        assert controller.snapshot().get('output_path') is None
    else:
        controller._publish_verified_complete()
        assert controller.snapshot()['status'] == 'complete'
        changed.append(True)
        failure = controller.public_result()
        assert failure['status'] == 'failed'
        assert controller.snapshot()['status'] == 'failed'
        assert controller.snapshot().get('output_path') is None
