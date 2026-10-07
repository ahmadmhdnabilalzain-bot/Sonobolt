"""RED-only bound request entry; standard library until actual worker loading."""
import importlib.util
from pathlib import Path


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name,Path(__file__).with_name(file))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_BACKEND = _load('_djai_isolated_pinned_backend','isolated_backend.py')
_WORKER = _load('_djai_isolated_bound_worker','isolated_worker.py')


def run_bound_request(request_path, request_sha256, *, backend_loader=None):
    """Read bounded finite original JSON and verify its original bytes/SHA.

Run existing full-source worker with the selected real backend by default;
retain request, original-source, dependency and entry/backend/code identities
through final publication. Late failure must retract only known owned outputs
and preserve original source, unrelated files and the primary exception.
No launch, retry, timeout reset or independent process lifecycle.
After actual RED, isolated_worker.__main__ will delegate to this entry; launch
must later use the existing jobs supervisor directly with selected interpreter.
"""
    raise NotImplementedError('Awaiting actual bound-isolated-entry RED')
