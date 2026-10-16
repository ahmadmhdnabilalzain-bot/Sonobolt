"""Bounded, metadata-only ignored source preservation inventory; no app imports."""
from pathlib import Path
import collections
import datetime
import hashlib
import json
import os
import re
import stat
import subprocess
import time

BASE = Path(r'C:/Users/Opera/Projects/DJAI')
ROOT = BASE / '.runtime'
OUT = ROOT / 'ignored-source-preservation-audit'
RELAY = ROOT / 'intro-corpus-20261014/github-sync.git'
START = time.monotonic()
MAX_SECONDS = 180
MAX_TOTAL_BYTES = 256 * 1024**2
MAX_FILE_BYTES = 16 * 1024**2
SOURCE = {'.py', '.pyi', '.js', '.ts', '.tsx', '.yml', '.yaml', '.toml', '.md',
          '.ps1', '.sh', '.bat', '.cmd', '.css', '.html', '.c', '.h', '.cpp',
          '.hpp', '.rs', '.go', '.sql', '.ini', '.cfg', '.patch', '.diff'}
METADATA = {'.json', '.xml', '.txt', '.csv', '.log', '.stdout', '.stderr'}
SPECIAL = {'dockerfile', 'license', 'copying', 'notice', 'copyright', 'makefile'}
EXCLUDED_DIRS = {'.git', '.venv', 'venv', 'node_modules', 'site-packages',
                 '__pycache__', '.ssh', '.secrets', 'secrets', 'credentials'}
CREDS = re.compile(r'(?i)(?:^\.env(?:\.|$)|\.(?:pem|key|pfx|p12)$|'
                   r'(?:api[-_]?key|gemini[-_]?key|access[-_]?token|'
                   r'credentials?|secret|dpapi)[^/]*\.(?:txt|json|bin|dat)$)')
RULES = {
    'openai_like_literal': re.compile(rb'(?<![A-Za-z0-9])sk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{20,}'),
    'google_api_key_like': re.compile(rb'AIza[0-9A-Za-z_-]{30,}'),
    'github_token_like': re.compile(rb'(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{30,})'),
    'aws_access_key_like': re.compile(rb'(?:AKIA|ASIA)[A-Z0-9]{16}'),
    'private_key_pem_like': re.compile(rb'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----'),
    'credential_url_userinfo': re.compile(rb'https?://[^\s/\'\"]{1,80}:[^\s/\'\"]{4,160}@'),
    'signed_or_token_query': re.compile(rb'[?&](?:api_key|apikey|access_token|token|sig|signature)=[A-Za-z0-9%_+/=-]{12,}', re.I),
    'generic_literal_assignment': re.compile(rb'(?i)(?:api[_-]?key|access[_-]?token|password|client[_-]?secret)\s*[\'\"]?\s*[:=]\s*[\'\"]([^\'\"\r\n]{8,200})[\'\"]'),
}
PLACEHOLDER = re.compile(rb'^(?:<.*>|\$\{.*\}|test[-_].*|dummy.*|example.*|fake.*|placeholder.*|your[_ -].*|redacted.*|change[_-]?me.*)$', re.I)


def dump(name, value):
    (OUT / name).write_text(json.dumps(value, indent=2, allow_nan=False) + '\n', encoding='utf8')


def scan(raw):
    hits = {}
    for name, pattern in RULES.items():
        matches = list(pattern.finditer(raw))
        if name == 'generic_literal_assignment':
            matches = [m for m in matches if not PLACEHOLDER.fullmatch(m.group(1))]
        if matches:
            hits[name] = len(matches)
    risks = {}
    for name, pattern in {
        'structured_transcript_text': rb'[\"\'](?:word|text|lyrics_text|full_lyrics|transcript)[\"\']\s*:\s*[\"\'][^\"\'\r\n]{1,}',
        'embedded_audio_data': rb'data:audio/',
    }.items():
        count = len(re.findall(pattern, raw, re.I))
        if count:
            risks[name] = count
    return hits, risks


def main():
    started = datetime.datetime.now(datetime.timezone.utc).isoformat()
    authority = ROOT / 'github-handover-storage-audit/REF-PRESERVATION.json'
    authority_raw = authority.read_bytes()
    refs = json.loads(authority_raw)['live_remote_heads']
    heads = sorted(set(refs.values()))
    argv = ['git', '--git-dir=' + str(RELAY)]
    result = subprocess.run([*argv, 'rev-list', '--objects', '--no-object-names', '--stdin'],
                            input=('\n'.join(heads) + '\n').encode(), capture_output=True,
                            timeout=45, check=True)
    objects = sorted(set(result.stdout.decode().splitlines()))
    result = subprocess.run([*argv, 'cat-file', '--batch-check=%(objectname) %(objecttype)'],
                            input=('\n'.join(objects) + '\n').encode(), capture_output=True,
                            timeout=45, check=True)
    blobs = {line.split()[0] for line in result.stdout.decode().splitlines()
             if line.split()[1] == 'blob'}
    dump('PUBLISHED-GRAPH.json', {'authority_path': str(authority.relative_to(BASE)),
         'authority_sha256': hashlib.sha256(authority_raw).hexdigest(),
         'pinned_remote_refs': refs, 'remote_head_objects': heads,
         'reachable_object_count': len(objects), 'reachable_blob_count': len(blobs),
         'reachable_blob_sha1': sorted(blobs),
         'live_refresh_performed': False,
         'scope': 'Independently recomputed graph from cached, previously live-verified 106 refs; conservative snapshot, not new network observation.'})
    files, skipped, walk_errors = [], [], []
    stack = [ROOT]
    while stack:
        directory = stack.pop()
        try:
            with os.scandir(directory) as entries:
                for entry in entries:
                    path = Path(entry.path)
                    rel = path.relative_to(BASE).as_posix()
                    try:
                        info = entry.stat(follow_symlinks=False)
                        if path == OUT:
                            skipped.append({'path': rel, 'reason': 'own_output_subtree_not_scanned'})
                            continue
                        if entry.is_symlink() or getattr(info, 'st_reparse_tag', 0):
                            skipped.append({'path': rel, 'reason': 'symlink_or_reparse_not_followed'})
                            continue
                        if entry.is_dir(follow_symlinks=False):
                            if entry.name.lower() in EXCLUDED_DIRS or entry.name.lower().endswith('.git'):
                                skipped.append({'path': rel, 'reason': 'Git_environment_cache_or_credential_subtree_not_walked'})
                            else:
                                stack.append(path)
                            continue
                        if not stat.S_ISREG(info.st_mode):
                            skipped.append({'path': rel, 'reason': 'not_regular_file'})
                            continue
                        suffix = path.suffix.lower()
                        size = info.st_size
                        if CREDS.search(entry.name):
                            skipped.append({'path': rel, 'bytes': size, 'reason': 'credential_filename_content_not_read'})
                            continue
                        is_source = suffix in SOURCE or entry.name.lower() in SPECIAL
                        if not is_source and suffix not in METADATA:
                            skipped.append({'path': rel, 'bytes': size, 'reason': 'not_selected_plain_source_or_metadata'})
                            continue
                        if size > MAX_FILE_BYTES:
                            skipped.append({'path': rel, 'bytes': size, 'reason': 'exceeds_16MiB_plaintext_cap'})
                            continue
                        if suffix == '.html' and size > 1024**2:
                            skipped.append({'path': rel, 'bytes': size, 'reason': 'large_generated_HTML_deferred_not_source_proof'})
                            continue
                        if not is_source and size > 128 * 1024:
                            skipped.append({'path': rel, 'bytes': size, 'reason': 'metadata_over_128KiB_deferred_not_source_proof'})
                            continue
                        if not is_source and re.search(r'(?i)(?:private|transcript|lyrics|words\.json)', rel):
                            skipped.append({'path': rel, 'bytes': size, 'reason': 'private_or_lyric_metadata_path_not_read'})
                            continue
                        priority = (2 if suffix == '.html' else 1 if suffix in ('.c', '.h', '.cpp', '.hpp') else 0) if is_source else 3
                        files.append((priority, rel, size, info.st_mtime_ns, info.st_ino))
                    except OSError as error:
                        walk_errors.append({'path': rel, 'error': type(error).__name__})
        except OSError as error:
            walk_errors.append({'path': str(directory.relative_to(BASE)), 'error': type(error).__name__})
    files.sort(key=lambda r: (r[0], '/proposed/' not in r[1], '/assembled/' in r[1], r[1]))
    rows, read_bytes = [], 0
    for priority, rel, size, mtime, inode in files:
        if time.monotonic() - START >= MAX_SECONDS:
            skipped.append({'path': rel, 'bytes': size, 'reason': '180second_inventory_read_cap'})
            continue
        if read_bytes + size > MAX_TOTAL_BYTES:
            skipped.append({'path': rel, 'bytes': size, 'reason': '768MiB_total_plaintext_read_cap'})
            continue
        path = BASE / rel
        try:
            raw = path.read_bytes()
            read_bytes += len(raw)
            post = path.stat(follow_symlinks=False)
            # Windows scandir.stat documents zero st_ino even when Path.stat
            # returns a real file ID. Size/mtime and link flags are comparable.
            if ((len(raw), post.st_size, post.st_mtime_ns) != (size, size, mtime)
                    or path.is_symlink() or getattr(post, 'st_reparse_tag', 0)):
                skipped.append({'path': rel, 'bytes': size, 'reason': 'file_changed_during_snapshot'})
                continue
            sha256 = hashlib.sha256(raw).hexdigest()
            sha1 = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
            published = sha1 in blobs
            secrets, risks = scan(raw) if not published else ({}, {})
            if published:
                disposition = 'PUBLISHED_EXACT_BLOB_CLEANUP_CANDIDATE_AFTER_HANDOVER'
            elif secrets or risks:
                disposition = 'UNPROVED_EXCLUDED_PENDING_PRIVATE_OR_CREDENTIAL_REVIEW'
            else:
                disposition = 'UNPROVED_PLAIN_SOURCE_RECOVERY_CANDIDATE'
            rows.append({'path': rel, 'bytes': size, 'mtime_ns': mtime,
                         'sha256': sha256, 'raw_Git_blob_sha1': sha1,
                         'source_or_metadata': 'source_doc' if priority < 3 else 'metadata_log',
                         'proved_in_pinned_published_blob_graph': published,
                         'credential_rule_counts': secrets, 'private_or_lyric_rule_counts': risks,
                         'credential_scan_not_repeated_for_already_published_blob': published,
                         'disposition': disposition})
        except OSError as error:
            walk_errors.append({'path': rel, 'error': type(error).__name__})
    dump('FILES.json', {'files': rows})
    dump('SKIPPED.json', {'entries': skipped, 'walk_errors': walk_errors,
         'subtree_scope': 'Excluded directory entries identify intentionally unenumerated descendant subtrees; no claim of descendant counts.'})
    by_disposition = collections.defaultdict(lambda: {'files': 0, 'bytes': 0})
    for row in rows:
        value = by_disposition[row['disposition']]
        value['files'] += 1
        value['bytes'] += row['bytes']
    summary = {'started_utc': started, 'finished_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
         'elapsed_seconds': round(time.monotonic() - START, 3),
         'selected_plaintext_files': len(files), 'hashed_files': len(rows),
         'read_bytes': read_bytes, 'bounds': {'seconds': MAX_SECONDS, 'total_plaintext_bytes': MAX_TOTAL_BYTES,
                                          'each_plaintext_bytes': MAX_FILE_BYTES},
         'dispositions': dict(by_disposition),
         'skipped_by_reason': dict(collections.Counter(x['reason'] for x in skipped)),
         'walk_errors': len(walk_errors), 'source_files_before_metadata': True,
         'snapshot_refresh_at_cutoff_required': True,
         'not_read': 'Credential-named data, obvious private/lyric metadata, media, weights, archive binaries, Git databases, installed environments.',
         'source_copies_uploads_deletions_Git_mutations_target_import_tests_DSP': False,
         'limits': ['Exact published blob availability does not establish activation or feature quality.',
                    'Unproved credential/lyric rules are heuristic; no full secret/rights certification.',
                    'Already-published blobs were hashed, not rescanned for content safety; do not newly publish them based on this inventory.',
                    'No whole-directory cleanup authorization. Preserve active checkpoints, current source/reviews, ownership manifests and unique metadata until verified handover.']}
    dump('SUMMARY.json', summary)
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
