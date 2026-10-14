"""Read-only discovery followed by the unchanged exact-run qualifier.

No dispatch, re-run, check update or merge. Push bootstrap initially fails closed.
"""
import argparse
from datetime import datetime
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import urllib.parse

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
REPO = 'ahmadmhdnabilalzain-bot/djai-engine'
VERIFY_PATH = '.github/workflows/verify.yml'
QUALIFY_PATH = '.github/workflows/qualify-integration.yml'
WRAPPER_PATH = 'development/pyin-production-ci-candidate/discover_and_qualify.py'
ORIGINAL_PATH = 'development/pyin-production-ci-candidate/qualify.py'
POLICY_PATH = 'development/pyin-production-ci-candidate/POLICY.json'
ORIGINAL_SHA = '08da184b7182cd690fb3bc1208e6d74b295edfc8c1348bc5dc500310bdc68e10'  # Root binds only after final independent source review.
POLICY_SHA = '31db93b6dc78deae428779cb34080d12625244e7eca49a32c4a03dd9e914f172'  # Pending final policy/association; never executes as drafted.
MAX_JSON = 8 * 1024**2


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def positive_integer(value):
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def select_latest(page, expected_sha):
    """Never filter by success or fall back to an older passing run."""
    require(re.fullmatch('[0-9a-f]{40}', expected_sha) is not None, 'Exact SHA required.')
    rows = page.get('workflow_runs')
    count = page.get('total_count')
    require(isinstance(rows, list) and isinstance(count, int) and not isinstance(count, bool)
            and 0 <= count <= 100 and count == len(rows), 'Discovery is truncated or invalid.')
    require(all(isinstance(row, dict) and positive_integer(row.get('id')) for row in rows)
            and len({row['id'] for row in rows}) == len(rows), 'Discovery contains duplicate or invalid runs.')
    matching = [row for row in rows if row.get('head_sha') == expected_sha
                and row.get('event') == 'workflow_dispatch' and row.get('path') == VERIFY_PATH
                and row.get('repository', {}).get('full_name') == REPO]
    require(matching, 'No exact-head selected verification run exists.')
    def order(row):
        require(isinstance(row.get('created_at'), str), 'Run creation timestamp is missing.')
        created = datetime.fromisoformat(row['created_at'].replace('Z', '+00:00'))
        require(created.tzinfo is not None, 'Run creation timestamp is not absolute.')
        return created, row['id']
    latest = max(matching, key=order)
    require(positive_integer(latest.get('run_attempt')), 'Original run attempt is invalid.')
    require(latest.get('status') == 'completed' and latest.get('conclusion') == 'success',
            'Latest exact-head verification is not completed success; older success cannot qualify.')
    return latest


def physical(path):
    require(path.is_absolute() and path.resolve() == path, 'Code authority path is aliased.')
    parents = []
    for parent in reversed(path.parents):
        value = parent.lstat()
        require(stat.S_ISDIR(value.st_mode) and not stat.S_ISLNK(value.st_mode)
                and not getattr(value, 'st_file_attributes', 0) & 0x400, 'Code ancestor is aliased.')
        parents.append((str(parent), value.st_dev, value.st_ino))
    value = path.lstat()
    require(stat.S_ISREG(value.st_mode) and value.st_nlink == 1
            and not getattr(value, 'st_file_attributes', 0) & 0x400
            and 0 <= value.st_size <= MAX_JSON, 'Code authority is not a bounded original regular file.')
    return (value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns, value.st_ctime_ns), tuple(parents)


def admit_file(path, committed):
    before = physical(path)
    raw = path.read_bytes()
    require(raw == committed, 'Working authority differs from committed original: ' + path.name)
    require(physical(path) == before, 'Code authority changed during admission.')
    return raw, before


def git(*args):
    value = subprocess.run(['git', *args], cwd=ROOT, stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, timeout=60, check=False)
    require(value.returncode == 0 and len(value.stdout) <= MAX_JSON, 'Read-only Git authority lookup failed.')
    return value.stdout


def bind_sources(expected_sha):
    require(git('rev-parse', 'HEAD').decode().strip() == expected_sha, 'Bootstrap checkout SHA differs.')
    require(Path(__file__).resolve() == ROOT / WRAPPER_PATH, 'Bootstrap script origin differs.')
    retained = {}
    for name in [WRAPPER_PATH, ORIGINAL_PATH, POLICY_PATH, QUALIFY_PATH]:
        retained[name] = admit_file(ROOT / name, git('show', expected_sha + ':' + name))
    require(digest(retained[ORIGINAL_PATH][0]) == ORIGINAL_SHA
            and digest(retained[POLICY_PATH][0]) == POLICY_SHA, 'Reviewed original qualifier or policy changed.')
    return retained


def recheck_sources(expected_sha, retained):
    require(git('rev-parse', 'HEAD').decode().strip() == expected_sha, 'Bootstrap checkout changed.')
    for name, (raw, stamp) in retained.items():
        require(physical(ROOT / name) == stamp and (ROOT / name).read_bytes() == raw
                and physical(ROOT / name) == stamp, 'Retained bootstrap authority changed: ' + name)


def original_api(retained):
    """Reuse the reviewed stdlib-only GET client after original code admission."""
    require((ROOT / ORIGINAL_PATH).read_bytes() == retained[ORIGINAL_PATH][0], 'Qualifier buffer changed before load.')
    spec = importlib.util.spec_from_file_location('reviewed_original_merge_qualifier', ROOT / ORIGINAL_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    require((ROOT / ORIGINAL_PATH).read_bytes() == retained[ORIGINAL_PATH][0], 'Qualifier buffer changed after load.')
    return module.GitHub(os.environ.get('GITHUB_TOKEN'))


def discovery(api, expected_sha):
    query = urllib.parse.urlencode({'event': 'workflow_dispatch', 'head_sha': expected_sha,
                                    'per_page': 100, 'page': 1})
    page = api.json('actions/runs?' + query)
    selected = select_latest(page, expected_sha)
    original = api.json('actions/runs/' + str(selected['id']))
    for key in ['id', 'head_sha', 'path', 'event', 'status', 'conclusion', 'run_attempt', 'created_at']:
        require(original.get(key) == selected.get(key), 'Discovered run differs from original run detail.')
    require(original.get('repository', {}).get('full_name') == REPO, 'Original run repository differs.')
    return original


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--expected-sha', required=True)
    args = parser.parse_args()
    record = {'schema': 'exact-head-qualification-bootstrap-v1', 'status': 'unqualified',
              'expected_sha': args.expected_sha, 'dispatch_performed': False, 'rerun_performed': False,
              'merge_performed': False}
    try:
        require(args.expected_sha == os.environ.get('GITHUB_SHA') and re.fullmatch('[0-9a-f]{40}', args.expected_sha),
                'Bootstrap must use its original workflow SHA.')
        require(os.environ.get('GITHUB_REPOSITORY') == REPO
                and os.environ.get('GITHUB_EVENT_NAME') in {'push', 'workflow_dispatch'}, 'Bootstrap event/repository differs.')
        retained = bind_sources(args.expected_sha)
        api = original_api(retained)
        recheck_sources(args.expected_sha, retained)
        selected = discovery(api, args.expected_sha)
        record['selected_run'] = {key: selected[key] for key in
                                  ['id', 'head_sha', 'path', 'event', 'status', 'conclusion', 'run_attempt', 'created_at']}
        command = [sys.executable, '-B', str(ROOT / ORIGINAL_PATH), '--verification-run-id', str(selected['id']),
                   '--expected-sha', args.expected_sha, '--qualification-sha', args.expected_sha,
                   '--output', str(ROOT / 'verification/merge-qualification.json')]
        result = subprocess.run(command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                timeout=780, check=False)
        record['original_qualifier_returncode'] = result.returncode
        record['original_qualifier_streams'] = {role: {'bytes': len(raw), 'sha256': digest(raw)}
                                               for role, raw in [('stdout', result.stdout), ('stderr', result.stderr)]}
        require(result.returncode == 0, 'Original exact-run qualifier failed; no bootstrap relaxation.')
        output = ROOT / 'verification/merge-qualification.json'
        output_stamp = physical(output)
        raw = output.read_bytes()
        require(physical(output) == output_stamp and len(raw) <= MAX_JSON, 'Original qualification receipt changed.')
        qualified = json.loads(raw)
        require(qualified.get('status') == 'verified_selected_software_scope'
                and qualified.get('expected_sha') == args.expected_sha
                and qualified.get('verification_run_id') == selected['id']
                and qualified.get('qualification', {}).get('verification_attempt') == selected['run_attempt'],
                'Original qualifier outcome association differs.')
        latest = discovery(api, args.expected_sha)
        require(latest == selected, 'Latest exact-head verification changed during qualification.')
        recheck_sources(args.expected_sha, retained)
        require(physical(output) == output_stamp and output.read_bytes() == raw and physical(output) == output_stamp,
                'Original qualification receipt changed during terminal proof.')
        record['original_qualification'] = {'bytes': len(raw), 'sha256': digest(raw)}
        record['retained_code'] = {name: {'bytes': len(row[0]), 'sha256': digest(row[0])}
                                   for name, row in retained.items()}
        record['status'] = 'verified_original_selected_software_scope'
    except Exception as error:
        record['error'] = {'type': type(error).__name__,
                           'message': str(error) if isinstance(error, ValueError) else 'Bootstrap qualification failed.'}
    folder = ROOT / 'verification'
    folder.mkdir(exist_ok=True)
    with (folder / 'qualification-bootstrap.json').open('xb') as stream:
        stream.write((json.dumps(record, indent=2, allow_nan=False) + '\n').encode())
    print(json.dumps({'status': record['status'], 'expected_sha': args.expected_sha}))
    return 0 if record['status'] == 'verified_original_selected_software_scope' else 1


if __name__ == '__main__':
    sys.exit(main())
