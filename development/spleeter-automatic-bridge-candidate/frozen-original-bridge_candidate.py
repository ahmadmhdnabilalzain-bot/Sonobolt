"""Evaluation-only bridge RED seam; no production default or model execution.

Implement only after the frozen connected tests reproduce actual failures.
Heavy inference and installed registry validation stay at their existing APIs.
"""
import importlib.util
from pathlib import Path

from djai.automatic_analysis import LocalAdapters
from djai.jobs import run_isolated_worker

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location('_evaluation_spleeter_contract',
    ROOT/'development/spleeter-runtime-candidate/runtime_candidate.py')
_contract = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_contract)
installed_selection = _contract.installed_selection


class EvaluationSpleeterAdapters(LocalAdapters):
    """Explicit internal evaluation opt-in; no automatic HDemucs replacement."""
    def __init__(self, *, model_root, runtime_root):
        self.model_root = Path(model_root)
        self.runtime_root = Path(runtime_root)

    def discover(self, branch):
        if branch.name == 'stems':
            raise NotImplementedError('Installed isolated selection is not bridged yet.')
        return super().discover(branch)

    def _execute_worker(self, branch, path, folder, selected, dependencies, timeout, memory_mib):
        if branch.name == 'stems':
            raise NotImplementedError('Genuine isolated publication is not bridged yet.')
        return super()._execute_worker(branch, path, folder, selected, dependencies, timeout, memory_mib)


def capture_evaluation_closure(report, *, source_path, owned_root):
    """Bind real automatic closure plus every genuine isolated derivative.

    Production capture_dependency_closure currently does not include the
    isolated_execution.dependencies WAV/request/helper closure. An internal
    evaluation wrapper must not advertise those references as globally frozen
    until it validates and retains them alongside the actual base closure.
    """
    raise NotImplementedError('Transitive isolated automatic publication is not bound yet.')
