"""Explicit current-source fixture epoch; no production imports in this hook."""
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
# The selected test files use one explicit local fixture helper. This path adds
# no djai package and never redirects or replaces a production module.
sys.path.insert(0, str(HERE))


def verify_source_epoch():
    data = json.loads((HERE / 'CURRENT-SOURCE-ORIGIN.json').read_bytes())
    actual = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / 'src/djai').rglob('*.py'))
    tests = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / 'tests').rglob('*.py'))
    if tests != data['permanent_test_members'] or len(tests) != 134:
        raise ValueError('Current permanent134 membership changed.')
    if actual != data['production_members']:
        raise ValueError('Current production source membership changed.')
    for name, row in data['files'].items():
        raw = (ROOT / name).read_bytes()
        if len(raw) != row['bytes'] or hashlib.sha256(raw).hexdigest() != row['sha256']:
            raise ValueError('Explicit original/current fixture source changed: ' + name)


def pytest_sessionstart(session):
    verify_source_epoch()


def pytest_sessionfinish(session, exitstatus):
    verify_source_epoch()
    sys.path.remove(str(HERE))
