"""Bind preserved fixture helpers explicitly for pytest importlib collection."""
import importlib.util
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[2]
for name, path in (
    ('_djai_technique_integration_harness', ROOT/'development/technique-integration-candidate/harness.py'),
    ('_djai_recurrence_parent_harness', Path(__file__).with_name('harness.py')),
):
    previous = sys.modules.get(name)
    if previous is not None:
        if Path(previous.__file__).resolve() != path:
            raise RuntimeError('Parent recurrence helper alias belongs to another source.')
        continue
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(name, None)
        raise
