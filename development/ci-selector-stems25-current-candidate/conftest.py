"""Current tracked source admission, separate from immutable preparation history."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ORIGIN_RAW = (HERE / 'CURRENT-SOURCE-ORIGIN.json').read_bytes()
ORIGIN = json.loads(ORIGIN_RAW)
REQUIRED = [
    'development/technique-integration-candidate/harness.py',
    'development/technique-integration-candidate/test_parent_publication.py',
    'development/automatic-technique-selection-candidate/test_selection.py',
    (HERE / 'test_public_selection.py').relative_to(ROOT).as_posix(),
    (HERE / 'conftest.py').relative_to(ROOT).as_posix(),
]


def verify():
    if (HERE / 'CURRENT-SOURCE-ORIGIN.json').read_bytes() != ORIGIN_RAW:
        raise ValueError('Original runtime source admission changed.')
    data = ORIGIN
    source = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / 'src/djai').rglob('*.py'))
    tests = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / 'tests').rglob('*.py'))
    if source != data['production_members'] or tests != data['permanent_test_members']:
        raise ValueError('Current source or permanent-test membership changed.')
    if len(source) != 121 or len(tests) != 131:
        raise ValueError('Current116/131 admission is not present.')
    if data['required_fixture_leaves'] != REQUIRED or set(data['files']) != set([*source, *tests, *REQUIRED]):
        raise ValueError('Exact tracked runtime authority membership differs.')
    for name, expected in data['files'].items():
        if (not name.startswith(('src/djai/', 'tests/')) and name not in REQUIRED):
            raise ValueError('Runtime admission contains an undeclared historical or raw authority.')
        raw = (ROOT / name).read_bytes()
        if {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()} != expected:
            raise ValueError('Current tracked contract authority changed: ' + name)


verify()
NAME = '_djai_technique_integration_harness'
PATH = ROOT / 'development/technique-integration-candidate/harness.py'
previous = sys.modules.get(NAME)
if previous is not None:
    if Path(previous.__file__).resolve() != PATH:
        raise RuntimeError('Original helper alias belongs to a different source.')
else:
    spec = importlib.util.spec_from_file_location(NAME, PATH)
    module = importlib.util.module_from_spec(spec)
    sys.modules[NAME] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(NAME, None)
        raise


def pytest_sessionstart(session):
    verify()


def pytest_sessionfinish(session, exitstatus):
    verify()
