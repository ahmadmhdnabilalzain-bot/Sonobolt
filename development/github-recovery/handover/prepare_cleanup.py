"""Source-only proposal: prepare a finite, preservation-bound cleanup allowlist."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
from datetime import datetime, timezone

ROOT = Path('C:/Users/Opera/Projects/DJAI')
MAX_FILES = 40000
MAX_BYTES = 6 * 1024**3
REBUILDABLE = {'.venv', '.pytest_cache', '.pytest-tmp'}


def need(value, reason):
    if not value:
        raise ValueError(reason)


def safe(path):
    path = Path(os.path.abspath(path))
    for part in reversed((path, *path.parents)):
        try:
            info = part.lstat()
        except FileNotFoundError:
            continue
        need(not stat.S_ISLNK(info.st_mode) and not getattr(info, 'st_reparse_tag', 0), 'link_or_reparse_path')
    return path


def relative(value):
    need(type(value) is str and '\\' not in value and ':' not in value, 'invalid_relative_path')
    parts = value.split('/')
    need(all(p and p not in ('.', '..') and p.rstrip(' .') == p for p in parts), 'invalid_relative_path')
    path = safe(ROOT.joinpath(*parts))
    need(path.is_relative_to(ROOT) and path != ROOT, 'outside_explicit_project')
    return path


def file_pin(path, *, maximum=16 * 1024**2):
    path = safe(path)
    before = path.stat(follow_symlinks=False)
    need(stat.S_ISREG(before.st_mode) and before.st_size <= maximum, 'not_regular_or_bounded')
    with path.open('rb') as stream:
        sha = hashlib.file_digest(stream, 'sha256').hexdigest()
    after = path.stat(follow_symlinks=False)
    safe(path)
    need((before.st_size, before.st_mtime_ns) == (after.st_size, after.st_mtime_ns), 'file_changed')
    return {'bytes': before.st_size, 'sha256': sha, 'mtime_ns': before.st_mtime_ns}


def load(path, expected):
    pin = file_pin(path)
    need(pin['sha256'] == expected, 'input_pin_mismatch')
    raw = Path(path).read_bytes()
    need(hashlib.sha256(raw).hexdigest() == expected, 'input_changed')
    def pairs(rows):
        result = {}
        for key, value in rows:
            need(key not in result, 'duplicate_JSON_key')
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs), pin


def processes(paths, powershell):
    # Only PID/name/flags leave PowerShell; command lines never enter receipts.
    script = r'''$ErrorActionPreference='Stop'; $targets=ConvertFrom-Json $env:DJAI_CLEANUP_TARGETS; $rows=@(); $count=0; foreach($p in Get-CimInstance Win32_Process){$count++; foreach($t in $targets){if(($p.ExecutablePath -and $p.ExecutablePath.IndexOf($t,[StringComparison]::OrdinalIgnoreCase) -ge 0) -or ($p.CommandLine -and $p.CommandLine.IndexOf($t,[StringComparison]::OrdinalIgnoreCase) -ge 0)){$rows+=@{PID=$p.ProcessId;Name=$p.Name;Target=$t;CommandLineOmitted=$true}}}}; @{observed_utc=[DateTime]::UtcNow.ToString('o');inspected=$count;matches=@($rows);open_handle_scan=$false}|ConvertTo-Json -Depth 6 -Compress'''
    env = dict(os.environ, DJAI_CLEANUP_TARGETS=json.dumps([str(p) for p in paths]))
    result = subprocess.run([powershell, '-NoProfile', '-NonInteractive', '-Command', script],
                            capture_output=True, timeout=45, env=env, check=False)
    need(result.returncode == 0 and len(result.stdout) < 2 * 1024**2, 'process_check_failed')
    return json.loads(result.stdout)


def git_heads(path, git_dir):
    result = subprocess.run(['git', '--no-replace-objects', '--git-dir=' + str(git_dir),
                             'bundle', 'list-heads', str(path)], capture_output=True, timeout=30)
    need(result.returncode == 0 and len(result.stdout) < 1024**2, 'bundle_head_read_failed')
    return sorted(line.split(' ', 1) for line in result.stdout.decode().splitlines())


def tree_snapshot(name):
    root = relative(name)
    need(name in REBUILDABLE and root.is_dir(), 'unexpected_rebuildable_subtree')
    files, dirs, packages, total = [], [], [], 0
    queue = [root]
    while queue:
        current = queue.pop()
        safe(current)
        dirs.append(current.relative_to(ROOT).as_posix())
        for entry in os.scandir(current):
            path = safe(entry.path)
            info = path.lstat()
            if stat.S_ISDIR(info.st_mode):
                queue.append(path)
            else:
                pin = file_pin(path, maximum=MAX_BYTES)
                total += pin['bytes']
                need(len(files) < MAX_FILES and total <= MAX_BYTES, 'rebuildable_bound_exceeded')
                files.append({'path': path.relative_to(ROOT).as_posix(), **pin})
                if path.name == 'METADATA' and path.parent.name.endswith('.dist-info'):
                    need(pin['bytes'] <= 4 * 1024**2, 'package_metadata_too_large')
                    text = path.read_text(encoding='utf8', errors='replace')
                    fields = {}
                    for line in text.splitlines():
                        if line.startswith(('Name: ', 'Version: ')):
                            key, value = line.split(': ', 1)
                            fields[key] = value
                    packages.append({'path': path.relative_to(ROOT).as_posix(), **fields, **pin})
    pyvenv = root / 'pyvenv.cfg'
    metadata = {'installed_package_names_versions': packages, 'external_paths_never_deleted': True}
    if pyvenv.is_file():
        metadata['pyvenv_cfg'] = {'path': pyvenv.relative_to(ROOT).as_posix(), **file_pin(pyvenv),
                                 'text_for_rebuild_only': pyvenv.read_text(encoding='utf8')}
    return {'path': name, 'files': sorted(files, key=lambda r: r['path']),
            'directories': sorted(dirs), 'bytes': total, 'rebuild_metadata': metadata}


def prepare(args):
    need(os.name == 'nt', 'Windows_only_cleanup_planning')
    need(safe(ROOT).resolve(strict=True) == ROOT.resolve(strict=True), 'project_root_resolution')
    datasets, pins = {}, {}
    for role in ('duplicates', 'bundles', 'graph', 'preservation', 'frozen_dependencies'):
        path, sha = getattr(args, role), getattr(args, role + '_sha256')
        datasets[role], pins[role] = load(path, sha)
        pins[role]['path'] = str(safe(path))
    receipt, graph = datasets['preservation'], datasets['graph']
    need(receipt.get('status') == 'verified_durable_github_recovery'
         and receipt.get('cloud_utility_status') == 'passed'
         and receipt.get('duplicate_graph_verification_exit_code') == 0
         and receipt.get('source_zip_sha256') == receipt.get('source_zip_download_readback_sha256')
         and type(receipt.get('source_zip_sha256')) is str and len(receipt['source_zip_sha256']) == 64
         and type(receipt.get('release_id')) is int
         and receipt.get('graph_sha256') == pins['graph']['sha256'], 'durable_preservation_not_closed')
    age = (datetime.now(timezone.utc) - datetime.fromisoformat(receipt['verified_utc'].replace('Z', '+00:00'))).total_seconds()
    need(0 <= age <= 1800, 'preservation_receipt_not_fresh')
    need(graph.get('live_refresh_performed') is True and graph.get('pinned_remote_refs'), 'fresh_graph_required')
    blobs, commits = set(graph['reachable_blob_sha1']), set(graph['reachable_commit_sha1'])
    frozen = datasets['frozen_dependencies']
    need(frozen.get('feature_agents_stopped') is True and type(frozen.get('keep_paths')) is list,
         'explicit_frozen_dependencies_required')
    keep = {p.casefold() for p in frozen['keep_paths']}
    released = set(frozen.get('released_active_paths', []))
    for path in (*frozen['keep_paths'], *released):
        relative(path)
    selected, retained = [], []
    def kept(name):
        folded = name.casefold()
        return any(folded == p or folded.startswith(p + '/') for p in keep)
    for row in datasets['duplicates']['files']:
        name = row['path']
        path = relative(name)
        if kept(name) or (row.get('active_handover_dependency_preserve_now') and name not in released):
            retained.append({'path': name, 'reason': 'frozen_or_unreleased_dependency'})
            continue
        try:
            pin = file_pin(path)
            need(pin['bytes'] == row['bytes'] and pin['sha256'] == row['sha256'], 'candidate_changed')
            with path.open('rb') as stream:
                raw = stream.read()
            blob = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
            need(blob == row['raw_Git_blob_sha1'] and blob in blobs, 'published_blob_not_preserved')
            selected.append({'path': name, **pin, 'category': 'published_exact_source_duplicate', 'Git_blob_sha1': blob})
        except (OSError, ValueError) as error:
            retained.append({'path': name, 'reason': type(error).__name__ + ':' + str(error)[:100]})
    for row in datasets['bundles']['files']:
        if not row.get('candidate_only_if_all_heads_published') or row.get('list_heads_exit') != 0:
            continue
        path = safe(row['path'])
        need(path.is_relative_to(ROOT), 'bundle_outside_project')
        name = path.relative_to(ROOT).as_posix()
        if kept(name):
            retained.append({'path': name, 'reason': 'frozen_dependency'})
            continue
        try:
            pin = file_pin(path, maximum=32 * 1024**2)
            heads = git_heads(path, args.git_dir)
            expected = sorted([h['commit'], h['ref']] for h in row['advertised_heads'])
            need(pin['bytes'] == row['bytes'] and heads == expected
                 and heads and all(h[0] in commits for h in heads), 'bundle_heads_not_preserved')
            need(file_pin(path, maximum=32 * 1024**2) == pin, 'bundle_changed')
            selected.append({'path': name, **pin, 'category': 'published_head_source_bundle', 'advertised_heads': heads})
        except (OSError, ValueError) as error:
            retained.append({'path': name, 'reason': type(error).__name__ + ':' + str(error)[:100]})
    subtrees = []
    wanted = args.include_rebuildable or []
    need(set(wanted) <= REBUILDABLE, 'unexpected_recursive_target')
    process = processes([relative(name) for name in wanted], args.powershell)
    need(not process['matches'], 'rebuildable_environment_or_cache_active')
    for name in wanted:
        need(frozen.get('exclusive_rebuildable_ownership_verified') is True
             and receipt.get('dependency_metadata_durable') is True,
             'rebuildable_shared_ownership_or_dependency_proof_missing')
        snapshot = tree_snapshot(name)
        need(not any(kept(r['path']) for r in snapshot['files']), 'retained_dependency_in_recursive_target')
        subtrees.append(snapshot)
    names = [r['path'].casefold() for r in selected]
    need(len(names) == len(set(names)) and len(selected) <= MAX_FILES, 'duplicate_or_excess_cleanup_file')
    plan = {'schema': 'djai-verified-narrow-cleanup-v1', 'project_root': str(ROOT),
            'created_utc': datetime.now(timezone.utc).isoformat(), 'inputs': pins,
            'files': selected, 'rebuildable_subtrees': subtrees, 'retained': retained,
            'process_snapshot': process, 'logical_selected_bytes': sum(r['bytes'] for r in selected) + sum(r['bytes'] for r in subtrees),
            'limitations': ['Logical file sizes are not reclaimed physical disk bytes.',
                           'No open-handle proof; explicit exclusive ownership and fresh process scan required.',
                           'Bundle proof covers exact advertised published heads; no claim about unreachable extra pack objects.',
                           'No originals/media/models/Git DB/root or whole.runtime deletion.']}
    output = safe(args.output)
    need(not output.exists() and output.parent.is_dir(), 'output_plan_must_be_fresh')
    for role, pin in pins.items():
        need(file_pin(pin['path'])['sha256'] == pin['sha256'], 'input_changed_before_plan')
    raw = (json.dumps(plan, indent=2, allow_nan=False) + '\n').encode()
    with output.open('xb') as stream:
        stream.write(raw)
    return {'plan': str(output), **file_pin(output, maximum=64 * 1024**2),
            'selected_files': len(selected), 'selected_subtrees': len(subtrees),
            'logical_selected_bytes': plan['logical_selected_bytes'], 'no_deletion_performed': True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for role in ('duplicates', 'bundles', 'graph', 'preservation', 'frozen-dependencies'):
        parser.add_argument('--' + role, required=True)
        parser.add_argument('--' + role + '-sha256', required=True)
    parser.add_argument('--git-dir', required=True)
    parser.add_argument('--powershell', required=True)
    parser.add_argument('--include-rebuildable', action='append', choices=sorted(REBUILDABLE))
    parser.add_argument('--output', required=True)
    print(json.dumps(prepare(parser.parse_args()), indent=2))


if __name__ == '__main__':
    main()
