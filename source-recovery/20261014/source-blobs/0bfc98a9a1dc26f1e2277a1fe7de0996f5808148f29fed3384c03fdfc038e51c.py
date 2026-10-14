"""Exact source-only successor admission and original helper binding."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def verify():
    data = json.loads((HERE / 'SOURCE-FREEZE.json').read_bytes())
    for category, base in (('owned', HERE), ('external', ROOT)):
        for name, expected in data[category].items():
            raw = (base / name).read_bytes()
            if {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()} != expected:
                raise ValueError('Reviewed contract successor authority changed: ' + name)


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
