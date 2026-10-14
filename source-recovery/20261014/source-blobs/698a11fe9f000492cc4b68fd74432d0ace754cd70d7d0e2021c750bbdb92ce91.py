"""Read-only Git/source audit; emits explicit publication lists only in this folder."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat
import subprocess

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
PREP = ROOT / '.runtime/discovery-current-ci-integration-preparation'
EXPECTED_HEAD = 'ccba761a9873da6a04a98e4c34831a05f66442c0'
MAX_FILE = 16 * 1024**2
held = {}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def stamp(path):
    s = path.lstat()
    return (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns)


def parents(path):
    result = []
    for p in reversed(path.parents):
        s = p.lstat()
        assert stat.S_ISDIR(s.st_mode) and not stat.S_ISLNK(s.st_mode)
        assert not getattr(s, 'st_file_attributes', 0) & 0x400
        result.append((str(p), s.st_dev, s.st_ino, s.st_mode))
    return tuple(result)


def hold(path):
    path = Path(path)
    before, ancestors = stamp(path), parents(path)
    assert path.resolve() == path and stat.S_ISREG(before[2]) and before[3] == 1
    assert 0 <= before[4] <= MAX_FILE
    with path.open('rb') as stream:
        first = os.fstat(stream.fileno())
        f = (first.st_dev, first.st_ino, first.st_mode, first.st_nlink,
             first.st_size, first.st_mtime_ns, first.st_ctime_ns)
        assert f[:6] == before[:6]
        raw = stream.read(before[4] + 1)
        last = os.fstat(stream.fileno())
        assert f == (last.st_dev, last.st_ino, last.st_mode, last.st_nlink,
                     last.st_size, last.st_mtime_ns, last.st_ctime_ns)
    assert stamp(path) == before and parents(path) == ancestors and len(raw) == before[4]
    record = (before, ancestors, raw)
    if path in held:
        assert record == held[path], 'Original input changed: ' + str(path)
    else:
        held[path] = record
    return raw


def reference(path, raw):
    return {'path': path, 'bytes': len(raw), 'sha256': sha(raw)}


def relative(path):
    p = PurePosixPath(path)
    assert not p.is_absolute() and '..' not in p.parts and p.as_posix() == path
    assert '\\' not in path and '\0' not in path and '\n' not in path
    return path


def git(*args, input=None):
    env = os.environ.copy()
    env['GIT_OPTIONAL_LOCKS'] = '0'
    result = subprocess.run(['git', '--no-optional-locks', *args], cwd=ROOT,
                            input=input, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            env=env, timeout=60, check=False)
    assert result.returncode == 0, result.stderr.decode('utf-8', 'replace')
    assert len(result.stdout) <= 64 * 1024**2
    return result.stdout


def publish(name, raw):
    path = HERE / name
    with path.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    assert path.read_bytes() == raw
    return reference(path.relative_to(ROOT).as_posix(), raw)


def json_bytes(value):
    return (json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + '\n').encode()


def main():
    assert Path.cwd().resolve() == ROOT
    self_raw = hold(Path(__file__).resolve())
    head = git('rev-parse', 'HEAD').decode().strip()
    assert head == EXPECTED_HEAD
    index_raw = git('ls-files', '--stage', '-z')
    tree_raw = git('ls-tree', '-r', '-z', 'HEAD')
    staged_raw = git('diff', '--cached', '--name-status', '-z')
    assert not staged_raw, 'Publication preparation requires an empty staged diff.'
    index = {}
    for record in index_raw.split(b'\0'):
        if record:
            meta, path = record.split(b'\t', 1)
            mode, oid, stage = meta.decode().split()
            assert stage == '0'
            index[path.decode()] = (mode, oid)
    tree = {}
    for record in tree_raw.split(b'\0'):
        if record:
            meta, path = record.split(b'\t', 1)
            mode, kind, oid = meta.decode().split()
            tree[path.decode()] = (mode, kind, oid)
    index_path_raw = git('rev-parse', '--git-path', 'index').decode().strip()
    index_path = Path(index_path_raw)
    if not index_path.is_absolute():
        index_path = ROOT / index_path
    original_index = hold(index_path)
    proposal_raw = hold(PREP / 'SOURCE-PROPOSAL.json')
    proposal = json.loads(proposal_raw)
    freeze_raw = hold(PREP / 'SOURCE-FREEZE.json')
    hold(PREP / 'PRIMARY-ASSOCIATION.json')
    assert proposal['target_count'] == len(proposal['targets']) == 23
    targets = {r['target']: r for r in proposal['targets']}
    assert len(targets) == 23
    overlay = {n: ROOT / r['proposed_path'] for n, r in targets.items()}
    manifest_name = 'development/pyin-production-ci-candidate/PUBLICATION-MANIFEST.json'
    manifest_raw = hold(overlay[manifest_name])
    manifest = json.loads(manifest_raw)
    assert len(manifest['current_closure']) == 534 and len(manifest['code_files']) == 330
    association_name = 'development/pyin-production-integration-candidate/CURRENT-SOURCE-ASSOCIATION.json'
    association = json.loads(hold(overlay[association_name]))
    required, replay_exclusions, direct_origins = {}, {}, []

    def add(row, reason):
        n = relative(row['path'])
        ref = {k: row[k] for k in ('path', 'bytes', 'sha256')}
        if n.startswith('.runtime/'):
            replay_exclusions.setdefault(n, {'reference': ref, 'reasons': []})['reasons'].append(reason)
            return
        assert not n.startswith(('models/', 'benchmarks/', '.venv/', '.git/'))
        assert Path(n).suffix.lower() not in {'.wav', '.mp3', '.flac', '.ogg', '.pt', '.pth', '.onnx', '.exe', '.dll', '.so', '.zip', '.tar'}
        if n in required:
            assert required[n]['expected_after'] == ref, 'Conflicting required row: ' + n
            required[n]['reasons'].append(reason)
        else:
            required[n] = {'expected_after': ref, 'reasons': [reason]}

    for key in ('current_closure', 'published_metadata', 'code_files', 'test_files', 'packet_files'):
        for row in manifest[key]:
            add(row, 'publication_manifest.' + key)
    add(manifest['historical_manifest_reference'], 'literal_historical_manifest')
    for row in association['files'].values():
        add(row, 'canonical28_fixture_required_files')
    for row in proposal['unchanged_control_material']:
        add(row, 'unchanged_canonical_discovery_controls')
    for name, target in targets.items():
        assert target['after']['path'] == name
        add(target['after'], 'reviewed_23_target_overlay')
        assert reference(name, hold(overlay[name])) == target['after']
        if target['before'] is not None:
            assert reference(name, hold(ROOT / target['original_path'])) == target['before']
    for name in sorted(targets):
        if not name.endswith('.json') or not any(word in name for word in (
                'CURRENT-SOURCE-ORIGIN', 'CURRENT-SOURCE-PINS', 'CONTROL-SOURCE-ORIGIN',
                'CANONICAL-EPOCH-TEMPLATE')):
            continue
        origin = json.loads(hold(overlay[name]))
        rows = origin.get('files', origin.get('rows', []))
        if isinstance(rows, dict):
            rows = [dict(v, path=v.get('path', k)) for k, v in rows.items()]
        for row in rows:
            add(row, 'direct_current_admission:' + name)
        for key in ('historical_origin_reference', 'historical_source_origin_reference'):
            if key in origin:
                add(origin[key], 'literal_origin_required_by:' + name)
        direct_origins.append({'path': name, 'direct_row_count': len(rows)})
    root_named = ['.gitattributes', '.gitignore', '.github/workflows/qualify-integration.yml',
                 'docs/PROGRESS.md', 'scripts/verify_autonomous_mix.py',
                 'development/technique-integration-candidate/harness.py',
                 'development/technique-integration-candidate/test_parent_publication.py']
    for name in root_named:
        add(reference(name, hold(ROOT / name)), 'explicit_root_current_integration')

    recipes = manifest['replay_targets']
    assert len(recipes) == 35
    for row in recipes:
        assert row['path'].startswith('.runtime/')
        add({**row, 'path': row['publication_path']}, 'historical_replay_source')
        assert reference(row['publication_path'], hold(ROOT / row['publication_path'])) == {
            'path': row['publication_path'], 'bytes': row['bytes'], 'sha256': row['sha256']}
    # The additional discovery history is replayed by its new Base helper.
    discovery_freeze_name = 'development/automatic-discovery-proof-reuse-canonical-controls/SOURCE-FREEZE.json'
    discovery_freeze = json.loads(hold(ROOT / discovery_freeze_name))
    for row in discovery_freeze['owned_files'] + discovery_freeze['external_files']:
        add(row, 'canonical_discovery_fixture_direct_hold')
    discovery_history = next(r for r in discovery_freeze['external_files'] if r['path'].startswith('.runtime/'))
    published_history_name = 'development/discovery-current-ci-candidate/literal_metadata/discovery-retention262-QUALIFIED.json'
    assert reference(discovery_history['path'], hold(overlay[published_history_name])) == discovery_history

    # Read only the required HEAD blobs; no worktree filters or index writes.
    oids = sorted({tree[n][2] for n in required if n in tree})
    packed = git('cat-file', '--batch', input=('\n'.join(oids) + '\n').encode())
    committed, offset = {}, 0
    for oid in oids:
        end = packed.index(b'\n', offset)
        got, kind, size = packed[offset:end].decode().split()
        assert got == oid and kind == 'blob'
        offset = end + 1
        size = int(size)
        raw = packed[offset:offset + size]
        assert len(raw) == size and packed[offset + size:offset + size + 1] == b'\n'
        assert hashlib.sha1(b'blob ' + str(size).encode() + b'\0' + raw).hexdigest() == oid
        committed[oid] = raw
        offset += size + 1
    assert offset == len(packed)

    missing, conflicts, rows, changes, ignored, states = [], [], [], [], [], {}
    for name in sorted(required):
        record = required[name]
        source = overlay.get(name, ROOT / name)
        if not source.exists():
            missing.append(name)
            continue
        raw = hold(source)
        assert reference(name, raw) == record['expected_after'], 'Required publication bytes mismatch: ' + name
        actual_path = ROOT / name
        current = reference(name, hold(actual_path)) if actual_path.exists() else None
        if name in targets:
            target = targets[name]
            if current == target['after']:
                state = 'installed_after'
            elif current == target['before']:
                state = 'original_before'
            else:
                state = 'unexpected_current'
                conflicts.append(name)
        else:
            state = 'current_exact'
            assert current == record['expected_after']
        states[state] = states.get(state, 0) + 1
        baseline = reference(name, committed[tree[name][2]]) if name in tree else None
        if name in tree:
            assert tree[name][0] == '100644' and tree[name][1] == 'blob'
            assert index.get(name) == (tree[name][0], tree[name][2])
        else:
            assert name not in index
        action = 'add_required_untracked' if baseline is None else (
            'update_tracked' if baseline != record['expected_after'] else 'already_committed_exact')
        row = {'path': name, **record, 'source_buffer': source.relative_to(ROOT).as_posix(),
               'head_reference': baseline, 'head_blob_oid': tree[name][2] if name in tree else None,
               'index_equals_head': name in tree, 'worktree_observed_reference': current,
               'worktree_state': state, 'publication_action': action}
        if name in targets:
            row['reviewed_before_reference'] = targets[name]['before']
            row['preserved_original_buffer'] = targets[name].get('original_path')
        rows.append(row)
        if action != 'already_committed_exact':
            changes.append(name)
    assert not missing and not conflicts
    attributes_raw = git('check-attr', '-z', '--stdin', 'text', 'filter',
                         input=b''.join(n.encode() + b'\0' for n in sorted(required)))
    attrs = attributes_raw.split(b'\0')
    assert attrs[-1] == b''
    for i in range(0, len(attrs) - 1, 3):
        name, attribute, value = (v.decode() for v in attrs[i:i + 3])
        assert name in required
        assert (attribute == 'text' and value == 'unset') or (attribute == 'filter' and value == 'unspecified')
    # check-ignore returns 1 if no selected path is ignored.
    ignored_result = subprocess.run(['git', '--no-optional-locks', 'check-ignore', '--no-index', '-z', '--stdin'],
                                    input=b''.join(n.encode() + b'\0' for n in changes), cwd=ROOT,
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30)
    assert ignored_result.returncode in (0, 1)
    ignored = [n.decode() for n in ignored_result.stdout.split(b'\0') if n]
    dirty = [n.decode() for n in git('diff', '--name-only', '-z').split(b'\0') if n]
    outside_dirty = sorted(set(dirty) - set(required))
    assert not outside_dirty
    source_members = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / 'src/djai').rglob('*.py'))
    test_members = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / 'tests').rglob('*.py'))
    assert source_members == manifest['production_members'] and len(source_members) == 116
    assert test_members == manifest['permanent_test_members'] and len(test_members) == 126
    assert all(n in required for n in source_members + test_members)
    for path in list(held):
        hold(path)
    assert git('rev-parse', 'HEAD').decode().strip() == head
    assert git('ls-files', '--stage', '-z') == index_raw
    assert not git('diff', '--cached', '--name-status', '-z')
    assert hold(index_path) == original_index

    complete = sorted(required)
    change_records = [r for r in rows if r['path'] in changes]
    counts = {'required_publication_files': len(rows), 'literal_paths_to_stage_after_installation': len(changes),
              'tracked_updates': sum(r['publication_action'] == 'update_tracked' for r in rows),
              'required_untracked_additions': sum(r['publication_action'] == 'add_required_untracked' for r in rows),
              'already_committed_exact': sum(r['publication_action'] == 'already_committed_exact' for r in rows),
              'current_closure': 534, 'code_files': 330, 'reviewed_targets': 23,
              'production_sources': 116, 'permanent_tests': 126,
              'missing_required_buffers': len(missing), 'unexpected_current_bytes': len(conflicts)}
    manifest_out = {
        'schema': 'discovery-current-ci-git-publication-intake-v1',
        'status': 'source_only_proposed_overlay_no_index_or_git_mutation',
        'head': head, 'counts': counts, 'worktree_observed_states': states,
        'source_proposal_reference': reference((PREP/'SOURCE-PROPOSAL.json').relative_to(ROOT).as_posix(), proposal_raw),
        'source_freeze_reference': reference((PREP/'SOURCE-FREEZE.json').relative_to(ROOT).as_posix(), freeze_raw),
        'projected_publication_manifest_reference': reference(manifest_name, manifest_raw),
        'git_before_after': {'head_unchanged': True, 'index_listing_sha256': sha(index_raw),
                             'index_body_sha256': sha(original_index), 'index_original_unchanged': True,
                             'staged_diff_empty': True, 'exact_bytes_text_unset_filter_unspecified': True},
        'rows': rows, 'direct_current_admission_tables': direct_origins,
        'runtime_paths_excluded_from_git': sorted(replay_exclusions),
        'historical_replay_recipes': recipes,
        'discovery_history_replay': {'original_runtime_reference': discovery_history,
                                     'published_path': published_history_name},
        'ignored_stage_paths': ignored, 'existing_tracked_dirty_paths': dirty,
        'unrelated_tracked_dirty_paths': outside_dirty,
        'scope': ['Publish the reviewed23 future targets, canonical discovery controls and required literal comparators.',
                  'Retain HEAD dependencies unchanged; include explicit current Repair/Connected and private28 admission files.',
                  'Do not stage .runtime, media, checkpoints, native binaries, virtual environments, or unrelated candidates.',
                  'Historical source freezes are literal required metadata; no recursive publication of their old runtime histories.',
                  'Root must install23 first, freshly reprove intended bytes and empty index, then stage only the exact changed-file list.',
                  'This is a source/publication intake audit, not CI execution, merge, natural-music or product acceptance.'],
        'audit_script_reference': reference(Path(__file__).relative_to(ROOT).as_posix(), self_raw)}
    outputs = []
    outputs.append(publish('PUBLICATION-INTAKE.json', json_bytes(manifest_out)))
    outputs.append(publish('REQUIRED-FILES.txt', ('\n'.join(complete) + '\n').encode()))
    outputs.append(publish('STAGE-ALLOWLIST.txt', ('\n'.join(changes) + '\n').encode()))
    outputs.append(publish('STAGE-PATHSPEC.nul', b''.join(n.encode() + b'\0' for n in changes)))
    review = {'schema': 'discovery-current-ci-publication-readonly-review-v1',
              'status': 'coherent_exact_proposed_publication_requires_root_installation_and_staging',
              'head': head, 'counts': counts, 'worktree_observed_states': states,
              'findings': [], 'required_untracked_additions': [r for r in change_records if r['head_reference'] is None],
              'tracked_changes': [r for r in change_records if r['head_reference'] is not None],
              'ignored_stage_paths': ignored, 'outputs': outputs,
              'historical_runtime_replay_count': len(recipes), 'additional_discovery_history_replay_count': 1,
              'current_runtime_records_not_staged': 22,
              'private28_direct_file_rows': len(association['files']),
              'parent_root_operations_remaining': ['Serialize23 installation and preserve its receipt.',
                   'Verify every selected path equals expected_after and exact attributes still preserve bytes.',
                   'Verify HEAD/index are unchanged/empty and explicitly review any new tracked dirty paths.',
                   'Stage only literal STAGE-PATHSPEC.nul, verify every staged blob and exact changed-file membership.',
                   'Commit/push/CI remain root-owned and unperformed by this audit.'],
              'evidence_limits': ['No executable dependency closure or runtime pass is inferred beyond the declared source tables.',
                   'Required existing HEAD files remain in checkout automatically; unchanged rows need no staging.',
                   'No cloud files, model/audio bodies, engine imports or tests were read or executed.']}
    outputs.append(publish('REVIEW.json', json_bytes(review)))
    print(json.dumps({'counts': counts, 'worktree_states': states, 'ignored': ignored, 'outputs': outputs}, indent=2))


if __name__ == '__main__':
    main()
