"""Fixed read-only post-a9e0ace metadata cleanup validator; never deletes/writes."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys

ROOT = Path(r'C:\Users\Opera\Projects\DJAI')
METADATA = ROOT / '.runtime/cloud-reports'
COMMIT = 'a9e0acee9d25063980b5e9ba89d195d6e3c88641'
REMOTE = 'https://github.com/ahmadmhdnabilalzain-bot/djai-engine.git'
ALLOWLIST = ROOT / '.runtime/read-only-cleanup-a9e0ace.json'
ALLOWLIST_SIZE = 65936
ALLOWLIST_SHA = 'a4748e744800f1bd650189340b734969cf78cb634932329b39e4e4c11847979f'
RETAINED = ROOT / '.runtime/posta9-retained-snapshot.json'
RETAINED_SIZE = 10271
RETAINED_SHA = '26d411220856621052a6e44241fc6aaa1b67c45f5f32e3b4080dd8c7f43e67ba'


def fail(message):
    raise ValueError(message)


def stamp(info):
    return tuple(getattr(info, key) for key in
                 ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns'))


def physical(path):
    if not path.is_absolute() or path.resolve() != path:
        fail('Nonphysical absolute path: ' + str(path))
    for item in (path, *path.parents):
        info = item.lstat()
        if (stat.S_ISLNK(info.st_mode)
                or getattr(info, 'st_file_attributes', 0) & 0x400
                or not (stat.S_ISREG(info.st_mode) if item == path
                        else stat.S_ISDIR(info.st_mode))):
            fail('Nonphysical file/ancestor: ' + str(item))
    info = path.stat()
    if info.st_nlink != 1:
        fail('File has a link alias: ' + str(path))
    return info


def original_path(value):
    path = Path(value)
    if not path.is_absolute() or path.resolve() != path:
        fail('Invalid original path geometry.')
    try:
        relative = path.relative_to(METADATA)
    except ValueError:
        fail('Original path escaped fixed metadata root.')
    if not relative.parts or '..' in relative.parts:
        fail('Invalid original relative path.')
    return path


def counterpart_path(row):
    value = row['preserved_counterpart']
    if '\n' in value or '\r' in value:
        fail('Invalid counterpart command geometry.')
    path = ROOT / value
    if not path.is_absolute() or path.resolve() != path:
        fail('Invalid counterpart path geometry.')
    try:
        path.relative_to(ROOT / 'evidence/cloud/2026-10-07')
    except ValueError:
        fail('Counterpart escaped fixed evidence root.')
    return path


def verify_file(path, size, wanted, frozen=None, buffer=False):
    before = physical(path)
    if before.st_size != size:
        fail('Original file size differs: ' + str(path))
    if frozen is not None:
        expected = (frozen['st_dev'], frozen['st_ino'], frozen['bytes'],
                    frozen['st_mtime_ns'], frozen['st_ctime_ns'])
        if stamp(before) != expected or frozen['st_nlink'] != 1:
            fail('Frozen physical identity differs: ' + str(path))
    digest = hashlib.sha256()
    chunks = []
    remaining = size
    with path.open('rb') as stream:
        if stamp(os.fstat(stream.fileno())) != stamp(before):
            fail('File changed before read: ' + str(path))
        while remaining:
            chunk = stream.read(min(1024 * 1024, remaining))
            if not chunk:
                fail('Original file shortened: ' + str(path))
            remaining -= len(chunk)
            digest.update(chunk)
            if buffer:
                chunks.append(chunk)
        if stream.read(1) or stamp(os.fstat(stream.fileno())) != stamp(before):
            fail('Original file changed during read: ' + str(path))
    if stamp(physical(path)) != stamp(before) or digest.hexdigest() != wanted:
        fail('Original file identity/hash differs: ' + str(path))
    return b''.join(chunks) if buffer else None


def git(*args):
    result = subprocess.run(['git', *args], cwd=ROOT, check=True,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            timeout=30)
    if len(result.stdout) > 1024 * 1024:
        fail('Read-only Git response exceeded bound.')
    return result.stdout


def snapshot_gate(remote):
    if git('rev-parse', 'HEAD').decode().strip() != COMMIT:
        fail('Current HEAD differs from reviewed publication.')
    if git('remote', 'get-url', 'origin').decode().strip() != REMOTE:
        fail('Origin is not the reviewed private repository.')
    if git('rev-parse', 'refs/remotes/origin/main').decode().strip() != COMMIT:
        fail('Recorded origin/main differs from reviewed publication.')
    if remote:
        fields = git('ls-remote', '--exit-code', 'origin', 'refs/heads/main').split()
        if fields != [COMMIT.encode(), b'refs/heads/main']:
            fail('Actual remote main differs from reviewed publication.')


def load_packet():
    raw = verify_file(ALLOWLIST, ALLOWLIST_SIZE, ALLOWLIST_SHA, buffer=True)
    packet = json.loads(raw)
    retained = json.loads(verify_file(RETAINED, RETAINED_SIZE,
                                      RETAINED_SHA, buffer=True))
    rows = packet['candidate_files']
    if (len(rows) != 67 or packet['published_commit'] != COMMIT
            or packet['directories_allowed_for_deletion'] != []
            or len(retained['files']) != 23
            or retained['manifest_sha256'] != ALLOWLIST_SHA):
        fail('Fixed cleanup packet contract differs.')
    paths = [str(original_path(row['path'])) for row in rows]
    if len(set(paths)) != 67:
        fail('Duplicate cleanup paths.')
    retained_paths = {str(original_path(row['path'])) for row in retained['files']}
    if (retained_paths != {str(original_path(row['path']))
                          for row in packet['retained_files']}
            or set(paths) & retained_paths):
        fail('Retained/candidate path sets differ or overlap.')
    for row in rows:
        counterpart_path(row)
    return rows, retained['files']


def verify_retained(rows):
    for row in rows:
        verify_file(original_path(row['path']), row['bytes'], row['sha256'], row)


def verify_counterparts(rows):
    """Stream fixed immutable commit blobs; no extraction or file mutation."""
    process = subprocess.Popen(['git', 'cat-file', '--batch'], cwd=ROOT,
                               stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE)
    try:
        for row in rows:
            verify_file(counterpart_path(row), row['bytes'], row['sha256'])
            spec = COMMIT + ':' + row['preserved_counterpart']
            process.stdin.write(spec.encode('utf-8') + b'\n')
            process.stdin.flush()
            header = process.stdout.readline(256)
            fields = header.strip().split()
            if (len(fields) != 3 or fields[0].decode() != row['git_blob_sha1']
                    or fields[1] != b'blob' or fields[2] != str(row['bytes']).encode()
                    or not header.endswith(b'\n')):
                fail('Committed counterpart blob contract differs.')
            remaining = row['bytes']
            digest = hashlib.sha256()
            while remaining:
                chunk = process.stdout.read(min(1024 * 1024, remaining))
                if not chunk:
                    fail('Committed counterpart blob shortened.')
                remaining -= len(chunk)
                digest.update(chunk)
            if process.stdout.read(1) != b'\n' or digest.hexdigest() != row['sha256']:
                fail('Committed counterpart bytes differ.')
        process.stdin.close()
        if process.wait(timeout=30) != 0:
            fail('Read-only commit blob verification failed.')
    finally:
        if process.poll() is None:
            process.kill()
            process.wait(timeout=30)
        process.stdout.close()
        process.stderr.close()


def require_untracked(rows):
    for row in rows:
        relative = original_path(row['path']).relative_to(ROOT).as_posix()
        if git('ls-files', '--', relative):
            fail('A cleanup target is tracked: ' + relative)


def absent(path):
    # lstat finds dangling links too; absence cannot hide a substituted alias.
    try:
        path.lstat()
    except FileNotFoundError:
        for parent in path.parents:
            info = parent.lstat()
            if (not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode)
                    or getattr(info, 'st_file_attributes', 0) & 0x400):
                fail('Postflight original ancestor changed.')
        return
    fail('Candidate still exists after cleanup: ' + str(path))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('preflight', 'file', 'postflight'))
    parser.add_argument('--path')
    args = parser.parse_args()
    rows, retained = load_packet()
    if args.mode == 'file':
        if args.path is None:
            fail('File mode requires an exact frozen row path.')
        matches = [row for row in rows
                   if args.path in (row['path'], str(Path(row['path'])))]
        if len(matches) != 1:
            fail('Path is not an exact normalized frozen row.')
        rows = matches
    elif args.path is not None:
        fail('Path is only accepted in file mode.')
    snapshot_gate(remote=args.mode != 'file')
    require_untracked(rows)
    verify_retained(retained)
    verify_counterparts(rows)
    if args.mode == 'postflight':
        for row in rows:
            absent(original_path(row['path']))
    else:
        for row in rows:
            verify_file(original_path(row['path']), row['bytes'], row['sha256'], row)
    print(json.dumps({'status': 'complete_read_only', 'mode': args.mode,
                      'candidate_files_checked': len(rows), 'retained_files_checked': 23,
                      'published_commit': COMMIT, 'directory_allowance': 0,
                      'deletion_executed': False}, sort_keys=True))


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        print(json.dumps({'status': 'failed_closed', 'error_type': type(error).__name__,
                          'error': str(error)[:1500], 'deletion_executed': False}),
              file=sys.stderr)
        raise SystemExit(1)
