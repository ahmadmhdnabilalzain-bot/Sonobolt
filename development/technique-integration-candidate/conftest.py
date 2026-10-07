"""Explicit owned helper binding for pytest's importlib collection mode."""
import importlib.util
from pathlib import Path
import sys


NAME = '_djai_technique_integration_harness'
PATH = Path(__file__).resolve().with_name('harness.py')
previous = sys.modules.get(NAME)
if previous is not None:
    if Path(previous.__file__).resolve() != PATH:
        raise RuntimeError('Technique integration helper alias belongs to another source.')
else:
    spec = importlib.util.spec_from_file_location(NAME, PATH)
    module = importlib.util.module_from_spec(spec)
    sys.modules[NAME] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(NAME, None)
        raise
