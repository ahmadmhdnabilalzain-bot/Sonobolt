"""Exact read-only validation for the new 126-file archive cleanup. Never deletes."""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess

ROOT = Path(r'C:\Users\Opera\Projects\DJAI')
HERE = ROOT / '.runtime/cleanup-post79a8b83-preparation'
COMMIT = '79a8b83dff5e92d6da90cec303467b92c8643bc4'
REMOTE = 'https://github.com/ahmadmhdnabilalzain-bot/djai-engine.git'
PINS = {
    'AUDIT.json': (189150, '122be15fc7371a211109a571c81a5c7d56245891e6c6a153a1f104e06006971e'),
    'ALLOWLIST.json': (31275, '174bebcc50f2a4a28cb44579e5170fe4d8d37b2c15032168eaa1ac2ac8aade47'),
}
STAGES = (
    'staged-native-clock-contract', 'staged-native-clock-workers',
    'staged-native-clock-lyric-endpoint', 'staged-native-clock-endpoint-corrected',
    'staged-native-clock-word-boundary',
)


def physical(path, directory=False):
    path = Path(path)
    if not path.is_absolute() or path != Path(os.path.abspath(path)):
        raise ValueError('Noncanonical absolute path: ' + str(path))
    for current in [*reversed(path.parents), path]:
        row = current.lstat()
        if stat.S_ISLNK(row.st_mode) or getattr(row, 'st_file_attributes', 0) & 1024:
            raise ValueError('Linked/reparse authority: ' + str(current))
        if current != path and not stat.S_ISDIR(row.st_mode):
            raise ValueError('Non-directory ancestor: ' + str(current))
    row = path.lstat()
    if directory:
        if not stat.S_ISDIR(row.st_mode):
            raise ValueError('Not physical directory: ' + str(path))
    elif not stat.S_ISREG(row.st_mode) or row.st_nlink != 1:
        raise ValueError('Not one-link physical regular file: ' + str(path))
    if path.resolve(strict=True) != path:
        raise ValueError('Resolved path differs: ' + str(path))
    return {'device': row.st_dev, 'inode': row.st_ino, 'size': row.st_size,
            'mtime_ns': row.st_mtime_ns, 'ctime_ns': row.st_ctime_ns,
            'link_count': row.st_nlink}


def read(path, expected=None, maximum=None):
    before = physical(path)
    if maximum is not None and before['size'] > maximum:
        raise ValueError('Read bound exceeded: ' + str(path))
    digest = hashlib.sha256()
    count = 0
    pieces = [] if maximum is not None else None
    with Path(path).open('rb') as stream:
        remaining = before['size'] + 1
        while remaining:
            block = stream.read(min(1024 * 1024, remaining))
            if not block:
                break
            remaining -= len(block)
            count += len(block)
            digest.update(block)
            if pieces is not None:
                pieces.append(block)
    observed = {'bytes': count, 'sha256': digest.hexdigest(), 'physical': before}
    if count != before['size'] or physical(path) != before:
        raise ValueError('Changed during full read: ' + str(path))
    if expected is not None:
        target = {key: expected[key] for key in observed}
        if observed != target:
            raise ValueError('Original physical/hash authority differs: ' + str(path))
    return observed, b''.join(pieces) if pieces is not None else None


def command(argv, limit=60):
    result = subprocess.run(argv, cwd=ROOT, capture_output=True, timeout=limit, check=False)
    if result.returncode:
        # Command stderr may contain credential/helper details; do not serialize it.
        raise ValueError('Read-only command failed: ' + argv[0] + '/' + argv[1])
    return result.stdout


def git(*args):
    return command(['git', *args])


def publication(remote=False):
    observed = {'head': git('rev-parse', 'HEAD').decode().strip(),
                'origin_main': git('rev-parse', 'origin/main').decode().strip(),
                'origin_url': git('remote', 'get-url', 'origin').decode().strip()}
    if observed['head'] != COMMIT or observed['origin_main'] != COMMIT or observed['origin_url'] != REMOTE:
        raise ValueError('Local publication authority changed')
    if remote:
        rows = git('ls-remote', 'origin', 'refs/heads/main').decode().splitlines()
        if rows != [COMMIT + '\trefs/heads/main']:
            raise ValueError('Remote main differs')
        api = command(['gh', 'api', 'repos/ahmadmhdnabilalzain-bot/djai-engine/commits/main',
                       '--jq', '.sha']).decode().strip()
        if api != COMMIT:
            raise ValueError('GitHub API main differs')
        observed.update(ls_remote=COMMIT, github_api=api)
    return observed


def authorities():
    loaded = {}
    for name, (size, sha) in PINS.items():
        observed, buffer = read(HERE / name, maximum=size)
        if (observed['bytes'], observed['sha256']) != (size, sha):
            raise ValueError('Pinned cleanup authority differs: ' + name)
        loaded[name] = json.loads(buffer)
    audit, allow = loaded['AUDIT.json'], loaded['ALLOWLIST.json']
    if audit['publication_commit'] != COMMIT or allow['publication_commit'] != COMMIT:
        raise ValueError('Wrong publication epoch')
    if allow['audit_sha256'] != PINS['AUDIT.json'][1] or allow['directories'] or audit['directories_allowed_for_deletion']:
        raise ValueError('Wrong cleanup binding/directory allowance')
    rows = audit['rows']
    if len(rows) != 126 or audit['candidate_count'] != 126 or allow['candidate_count'] != 126:
        raise ValueError('Wrong cleanup count')
    if sum(row['bytes'] for row in rows) != 831941:
        raise ValueError('Wrong logical bytes')
    if allow['files'] != [{'path': row['original_path'], 'bytes': row['bytes'], 'sha256': row['sha256']} for row in rows]:
        raise ValueError('Allowlist differs from original audit')
    paths = set()
    for row in rows:
        path = Path(row['original_path'])
        relative = path.relative_to(ROOT / '.runtime')
        if len(relative.parts) < 2 or relative.parts[0] not in STAGES:
            raise ValueError('Outside fixed five staging folders')
        if path != ROOT / row['original_relative'] or str(path).casefold() in paths:
            raise ValueError('Duplicate/noncanonical original')
        paths.add(str(path).casefold())
        counterpart = ROOT / row['counterpart_relative']
        if counterpart != Path(row['counterpart_path']) or not counterpart.is_relative_to(ROOT / 'development'):
            raise ValueError('Invalid preserved counterpart')
    if len(audit['previous_protected8']) != 8 or len(audit['current_pilot_and_production_retained']) != 43 or len(audit['archive_notes_retained']) != 5:
        raise ValueError('Retained authority count differs')
    return audit


def walk(folder):
    physical(folder, directory=True)
    with os.scandir(folder) as iterator:
        entries = sorted(iterator, key=lambda item: item.name)
    for entry in entries:
        path = Path(entry.path)
        if entry.is_dir(follow_symlinks=False):
            yield from walk(path)
        else:
            physical(path)
            yield path


def directory_ids(audit):
    paths = set()
    for row in audit['rows']:
        path = Path(row['original_path']).parent
        while path != ROOT.parent:
            paths.add(path)
            path = path.parent
    return {str(path): {key: physical(path, directory=True)[key] for key in ('device', 'inode')}
            for path in sorted(paths)}


def membership(audit, state=None, empty=False):
    expected = {row['original_path'] for row in audit['rows']}
    actual = {str(path) for name in STAGES for path in walk(ROOT / '.runtime' / name)}
    if (state is None and actual != expected) or not actual <= expected or (empty and actual):
        raise ValueError('Staging file membership differs')
    if state is not None and directory_ids(audit) != state['original_directory_identities']:
        raise ValueError('Original staging/ancestor directory replaced')
    return {'remaining_file_count': len(actual), 'absent_count': len(expected - actual), 'directory_removal_count': 0}


def counterpart(row):
    expected = {'bytes': row['bytes'], 'sha256': row['sha256'], 'physical': row['counterpart_physical']}
    read(row['counterpart_path'], expected)
    relative = row['counterpart_relative']
    for spec in (COMMIT + ':' + relative, ':' + relative):
        raw = git('cat-file', 'blob', spec)
        if (len(raw), hashlib.sha256(raw).hexdigest()) != (row['bytes'], row['sha256']):
            raise ValueError('Committed/index preserved bytes differ: ' + relative)
    if git('rev-parse', COMMIT + ':' + relative).decode().strip() != row['git_blob_sha1']:
        raise ValueError('Original committed blob identity differs')
    if git('ls-files', '--', row['original_relative']).strip():
        raise ValueError('Staging original became tracked')


def retained(audit):
    result = {}
    for group in ('previous_protected8', 'current_pilot_and_production_retained', 'archive_notes_retained'):
        for row in audit[group]:
            observed, _ = read(row['path'], row)
            result[row['path']] = observed
    if len(result) != 56:
        raise ValueError('Retained paths alias/overlap')
    return result


def active_references(audit):
    needles = [(str(ROOT / '.runtime' / stage).replace('\\', '/'), '.runtime/' + stage) for stage in STAGES]
    hits = []
    for root in audit['active_reference_scan']['roots']:
        for path in walk(Path(root)):
            if path.suffix in ('.py', '.json', '.md'):
                _, raw = read(path, maximum=16 * 1024 * 1024)
                text = raw.decode('utf-8').replace('\\\\', '/').replace('\\', '/')
                if any(absolute in text or relative in text for absolute, relative in needles):
                    hits.append(str(path))
    if hits:
        raise ValueError('Active source references staging originals: ' + ', '.join(hits))
    return {'matches': [], 'extensions': ['.py', '.json', '.md']}


def save_new(path, value):
    path = Path(path)
    if path.parent != HERE or not path.name.startswith('preflight-') or path.suffix != '.json':
        raise ValueError('Snapshot outside fixed fresh namespace')
    physical(path.parent, directory=True)
    buffer = (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n').encode('utf-8')
    with path.open('xb') as stream:
        stream.write(buffer)
        stream.flush()
        os.fsync(stream.fileno())
    return read(path, maximum=2 * 1024 * 1024)[0]


def snapshot(path, expected_sha):
    path = Path(path)
    if path.parent != HERE or not path.name.startswith('preflight-') or path.suffix != '.json':
        raise ValueError('Unrecognized snapshot path')
    observed, raw = read(path, maximum=2 * 1024 * 1024)
    if observed['sha256'] != expected_sha:
        raise ValueError('Snapshot bytes changed')
    state = json.loads(raw)
    if state['schema'] != 'djai.cleanup-post79a8b83-preflight.v1' or state['publication_commit'] != COMMIT or state['audit_sha256'] != PINS['AUDIT.json'][1]:
        raise ValueError('Wrong snapshot epoch')
    if state['validator_identity'] != read(Path(__file__).absolute())[0]:
        raise ValueError('Validator changed since preflight')
    return state


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=('preflight', 'check-one', 'retained', 'postflight'))
    parser.add_argument('--snapshot', required=True)
    parser.add_argument('--snapshot-sha256')
    parser.add_argument('--path')
    args = parser.parse_args()
    audit = authorities()
    if args.mode == 'preflight':
        refs = publication(remote=True)
        members = membership(audit)
        for row in audit['rows']:
            read(row['original_path'], row)
            counterpart(row)
        saved = retained(audit)
        scan = active_references(audit)
        state = {'schema': 'djai.cleanup-post79a8b83-preflight.v1', 'publication_commit': COMMIT,
                 'audit_sha256': PINS['AUDIT.json'][1], 'allowlist_sha256': PINS['ALLOWLIST.json'][1],
                 'validator_identity': read(Path(__file__).absolute())[0],
                 'original_directory_identities': directory_ids(audit),
                 'retained': saved, 'publication': refs, 'membership': members,
                 'active_reference_scan': scan, 'candidate_count': 126, 'logical_bytes': 831941,
                 'created_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
                 'limitations': ['Local CIM checks are executor-owned observations, not an exhaustive open-handle proof.',
                                 'Protected8 binds diagnostic metadata, not a fresh model/environment leaf audit.',
                                 'Only 126 regular files; no directories, media, models, environments or other paths.']}
        publication(remote=True)
        print(json.dumps({'status': 'preflight_complete_no_deletion', 'snapshot': save_new(args.snapshot, state)}))
        return
    if not args.snapshot_sha256:
        raise ValueError('Original snapshot SHA required')
    state = snapshot(args.snapshot, args.snapshot_sha256)
    publication(remote=args.mode == 'postflight')
    if args.mode == 'check-one':
        matches = [row for row in audit['rows'] if row['original_path'] == args.path]
        if len(matches) != 1:
            raise ValueError('Target not in exact allowlist')
        members = membership(audit, state)
        row = matches[0]
        counterpart(row)
        publication()
        # The final original full-byte/physical proof follows the subprocess observations.
        read(row['original_path'], row)
        print(json.dumps({'status': 'one_original_verified', 'path': args.path, 'membership': members}))
        return
    for row in audit['rows']:
        counterpart(row)
    if retained(audit) != state['retained']:
        raise ValueError('Retained preflight authority changed')
    if args.mode == 'postflight':
        members = membership(audit, state, empty=True)
        for row in audit['rows']:
            try:
                Path(row['original_path']).lstat()
            except FileNotFoundError:
                physical(Path(row['original_path']).parent, directory=True)
            else:
                raise ValueError('Original still present (including linked leaf)')
        active_references(audit)
        publication(remote=True)
        # Refresh retained bytes after the final remote/publication observations.
        if retained(audit) != state['retained']:
            raise ValueError('Retained authority changed at final postflight')
        print(json.dumps({'status': 'postflight_complete', 'absent_files': 126,
                          'retained_files': 56, 'membership': members, 'acceptance_claim': False}))
    else:
        print(json.dumps({'status': 'retained_and_archives_verified', 'retained_files': 56,
                          'archive_counterparts': 126, 'acceptance_claim': False}))


if __name__ == '__main__':
    main()
