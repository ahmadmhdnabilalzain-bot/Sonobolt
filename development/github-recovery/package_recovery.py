"""Prepare only an explicitly pinned source-recovery allowlist. Never activate it."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import zipfile

from recovery_archive import (EMPTY_SHA, MAX_FILE, MAX_FILES, MAX_TOTAL, SCHEMA,
                              SHA1, SHA256, Refused, _json, identity,
                              inspect_archive, logical_path, no_links, read_file, require)

TEXT_EXTENSIONS = {'.py', '.pyi', '.js', '.ts', '.tsx', '.yml', '.yaml', '.toml',
                   '.md', '.ps1', '.sh', '.bat', '.cmd', '.css', '.html', '.c',
                   '.h', '.cpp', '.hpp', '.rs', '.go', '.sql', '.ini', '.cfg',
                   '.patch', '.diff', '.json', '.xml', '.txt', '.csv', '.log',
                   '.stdout', '.stderr'}
SPECIAL_FILES = {'license', 'copying', 'notice', 'copyright', 'dockerfile', 'makefile'}
FORBIDDEN_DIRS = {'.git', '.venv', 'venv', 'node_modules', 'site-packages',
                  '__pycache__', '.ssh', '.secrets', 'secrets', 'credentials'}
CREDENTIAL_NAME = re.compile(r'(?i)(?:^\.env(?:\.|$)|\.(?:pem|key|pfx|p12)$|'
                             r'(?:api[-_]?key|gemini[-_]?key|access[-_]?token|credentials?|'
                             r'secret|dpapi)[^/]*\.(?:txt|json|bin|dat)$)')
RULES = {
    'openai_like_literal': re.compile(rb'(?<![A-Za-z0-9])sk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{20,}'),
    'google_api_key_like': re.compile(rb'AIza[0-9A-Za-z_-]{30,}'),
    'github_token_like': re.compile(rb'(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{30,})'),
    'aws_access_key_like': re.compile(rb'(?:AKIA|ASIA)[A-Z0-9]{16}'),
    'private_key_PEM_like': re.compile(rb'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----'),
    'URL_userinfo': re.compile(rb'https?://[^\s/\'\"]{1,80}:[^\s/\'\"]{4,160}@'),
    'signed_or_token_URL': re.compile(rb'(?i)[?&](?:sig|signature|token|api_key|apikey|access_token|X-Amz-(?:Signature|Security-Token|Credential)|X-Goog-(?:Signature|Credential))=[A-Za-z0-9%_+/=-]{12,}'),
    'literal_Bearer': re.compile(rb'(?i)\bBearer[ \t]+[A-Za-z0-9._~+/=-]{12,}'),
    'generic_literal_assignment': re.compile(rb'(?i)(?:api[_-]?key|access[_-]?token|password|client[_-]?secret)\s*[\'\"]?\s*[:=]\s*[\'\"]([^\'\"\r\n]{8,200})[\'\"]'),
    'structured_transcript_text': re.compile(rb'[\"\'](?:word|text|lyrics_text|full_lyrics|transcript)[\"\']\s*:\s*[\"\'][^\"\'\r\n]{1,}'),
    'embedded_audio': re.compile(rb'data:audio/', re.I),
}
PLACEHOLDER = re.compile(rb'^(?:<.*>|\$\{.*\}|test[-_].*|dummy.*|example.*|fake.*|placeholder.*|your[_ -].*|redacted.*|change[_-]?me.*)$', re.I)
STATE = {'canonical-state/STAGED.patch': ['diff', '--cached', '--binary'],
         'canonical-state/WORKTREE.patch': ['diff', '--binary'],
         'canonical-state/INDEX-STAGE.z': ['ls-files', '--stage', '-z']}
SOFT_REVIEW_RULES = {'URL_userinfo', 'signed_or_token_URL', 'literal_Bearer',
                     'generic_literal_assignment', 'structured_transcript_text'}


def _counts(raw, *, index_state=False):
    counts = {}
    for name, pattern in RULES.items():
        found = list(pattern.finditer(raw))
        if name == 'generic_literal_assignment':
            found = [m for m in found if not PLACEHOLDER.fullmatch(m.group(1))]
        if found:
            counts[name] = len(found)
    if not index_state and (raw.startswith((b'\xff\xfe', b'\xfe\xff')) or b'\0' in raw):
        counts['unsupported_text_encoding'] = 1
    return counts


def _pin(value):
    require(type(value) is dict and type(value.get('bytes')) is int
            and 0 <= value['bytes'] <= MAX_FILE and type(value.get('sha256')) is str
            and SHA256.fullmatch(value['sha256']), 'invalid_source_identity')
    return {'bytes': value['bytes'], 'sha256': value['sha256']}


def _source_parts(relative):
    parts = logical_path(relative)
    lower = [p.casefold() for p in parts]
    require(not any(p in FORBIDDEN_DIRS or p.endswith('.git') for p in lower), 'forbidden_source_subtree')
    name = parts[-1]
    require(not CREDENTIAL_NAME.search(name), 'credential_source_path_refused')
    require(Path(name).suffix.casefold() in TEXT_EXTENSIONS or name.casefold() in SPECIAL_FILES,
            'media_model_archive_or_unselected_source_type')
    if 'models' in lower:
        require(name.casefold() in ('manifest.json', 'acquisition-manifest.json'), 'model_content_refused')
    return parts


def _local(source_root, relative):
    parts = _source_parts(relative)
    path = no_links(source_root.joinpath(*parts))
    require(path.resolve(strict=True).is_relative_to(source_root), 'source_escape')
    return path


def _run_git(argv):
    result = subprocess.run(argv, capture_output=True, timeout=45, check=False)
    require(result.returncode == 0, 'fixed_Git_capture_failed')
    require(len(result.stdout) <= MAX_FILE, 'fixed_Git_capture_too_large')
    return result.stdout


def _git(git_dir, *args):
    return _run_git(['git', '--no-replace-objects', '-c', 'core.fsmonitor=false',
                     '--git-dir=' + str(git_dir), *args])


def _capture(record, source_root, git_dir):
    kind = record['kind']
    if kind == 'local':
        return read_file(_local(source_root, record['relative']))
    if kind == 'git_blob':
        sha = record['Git_blob_sha1']
        require(SHA1.fullmatch(sha), 'invalid_Git_blob_SHA1')
        size = _git(git_dir, 'cat-file', '-s', sha).strip()
        require(size.isdigit() and int(size) <= MAX_FILE, 'Git_blob_too_large')
        raw = _git(git_dir, 'cat-file', 'blob', sha)
        require(hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest() == sha,
                'Git_blob_object_mismatch')
        return raw
    require(kind == 'fixed_state' and record['logical_path'] in STATE, 'unknown_source_capture')
    recipe = STATE[record['logical_path']]
    command = (['diff', '--no-ext-diff', '--no-textconv', *recipe[1:]]
               if recipe[0] == 'diff' else recipe)
    return _run_git(['git', '-c', 'core.fsmonitor=false', '-C', str(source_root), *command])


def _commit_join(old, metadata):
    rows = [r for r in old['file_records'] if 'Git_blob_sha1' in r]
    expected = {(r.get('commit'), r.get('ref'), r.get('source_path'),
                 r['Git_blob_sha1'], r['identity']['bytes']) for r in rows}
    commits = {r.get('commit') for r in rows}
    require(len(commits) == 5 and all(type(x) is str and SHA1.fullmatch(x) for x in commits),
            'five_pinned_unpublished_commits_required')
    branches = metadata.get('branches')
    require(type(branches) is list and len(branches) == 5, 'five_commit_metadata_branches_required')
    observed = set()
    for branch in branches:
        commit, ref = branch.get('commit'), branch.get('ref')
        require(type(commit) is str and SHA1.fullmatch(commit)
                and type(ref) is str and ref.startswith('refs/heads/'), 'invalid_commit_metadata')
        require(branch.get('unpublished_commit_count') == 1, 'unsupported_unpublished_history_shape')
        for row in branch['unique_at_tip_paths']:
            logical_path(row['path'])
            require(row.get('type') == 'blob' and row.get('mode') in ('100644', '100755')
                    and type(row.get('object')) is str and SHA1.fullmatch(row['object']),
                    'invalid_commit_tip_blob')
            observed.add((commit, ref, row['path'], row['object'], row['bytes']))
    require(observed == expected and {b['commit'] for b in branches} == commits,
            'commit_metadata_does_not_join_pinned_source_blobs')


def _history_plan(old, metadata, published, git_dir):
    """Admit only the five exact reviewed source commits, not a whole Git DB."""
    branches = metadata['branches']
    heads = {row['ref']: row['commit'] for row in branches}
    require(len(heads) == 5, 'duplicate_unpublished_refs')
    for ref, commit in heads.items():
        require(re.fullmatch(r'refs/heads/[A-Za-z0-9_./-]+', ref)
                and '..' not in ref and not ref.endswith(('/', '.')),
                'unsafe_unpublished_ref')
        require(_git(git_dir, 'rev-parse', '--verify', ref).decode().strip() == commit,
                'unpublished_ref_changed')
    remote = published.get('live_remote_refs')
    require(type(remote) is dict and remote and len(remote) <= 1000,
            'pinned_published_graph_missing')
    bases = sorted(set(remote.values()))
    require(all(type(sha) is str and SHA1.fullmatch(sha) for sha in bases),
            'invalid_published_graph_commit')
    commits = sorted(set(heads.values()))
    revisions = [*commits, '--not', *bases]
    actual = _git(git_dir, 'rev-list', *revisions).decode().splitlines()
    require(len(actual) == 5 and set(actual) == set(commits),
            'unpublished_history_not_exact_five_commits')
    objects = _git(git_dir, 'rev-list', '--objects', '--no-object-names', *revisions).decode().splitlines()
    require(len(objects) == len(set(objects)) and len(objects) <= 10000
            and all(SHA1.fullmatch(sha) for sha in objects), 'invalid_history_object_set')
    blob_ids, commit_ids = set(), set()
    for sha in objects:
        kind = _git(git_dir, 'cat-file', '-t', sha).decode().strip()
        size = _git(git_dir, 'cat-file', '-s', sha).strip()
        require(size.isdigit() and int(size) <= MAX_FILE, 'unpublished_history_object_too_large')
        require(kind in ('blob', 'tree', 'commit'), 'unsupported_unpublished_object_type')
        if kind == 'blob':
            blob_ids.add(sha)
        elif kind == 'commit':
            commit_ids.add(sha)
            require(not _counts(_git(git_dir, 'cat-file', 'commit', sha)),
                    'commit_metadata_requires_independent_review')
    expected_blobs = {r['Git_blob_sha1'] for r in old['file_records'] if 'Git_blob_sha1' in r}
    require(blob_ids == expected_blobs and commit_ids == set(commits),
            'history_contains_unreviewed_or_missing_source_objects')
    return {'advertised_heads': heads, 'published_prerequisite_graph': remote,
            'unpublished_commits': commits, 'unique_source_blobs': sorted(blob_ids),
            'unique_object_count': len(objects)}


def _bundle_history(plan, output, git_dir):
    """Create one inert incremental bundle; never change refs or activate source."""
    path = output / 'five-unpublished-commits.bundle'
    require(not path.exists(), 'history_bundle_must_be_fresh')
    bases = sorted(set(plan['published_prerequisite_graph'].values()))
    _git(git_dir, 'bundle', 'create', str(path), *sorted(plan['advertised_heads']), '--not', *bases)
    raw = read_file(path)
    require(raw.startswith((b'# v2 git bundle\n', b'# v3 git bundle\n')), 'invalid_git_bundle_header')
    _git(git_dir, 'bundle', 'verify', str(path))
    listed = _git(git_dir, 'bundle', 'list-heads', str(path)).decode().splitlines()
    heads = {}
    for line in listed:
        sha, ref = line.split(' ', 1)
        require(ref not in heads and SHA1.fullmatch(sha), 'invalid_bundle_advertised_heads')
        heads[ref] = sha
    require(heads == plan['advertised_heads'], 'bundle_advertised_heads_mismatch')
    return raw, {'logical_path': 'git-history/five-unpublished-commits.bundle',
                 'identity': identity(raw), 'verification': 'git_bundle_verify_zero_exit', **plan}


def _load_input(path, sha):
    require(type(sha) is str and SHA256.fullmatch(sha), 'invalid_input_manifest_SHA256')
    raw = read_file(path)
    require(hashlib.sha256(raw).hexdigest() == sha, 'input_manifest_SHA256_mismatch')
    data = _json(raw)
    require(type(data) is dict, 'input_manifest_not_object')
    return data, raw


def _write_member(archive, name, raw):
    logical_path(name)
    info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
    info.create_system = 3
    info.external_attr = 0o100600 << 16
    info.compress_type = zipfile.ZIP_DEFLATED
    archive.writestr(info, raw, compresslevel=6)


def package(*, source_root, git_dir, output, inputs):
    """`inputs` is role -> (explicit JSON path, caller supplied SHA256)."""
    required = {'old_proposal', 'ignored_extension', 'risk_list', 'published_map', 'commit_metadata'}
    require(required <= set(inputs) <= required | {'extra_allowlist', 'reviewed_fixtures'},
            'required_pinned_inputs_missing')
    source_root = no_links(source_root).resolve(strict=True)
    git_dir = no_links(git_dir).resolve(strict=True)
    require(source_root.is_dir() and git_dir.is_dir(), 'source_or_Git_directory_missing')
    output = no_links(output)
    require(not output.exists() and output.parent.is_dir(), 'output_must_be_fresh')
    loaded, pins = {}, {}
    for role, (path, sha) in inputs.items():
        data, raw = _load_input(path, sha)
        loaded[role] = data
        pins[role] = {'path_for_audit_only': str(Path(path)), **identity(raw)}
    old, ignored = loaded['old_proposal'], loaded['ignored_extension']
    require(old.get('status') == 'PROPOSAL_ONLY_NO_ASSET_OR_BRANCH_CREATED'
            and ignored.get('status') == 'PROPOSAL_ONLY_NOT_COPIED_OR_PUBLISHED', 'unsupported_proposal_status')
    _commit_join(old, loaded['commit_metadata'])
    reviews = {}
    if 'reviewed_fixtures' in loaded:
        review = loaded['reviewed_fixtures']
        require(review.get('schema') == 'djai-independent-source-fixture-review-v1',
                'unsupported_fixture_review')
        for row in review['files']:
            sha, counts = row.get('sha256'), row.get('allowed_rule_counts')
            require(type(sha) is str and SHA256.fullmatch(sha) and sha not in reviews
                    and row.get('decision') == 'independently_verified_no_real_secret_or_private_lyrics'
                    and row.get('category') in ('synthetic_fixture', 'environment_variable_name_or_template')
                    and type(counts) is dict and set(counts) <= SOFT_REVIEW_RULES
                    and all(type(n) is int and n > 0 for n in counts.values()),
                    'invalid_or_hard_rule_fixture_exception')
            paths = row.get('source_paths')
            require(type(paths) is list and paths and len(paths) == len(set(paths)),
                    'fixture_review_exact_source_paths_required')
            for path in paths:
                logical_path(path)
            reviews[sha] = {'counts': counts, 'paths': set(paths)}
    denied_paths, denied_hashes = set(), set()
    private_paths, private_hashes = set(), set()
    for index, row in enumerate([*old.get('excluded_retained_local_no_upload', []),
                                *loaded['risk_list'].get('files', [])]):
        path = row.get('source_path', row.get('path'))
        if path:
            logical_path(path)
            denied_paths.add(path.casefold())
            if index < len(old.get('excluded_retained_local_no_upload', [])):
                private_paths.add(path.casefold())
        sha = row.get('sha256', row.get('identity', {}).get('sha256'))
        if sha:
            require(SHA256.fullmatch(sha), 'invalid_risk_SHA256')
            denied_hashes.add(sha)
            if index < len(old.get('excluded_retained_local_no_upload', [])):
                private_hashes.add(sha)
    records, excluded = [], []

    def add(logical, pin, origin, *, relative=None, Git_blob_sha1=None, fixed_state=False,
            review_path=None):
        logical_path(logical)
        pin = _pin(pin)
        if relative:
            logical_path(relative)
        source_path = review_path or relative
        if source_path:
            logical_path(source_path)
        reviewed = reviews.get(pin['sha256'])
        allowed_review = reviewed is not None and source_path in reviewed['paths']
        never_override = ((source_path and source_path.casefold() in private_paths)
                          or pin['sha256'] in private_hashes)
        pending = ((source_path and source_path.casefold() in denied_paths)
                   or pin['sha256'] in denied_hashes)
        if never_override or (pending and not allowed_review):
            excluded.append({'logical_path': logical, 'origin': origin, 'identity': pin,
                             'reason': 'pending_private_or_credential_review_by_path_or_SHA256'})
            return
        kind = 'fixed_state' if fixed_state else 'git_blob' if Git_blob_sha1 else 'local'
        record = {'logical_path': logical, **pin, 'origin': origin, 'kind': kind}
        if relative:
            record['relative'] = relative
        if source_path:
            record['review_path'] = source_path
        if Git_blob_sha1:
            require(type(Git_blob_sha1) is str and SHA1.fullmatch(Git_blob_sha1), 'invalid_Git_blob_SHA1')
            _source_parts(source_path)
            record['Git_blob_sha1'] = Git_blob_sha1
        if kind == 'local':
            require(relative is not None, 'local_source_path_missing')
            path = _local(source_root, relative)
            require(not path.is_relative_to(output) and path != Path(__file__).resolve(),
                    'output_or_packager_self_capture_refused')
        records.append(record)

    for row in old['file_records']:
        require(row.get('disposition') == 'ALLOW_PRIVATE_SOURCE_RECOVERY_CANDIDATE'
                and not row.get('credential_rule_counts')
                and not row.get('lyric_or_embedded_media_rule_counts'), 'old_record_not_allowed')
        logical = row['asset_path']
        if 'capture_command' in row:
            expected = ['git', '-C', 'CANONICAL_SOURCE_ROOT', *STATE.get(logical, [])]
            require(logical in STATE and row['capture_command'] == expected, 'arbitrary_capture_command_refused')
            add(logical, row['identity'], {'type': 'fixed_Git_state', 'recipe': STATE[logical]}, fixed_state=True)
        elif 'Git_blob_sha1' in row:
            add(logical, row['identity'], {'type': 'unpublished_commit_blob',
                'commit': row.get('commit'), 'ref': row.get('ref'),
                'repository_path': row.get('source_path')}, Git_blob_sha1=row['Git_blob_sha1'],
                review_path=row.get('source_path'))
        else:
            add(logical, row['identity'], {'type': 'local_snapshot', 'relative': row['source_path']},
                relative=row['source_path'])
    for row in old.get('empty_files_reconstruct_from_manifest', []):
        add('canonical/' + row['source_path'], {'bytes': 0, 'sha256': EMPTY_SHA},
            {'type': 'empty_local_file', 'relative': row['source_path']}, relative=row['source_path'])
    for row in ignored['files']:
        require(row.get('disposition') in ('UNPROVED_PLAIN_SOURCE_RECOVERY_CANDIDATE',
                'UNPROVED_COMPANION_METADATA_RECOVERY_CANDIDATE')
                and not row.get('credential_rule_counts') and not row.get('private_or_lyric_rule_counts'),
                'ignored_record_not_allowed')
        add('ignored-source/' + row['path'], row,
            {'type': 'ignored_local_snapshot', 'relative': row['path']}, relative=row['path'])
    # Independent review explicitly enrolls risk-only source, as well as waiving
    # its exact soft flags. Unreviewed/private rows are recorded without reading.
    for row in loaded['risk_list']['files']:
        add('reviewed-risk-source/' + row['path'], row,
            {'type': 'independently_reviewed_risk_source', 'relative': row['path']},
            relative=row['path'])
    if 'extra_allowlist' in loaded:
        extra = loaded['extra_allowlist']
        require(extra.get('schema') == 'djai-reviewed-extra-source-allowlist-v1', 'unsupported_extra_allowlist')
        for row in extra['files']:
            require(row.get('content_review') == 'independently_reviewed_source_only'
                    and not row.get('credential_rule_counts') and not row.get('private_or_lyric_rule_counts'),
                    'extra_source_not_reviewed')
            add(row['logical_path'], row, {'type': 'explicit_reviewed_extra', 'relative': row['source_path']},
                relative=row['source_path'])
    # Preserve these pinned metadata documents as ordinary inactive logical files.
    for role in sorted(inputs):
        path, _ = inputs[role]
        relative = Path(path).resolve(strict=True).relative_to(source_root).as_posix()
        add('recovery-metadata/' + role + '.json', pins[role],
            {'type': 'pinned_recovery_metadata', 'role': role}, relative=relative)
    require(0 < len(records) <= MAX_FILES, 'logical_file_count')
    names, total = {}, 0
    for row in records:
        folded = row['logical_path'].casefold()
        require(folded not in names, 'duplicate_or_case_colliding_logical_path')
        names[folded] = row
        total += row['bytes']
    require(total <= MAX_TOTAL * 8, 'logical_total_size')
    history_plan = _history_plan(old, loaded['commit_metadata'], loaded['published_map'], git_dir)
    require({r.get('Git_blob_sha1') for r in records if r['kind'] == 'git_blob'}
            == set(history_plan['unique_source_blobs']), 'risk_excluded_source_blocks_complete_history')
    output.mkdir(exist_ok=False)
    try:
        blobs, logical_files = {}, []
        for row in records:
            raw = _capture(row, source_root, git_dir)
            require(identity(raw) == {'bytes': row['bytes'], 'sha256': row['sha256']}, 'source_identity_changed')
            index_state = row['logical_path'] == 'canonical-state/INDEX-STAGE.z'
            counts = _counts(raw, index_state=index_state)
            review = reviews.get(row['sha256'])
            require(not counts or (review is not None and review['counts'] == counts
                    and row.get('review_path') in review['paths'] and set(counts) <= SOFT_REVIEW_RULES),
                    'fresh_source_content_requires_independent_review')
            if raw:
                blobs.setdefault(row['sha256'], raw)
                require(sum(len(x) for x in blobs.values()) <= MAX_TOTAL, 'unique_blob_total_size')
            logical_files.append({'logical_path': row['logical_path'], 'bytes': len(raw),
                'sha256': row['sha256'], 'storage': 'blob' if raw else 'empty', 'origin': row['origin'],
                'reviewed_soft_rule_exception': counts if counts else None})
        history_raw, history_proof = _bundle_history(history_plan, output, git_dir)
        history_pin = identity(history_raw)
        blobs.setdefault(history_pin['sha256'], history_raw)
        require(sum(len(x) for x in blobs.values()) <= MAX_TOTAL, 'unique_blob_total_size')
        logical_files.append({'logical_path': history_proof['logical_path'], **history_pin,
            'storage': 'blob', 'origin': {'type': 'fresh_git_verified_incremental_source_history'},
            'reviewed_soft_rule_exception': None})
        manifest = {'schema': SCHEMA, 'activation': 'UNACTIVATED_SOURCE_RECOVERY_ONLY',
            'source_root_for_audit_only_never_extraction_authority': str(source_root),
            'inputs': pins, 'files': logical_files,
            'blobs': [{'sha256': sha, 'bytes': len(raw)} for sha, raw in sorted(blobs.items())],
            'excluded_pending_review': excluded,
            'incremental_git_history': history_proof,
            'limits': ['No source activation, patch application, model/API/audio work or merge qualification.',
                       'Original C: locations are audit provenance only. Extraction uses only validated logical relative paths.',
                       'Pinned input documents, source blobs and Git-verified incremental five-commit bundle are preserved.',
                       'Bundle prerequisites require the pinned published GitHub graph; no refs are applied by this utility.']}
        manifest_raw = (json.dumps(manifest, indent=2, allow_nan=False) + '\n').encode()
        require(len(manifest_raw) <= MAX_FILE, 'recovery_manifest_too_large')
        partial = output / 'djai-source-recovery.partial.zip'
        with zipfile.ZipFile(partial, 'x', compression=zipfile.ZIP_DEFLATED) as archive:
            _write_member(archive, 'RECOVERY-MANIFEST.json', manifest_raw)
            for sha, raw in sorted(blobs.items()):
                _write_member(archive, 'blobs/' + sha, raw)
        # Re-read all pinned inputs and every source/capture after the archive is built.
        for role, (path, _) in inputs.items():
            require(identity(read_file(path)) == {k: pins[role][k] for k in ('bytes', 'sha256')},
                    'input_manifest_changed_before_finalization')
        for row in records:
            require(identity(_capture(row, source_root, git_dir)) == {'bytes': row['bytes'], 'sha256': row['sha256']},
                    'source_changed_before_finalization')
        require(identity(read_file(output / 'five-unpublished-commits.bundle')) == history_pin,
                'history_bundle_changed_before_finalization')
        require(_history_plan(old, loaded['commit_metadata'], loaded['published_map'], git_dir)
                == history_plan, 'history_graph_changed_before_finalization')
        with partial.open('rb') as stream:
            sha = hashlib.file_digest(stream, 'sha256').hexdigest()
        verification = inspect_archive(partial, sha)
        final = output / 'djai-source-recovery.zip'
        require(not final.exists(), 'final_archive_already_exists')
        partial.rename(final)
        result = {'status': 'source_recovery_asset_built_not_uploaded', 'archive': final.name,
            'bytes': final.stat().st_size, 'sha256': sha, 'verification': verification,
            'recovery_manifest_identity': identity(manifest_raw), 'logical_files': len(logical_files),
            'unique_blobs': len(blobs), 'excluded_pending_review': excluded,
            'original_sources_unchanged_under_exact_identity_readback': True,
            'source_activation': False, 'GitHub_publication': False, 'merge_clearance': False}
        (output / 'RECOVERY-MANIFEST.json').write_bytes(manifest_raw)
        (output / 'RESULT.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf8')
        return result
    except Exception as error:
        (output / 'FAILED.json').write_text(json.dumps({'status': 'source_recovery_packaging_failed',
            'exception_type': type(error).__name__, 'reason_code': str(error) if type(error) is Refused else None,
            'no_originals_modified_or_deleted': True, 'no_publication_or_source_activation': True}) + '\n', encoding='utf8')
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', required=True)
    parser.add_argument('--git-dir', required=True)
    parser.add_argument('--output', required=True)
    roles = ('old-proposal', 'ignored-extension', 'risk-list', 'published-map', 'commit-metadata',
             'extra-allowlist', 'reviewed-fixtures')
    for role in roles:
        parser.add_argument('--' + role, required=role not in ('extra-allowlist', 'reviewed-fixtures'))
        parser.add_argument('--' + role + '-sha256', required=role not in ('extra-allowlist', 'reviewed-fixtures'))
    args = parser.parse_args()
    inputs = {}
    for role in roles:
        key = role.replace('-', '_')
        value, sha = getattr(args, key), getattr(args, key + '_sha256')
        require(bool(value) == bool(sha), 'extra_input_and_SHA256_jointly_required')
        if value:
            inputs[key] = (value, sha)
    print(json.dumps(package(source_root=args.source_root, git_dir=args.git_dir,
                             output=args.output, inputs=inputs), indent=2))


if __name__ == '__main__':
    main()
