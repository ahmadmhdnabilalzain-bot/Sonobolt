"""Fixed twelve-file metadata cleanup validator; deletion is native PowerShell only."""
import argparse
import hashlib
import json
import stat
import subprocess
from pathlib import Path

ROOT = Path('C:/Users/Opera/Projects/DJAI')
HERE = ROOT / '.runtime/cleanup-post7f942'
AUDIT = HERE / 'AUDIT.json'
AUDIT_PIN = (19087, 'bd6559b0d25225dae739798d2df171ece82c29ac98fa45a7ff39033b4a1aea27')
COMMIT = '7f942ae63d5d4e4452d8876424781b4ffd1d9610'
PREFIX = '.runtime/cloud-reports/jam-alt-child-alias-'
ALLOWED = {PREFIX + phase + '-' + suffix for phase in ('red', 'setup-error', 'green17') for suffix in ('guard.json', 'stdout.txt', 'stderr.txt', 'tests.xml')}

def git(*args):
    return subprocess.run(['git', *args], cwd=ROOT, check=True, capture_output=True).stdout

def identity(path):
    path = Path(path)
    for ancestor in [*reversed(path.parents), path]:
        item = ancestor.lstat()
        if stat.S_ISLNK(item.st_mode) or getattr(item, 'st_file_attributes', 0) & 1024:
            raise ValueError('Linked/reparse path: ' + str(ancestor))
    item = path.stat()
    if not stat.S_ISREG(item.st_mode) or item.st_nlink != 1:
        raise ValueError('Not a single-link regular file: ' + str(path))
    return dict(device=item.st_dev, inode=item.st_ino, size=item.st_size, mtime_ns=item.st_mtime_ns, ctime_ns=item.st_ctime_ns, link_count=item.st_nlink)

def digest(path, expected_size):
    before = identity(path)
    if before['size'] != expected_size:
        raise ValueError('Size changed: ' + str(path))
    remaining = expected_size + 1
    hashed = hashlib.sha256()
    observed = 0
    with Path(path).open('rb') as stream:
        while remaining:
            block = stream.read(min(1024 * 1024, remaining))
            if not block:
                break
            observed += len(block)
            remaining -= len(block)
            hashed.update(block)
    if observed != expected_size or identity(path) != before:
        raise ValueError('File changed during hashing: ' + str(path))
    return dict(bytes=observed, sha256=hashed.hexdigest(), physical=before)

def same(path, size, sha, physical):
    actual = digest(path, size)
    if actual['sha256'] != sha or actual['physical'] != physical:
        raise ValueError('Frozen byte/physical authority changed: ' + str(path))
    return actual

def original(row):
    same(row['original_path'], row['bytes'], row['sha256'], row['original_physical'])

def counterpart(row):
    same(row['preserved_counterpart'], row['bytes'], row['sha256'], row['counterpart_physical'])

def protected_rows(audit):
    result = {}
    for name in audit['protected_active_original_paths']:
        item = identity(name)
        result[name] = digest(name, item['size'])
    return result

def protected_same(snapshot):
    for name, row in snapshot['protected'].items():
        same(name, row['bytes'], row['sha256'], row['physical'])

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=('preflight', 'file', 'postflight', 'protected'))
    parser.add_argument('--snapshot', required=True)
    parser.add_argument('--path')
    args = parser.parse_args()
    audit_identity = digest(AUDIT, AUDIT_PIN[0])
    if (audit_identity['bytes'], audit_identity['sha256']) != AUDIT_PIN:
        raise ValueError('Audit pin changed')
    with AUDIT.open('rb') as stream:
        audit_raw = stream.read(AUDIT_PIN[0] + 1)
    if (len(audit_raw), hashlib.sha256(audit_raw).hexdigest()) != AUDIT_PIN or identity(AUDIT) != audit_identity['physical']:
        raise ValueError('Audit changed during parsing')
    audit = json.loads(audit_raw)
    rows = audit['rows']
    if len(rows) != 12 or {row['relative_path'] for row in rows} != ALLOWED or audit['publication_commit'] != COMMIT:
        raise ValueError('Exact twelve-file allowlist changed')
    for row in rows:
        if Path(row['original_path']) != ROOT / row['relative_path'] or Path(row['preserved_counterpart']) != ROOT / row['counterpart_relative']:
            raise ValueError('Path authority changed')
    snapshot_path = Path(args.snapshot)
    if snapshot_path.parent != HERE or not snapshot_path.name.startswith('preflight-') or snapshot_path.suffix != '.json':
        raise ValueError('Snapshot must be fresh fixed-folder receipt')
    if args.mode == 'preflight':
        if git('rev-parse', 'HEAD').decode().strip() != COMMIT or git('rev-parse', 'origin/main').decode().strip() != COMMIT or git('ls-remote', 'origin', 'refs/heads/main').decode().split()[0] != COMMIT:
            raise ValueError('Published authority changed; retain targets')
        for row in rows:
            original(row)
            counterpart(row)
            if git('ls-files', '--', row['relative_path']):
                raise ValueError('Cleanup target is tracked')
            blob = git('cat-file', 'blob', COMMIT + ':' + row['counterpart_relative'])
            if len(blob) != row['bytes'] or hashlib.sha256(blob).hexdigest() != row['sha256']:
                raise ValueError('Committed counterpart changed')
        result = subprocess.run(['rg', '-n', '--glob', '*.py', '--glob', '*.json', '--glob', '*.ps1', '--glob', '*.yml', '--glob', '*.yaml', 'jam-alt-child-alias-(red|setup-error|green17)', 'src', 'scripts', 'tests', 'development', '.github'], cwd=ROOT, capture_output=True, text=True)
        if result.returncode not in (0, 1) or result.stdout.splitlines() != audit['source_reference_check']['metadata_filename_labels']:
            raise ValueError('Source/test reference search changed')
        snapshot = {'status': 'preflight_complete_no_deletion', 'audit_sha256': AUDIT_PIN[1], 'commit': COMMIT, 'protected': protected_rows(audit), 'candidate_count': 12, 'logical_bytes': 73310}
        with snapshot_path.open('x', encoding='utf-8', newline='\n') as stream:
            json.dump(snapshot, stream, indent=2, sort_keys=True)
            stream.write('\n')
    else:
        before = identity(snapshot_path)
        if before['size'] > 1024 * 1024:
            raise ValueError('Oversized preflight snapshot')
        with snapshot_path.open('rb') as stream:
            raw = stream.read(before['size'] + 1)
        if len(raw) != before['size'] or identity(snapshot_path) != before:
            raise ValueError('Preflight snapshot changed during parsing')
        snapshot = json.loads(raw)
        if snapshot['audit_sha256'] != AUDIT_PIN[1] or snapshot['commit'] != COMMIT or len(snapshot['protected']) != 8:
            raise ValueError('Preflight snapshot authority changed')
        protected_same(snapshot)
        if args.mode == 'file':
            selected = [row for row in rows if row['original_path'] == args.path]
            if len(selected) != 1:
                raise ValueError('Path not on frozen allowlist')
            original(selected[0])
            counterpart(selected[0])
        elif args.mode == 'postflight':
            for row in rows:
                try:
                    Path(row['original_path']).lstat()
                except FileNotFoundError:
                    pass
                else:
                    raise ValueError('Original target remains: ' + row['original_path'])
                counterpart(row)
        else:
            for row in rows:
                counterpart(row)
    print(json.dumps({'status': args.mode + '_complete', 'audit_sha256': AUDIT_PIN[1], 'protected_count': 8, 'candidate_count': 12}))

if __name__ == '__main__':
    main()
