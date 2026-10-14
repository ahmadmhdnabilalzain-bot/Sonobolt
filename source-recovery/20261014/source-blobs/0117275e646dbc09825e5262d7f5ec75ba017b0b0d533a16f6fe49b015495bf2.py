"""Root-only offline dependency action, under the original unchanged guard.

No invocation has occurred. A failed action preserves partial installed state;
it never uninstalls, rolls back, retries, tunes decoder code or claims readiness.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import uuid

HERE = Path(__file__).resolve().parent
PREP = HERE.parent
ROOT = next(p for p in HERE.parents if (p / 'src/djai/__init__.py').is_file())


def check(path, row):
    p = Path(path)
    if p.is_symlink() or not p.is_file():
        raise ValueError('Regular fixed input required: ' + str(p))
    h = hashlib.sha256(); count = 0
    with p.open('rb') as stream:
        for block in iter(lambda: stream.read(1024**2), b''):
            h.update(block); count += len(block)
    if (count, h.hexdigest()) != (row['bytes'], row['sha256']):
        raise ValueError('Fixed input differs: ' + str(p))


def reference(path):
    p = Path(path); count = 0; h = hashlib.sha256()
    with p.open('rb') as stream:
        for block in iter(lambda: stream.read(1024**2), b''):
            count += len(block); h.update(block)
    return {'path': str(p), 'bytes': count, 'sha256': h.hexdigest()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--execute', action='store_true')
    args = ap.parse_args()
    if not args.execute:
        raise ValueError('Explicit root execution required; preparation performs no action.')
    if sys.prefix != str(ROOT / '.venv'):
        raise ValueError('Existing primary virtualenv required.')
    inputs = json.loads((HERE / 'RUN-INPUTS.json').read_bytes())
    for name, row in inputs['files'].items():
        check(ROOT / name, row)
    # This is the sole existing outer 600/3072 supervisor. No fresh child
    # deadline or per-stage 600-second allowance is created.
    import psutil
    parent = psutil.Process(os.getppid())
    command = parent.cmdline()
    guard = (ROOT / 'scripts/run_guarded_check.py').resolve()
    if not any(Path(a).resolve() == guard for a in command if 'run_guarded_check.py' in a):
        raise ValueError('Actual original resource guard must be the direct parent.')
    for package in ('Cython', 'wheel', 'pytest-runner', 'mido', 'madmom'):
        import importlib.metadata
        try:
            version = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError:
            continue
        raise ValueError('One-use original missing-dependency state changed: ' + package + '=' + version)
    nonce = uuid.uuid4().hex
    action = ROOT / '.runtime' / ('madmom-build-action-' + nonce)
    tree = ROOT / '.runtime' / ('madmom-code-only-27f032-' + nonce)
    action.mkdir(exist_ok=False)
    wheels = action / 'wheel'; wheels.mkdir()
    record = {'schema': 'offline-root-code-only-dependency-action-v1',
              'status': 'running', 'original_guard': str(guard),
              'original_guard_pid': parent.pid, 'original_guard_birth': parent.create_time(),
              'no_new_deadline': True, 'stages': [], 'runtime_admission': 'not_composed'}
    environment = dict(os.environ, PIP_NO_INDEX='1', PIP_DISABLE_PIP_VERSION_CHECK='1',
                       PYTHONDONTWRITEBYTECODE='1')

    def stage(name, argv):
        for file, row in inputs['files'].items():
            check(ROOT / file, row)
        entry = {'name': name, 'command': argv, 'returncode': None}
        record['stages'].append(entry)
        with (action / (name + '-stdout.txt')).open('xb') as output, \
             (action / (name + '-stderr.txt')).open('xb') as error:
            # The original outer sampled guard owns time, RSS and cleanup.
            result = subprocess.run(argv, cwd=ROOT, env=environment, stdin=subprocess.DEVNULL,
                                    stdout=output, stderr=error, check=False)
        entry['returncode'] = result.returncode
        for role in ('stdout', 'stderr'):
            p = action / (name + '-' + role + '.txt')
            entry[role] = reference(p)
        if result.returncode:
            raise RuntimeError('Actual dependency stage failed: ' + name)

    try:
        stage('source_prepare', [sys.executable, '-B', str(PREP / 'prepare_code_only_tree.py'),
                                '--archive', str(ROOT / inputs['archive']), '--destination', str(tree)])
        stage('independent_written_tree', [sys.executable, '-B', str(HERE / 'verify_written_tree.py'), str(tree)])
        stage('fixed_build_tools', [sys.executable, '-m', 'pip', 'install', '--no-deps', '--no-index',
                                   '--no-compile', *[str(ROOT / n) for n in inputs['fixed_wheels']]])
        stage('code_only_wheel', [sys.executable, '-m', 'pip', 'wheel', '--no-deps', '--no-index',
                                 '--no-build-isolation', '--wheel-dir', str(wheels), str(tree)])
        stage('built_wheel_inspection', [sys.executable, '-B', str(HERE / 'inspect_built_wheel.py'),
                                         str(wheels), str(tree)])
        selected = list(wheels.glob('*.whl'))
        if len(selected) != 1:
            raise ValueError('One inspected derivative wheel required.')
        inspection_raw = (wheels / 'WHEEL-INSPECTION.json').read_bytes()
        inspection = json.loads(inspection_raw)
        inspected = inspection['wheel']
        if (inspection['status'] != 'inspected_not_installed' or
                Path(inspected['path']).resolve() != selected[0].resolve()):
            raise ValueError('Selected install path differs from original wheel inspection.')
        check(selected[0], inspected)
        stage('install_inspected_wheel', [sys.executable, '-m', 'pip', 'install', '--no-deps', '--no-index',
                                         '--no-compile', str(selected[0])])
        check(selected[0], inspected)
        if (wheels / 'WHEEL-INSPECTION.json').read_bytes() != inspection_raw:
            raise ValueError('Original built wheel inspection changed during installation.')
        stage('mandatory_actual_abi_dbn', [sys.executable, '-B', str(HERE / 'probe_actual_dbn.py')])
        for name, row in inputs['files'].items():
            check(ROOT / name, row)
        record['status'] = 'dependency_action_completed_fresh_runtime_admission_required'
    except Exception as error:
        record['status'] = 'failed_partial_state_retained_no_readiness'
        record['error'] = {'type': type(error).__name__, 'message': str(error)}
    finally:
        with (action / 'ACTION.json').open('x', encoding='utf-8') as stream:
            json.dump(record, stream, sort_keys=True, indent=2, allow_nan=False)
    print(json.dumps({'status': record['status'], 'record': str(action / 'ACTION.json')}))
    return 1 if 'error' in record else 0


if __name__ == '__main__':
    sys.exit(main())
