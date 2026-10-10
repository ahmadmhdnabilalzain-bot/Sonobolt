"""Opt-in pytest fixture loader for an explicitly pinned current-source epoch.

Load with -p current_admission_plugin and this directory on PYTHONPATH. The
original command without this plugin keeps the historical fixture behavior.
"""
import hashlib
import importlib.util
import json
import pytest
import current_fixture_admission
from pathlib import Path

from current_fixture_admission import verify_origin

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
_original_spec = None


@pytest.fixture(autouse=True)
def actual_pytest_temporary_root(request, monkeypatch):
    if "tmp_path" not in request.fixturenames:
        return
    root = Path(request.getfixturevalue("tmp_path")).absolute()
    row = root.lstat()
    monkeypatch.setattr(current_fixture_admission, "CURRENT_FIXTURE_ROOT",
                        (root, (row.st_dev, row.st_ino, row.st_mode)))


def pytest_sessionstart(session):
    global _original_spec
    verify_origin()
    origin = json.loads((HERE / 'CURRENT-SOURCE-ORIGIN.json').read_bytes())
    targets = {
        (ROOT / 'development' / ('jam-alt-' + family + '-candidate') / 'harness.py').resolve():
            HERE / (family + '-harness.py')
        for family in ('transition-diagnostic', 'publisher-reference')
    }
    _original_spec = importlib.util.spec_from_file_location

    def admitted_spec(name, location, *args, **kwargs):
        path = Path(location).resolve() if location is not None else None
        if path in targets:
            raw = path.read_bytes()
            row = origin['files'][path.relative_to(ROOT).as_posix()]
            if (len(raw), hashlib.sha256(raw).hexdigest()) != (row['bytes'], row['sha256']):
                raise ValueError('Historical shared fixture source changed.')
            return _original_spec(name, targets[path], *args, **kwargs)
        return _original_spec(name, location, *args, **kwargs)

    importlib.util.spec_from_file_location = admitted_spec


def pytest_sessionfinish(session, exitstatus):
    if _original_spec is not None:
        importlib.util.spec_from_file_location = _original_spec
    verify_origin()


def pytest_collection_modifyitems(session, config, items):
    # This opt-in is only the exact original128 scope, not a fuzzy directory
    # filter. Extra, omitted or deselected cases cannot silently qualify it.
    origin = json.loads((HERE / 'CURRENT-SOURCE-ORIGIN.json').read_bytes())
    actual = sorted(item.nodeid.replace('\\', '/') for item in items)
    if actual != sorted(origin['selected_nodeids']):
        raise ValueError('Explicit current connected128 node membership changed.')
