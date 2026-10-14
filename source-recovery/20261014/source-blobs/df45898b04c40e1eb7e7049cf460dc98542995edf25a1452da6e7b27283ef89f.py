"""Fresh proposal only: eight literal receipt copies, no deletion or mutation elsewhere."""
from pathlib import Path
import ast
import hashlib
import json
import os
import stat
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

ROOT = Path(r'C:\Users\Opera\Projects\DJAI')
OUT = ROOT / '.runtime/cleanup-post83eadaa-preparation'
COMMIT = '83eadaaed192b04f9d73393cad27852f6eb91d5f'
INTERPRETER = Path(r'C:\Users\Opera\AppData\Local\Python\pythoncore-3.14-64\python.exe')
REGISTRY = ROOT / 'evidence/cloud/2026-10-07/RECEIPTS.json'
MANIFESTS = (
    ('development/second-chorus-control-candidate/SOURCE-GREEN-FREEZE.json', 170),
    ('development/second-chorus-control-candidate/CORE-THREE-FREEZE.json', 176),
    ('development/second-chorus-control-candidate/RELEASE-FREEZE.json', 16),
    ('development/public-twenty-current-candidate/CURRENT-FREEZE.json', 137),
    ('development/jam-alt-local-pulse-pilot-candidate/FAMILY-VERIFIED-RELEASE.json', 197),
    ('.runtime/MUSIC-PLANNING-PRODUCTION-PINS.json', 127),
    ('development/accepted-word-projection-candidate/GREEN-FREEZE.json', 149),
)
PREFIXES = ('compact-analysis-production-initial', 'jam-alt-transition-diagnostic-red')
SUFFIXES = ('-guard.json', '-stdout.txt', '-stderr.txt', '-tests.xml')


def run(*args):
    return subprocess.run(args, cwd=ROOT, check=True, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE).stdout


def digest(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def physical(path):
    path = Path(path)
    if not path.is_absolute() or (not path.is_relative_to(ROOT) and path != INTERPRETER) or path.resolve(strict=True) != path:
        raise ValueError('Not a fixed physical workspace file: ' + str(path))
    ancestors = []
    for item in [*reversed(path.parents), path]:
        row = item.lstat()
        attributes = getattr(row, 'st_file_attributes', 0)
        if stat.S_ISLNK(row.st_mode) or attributes & 0x400:
            raise ValueError('Link/reparse point excluded: ' + str(item))
        if item != path:
            if not stat.S_ISDIR(row.st_mode):
                raise ValueError('Non-directory ancestor: ' + str(item))
            ancestors.append({'path': str(item), 'device': row.st_dev, 'inode': row.st_ino,
                              'file_attributes': attributes})
    if not stat.S_ISREG(row.st_mode) or row.st_nlink != 1:
        raise ValueError('Not a single-link regular file: ' + str(path))
    return {'path': str(path), 'leaf': {'device': row.st_dev, 'inode': row.st_ino,
            'mode': row.st_mode, 'links': row.st_nlink, 'bytes': row.st_size,
            'mtime_ns': row.st_mtime_ns, 'ctime_ns': row.st_ctime_ns,
            'file_attributes': attributes}, 'ancestors': ancestors}


def read_bound(path):
    before = physical(path)
    raw = Path(path).read_bytes()
    if physical(path) != before:
        raise ValueError('Physical file changed during original read: ' + str(path))
    return raw, {'path': str(path), **digest(raw), 'physical': before}


def verify(proof):
    raw, current = read_bound(Path(proof['path']))
    if current != proof:
        raise ValueError('Original authority changed after capture: ' + proof['path'])
    return raw


def refs():
    calls = (
        ('HEAD', ('git', 'rev-parse', 'HEAD')),
        ('origin_main', ('git', 'rev-parse', 'origin/main')),
        ('remote_main', ('git', 'ls-remote', 'origin', 'refs/heads/main')),
        ('github_main', ('gh', 'api', 'repos/ahmadmhdnabilalzain-bot/djai-engine/commits/main', '--jq', '.sha')),
    )
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda row: (row[0], run(*row[1]).decode().strip().split()[0]), calls))
    result = dict(results)
    if set(result.values()) != {COMMIT}:
        raise ValueError('Publication identity changed: ' + repr(result))
    return result


def declaration_rows(path, document):
    for key in ('files', 'external_files'):
        values = document.get(key, {})
        if not isinstance(values, dict):
            continue
        for name, row in values.items():
            if not isinstance(row, dict) or set(('bytes', 'sha256')) - row.keys():
                continue
            base = ROOT if key == 'external_files' or name.startswith(('src/', 'tests/', '.runtime/', 'development/')) else path.parent
            yield base / name, {'bytes': row['bytes'], 'sha256': row['sha256']}


def source_scan():
    tracked = run('git', 'ls-files', '-z').decode().split('\0')
    paths = {ROOT / n for n in tracked if n and Path(n).suffix.lower() in ('.py', '.ps1', '.sh', '.js', '.ts')}
    # Ignored one-use helpers can still name a receipt. Older packets remain intact.
    paths.update(p for p in (ROOT / '.runtime').glob('*') if p.is_file() and p.suffix.lower() in ('.py', '.ps1', '.sh'))
    paths.update(p for p in (ROOT / 'development').rglob('*.py') if p.is_file() and '__pycache__' not in p.parts)
    paths.discard(Path(__file__))
    observations = []
    for path in sorted(paths):
        raw, proof = read_bound(path)
        observations.append((proof, raw.decode('utf-8', errors='replace')))
    return observations


def main():
    if sys.version_info[:3] != (3, 14, 5) or Path(sys.executable) != INTERPRETER or Path(__file__).resolve().parent != OUT:
        raise ValueError('Use the fixed original Python3.14.5 and fresh proposal directory.')
    _, interpreter_proof = read_bound(INTERPRETER)
    publication_before = refs()
    registry_raw, registry_proof = read_bound(REGISTRY)
    registry = json.loads(registry_raw)
    published_registry_raw = run('git', 'show', COMMIT + ':evidence/cloud/2026-10-07/RECEIPTS.json')
    published_registry = json.loads(published_registry_raw)
    if len(published_registry['files']) != 1125 or len(registry['files']) != 1135 or registry['files'][:1125] != published_registry['files']:
        raise ValueError('Published receipt prefix/current registry epoch changed.')
    published_registry_oid = run('git', 'rev-parse', COMMIT + ':evidence/cloud/2026-10-07/RECEIPTS.json').decode().strip()
    retained_declared, manifest_proofs = {}, []
    for name, count in MANIFESTS:
        path = ROOT / name
        raw, proof = read_bound(path)
        document = json.loads(raw)
        declarations = list(declaration_rows(path, document))
        if len(declarations) != count:
            raise ValueError('Required authority coverage changed: ' + name)
        manifest_proofs.append(proof)
        for leaf, identity in declarations:
            key = str(leaf)
            if key in retained_declared and retained_declared[key] != identity:
                raise ValueError('Contradictory current authority: ' + key)
            retained_declared[key] = identity
        retained_declared[str(path)] = digest(raw)
    # Also exclude paths named in every top-level development manifest; this is
    # conservative exclusion, not adoption of historical hashes as current truth.
    exclusion_documents = []
    excluded_paths = set(retained_declared)
    for folder in sorted((ROOT / 'development').iterdir()):
        if not folder.is_dir() or folder.is_symlink():
            continue
        for path in sorted(folder.glob('*.json')):
            if path.stat().st_size > 2_000_000:
                continue
            raw, proof = read_bound(path)
            document = json.loads(raw)
            if not isinstance(document, dict) or not any(k in document for k in ('files', 'external_files')):
                continue
            declarations = list(declaration_rows(path, document))
            if declarations:
                exclusion_documents.append(proof)
                excluded_paths.update(str(p) for p, _ in declarations)
    retained = []
    for name, expected in sorted(retained_declared.items()):
        raw, proof = read_bound(Path(name))
        if digest(raw) != expected:
            raise ValueError('Current protected authority differs: ' + name)
        retained.append(proof)
    sources = source_scan()
    selected, rejected = [], []
    for prefix in PREFIXES:
        for suffix in SUFFIXES:
            source = ROOT / '.runtime/cloud-reports' / (prefix + suffix)
            if source.name.startswith('accepted-word-'):
                raise ValueError('All active word raw receipts remain excluded.')
            matches = [row for row in published_registry['files'] if row.get('original_local_path') == str(source)]
            if len(matches) != 1:
                raise ValueError('Not one exact registered source: ' + str(source))
            row = matches[0]
            if str(source) in excluded_paths:
                rejected.append({'path': str(source), 'reason': 'Named by a current or conservatively excluded development authority map'})
                continue
            witnesses = [proof['path'] for proof, text in sources if source.relative_to(ROOT).as_posix() in text or str(source) in text or source.name in text]
            if witnesses:
                rejected.append({'path': str(source), 'reason': 'Executable/helper literal reference', 'witnesses': witnesses})
                continue
            raw, source_proof = read_bound(source)
            expected = {'bytes': row['bytes'], 'sha256': row['sha256']}
            if digest(raw) != expected:
                rejected.append({'path': str(source), 'reason': 'Original bytes changed since registration'})
                continue
            if suffix == '-guard.json' and not {'command', 'returncode', 'limits'}.issubset(json.loads(raw)):
                raise ValueError('Not a literal guard receipt: ' + str(source))
            archive = ROOT / row['tracked_path']
            archive_raw, archive_proof = read_bound(archive)
            if archive_raw != raw:
                raise ValueError('Working archive differs: ' + str(source))
            indexed = run('git', 'ls-files', '--stage', '--', row['tracked_path']).decode().strip()
            committed = run('git', 'ls-tree', COMMIT, '--', row['tracked_path']).decode().strip()
            header, indexed_name = indexed.split('\t'); mode, index_oid, stage = header.split()
            header, committed_name = committed.split('\t'); commit_mode, kind, commit_oid = header.split()
            if (mode, stage, commit_mode, kind, indexed_name, committed_name) != ('100644', '0', '100644', 'blob', row['tracked_path'], row['tracked_path']):
                raise ValueError('Index/commit association mismatch')
            for oid in {index_oid, commit_oid}:
                if digest(run('git', 'cat-file', 'blob', oid)) != expected:
                    raise ValueError('Published/index blob differs: ' + row['tracked_path'])
            selected.append({'source': source_proof, 'archive': archive_proof, 'archive_relative': row['tracked_path'],
                             'registry_record': row, 'git': {'commit': COMMIT, 'index_blob': index_oid,
                             'commit_blob': commit_oid, 'mode': '100644'}})
    # Recheck original epochs, never capture a replacement baseline.
    for proof in [interpreter_proof, registry_proof, *manifest_proofs, *exclusion_documents, *retained, *[p for p, _ in sources]]:
        verify(proof)
    for row in selected:
        verify(row['source']); verify(row['archive'])
        if run('git', 'rev-parse', ':' + row['archive_relative']).decode().strip() != row['git']['index_blob']:
            raise ValueError('Index changed after capture')
    if {proof['path'] for proof, _ in source_scan()} != {proof['path'] for proof, _ in sources}:
        raise ValueError('Executable source membership changed during fresh capture.')
    publication_after = refs()
    total = sum(row['source']['bytes'] for row in selected)
    common = {'schema': 'fresh-published-literal-receipt-cleanup-proposal-v1', 'status': 'read_only_proposal_no_deletion',
              'created_utc': datetime.now(timezone.utc).isoformat(), 'commit': COMMIT,
              'candidate_count': len(selected), 'candidate_bytes': total, 'directory_count': 0,
              'publication_before': publication_before, 'publication_after': publication_after}
    audit = {**common, 'interpreter': interpreter_proof,
             'registry': registry_proof, 'registry_record_count': len(registry['files']), 'published_registry_record_count': len(published_registry['files']),
             'published_registry': {**digest(published_registry_raw), 'commit_blob': published_registry_oid, 'commit': COMMIT, 'path': 'evidence/cloud/2026-10-07/RECEIPTS.json'},
             'current_first1125_rows_equal_published': True, 'prior_proposal_status': 'immutable_history_not_current_after_registry_append', 'required_manifest_proofs': manifest_proofs,
             'conservative_exclusion_document_proofs': exclusion_documents, 'retained_count': len(retained), 'retained': retained,
             'source_scan_count': len(sources), 'source_scan': [p for p, _ in sources], 'rows': selected, 'rejected': rejected,
             'scope': 'Only selected immediate .runtime/cloud-reports literal raw copies; no derived evidence, source, model, media, gold, environment, directory or older cleanup packet targets.'}
    allowlist = {**common, 'metadata_root': str(ROOT / '.runtime/cloud-reports'), 'rows': selected,
                 'retained_count': len(retained), 'retained_original_proofs_in': 'REFRESHED-READ-ONLY-AUDIT.json', 'rejected': rejected}
    for name, data in [('REFRESHED-READ-ONLY-AUDIT.json', audit), ('REFRESHED-DELETE-ALLOWLIST.json', allowlist)]:
        with (OUT / name).open('x', encoding='utf-8', newline='\n') as stream:
            json.dump(data, stream, ensure_ascii=False, indent=2); stream.write('\n')
    print(json.dumps({'candidate_count': len(selected), 'candidate_bytes': total, 'retained': len(retained),
                      'rejected': rejected, 'rows': [row['source']['path'] for row in selected]}))


if __name__ == '__main__':
    main()
