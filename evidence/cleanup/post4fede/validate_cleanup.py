"""Read-only validator for the exact post-4fede 54-file metadata cleanup."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import stat
import subprocess
import sys

ROOT = Path(r'C:\Users\Opera\Projects\DJAI')
METADATA = ROOT / '.runtime/cloud-reports'
EVIDENCE = ROOT / 'evidence/cloud/2026-10-07'
PLAN = ROOT / '.runtime/cleanup-post4fede/read-only-allowlist.json'
PLAN_SIZE = 66114
PLAN_SHA = 'c430c539a8d7c7da443966ccfaa86a31523a0e5d5386b5588fc131218283840f'
COMMIT = '4fede71aaa46b19e81be8336c9481a3c019e14a4'
REMOTE = 'https://github.com/ahmadmhdnabilalzain-bot/djai-engine.git'


def canonical(value):
    if not isinstance(value, str) or any(x in value for x in ('\0', '\n', '\r')):
        raise ValueError('Invalid path text.')
    # PureWindowsPath normalizes repeated separators without touching the disk.
    # UNC/device paths, drive-relative paths and dot traversal are not accepted.
    windows = PureWindowsPath(value)
    if (not windows.is_absolute() or windows.drive.lower() != 'c:'
            or '..' in windows.parts or any(':' in x for x in windows.parts[1:])):
        raise ValueError('Only absolute fixed-drive nontraversing Windows paths are accepted.')
    path = Path(str(windows))
    if os.name != 'nt' or os.path.normcase(os.path.abspath(path)) != os.path.normcase(str(path)):
        raise ValueError('This fixed native Windows validator cannot run elsewhere.')
    return path


def confined(value, base):
    path = canonical(value)
    relative = path.relative_to(base)
    if not relative.parts:
        raise ValueError('A root directory is never a cleanup target.')
    return path


def physical(path, file=True):
    for item in (path, *path.parents):
        info = item.lstat()
        expected = stat.S_ISREG if item == path and file else stat.S_ISDIR
        if (stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & 0x400
                or not expected(info.st_mode)):
            raise ValueError('Linked/nonphysical member or ancestor: ' + str(item))
    info = path.lstat()
    if file and info.st_nlink != 1:
        raise ValueError('A file has an additional link alias: ' + str(path))
    return info


def stamp(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def verify(path, row, frozen=False, capture=False):
    before = physical(path)
    if (type(row['bytes']) is not int or not 0 <= row['bytes'] <= 16 * 1024**2
            or before.st_size != row['bytes']):
        raise ValueError('Frozen file size differs: ' + str(path))
    if frozen and (row['st_nlink'] != 1 or stamp(before) != (
            row['st_dev'], row['st_ino'], row['bytes'], row['st_mtime_ns'], row['st_ctime_ns'])):
        raise ValueError('Frozen physical stamp differs: ' + str(path))
    digest = hashlib.sha256()
    parts = []
    remaining = row['bytes']
    with path.open('rb') as stream:
        if stamp(os.fstat(stream.fileno())) != stamp(before):
            raise ValueError('Opened file differs from its original physical identity.')
        while remaining:
            data = stream.read(min(1024**2, remaining))
            if not data:
                raise ValueError('Frozen file shortened during verification.')
            remaining -= len(data)
            digest.update(data)
            if capture:
                parts.append(data)
        if stream.read(1) or stamp(os.fstat(stream.fileno())) != stamp(before):
            raise ValueError('Frozen file changed during verification.')
    if stamp(physical(path)) != stamp(before) or digest.hexdigest() != row['sha256']:
        raise ValueError('Frozen file bytes/physical identity differ: ' + str(path))
    fresh = dict(path=str(path), bytes=before.st_size, sha256=digest.hexdigest(),
                 st_dev=before.st_dev, st_ino=before.st_ino, st_nlink=before.st_nlink,
                 st_mtime_ns=before.st_mtime_ns, st_ctime_ns=before.st_ctime_ns)
    return (fresh, b''.join(parts)) if capture else fresh


def git(*args, bound=16 * 1024**2):
    value = subprocess.run(['git', *args], cwd=ROOT, check=True, timeout=30,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if len(value.stdout) > bound:
        raise ValueError('Read-only Git reply exceeded its fixed bound.')
    return value.stdout


def publication_gate(remote):
    if (git('rev-parse', 'HEAD').decode().strip() != COMMIT
            or git('rev-parse', 'refs/remotes/origin/main').decode().strip() != COMMIT
            or git('remote', 'get-url', 'origin').decode().strip() != REMOTE):
        raise ValueError('HEAD, recorded origin/main or private origin differ from the fixed publication.')
    if remote and git('ls-remote', '--exit-code', 'origin', 'refs/heads/main').split() != [
            COMMIT.encode(), b'refs/heads/main']:
        raise ValueError('Actual remote main differs from the fixed publication.')


def counterpart(row):
    relative = row['preserved_counterpart']
    if (not isinstance(relative, str) or any(c in relative for c in ('\0', '\n', '\r'))
            or PureWindowsPath(relative).is_absolute() or '..' in PureWindowsPath(relative).parts):
        raise ValueError('Invalid committed counterpart geometry.')
    return confined(str(ROOT / relative), EVIDENCE)


def verify_preservation(row):
    path = counterpart(row)
    fresh = verify(path, row)
    relative = path.relative_to(ROOT).as_posix()
    blob = row['git_blob_sha1']
    head = git('rev-parse', COMMIT + ':' + relative).decode().strip()
    index = git('ls-files', '--stage', '--', relative).decode().strip()
    fields, separator, indexed_path = index.partition('\t')
    values = fields.split()
    if (head != blob or not separator or indexed_path != relative or len(values) != 3
            or values[0] not in ('100644', '100755') or values[1:] != [blob, '0']):
        raise ValueError('Committed counterpart/index blob differs: ' + relative)
    if git('cat-file', '-s', blob).decode().strip() != str(row['bytes']):
        raise ValueError('Committed counterpart size differs.')
    raw = git('cat-file', 'blob', blob, bound=row['bytes'])
    if len(raw) != row['bytes'] or hashlib.sha256(raw).hexdigest() != row['sha256']:
        raise ValueError('Committed counterpart bytes differ.')
    # Git work must not mask a changed preserved worktree file.
    verify(path, fresh, frozen=True)
    return dict(original_path=str(confined(row['path'], METADATA)), counterpart=fresh,
                committed_blob_sha1=blob, index_matches=True)


def load_plan():
    _, raw = verify(PLAN, {'bytes': PLAN_SIZE, 'sha256': PLAN_SHA}, capture=True)
    packet = json.loads(raw)
    rows, retained = packet['candidate_files'], packet['retained_files']
    if (packet['published_commit'] != COMMIT or len(rows) != 54 or len(retained) != 27
            or packet['candidate_logical_bytes'] != 6991596
            or sum(row['bytes'] for row in rows) != 6991596
            or packet['directories_allowed_for_deletion'] != []
            or canonical(packet['fixed_root']) != ROOT
            or canonical(packet['fixed_metadata_root']) != METADATA):
        raise ValueError('Fixed cleanup packet shape differs.')
    candidate_paths = [confined(row['path'], METADATA) for row in rows]
    retained_paths = [confined(row['path'], METADATA) for row in retained]
    if (len(set(candidate_paths)) != 54 or len(set(retained_paths)) != 27
            or set(candidate_paths) & set(retained_paths)):
        raise ValueError('Duplicate/overlapping candidate and protected retained path sets.')
    for row in rows:
        counterpart(row)
    return rows, retained


def require_untracked(rows):
    for row in rows:
        relative = confined(row['path'], METADATA).relative_to(ROOT).as_posix()
        if git('ls-files', '--', relative):
            raise ValueError('A cleanup original is tracked: ' + relative)


def absent(path):
    try:
        path.lstat()
    except FileNotFoundError:
        physical(path.parent, file=False)
        return
    raise ValueError('A candidate still exists or was replaced after deletion: ' + str(path))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('preflight', 'check-one', 'postflight'))
    parser.add_argument('--path')
    args = parser.parse_args()
    rows, retained = load_plan()
    if args.mode == 'check-one':
        if args.path is None:
            raise ValueError('check-one requires an exact frozen path.')
        wanted = confined(args.path, METADATA)
        rows = [row for row in rows if confined(row['path'], METADATA) == wanted]
        if len(rows) != 1:
            raise ValueError('Path is not one of the exact 54 candidate rows.')
    elif args.path is not None:
        raise ValueError('--path is accepted only by check-one.')
    publication_gate(remote=args.mode != 'check-one')
    require_untracked(rows)
    protected = [verify(confined(row['path'], METADATA), row, frozen=True) for row in retained]
    preservation = [verify_preservation(row) for row in rows]
    checked = []
    for row in rows:
        path = confined(row['path'], METADATA)
        if args.mode == 'postflight':
            absent(path)
            checked.append({'path': str(path), 'absent': True})
        else:
            checked.append(verify(path, row, frozen=True))
    publication_gate(remote=False)
    # Final callback-free original retained/plan checks follow all Git observers.
    protected = [verify(confined(row['path'], METADATA), row, frozen=True) for row in retained]
    verify(PLAN, {'bytes': PLAN_SIZE, 'sha256': PLAN_SHA})
    print(json.dumps(dict(schema='djai.post4fede-cleanup-check.v1', status='complete_read_only',
                         mode=args.mode, published_commit=COMMIT, plan_sha256=PLAN_SHA,
                         directory_allowance=0, deletion_executed=False,
                         candidates=checked, preserved_counterparts=preservation,
                         retained_files=protected), sort_keys=True))


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        print(json.dumps({'status': 'failed_closed', 'error_type': type(error).__name__,
                          'error': str(error)[:1500], 'deletion_executed': False}), file=sys.stderr)
        raise SystemExit(1)
