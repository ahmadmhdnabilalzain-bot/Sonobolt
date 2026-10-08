"""Unconnected RED scaffold: preserve the current installed-only defaults.

The fixed v3 paths/pin declare the intended future installed backend. Neither
registry nor model is loaded at import. The unchanged private job/context copies
do not yet select this adapter or retain its extended isolated closure.
"""
from pathlib import Path

from djai import automatic_analysis as automatic
from djai.jobs import run_isolated_worker as _run_isolated_worker

ROOT = Path(__file__).resolve().parents[2]
MODEL_ROOT = ROOT / '.runtime/spleeter-4stems-verified'
RUNTIME_ROOT = ROOT / '.runtime/spleeter-runtime-v3'
RUNTIME_MANIFEST_PIN = (3626674, '8bfb4c58780a44352b81942b652be026849911f5662964ab1a58cb8d050e80be')
HELPER_DIRECTORY = ROOT / 'development/spleeter-optimized-connected-candidate/runtime'


class InstalledSpleeterAdapters(automatic.LocalAdapters):
    """Current ordinary adapter behavior; no v3 selection has been earned yet."""

    def capture_closure(self, report, *, source_path, owned_root):
        return automatic.capture_dependency_closure(report, source_path=source_path,
                                                     owned_root=owned_root)

    def verify_closure(self, closure):
        return automatic.verify_dependency_closure(closure)


def make_adapters():
    return InstalledSpleeterAdapters()
