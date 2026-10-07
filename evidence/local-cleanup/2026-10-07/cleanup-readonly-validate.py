"""Read-only frozen cleanup validation. Does not delete, install or import DJAI."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys

ROOT = Path(r'C:\Users\Opera\Projects\DJAI')
MANIFEST = ROOT / '.runtime/cleanup-allowlist-20261007.json'
MANIFEST_SHA = '518b2f7709618ed2d5e29b31827b57ecbabd65ce9e150eb9860cb56ebbc95d61'
COMMIT = 'b996fc7296135b7c74cffacb7d992c6dbfb1c80a'
REMOTE = 'https://github.com/ahmadmhdnabilalzain-bot/djai-engine.git'
ALLOWLIST = (
    '.pytest_cache', 'tests/__pycache__', 'src/djai/__pycache__',
    '.runtime/loop-test-temp', '.runtime/pulse-test-temp',
    '.runtime/pytest-cut-boundaries', '.runtime/pytest-render-audit',
    '.runtime/pytest-turbo-probe-worker', '.runtime/pytest-turbo-probe-worker-final',
    '.runtime/staged-auto-analysis', '.runtime/staged-job-integrity', '.runtime/staged-r6',
    '.runtime/staged-scratch', '.runtime/staged-structure', '.runtime/staged-techniques',
    '.runtime/staged-truepeak', '.runtime/staged-verification', '.runtime/staged-worker-lifecycle',
    '.runtime/cloud-reports/publication-receipts-bundle',
    '.runtime/cloud-sync-2b1af5f.bundle', '.runtime/cloud-sync-4cc3dc1.bundle',
    '.runtime/cloud-sync-b735c7b.bundle', '.runtime/cloud-sync-dd17461.bundle',
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def physical(path):
    path = Path(path)
    require(path.is_absolute() and path.is_relative_to(ROOT) and path != ROOT,
            'Path is outside the fixed workspace or equals its root.')
    require(path.resolve() == path, 'Path has an alias.')
    for part in (path, *path.parents):
        details = part.lstat()
        require(not stat.S_ISLNK(details.st_mode)
                and not getattr(details, 'st_file_attributes', 0) & 0x400,
                'Linked/reparse path or ancestor: ' + str(part))
    return path.lstat()


def stamp(details):
    return (details.st_dev, details.st_ino, details.st_size,
            details.st_mtime_ns, details.st_ctime_ns)


def file_identity(path):
    before = physical(path)
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
            'File is not ordinary and exclusively linked: ' + str(path))
    digest = hashlib.sha256()
    count = 0
    with path.open('rb') as stream:
        require(stamp(os.fstat(stream.fileno())) == stamp(before), 'Opened file changed.')
        while True:
            data = stream.read(1024 * 1024)
            if not data:
                break
            count += len(data)
            require(count <= before.st_size, 'File grew while being read.')
            digest.update(data)
        require(stamp(os.fstat(stream.fileno())) == stamp(before), 'File changed during read.')
    require(stamp(physical(path)) == stamp(before) and count == before.st_size,
            'File changed after read.')
    return {'bytes': count, 'sha256': digest.hexdigest(), 'device': before.st_dev,
            'inode': before.st_ino, 'mtime_ns': before.st_mtime_ns, 'ctime_ns': before.st_ctime_ns}


def manifest():
    identity = file_identity(MANIFEST)
    require(identity['sha256'] == MANIFEST_SHA, 'Frozen cleanup manifest SHA differs.')
    data = json.loads(MANIFEST.read_bytes())
    require(data['workspace'] == str(ROOT), 'Manifest workspace differs.')
    rows = data['candidates']
    require(len(rows) == 23 and {x['relative_path'] for x in rows} == set(ALLOWLIST),
            'Manifest does not match independent exact 23-path allowlist.')
    require(sum(len(x['files']) for x in rows) == 564, 'Frozen file count differs.')
    require(sum(x['bytes'] for x in rows) == 166294318, 'Frozen byte sum differs.')
    for row in rows:
        require(row['absolute_path'] == str(ROOT / row['relative_path']), 'Absolute path differs.')
        require(row['eligible_after_prerequisites'] is True and not row['unknown_extras'],
                'Candidate has unresolved extras.')
        prefix = ROOT / row['relative_path']
        for entry in row['files'] + row['directories']:
            require((ROOT / entry['relative_path']).is_relative_to(prefix),
                    'Member escapes its independently allowlisted candidate.')
    return data


def git(*args, input_bytes=None):
    result = subprocess.run(['git', *args], cwd=ROOT, input=input_bytes,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
    require(result.returncode == 0, 'Read-only Git check failed: ' + args[0])
    return result.stdout


def frozen_file(entry):
    actual = file_identity(ROOT / entry['relative_path'])
    require(all(actual[key] == entry[key] for key in actual),
            'Frozen file bytes or physical identity changed: ' + entry['relative_path'])


def frozen_directory(entry):
    details = physical(ROOT / entry['relative_path'])
    require(stat.S_ISDIR(details.st_mode)
            and (details.st_dev, details.st_ino) == (entry['device'], entry['inode']),
            'Frozen directory physical identity changed: ' + entry['relative_path'])


def counterparts(data):
    paths = set()
    for row in data['candidates']:
        for entry in row['files']:
            for key in ('preserved_counterpart', 'preserved_source'):
                if key in entry:
                    paths.add(Path(entry[key]))
            paths.update(Path(x) for x in entry.get('preserved_counterparts', []))
        if 'preserved_generator' in row:
            paths.add(Path(row['preserved_generator']['path']))
    ordered = sorted(paths)
    require(len(ordered) == 264, 'Preservation counterpart count differs.')
    relative = [x.relative_to(ROOT).as_posix() for x in ordered]
    raw = git('cat-file', '--batch', input_bytes=(''.join(COMMIT + ':' + x + '\n'
                                                        for x in relative)).encode('utf-8'))
    offset, identities = 0, {}
    for path in ordered:
        header_end = raw.index(b'\n', offset)
        header = raw[offset:header_end].split()
        require(len(header) == 3 and header[1] == b'blob', 'Counterpart missing from committed snapshot.')
        size = int(header[2]); begin = header_end + 1; end = begin + size
        require(raw[end:end+1] == b'\n', 'Invalid committed blob boundary.')
        blob_identity = {'bytes': size, 'sha256': hashlib.sha256(raw[begin:end]).hexdigest()}
        actual = file_identity(path)
        require(all(actual[k] == v for k, v in blob_identity.items()),
                'Working counterpart differs from published blob: ' + str(path))
        identities[str(path)] = blob_identity
        offset = end + 1
    require(offset == len(raw), 'Unexpected batch Git response tail.')
    for row in data['candidates']:
        for entry in row['files']:
            paths = ([entry['preserved_counterpart']] if 'preserved_counterpart' in entry else [])
            paths += entry.get('preserved_counterparts', [])
            for path in paths:
                require(identities[path] == {k: entry[k] for k in ('bytes', 'sha256')},
                        'Duplicate lacks byte-identical committed preservation.')
        if 'preserved_generator' in row:
            generator = row['preserved_generator']
            require(identities[generator['path']] == {k: generator[k] for k in ('bytes', 'sha256')},
                    'Synthetic generator changed since the frozen inventory.')
    return len(ordered)


def preflight(data):
    require(git('rev-parse', 'HEAD').decode().strip() == COMMIT, 'Local HEAD changed.')
    require(git('remote', 'get-url', 'origin').decode().strip() == REMOTE, 'Origin URL differs.')
    remote = git('ls-remote', '--exit-code', REMOTE, 'refs/heads/main').decode().split()
    require(remote == [COMMIT, 'refs/heads/main'], 'Current private remote main differs.')
    # Authorized ongoing source edits are preserved. Only the 264 preservation
    # counterparts below must still agree byte-for-byte with this commit.
    require(not git('ls-files', '-z', '--', *ALLOWLIST), 'Cleanup target contains a tracked file.')
    for row in data['candidates']:
        root = ROOT / row['relative_path']
        stack = [root] if row['kind'] == 'directory' else []
        seen_files, seen_dirs = set(), set()
        if not stack:
            seen_files.add(root.relative_to(ROOT).as_posix())
        while stack:
            directory = stack.pop()
            seen_dirs.add(directory.relative_to(ROOT).as_posix())
            physical(directory)
            for entry in os.scandir(directory):
                path = Path(entry.path); details = physical(path)
                if stat.S_ISDIR(details.st_mode):
                    stack.append(path)
                else:
                    require(stat.S_ISREG(details.st_mode), 'Unexpected special filesystem member.')
                    seen_files.add(path.relative_to(ROOT).as_posix())
        require(seen_files == {x['relative_path'] for x in row['files']}
                and seen_dirs == {x['relative_path'] for x in row['directories']},
                'Current candidate membership differs from its frozen inventory.')
        for entry in row['files']:
            frozen_file(entry)
        for entry in row['directories']:
            frozen_directory(entry)
        if row['category'].startswith('Git transport'):
            head = row['files'][0]['bundle_head']
            require(git('bundle', 'list-heads', str(root)).decode().split()[0] == head,
                    'Frozen transport head differs.')
            git('bundle', 'verify', str(root))
            git('merge-base', '--is-ancestor', head, COMMIT)
    return {'status': 'complete', 'snapshot': COMMIT, 'remote_verified': True,
            'candidates': 23, 'files': 564, 'logical_bytes': 166294318,
            'committed_counterparts': counterparts(data), 'mutation_performed': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('preflight', 'file', 'directory', 'postflight'))
    parser.add_argument('--path')
    args = parser.parse_args()
    data = manifest()
    if args.mode == 'preflight':
        require(args.path is None, 'Preflight takes no path override.')
        result = preflight(data)
    elif args.mode == 'postflight':
        require(args.path is None, 'Postflight takes no path override.')
        require(git('rev-parse', 'HEAD').decode().strip() == COMMIT, 'Local HEAD changed.')
        result = {'status': 'complete', 'snapshot': COMMIT,
                  'committed_counterparts': counterparts(data), 'mutation_performed': False}
    else:
        collection = 'files' if args.mode == 'file' else 'directories'
        matches = [x for row in data['candidates'] for x in row[collection]
                   if x['relative_path'] == args.path]
        require(len(matches) == 1, 'Requested path is not a single frozen member.')
        (frozen_file if args.mode == 'file' else frozen_directory)(matches[0])
        result = {'status': 'complete', 'mode': args.mode, 'relative_path': args.path,
                  'mutation_performed': False}
    print(json.dumps(result, ensure_ascii=True, allow_nan=False))


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        print(json.dumps({'status': 'failed', 'error': str(error)}, ensure_ascii=True))
        sys.exit(1)
