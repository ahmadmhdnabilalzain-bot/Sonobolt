"""Five separate pure fixture-boundary controls; not part of connected128."""
import importlib.util
from pathlib import Path
import pytest

HERE = Path(__file__).resolve().parent


def subject(tmp_path):
    spec = importlib.util.spec_from_file_location('isolated_fixture_root_admission', HERE/'current_fixture_admission.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    row = tmp_path.lstat()
    module.CURRENT_FIXTURE_ROOT = (tmp_path, (row.st_dev, row.st_ino, row.st_mode))
    return module


def test_operation_and_private_siblings_share_actual_pytest_authority(tmp_path):
    module = subject(tmp_path)
    operation = tmp_path/'project'; operation.mkdir()
    private = tmp_path/'private-earned-driver'; private.mkdir()
    assert module.owned_under_pytest(operation) == operation
    assert module.owned_under_pytest(private, private=True) == private


@pytest.mark.parametrize('damage', ['operation_outside', 'private_outside', 'parent_traversal', 'private_is_root'])
def test_fixture_root_does_not_authorize_outside_or_root_private_directory(tmp_path, damage):
    module = subject(tmp_path)
    path = tmp_path.parent if damage.endswith('outside') else tmp_path
    if damage == 'parent_traversal': path = tmp_path/'..'
    private = damage != 'operation_outside'
    with pytest.raises(ValueError):
        module.owned_under_pytest(path, private=private)
