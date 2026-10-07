"""Guarded first-source paired readiness; no acquisition or production change.

The preserved six-source driver remains unchanged. This fixed wrapper may select
only its first frozen source, with base then turbo, while retaining all six
reference authorities. Model startup/decoding remains the existing supervised
worker's responsibility. Prior failed execution produced no accepted transcript.
"""
import argparse
from copy import deepcopy
import hashlib
import importlib.util
import os
from pathlib import Path
import stat
import time
import uuid

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PLAN = ((0, 'base'), (0, 'turbo-int8'))
ORIGINAL_DRIVER_SHA = '38f5dc60bee0aed03039b283116698d6abff113bb2267c04f424670f29aace53'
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


def _bootstrap_file(path):
    """Small physical code snapshot before importing reusable helpers.

    This binds source files, not loaded instructions. The enclosing launch owns
    its independent pre-execution development-code freeze.
    """
    path=Path(os.path.abspath(path))
    if path.resolve()!=path:
        raise ValueError('Bootstrap source must be physical and unaliased.')
    for item in (path,*path.parents):
        details=item.lstat()
        if (stat.S_ISLNK(details.st_mode) or getattr(details,'st_file_attributes',0)&0x400
                or not (stat.S_ISREG(details.st_mode) if item==path else stat.S_ISDIR(details.st_mode))):
            raise ValueError('Bootstrap source or ancestor is not a physical regular member.')
    before=path.stat()
    if before.st_size>2*1024**2:
        raise ValueError('Bootstrap source exceeds its fixed small-code bound.')
    def stamp(details):
        return details.st_dev,details.st_ino,details.st_size,details.st_mtime_ns,details.st_ctime_ns
    with path.open('rb')as stream:
        if stamp(os.fstat(stream.fileno()))!=stamp(before):
            raise ValueError('Bootstrap source changed before its read.')
        raw=stream.read(2*1024**2+1)
        if stamp(os.fstat(stream.fileno()))!=stamp(before):
            raise ValueError('Bootstrap source changed during its read.')
    if len(raw)!=before.st_size or path.resolve()!=path or stamp(path.lstat())!=stamp(before):
        raise ValueError('Bootstrap source identity changed.')
    return {'path':str(path),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def run_pair(project_root, *, output_root, supervisor_guard, clock=time.monotonic, contract=None):
    """Trusted contract fixture seam; plan/policy are never caller selections."""
    started=clock()
    if not callable(supervisor_guard):
        raise ValueError('A live original enclosing guard is required.')
    supervisor_guard()
    root=Path(project_root).resolve()
    original=root/'development/arabic-comparison-driver-candidate'
    paths=[Path(__file__),HERE/'execution_candidate.py',original/'driver_candidate.py',
           original/'publication.py',original/'reference_candidate.py',
           root/'development/arabic-backend-comparison-candidate/backend_candidate.py',
           root/'development/arabic-diagnostic-candidate/arabic_candidate.py',
           *sorted((root/'src/djai').glob('*.py'))]
    code=[]
    for path in paths:
        if clock()>=started+600:
            raise RuntimeError('The original pair deadline expired during bootstrap.')
        code.append(_bootstrap_file(path))
    original_identity=next(row for row in code if row['path']==str(original/'driver_candidate.py'))
    if original_identity['sha256']!=ORIGINAL_DRIVER_SHA:
        raise ValueError('The reviewed original six-source contract changed.')
    if contract is None:
        contract = _load(original/'driver_candidate.py','_pair_original_comparison_contract')
    elif Path(contract.__file__).resolve()!=original/'driver_candidate.py':
        raise ValueError('Trusted fixture contract is not the original private source copy.')
    execution = _load(HERE/'execution_candidate.py','_pair_fixed_execution')
    for identity in code:
        contract.publication._identity(identity['path'],identity['sha256'],identity['bytes'])
    if clock()>=started+600:
        raise RuntimeError('The original pair deadline expired during helper loading.')
    return execution.run_fixed_plan(project_root, output_root=output_root,
        supervisor_guard=supervisor_guard, clock=clock, contract=contract,
        plan=PLAN, experiment=deepcopy(EXPERIMENT),
        extra_code_paths=(Path(__file__),Path(execution.__file__)),
        started_monotonic=started,bootstrap_code=code)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run',action='store_true')
    args = parser.parse_args(argv)
    if not args.run:
        parser.error('Explicit --run under the existing resource guard is required.')
    import psutil
    guard_path=ROOT/'scripts/run_guarded_check.py'
    guard_identity=_bootstrap_file(guard_path)
    enclosing=None
    for ancestor in psutil.Process().parents():
        try:
            if any(Path(part).name=='run_guarded_check.py'
                    and (Path(part)if Path(part).is_absolute()else Path(ancestor.cwd())/part).resolve()==guard_path
                    for part in ancestor.cmdline()):
                enclosing=(ancestor,ancestor.create_time())
                break
        except (psutil.NoSuchProcess,psutil.AccessDenied):
            continue
    if enclosing is None:
        raise RuntimeError('Actual project resource-guard ancestor is required.')
    if psutil.virtual_memory().available<1536*1024**2:
        raise RuntimeError('Insufficient readiness-pair launch headroom.')
    for name in ('HF_HUB_OFFLINE','TRANSFORMERS_OFFLINE','HF_HUB_DISABLE_TELEMETRY','DO_NOT_TRACK','PYTHONDONTWRITEBYTECODE'):
        os.environ[name]='1'
    process=psutil.Process()
    def guard():
        ancestor,birth=enclosing
        if not ancestor.is_running()or ancestor.create_time()!=birth:
            raise RuntimeError('The original enclosing resource guard is unavailable.')
        if _bootstrap_file(guard_path)!=guard_identity:
            raise RuntimeError('The original enclosing guard source changed.')
        rss=0
        for child in (process,*process.children(recursive=True)):
            try:rss+=child.memory_info().rss
            except psutil.NoSuchProcess:pass
        if rss>3072*1024**2 or psutil.virtual_memory().available<256*1024**2:
            raise RuntimeError('Readiness pair exceeded its original resource boundary.')
    folder=ROOT/'benchmarks/arabic-pair-readiness'/('pair-'+uuid.uuid4().hex)
    run_pair(ROOT,output_root=folder,supervisor_guard=guard)
    print(folder/'results.json')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
