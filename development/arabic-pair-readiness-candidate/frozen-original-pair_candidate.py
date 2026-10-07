"""RED-only first-source paired readiness proposal; no enabled model entry point.

The preserved six-source driver remains unchanged. This fixed wrapper may select
only its first frozen source, with base then turbo, while retaining all six
reference authorities. The delegated RED scaffold still incorrectly runs twelve
slots so tests reach genuine orchestration before the authorized repair.
"""
import argparse
from copy import deepcopy
import importlib.util
from pathlib import Path
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PLAN = ((0, 'base'), (0, 'turbo-int8'))
EXPERIMENT = {
    'name':'arabic-first-source-paired-readiness-v1',
    'purpose':'execution_readiness_only',
    'source_indices':[0], 'planned_slots':2,
    'selection':'First source in the unchanged six-family pre-prediction freeze; selected before this pilot produces outputs.',
    'source_previously_attempted':True,
    'previous_attempt':'Original twelve-slot run reached the first base lyric worker timeout; no comparison score was accepted.',
    'reference_freeze_unchanged':True,
    'population_accuracy_measured':False,
    'singing_accuracy_measured':False,
    'training_overlap':'unknown',
}


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name,path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run_pair(project_root, *, output_root, supervisor_guard, clock=time.monotonic, contract=None):
    """Trusted contract fixture seam; plan/policy are never caller selections."""
    if contract is None:
        contract = _load(Path(project_root)/'development/arabic-comparison-driver-candidate/driver_candidate.py',
                         '_pair_original_comparison_contract')
    execution = _load(HERE/'execution_candidate.py','_pair_fixed_execution')
    return execution.run_fixed_plan(project_root, output_root=output_root,
        supervisor_guard=supervisor_guard, clock=clock, contract=contract,
        plan=PLAN, experiment=deepcopy(EXPERIMENT),
        extra_code_paths=(Path(__file__),Path(execution.__file__)))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run',action='store_true')
    args = parser.parse_args(argv)
    if not args.run:
        parser.error('Explicit --run under the existing resource guard is required.')
    raise NotImplementedError('Real pair launch awaits the actual connected RED and reviewed repair.')


if __name__ == '__main__':
    raise SystemExit(main())
