"""Allowlisted source recovery only; no deletion, Git writes or network activity."""
import collections
import hashlib
import json
from pathlib import Path
import re
import subprocess

HERE = Path(__file__).resolve().parent
MAIN = Path('C:/Users/Opera/Projects/DJAI')
OTHER = Path('C:/Users/Opera/Projects/DJAI-prepared-production-review')
BARE = MAIN/'.runtime/intro-corpus-20261014/github-sync.git'
MAX_FILE = 20*1024**2
MAX_PACKET = 180*1024**2
CODE = {'.py', '.ps1', '.sh', '.js', '.ts', '.tsx', '.jsx', '.sql', '.bat', '.cmd'}
DOC = {'.md', '.rst', '.toml', '.yaml', '.yml', '.cfg', '.ini', '.html', '.css'}
COMMITS = ['25895a79fe0328fe981e8564ac95d897c324376d',
           'ac8ccd3db2e05f7cd96a77cd52224bf923843c99',
           '0153f549fd9794feb34e17ad878e98252a030c6b',
           '799b02783963bfb45860f9eb19f8088c885f9ec9']
SENSITIVE_NAME = re.compile(r'(^|[_. /\\-])(secret|credentials?|password|api[-_ ]?key|private[-_ ]?key|token)([_. /\\-]|$)', re.I)
RULES = {
    'google_api_key': re.compile(r'AIza[0-9A-Za-z_-]{35}'),
    'github_token': re.compile(r'(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{40,})'),
    'openai_or_anthropic_token': re.compile(r'\bsk-(?:proj-|ant-)?[A-Za-z0-9_-]{30,}'),
    'aws_access_key_id': re.compile(r'\b(?:AKIA|ASIA)[A-Z0-9]{16}\b'),
    'private_key_header': re.compile(r'-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----'),
    'literal_secret_assignment': re.compile(r'''(?i)(?:api[_-]?key|client[_-]?secret|password|access[_-]?token)\s*[:=]\s*["'](?=[A-Za-z0-9_/-]*[0-9])(?=[A-Za-z0-9_/-]*[A-Za-z])[A-Za-z0-9_/-]{24,}["']'''),
}
INSTALLED = re.compile(r'(^|/)(site-packages|node_modules|__pycache__|[^/]+\.dist-info|[^/]+\.egg-info)(/|$)|(^|/)(?:\.venv|venv|vendor|installed)(/|$)|structure-runtime-dependencies|\.runtime/temp/pytest', re.I)
REPORT = re.compile(r'(^|/)(demo-output|outputs?|input|cloud-reports|reports?|actual-red|actual-green)(/|$)|(?:^|/)(?:transcript|lyrics|word-timeline|analysis|evidence|result|stdout|stderr|worker|audio-review|independent-audit|review-evidence|benchmark-audit|baseline-independent-observation)[^/]*\.', re.I)
CONFIG_JSON = re.compile(r'(?:manifest|freeze|source[-_](?:origin|delta|association|snapshot|status|candidates)|delta|pins|policy|configuration|catalog|stage[-_]plan|bound|prerequisite|control)', re.I)
PRIVATE_KEYS = {'transcript', 'transcription', 'lyrics', 'words', 'segments', 'messages', 'prompt', 'response', 'api_key', 'access_token', 'password'}


def git(root, *args):
    p = subprocess.run(['git', '-C', str(root), *args], capture_output=True)
    if p.returncode:
        raise ValueError('Read-only Git query failed: '+str(root)+' '+args[0])
    return p.stdout


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=True, allow_nan=False)+'\n', encoding='utf-8')


def scan(data, path):
    try:
        text = data.decode('utf-16') if data.startswith((b'\xff\xfe', b'\xfe\xff')) else data.decode('utf-8-sig')
    except UnicodeDecodeError:
        # Preserve historical single-byte Markdown source without rewriting its bytes.
        # ASCII credential signatures remain detectable. Unknown NUL-bearing data is refused.
        if b'\0' in data:
            return [{'path': path, 'line': None, 'rule': 'unsupported_text_encoding'}]
        text = data.decode('latin-1')
    found = []
    for rule, pattern in RULES.items():
        for match in pattern.finditer(text):
            found.append({'path': path, 'line': text.count('\n', 0, match.start())+1, 'rule': rule})
    return found


def private_json_keys(data):
    try:
        value = json.loads(data)
    except (ValueError, UnicodeDecodeError):
        return True
    def walk(item):
        if isinstance(item, dict):
            return any(str(k).lower() in PRIVATE_KEYS or walk(v) for k, v in item.items())
        if isinstance(item, list):
            return any(walk(v) for v in item)
        return False
    return walk(value)


def main():
    tree = HERE/'recovery-tree'
    tree.mkdir(exist_ok=False)
    blobs = tree/'source-blobs'
    blobs.mkdir()
    canonical = {}
    for commit in COMMITS:
        for entry in git(BARE, 'ls-tree', '-r', '-z', commit).split(b'\0'):
            if not entry:
                continue
            fields, raw_path = entry.split(b'\t', 1)
            mode, kind, oid = fields.decode().split()
            if kind == 'blob':
                canonical.setdefault(oid, {'repository': 'ahmadmhdnabilalzain-bot/djai-engine',
                                          'commit': commit, 'path': raw_path.decode('utf-8', 'surrogateescape'),
                                          'git_blob_oid': oid})
    rows = json.loads((HERE/'SOURCE-INVENTORY.json').read_text())
    known = {r['path'] for r in rows}
    other = json.loads((HERE/'WORKTREE-OUTSTANDING-METADATA.json').read_text())
    for record in other['files']:
        if record['path'] not in known and record['bytes'] is not None:
            rows.append({'path': record['path'], 'bytes': record['bytes'], 'root': str(OTHER),
                         'relative_path': Path(record['path']).relative_to(OTHER).as_posix(),
                         'git_status': record['git_status'], 'tracked': record['index'] is not None})
    # The audit's own small source/design must be recoverable, but its generated inventories
    # are classified separately and are not copied recursively into themselves.
    for name in ('inventory_metadata.py', 'build_recovery_packet.py', 'PRESERVATION-AND-CLEANUP-PLAN.md'):
        p = HERE/name
        rows.append({'path': str(p), 'bytes': p.stat().st_size, 'root': str(MAIN),
                     'relative_path': p.relative_to(MAIN).as_posix(), 'tracked': False})
    records, findings, unique = [], [], {}
    packet_bytes = 0

    def preserve(data, path, version, extension, *, force_blob=False):
        nonlocal packet_bytes
        identity = hashlib.sha256(data).hexdigest()
        oid = hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
        found = scan(data, path)
        findings.extend(found)
        result = {'original_path': path, 'version': version, 'bytes': len(data), 'sha256': identity,
                  'git_blob_oid': oid, 'secret_scan': 'flagged' if found else 'no_pattern_findings',
                  'delete_authorized_now': False}
        if found:
            result.update(disposition='excluded', reason='private_scan_findings_retained_locally', recovery_path=None)
        elif oid in canonical and not force_blob:
            result.update(disposition='canonical_git_reference', canonical_reference=canonical[oid],
                          recovery_path=None, github_download_verification_pending=True)
        else:
            if identity not in unique:
                if packet_bytes+len(data) > MAX_PACKET:
                    result.update(disposition='excluded', reason='packet_byte_bound_reached_retained_locally', recovery_path=None)
                    return result
                relative = 'source-blobs/'+identity+extension
                (tree/relative).write_bytes(data)
                unique[identity] = relative
                packet_bytes += len(data)
            result.update(disposition='included_source_blob', recovery_path=unique[identity])
        return result

    for row in rows:
        path = Path(row['path'])
        relative = row['relative_path'].replace('\\', '/')
        result = {'original_path': str(path), 'version': 'working_tree', 'inventory_bytes': row['bytes'],
                  'delete_authorized_now': False}
        reason = None
        if path.name.startswith('.env') or path.suffix.lower() in {'.pem', '.key', '.pfx'} or SENSITIVE_NAME.search(relative):
            reason = 'credential_or_key_related_path_no_content_read'
        elif INSTALLED.search(relative) or '/third_party/' in '/'+relative:
            reason = 'installed_or_third_party_dependency_source_retained_locally_or_upstream'
        elif row['bytes'] > MAX_FILE:
            reason = 'per_file_20MiB_bound_retained_locally'
        elif REPORT.search(relative) and path.suffix.lower() not in CODE:
            reason = 'generated_or_personal_media_report_retained_locally'
        elif path.suffix.lower() == '.json' and not CONFIG_JSON.search(path.name):
            reason = 'non_allowlisted_generated_json_retained_locally'
        elif path.suffix.lower() not in CODE|DOC|{'.json', '.txt'} and path.name not in {'LICENSE', 'Dockerfile', 'Makefile', '.gitignore', '.gitattributes'}:
            reason = 'non_source_extension_retained_locally'
        elif path.suffix.lower() == '.txt' and not re.search(r'license|notice|requirements|stage[-_]paths|readme', path.name, re.I):
            reason = 'non_allowlisted_text_log_or_transcript_retained_locally'
        if reason:
            result.update(disposition='excluded', reason=reason, sha256=None, recovery_path=None, content_read=False)
        else:
            try:
                before = path.stat()
                if before.st_size > MAX_FILE:
                    raise ValueError('size_bound')
                data = path.read_bytes()
                after = path.stat()
                if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
                    raise ValueError('source_changed_during_copy')
                if path.suffix.lower() == '.json' and private_json_keys(data):
                    result.update(disposition='excluded', reason='private_or_detailed_media_json_keys_retained_locally',
                                  sha256=hashlib.sha256(data).hexdigest(), recovery_path=None, content_read=True)
                else:
                    result.update(preserve(data, str(path), 'working_tree', path.suffix or '.txt'), content_read=True)
            except (OSError, ValueError) as error:
                result.update(disposition='excluded', reason='unavailable_or_changed_source_retained_locally',
                              error_type=type(error).__name__, recovery_path=None)
        records.append(result)

    patches = []
    for label, root in (('main', MAIN), ('protected-worktree', OTHER)):
        for version, args in (('index-staged', ('diff', '--cached', '--binary', '--no-ext-diff')),
                              ('working-vs-index', ('diff', '--binary', '--no-ext-diff'))):
            data = git(root, *args)
            if data and len(data) <= MAX_FILE:
                entry = preserve(data, str(root)+'/'+version+'.patch', version, '.patch', force_blob=True)
                patches.append(entry)
        # Store exact staged file versions separately from patches and working copies.
        raw = git(root, 'diff', '--cached', '--name-only', '-z')
        for member in raw.split(b'\0'):
            if not member:
                continue
            path = member.decode('utf-8', 'surrogateescape')
            data = git(root, 'show', ':'+path)
            if len(data) <= MAX_FILE:
                records.append(preserve(data, str(root/path), 'index_staged_exact_file', Path(path).suffix or '.txt'))
    counts = collections.Counter(r['disposition'] for r in records)
    denied = collections.Counter(r.get('reason') for r in records if r['disposition'] == 'excluded')
    manifest = {'status': 'staged_source_recovery_not_published_not_cleanup_clearance',
                'source_inventory_rows': len(json.loads((HERE/'SOURCE-INVENTORY.json').read_text())),
                'classified_working_tree_rows': len(rows), 'records': records, 'patches': patches,
                'reference_commits': COMMITS, 'unique_source_blob_count': len(unique),
                'unique_source_blob_bytes': packet_bytes, 'per_file_max_bytes': MAX_FILE,
                'source_blob_packet_max_bytes': MAX_PACKET,
                'excluded_original_media_models_environments_credentials': True,
                'github_recovery_download_verified': False, 'cleanup_allowed': False,
                'secret_scan_limits': ['Pattern scan is not proof that source contains no secrets.',
                                       'Potential findings are excluded, never redacted or silently rewritten.']}
    write_json(tree/'RECOVERY-MANIFEST.json', manifest)
    write_json(HERE/'RECOVERY-OMITTED-CLASSIFICATIONS.json', [r for r in records if r['disposition']=='excluded'])
    write_json(HERE/'PRIVATE-SCAN-FINDINGS.json', findings)
    write_json(HERE/'RECOVERY-SUMMARY.json', {'record_dispositions': dict(counts), 'omission_reasons': dict(denied),
                                           'unique_source_blob_count': len(unique), 'unique_source_blob_bytes': packet_bytes,
                                           'patches': len(patches), 'finding_count': len(findings),
                                           'every_original_inventory_row_classified': len(records) >= len(rows),
                                           'github_recovery_download_verified': False, 'cleanup_allowed': False})
    print(json.dumps({'record_dispositions': dict(counts), 'omission_reasons': dict(denied),
                      'unique_source_blob_count': len(unique), 'unique_source_blob_bytes': packet_bytes,
                      'patches': len(patches), 'finding_count': len(findings)}, indent=2))


if __name__ == '__main__':
    main()
