"""Future CI only: execute one admitted command once; no dispatch or retries."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SCOPES = {'library_sixteen', 'library_twenty', 'process_six', 'process_twenty'}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def stamp(path):
    ancestry = []
    for parent in path.parents:
        value = parent.lstat()
        require(parent.is_dir() and not parent.is_symlink(), 'Linked CI authority ancestor.')
        ancestry.append((str(parent), value.st_dev, value.st_ino))
    value = path.lstat()
    require(path.is_file() and not path.is_symlink() and value.st_nlink == 1
            and value.st_size <= 1024 * 1024, 'CI authority is not an original bounded file.')
    return (value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns,
            value.st_ctime_ns, tuple(ancestry))


def retain(path):
    original = stamp(path)
    raw = path.read_bytes()
    require(stamp(path) == original, 'Original CI authority changed.')
    return raw, original


def reprove(retained):
    for path, (raw, original) in retained.items():
        require(stamp(path) == original and path.read_bytes() == raw
                and stamp(path) == original, 'Retained CI authority changed.')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--scope', choices=sorted(SCOPES), required=True)
    parser.add_argument('--expected-sha', required=True)
    parser.add_argument('--associate', action='store_true')
    args = parser.parse_args()
    require(str(ROOT) == '/workspaces/djai-engine'
            and re.fullmatch('[0-9a-f]{40}', args.expected_sha)
            and args.expected_sha == os.environ['GITHUB_SHA'], 'Exact original container/SHA required.')
    def git(*arguments):
        result = subprocess.run(['git', *arguments], cwd=ROOT, capture_output=True, timeout=60)
        require(result.returncode == 0 and len(result.stdout) <= 1024 * 1024, 'Original committed authority lookup failed.')
        return result.stdout
    require(git('rev-parse', 'HEAD').decode().strip() == args.expected_sha, 'Checkout SHA differs.')
    retained = {}
    for path in [Path(__file__).resolve(), HERE / 'POLICY.json',
                 ROOT / '.github/workflows/verify.yml']:
        retained[path] = retain(path)
        require(retained[path][0] == git('show', args.expected_sha + ':' + path.relative_to(ROOT).as_posix()),
                'Working CI invocation code/policy/workflow differs from commit.')
    policy = json.loads(retained[HERE / 'POLICY.json'][0])
    manifest_ref = policy['adjacent_publication_manifest']
    manifest_path = ROOT / manifest_ref['path']
    retained[manifest_path] = retain(manifest_path)
    require(len(retained[manifest_path][0]) == manifest_ref['bytes']
            and hashlib.sha256(retained[manifest_path][0]).hexdigest() == manifest_ref['sha256'],
            'Reviewed adjacent manifest changed.')
    admission = ROOT / 'verification' / ('adjacent-' + args.scope + '-admission.json')
    retained[admission] = retain(admission)
    raw = retained[admission][0]; value = json.loads(raw)
    github = {'run_id': int(os.environ['GITHUB_RUN_ID']), 'run_attempt': int(os.environ['GITHUB_RUN_ATTEMPT']),
              'head_sha': args.expected_sha, 'repository': os.environ['GITHUB_REPOSITORY']}
    require(value['schema'] == 'adjacent-set-fresh-ci-admission-v1'
            and value['status'] == 'source_admitted_not_executed'
            and value['github'] == github and value['scope'] == args.scope
            and value['manifest'] == manifest_ref, 'Actual prepared CI occurrence differs.')
    argv = value['command']
    require(argv[:6] == [str(ROOT / '.venv/bin/python'), '-B', str(ROOT / 'scripts/run_guarded_check.py'),
                         '--minimum-launch-mib', '1536', '--'], 'Original parent guard required.')
    expected = policy['adjacent_scopes'][args.scope]['node_ids']
    child = argv[6:]
    require(child[:5] == [str(ROOT / '.venv/bin/python'), '-B', '-m', 'pytest', '-q']
            and child[5].startswith('--basetemp=')
            and re.fullmatch('/tmp/djai-adjacent-ci-' + args.scope + '-[0-9a-f]{32}', child[5].removeprefix('--basetemp='))
            and child[6:-1] == expected
            and child[-1] == '--junitxml=verification/adjacent-' + args.scope + '-tests.xml',
            'Original exact scoped command changed.')
    require(value['limits'] == {'deadline_seconds': 600, 'process_tree_mib': 3072,
                               'available_floor_mib': 256, 'minimum_launch_mib': 1536}
            and value['expected_cases'] == policy['adjacent_scopes'][args.scope]['case_ids']
            and value['environment'] == {'PYTHONPATH': 'src', 'PYTHONDONTWRITEBYTECODE': '1',
                                        'OMP_NUM_THREADS': '2', 'OPENBLAS_NUM_THREADS': '2', 'MKL_NUM_THREADS': '2'},
            'Prepared original limits/cases/environment changed.')
    for key, expected_value in value['environment'].items():
        require(os.environ.get(key) == expected_value, 'Prepared numerical environment differs.')
    if args.associate:
        invocation_path = ROOT / 'verification' / ('adjacent-' + args.scope + '-invocation.json')
        retained[invocation_path] = retain(invocation_path)
        invocation = json.loads(retained[invocation_path][0])
        require(invocation['github'] == github and invocation['scope'] == args.scope
                and invocation['parent_command'] == argv and invocation['parent_returncode'] == 0
                and invocation['admission'] == {'path': str(admission), 'bytes': len(raw),
                                                'sha256': hashlib.sha256(raw).hexdigest()},
                'Actual invocation does not bind this prepared occurrence.')
        guard = invocation['guard']
        require(re.fullmatch(r'/workspaces/djai-engine/\.runtime/verification/guarded-[0-9a-f]{32}/result.json', guard['path']),
                'Actual guard path is not a finite original leaf.')
        retained[Path(guard['path'])] = retain(Path(guard['path']))
        require(len(retained[Path(guard['path'])][0]) == guard['bytes']
                and hashlib.sha256(retained[Path(guard['path'])][0]).hexdigest() == guard['sha256'],
                'Original invocation guard bytes changed.')
        helper = ROOT / 'development/pyin-production-ci-candidate/prepare_current_ci.py'
        retained[helper] = retain(helper)
        require(retained[helper][0] == git('show', args.expected_sha + ':' + helper.relative_to(ROOT).as_posix()),
                'Terminal association helper differs from commit.')
        reprove(retained)
        finish = [str(ROOT / '.venv/bin/python'), '-I', '-B', str(helper),
                  '--manifest-sha256', manifest_ref['sha256'], 'finish',
                  '--admission', admission.relative_to(ROOT).as_posix(),
                  '--admission-sha256', hashlib.sha256(raw).hexdigest(),
                  '--guard', Path(guard['path']).relative_to(ROOT).as_posix(),
                  '--xml', 'verification/adjacent-' + args.scope + '-tests.xml',
                  '--output', 'verification/adjacent-' + args.scope + '-terminal.json']
        result = subprocess.run(finish, cwd=ROOT, capture_output=True, timeout=300, shell=False)
        require(result.returncode == 0, 'Original terminal association failed.')
        reprove(retained)
        require(git('rev-parse', 'HEAD').decode().strip() == args.expected_sha, 'Commit changed during association.')
        return
    before = {p.name for p in (ROOT / '.runtime/verification').glob('guarded-*')}
    reprove(retained)
    # 650 bounds only waiting for the original600 guard and its bounded cleanup;
    # it cannot extend/reset the child's original numerical grant.
    result = subprocess.run(argv, cwd=ROOT, capture_output=True, timeout=650, shell=False)
    require(len(result.stdout) <= 1024 * 1024 and len(result.stderr) <= 1024 * 1024,
            'Guard parent diagnostics exceed bounded metadata budget.')
    for role, body in [('parent-stdout', result.stdout), ('parent-stderr', result.stderr)]:
        with (ROOT / 'verification' / ('adjacent-' + args.scope + '-' + role + '.txt')).open('xb') as stream:
            stream.write(body)
    require(result.returncode == 0, 'Original scoped guard failed; diagnostics remain retained.')
    spelling = result.stdout.decode('utf-8').strip()
    require(re.fullmatch(r'/workspaces/djai-engine/\.runtime/verification/guarded-[0-9a-f]{32}/result.json', spelling),
            'Original guard did not return one explicit new result path.')
    guard_path = Path(spelling)
    require(guard_path.parent.name not in before, 'Historical guard cannot be substituted for this invocation.')
    retained[guard_path] = retain(guard_path)
    actual = json.loads(retained[guard_path][0])
    require(actual['status'] == 'complete' and actual['returncode'] == 0
            and actual['source_inventory_unchanged'] is True and actual['command'] == child,
            'Original scoped guard is not complete.')
    reprove(retained)
    require(git('rev-parse', 'HEAD').decode().strip() == args.expected_sha, 'Checkout changed during scope.')
    record = {'schema': 'adjacent-set-ci-original-invocation-v1', 'status': 'original_guard_returned_zero',
              'github': github, 'scope': args.scope, 'parent_command': argv,
              'admission': {'path': str(admission), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()},
              'guard': {'path': str(guard_path), 'bytes': len(retained[guard_path][0]),
                        'sha256': hashlib.sha256(retained[guard_path][0]).hexdigest()},
              'parent_returncode': result.returncode,
              'parent_streams': {role: {'bytes': len(body), 'sha256': hashlib.sha256(body).hexdigest()}
                                for role, body in [('stdout', result.stdout), ('stderr', result.stderr)]},
              'qualification': 'Terminal association and server-side qualification remain required.'}
    destination = ROOT / 'verification' / ('adjacent-' + args.scope + '-invocation.json')
    payload = (json.dumps(record, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()
    # Capture original ancestry before creating a leaf; never acquire ownership
    # from a replacement after a fallible publication/readback boundary.
    parents = tuple((str(path), path.lstat().st_dev, path.lstat().st_ino) for path in destination.parents)
    descriptor = None; owner = None
    try:
        descriptor = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        opened = os.fstat(descriptor); owner = (opened.st_dev, opened.st_ino)
        require(stat.S_ISREG(opened.st_mode) and opened.st_nlink == 1, 'Original exclusive receipt FD required.')
        require(tuple((str(path), path.lstat().st_dev, path.lstat().st_ino) for path in destination.parents) == parents,
                'Original receipt ancestors changed.')
        with os.fdopen(descriptor, 'wb') as stream:
            descriptor = None; stream.write(payload); stream.flush(); os.fsync(stream.fileno())
        retained[destination] = retain(destination)
        require(retained[destination][1][:2] == owner and retained[destination][0] == payload
                and retained[destination][1][-1] == parents, 'Original owned receipt changed during readback.')
        require(git('rev-parse', 'HEAD').decode().strip() == args.expected_sha, 'Commit changed after invocation.')
        reprove(retained)
        print(json.dumps({'scope': args.scope, 'status': record['status'], 'guard': spelling}, sort_keys=True))
    except BaseException:
        try:
            now = stamp(destination)
            if owner is not None and now[:2] == owner and now[-1] == parents:
                destination.unlink()
        except (OSError, ValueError):
            pass
        raise
    finally:
        if descriptor is not None:
            os.close(descriptor)


if __name__ == '__main__':
    main()
