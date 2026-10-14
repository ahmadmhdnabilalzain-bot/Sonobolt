"""Read metadata/Git inventory only; do not read media, source text or secrets."""
import collections
import datetime
import json
import os
from pathlib import Path
import re
import subprocess

DEST = Path(__file__).resolve().parent
ROOTS = [Path('C:/Users/Opera/Projects/DJAI'),
         Path('C:/Users/Opera/OneDrive/Documents/ChatGPT/DJ Software')]
SKIP = {'.git', '.venv', 'node_modules', '__pycache__', '.pytest_cache', '.pytest-tmp',
        'models', 'songs', 'input', 'outputs', 'output', 'benchmark-media', 'verification'}
TEXT = {'.py', '.ps1', '.sh', '.js', '.ts', '.tsx', '.jsx', '.md', '.rst', '.txt',
        '.json', '.toml', '.yaml', '.yml', '.cfg', '.ini', '.html', '.css', '.sql',
        '.csv', '.xml', '.bat', '.cmd'}
SENSITIVE = re.compile(r'(^|[_. /\\-])(secret|credentials?|password|api[-_ ]?key|private[-_ ]?key|token)([_. /\\-]|$)', re.I)


def git(root, *args):
    result = subprocess.run(['git', '-C', str(root), *args], capture_output=True)
    return result.stdout if result.returncode == 0 else None


def git_inventory(root):
    tracked = {}
    raw = git(root, 'ls-files', '-s', '-z')
    if raw:
        for row in raw.decode('utf-8', 'surrogateescape').split('\0'):
            if row:
                properties, path = row.split('\t', 1)
                mode, identity, stage = properties.split()
                tracked[path] = {'index_blob_oid': identity, 'index_stage': int(stage), 'mode': mode}
    changed = {}
    raw = git(root, 'status', '--porcelain=v1', '-z', '--untracked-files=all')
    if raw:
        rows = iter(raw.decode('utf-8', 'surrogateescape').split('\0'))
        for row in rows:
            if not row:
                continue
            changed[row[3:]] = row[:2]
            if 'R' in row[:2] or 'C' in row[:2]:
                next(rows, None)
    head = git(root, 'rev-parse', '--verify', 'HEAD')
    branch = git(root, 'branch', '--show-current')
    return tracked, changed, {'root': str(root), 'head': head.decode().strip() if head else None,
                              'branch': branch.decode().strip() if branch else None,
                              'tracked_count': len(tracked),
                              'status_counts': dict(collections.Counter(changed.values()))}


def main():
    inventories = []
    summaries = []
    excluded = []
    git_roots = [ROOTS[0], ROOTS[1], ROOTS[1]/'AI-DJ-Mixing-System',
                 Path('C:/Users/Opera/Projects/DJAI-prepared-production-review')]
    vcs = {str(p): git_inventory(p) for p in git_roots}
    for root in ROOTS:
        totals = collections.defaultdict(lambda: {'count': 0, 'bytes': 0})
        for parent, dirs, files in os.walk(root, followlinks=False):
            directory = Path(parent)
            kept = []
            for name in dirs:
                path = directory/name
                if path == DEST or name.lower() in SKIP or path.is_symlink():
                    try:
                        stat = path.lstat()
                        excluded.append({'path': str(path), 'kind': 'protected_directory_not_traversed',
                                         'metadata_bytes': stat.st_size})
                    except OSError:
                        pass
                else:
                    kept.append(name)
            dirs[:] = kept
            for name in files:
                path = directory/name
                try:
                    stat = path.lstat()
                except OSError as error:
                    excluded.append({'path': str(path), 'kind': 'metadata_unavailable', 'error_type': type(error).__name__})
                    continue
                relative = path.relative_to(root).as_posix()
                is_sensitive = name.startswith('.env') or path.suffix.lower() in {'.key', '.pem', '.pfx'} or bool(SENSITIVE.search(relative))
                source_like = path.suffix.lower() in TEXT or name in {'LICENSE', 'Dockerfile', 'Makefile', '.gitignore', '.gitattributes'}
                if is_sensitive:
                    category = 'protected_sensitive_name_no_content_read'
                elif not source_like:
                    category = 'protected_binary_or_non_source_no_content_read'
                elif relative.startswith('demo-output/'):
                    category = 'output_recovery_evidence_requires_review'
                elif relative.startswith('.runtime/'):
                    category = 'ignored_runtime_source_or_recovery_requires_preservation'
                else:
                    category = 'source_or_document_requires_preservation'
                totals[category]['count'] += 1
                totals[category]['bytes'] += stat.st_size
                if not source_like or is_sensitive:
                    continue
                authority = root
                nested = ROOTS[1]/'AI-DJ-Mixing-System'
                if path.is_relative_to(nested):
                    authority = nested
                tracked, changed, _ = vcs[str(authority)]
                git_relative = path.relative_to(authority).as_posix()
                status = changed.get(git_relative, '  ' if git_relative in tracked else 'ignored_or_untracked')
                record = {'path': str(path), 'relative_path': relative, 'root': str(root),
                          'bytes': stat.st_size, 'mtime_ns': stat.st_mtime_ns,
                          'category': category, 'git_root': str(authority), 'git_status': status,
                          'tracked': git_relative in tracked, 'content_read': False,
                          'github_recovery_verified': False, 'delete_authorized_now': False,
                          'archive_requires_secret_and_rights_review': True}
                record.update(tracked.get(git_relative, {}))
                inventories.append(record)
        summaries.append({'root': str(root), 'categories': dict(totals)})
    report = {'generated_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
              'method': 'os.walk/lstat plus read-only git metadata; no file-content reads',
              'github_live_verification_performed': False,
              'git_snapshots': [values[2] for values in vcs.values()],
              'root_summaries': summaries, 'source_file_count': len(inventories),
              'source_metadata_bytes': sum(row['bytes'] for row in inventories),
              'directories_excluded_from_recursion': excluded}
    (DEST/'SOURCE-INVENTORY.json').write_text(json.dumps(inventories, indent=2)+'\n', encoding='utf-8')
    (DEST/'SUMMARY.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')
    allowlist = {'status': 'blocked_pending_recovery_verification', 'deletions_allowed_now': [],
                 'conditional_source_file_candidates': inventories,
                 'conditions': ['Preserve all staged and unstaged versions independently.',
                                'Hash every selected source file and verify a durable recovery copy.',
                                'Download recovery from GitHub and compare exact member paths, sizes and hashes.',
                                'Recheck active jobs, worktrees and original media before any cleanup.',
                                'Use a new exact-file deletion allowlist; never delete a whole workspace from this inventory.']}
    (DEST/'CONDITIONAL-CLEANUP-ALLOWLIST.json').write_text(json.dumps(allowlist, indent=2)+'\n', encoding='utf-8')
    print(json.dumps({k: report[k] for k in ('generated_utc', 'git_snapshots', 'root_summaries',
                                         'source_file_count', 'source_metadata_bytes')}, indent=2))


if __name__ == '__main__':
    main()
