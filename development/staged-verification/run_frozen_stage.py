"""Bind one staged pytest invocation to copied before/after file identities.

Invoke beneath the resource/process-tree guard. This standard-library wrapper
does not provide hard resource supervision, dependency isolation or inference.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import uuid


ROOT = Path(__file__).resolve().parents[2]
PRODUCTION = ROOT / 'src' / 'djai'


def file_identity(path):
    value = hashlib.sha256()
    size = 0
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            value.update(block)
            size += len(block)
    return {'sha256': value.hexdigest(), 'bytes': size}


def atomic_receipt(path, value):
    temporary = path.with_name(path.name + '.' + uuid.uuid4().hex + '.tmp')
    try:
        with temporary.open('w', encoding='utf-8', newline='\n') as stream:
            json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
            stream.write('\n')
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def contained_file(value):
    path = Path(value)
    if not path.is_absolute():
        path = ROOT / path
    path = path.resolve()
    if not path.is_relative_to(ROOT) or not path.is_file():
        raise ValueError('Frozen input must be a regular file inside the project: ' + str(path))
    return path


def production_inventory():
    if not PRODUCTION.is_dir():
        raise ValueError('Production source inventory is unavailable.')
    values = sorted(PRODUCTION.rglob('*.py'), key=lambda path: str(path.relative_to(ROOT)))
    return [contained_file(path) for path in values]


def snapshot(path, destination):
    before = file_identity(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with path.open('rb') as source, destination.open('xb') as target:
        shutil.copyfileobj(source, target, length=1024 * 1024)
        target.flush()
        os.fsync(target.fileno())
    copied = file_identity(destination)
    after = file_identity(path)
    if before != copied or before != after:
        raise ValueError('Frozen input changed while its copy was made: ' + str(path))
    return {'path': str(path), 'relative_path': str(path.relative_to(ROOT)),
            'copy_path': str(destination), **before}


def recheck(rows, expected_production):
    failures = []
    observed = {}
    try:
        current = [str(path) for path in production_inventory()]
        if current != expected_production:
            failures.append({'kind': 'production_inventory_changed', 'before': expected_production,
                             'after': current})
    except (OSError, ValueError) as error:
        failures.append({'kind': 'production_inventory_unavailable', 'error': str(error)[:2000]})
    for row in rows:
        for name in ('path', 'copy_path'):
            path = Path(row[name])
            try:
                identity = file_identity(path)
                observed[str(path)] = identity
                if identity != {'sha256': row['sha256'], 'bytes': row['bytes']}:
                    failures.append({'kind': 'identity_changed', 'role': name, 'path': str(path),
                                     'before': {'sha256': row['sha256'], 'bytes': row['bytes']},
                                     'after': identity})
            except OSError as error:
                failures.append({'kind': 'identity_unavailable', 'role': name, 'path': str(path),
                                 'error': str(error)[:2000]})
    return observed, failures


def hidden_process_options():
    if os.name != 'nt':
        return {}
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = 0
    return {'startupinfo': startup, 'creationflags': subprocess.CREATE_NO_WINDOW}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage-file', action='append', required=True,
                        help='Exact staged source/test/input file to bind; repeat for every relevant file.')
    parser.add_argument('--output-root', default=str(ROOT / '.runtime' / 'verification-stage'))
    parser.add_argument('pytest_arguments', nargs=argparse.REMAINDER,
                        help='After --, exact pytest selectors/options; no shell command is accepted.')
    args = parser.parse_args()
    requested = args.pytest_arguments[1:] if args.pytest_arguments[:1] == ['--'] else args.pytest_arguments
    if not requested:
        parser.error('Provide explicit pytest arguments/selectors after --.')
    folder = Path(args.output_root).resolve() / ('frozen-stage-' + uuid.uuid4().hex)
    if not folder.is_relative_to(ROOT / '.runtime'):
        parser.error('Verification output must stay inside the project .runtime directory.')
    folder.mkdir(parents=True, exist_ok=False)
    receipt_path = folder / 'result.json'
    command = [sys.executable, '-m', 'pytest', *requested]
    result = {
        'receipt_schema_version': 'frozen-stage-verification-v1', 'status': 'preparing',
        'created_at_utc': datetime.now(timezone.utc).isoformat(),
        'manifest_path': str(receipt_path), 'project_root': str(ROOT),
        'requested_stage_files': list(args.stage_file), 'requested_pytest_arguments': requested,
        'command': command, 'working_directory': str(ROOT),
        'python': {'path': sys.executable, 'version': sys.version},
        'stdout_path': str(folder / 'stdout.txt'), 'stderr_path': str(folder / 'stderr.txt'),
        'coverage': {
            'bound': 'Explicit staged files, this wrapper, recursive production Python inventory and copied bytes.',
            'hard_supervision': 'Required enclosing run_guarded_check; not enforced or verified by this wrapper.',
            'dependencies': 'Imported packages, configuration and media are not frozen unless supplied as explicit files.',
            'test_scope': 'The requested pytest invocation and identity checks; no musical or product acceptance follows.',
            'forced_termination': 'An outer forced stop can leave this receipt running; the outer guard outcome remains authoritative.',
        },
        'frozen_files': [],
    }
    rows = result['frozen_files']
    expected_production = None
    process = None
    exit_code = 1
    try:
        atomic_receipt(receipt_path, result)
        stages = [contained_file(value) for value in args.stage_file]
        production = production_inventory()
        expected_production = [str(path) for path in production]
        result['production_inventory_before'] = expected_production
        # Retain role labels even when an explicit source is already automatic.
        roles = {}
        for role, paths in [('staged', stages), ('wrapper', [contained_file(__file__)]), ('production', production)]:
            for path in paths:
                roles.setdefault(path, []).append(role)
        for path in sorted(roles, key=str):
            row = snapshot(path, folder / 'frozen' / path.relative_to(ROOT))
            row['roles'] = roles[path]
            rows.append(row)
        observed, failures = recheck(rows, expected_production)
        if failures:
            result.update(identities_after=observed, identity_failures=failures)
            raise ValueError('Input identity changed before pytest launch.')
        result.update(status='running', python={**result['python'], **file_identity(sys.executable)})
        atomic_receipt(receipt_path, result)
        environment = dict(os.environ, PYTHONUTF8='1', PYTHONIOENCODING='utf-8')
        with Path(result['stdout_path']).open('xb') as output, Path(result['stderr_path']).open('xb') as error:
            process = subprocess.Popen(command, cwd=ROOT, env=environment, stdin=subprocess.DEVNULL,
                                       stdout=output, stderr=error, **hidden_process_options())
            result['child_pid'] = process.pid
            atomic_receipt(receipt_path, result)
            result['returncode'] = process.wait()
        result['status'] = 'checking_identities'
        atomic_receipt(receipt_path, result)
        observed, failures = recheck(rows, expected_production)
        result.update(identities_after=observed, identity_failures=failures,
                      stdout_identity=file_identity(result['stdout_path']),
                      stderr_identity=file_identity(result['stderr_path']))
        if failures:
            result.update(status='failed', failure_kind='frozen_identity_changed')
        elif result['returncode'] != 0:
            result.update(status='failed', failure_kind='pytest_failed')
        else:
            result.update(status='complete', frozen_identities_unchanged=True)
            exit_code = 0
    except BaseException as error:
        result.update(status='failed', failure_kind='wrapper_failure',
                      error={'type': type(error).__name__, 'message': str(error)[:2000]})
    finally:
        # The enclosing tree guard owns descendant cleanup and hard deadlines.
        # Stop our direct child via its Popen handle if wrapper I/O was interrupted.
        if process is not None and process.poll() is None:
            try:
                process.kill()
                process.wait(timeout=5)
            except (OSError, subprocess.TimeoutExpired) as error:
                result.update(status='failed', failure_kind='direct_child_cleanup_failed',
                              cleanup_error={'type': type(error).__name__, 'message': str(error)[:2000]})
                exit_code = 1
        for name in ('stdout', 'stderr'):
            path = Path(result[name + '_path'])
            try:
                if path.is_file():
                    result[name + '_identity'] = file_identity(path)
            except OSError as error:
                result.update(status='failed', failure_kind='log_identity_unavailable',
                              error={'type': type(error).__name__, 'message': str(error)[:2000]})
        # Bind final identities after output hashing and any cleanup, rather
        # than publishing an earlier successful identity sample.
        if expected_production is not None:
            observed, failures = recheck(rows, expected_production)
            result.update(identities_after=observed, identity_failures=failures,
                          frozen_identities_unchanged=not failures)
            if failures:
                result.update(status='failed', failure_kind='frozen_identity_changed')
        if result['status'] != 'complete':
            exit_code = 1
        result['finished_at_utc'] = datetime.now(timezone.utc).isoformat()
        result['result_semantic_sha256'] = hashlib.sha256(json.dumps(
            result, sort_keys=True, separators=(',', ':'), ensure_ascii=False,
            allow_nan=False).encode('utf-8')).hexdigest()
        try:
            atomic_receipt(receipt_path, result)
        except OSError as error:
            result.update(status='failed', failure_kind='receipt_persistence_failed',
                          persistence_error={'type': type(error).__name__, 'message': str(error)[:2000]})
            exit_code = 1
            # Storage failure cannot guarantee a durable final receipt. Retain
            # the last saved state and expose the final failure to the guard log.
            print(json.dumps(result, ensure_ascii=True, allow_nan=False), file=sys.stderr)
    print(json.dumps({'status': result['status'], 'manifest_path': str(receipt_path)}, ensure_ascii=False))
    return exit_code


if __name__ == '__main__':
    raise SystemExit(main())
