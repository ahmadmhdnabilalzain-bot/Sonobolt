"""Bounded eight-receipt proposal; no deletion, executor or broad inventory."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
import stat
import subprocess
import sys

ROOT = Path(r'C:\Users\Opera\Projects\DJAI')
OUT = ROOT/'.runtime/cleanup-post483593a-small'
PYTHON = Path(r'C:\Users\Opera\AppData\Local\Python\pythoncore-3.14-64\python.exe')
COMMIT = '483593aebbc51daa6104b607c8b46f914726fff3'
OLD = ROOT/'.runtime/cleanup-post83eadaa-preparation/DELETE-ALLOWLIST.json'
REGISTRY = ROOT/'evidence/cloud/2026-10-07/RECEIPTS.json'
ACTIVE = (
    'development/second-chorus-control-candidate/SOURCE-GREEN-FREEZE.json',
    'development/second-chorus-control-candidate/CORE-THREE-FREEZE.json',
    'development/second-chorus-control-candidate/RELEASE-FREEZE.json',
    'development/public-twenty-current-candidate/CURRENT-FREEZE.json',
    'development/jam-alt-local-pulse-pilot-candidate/FAMILY-VERIFIED-RELEASE.json',
    '.runtime/MUSIC-PLANNING-PRODUCTION-PINS.json',
    'development/accepted-word-projection-candidate/GREEN-FREEZE.json',
    'development/observed-word-planner-candidate/GREEN-FREEZE.json',
    'development/observed-word-unknown-coverage-candidate/GREEN-FREEZE.json',
    'development/observed-word-unknown-coverage-candidate/VERIFIED-RELEASE.json',
    'development/retained-word-decision-comparison/SOURCE-PROPOSAL.json',
    'development/retained-word-decision-comparison/PROTOCOL.json',
    'development/retained-word-decision-comparison/HISTORICAL-INPUTS.json',
)
CODE_DIRS = (
    'src/djai', 'scripts', 'development/second-chorus-control-candidate',
    'development/public-twenty-current-candidate',
    'development/jam-alt-local-pulse-pilot-candidate',
    'development/accepted-word-projection-candidate',
    'development/observed-word-planner-candidate',
    'development/observed-word-unknown-coverage-candidate',
    'development/retained-word-decision-comparison',
)


def run(*args):
    return subprocess.run(args, cwd=ROOT, check=True, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, timeout=45).stdout


def digest(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def physical(path):
    if not path.is_absolute() or path.resolve(strict=True) != path:
        raise ValueError('Nonphysical absolute path: '+str(path))
    ancestors = []
    for item in [*reversed(path.parents), path]:
        row = item.lstat()
        attrs = getattr(row, 'st_file_attributes', 0)
        if stat.S_ISLNK(row.st_mode) or attrs & 0x400:
            raise ValueError('Link/reparse point: '+str(item))
        if item != path:
            if not stat.S_ISDIR(row.st_mode):
                raise ValueError('Non-directory ancestor: '+str(item))
            ancestors.append({'path': str(item), 'device': row.st_dev,
                              'inode': row.st_ino, 'file_attributes': attrs})
    if not stat.S_ISREG(row.st_mode) or row.st_nlink != 1:
        raise ValueError('Not regular single-link: '+str(path))
    return {'path': str(path), 'leaf': {'device': row.st_dev, 'inode': row.st_ino,
        'mode': row.st_mode, 'links': row.st_nlink, 'bytes': row.st_size,
        'mtime_ns': row.st_mtime_ns, 'ctime_ns': row.st_ctime_ns,
        'file_attributes': attrs}, 'ancestors': ancestors}


def read_bound(path):
    before = physical(path)
    raw = path.read_bytes()
    if physical(path) != before:
        raise ValueError('Changed during read: '+str(path))
    return raw, {'path': str(path), **digest(raw), 'physical': before}


def verify(proof):
    raw, current = read_bound(Path(proof['path']))
    if current != proof:
        raise ValueError('Changed after capture: '+proof['path'])
    return raw


def refs():
    args = (
        ('HEAD', ('git', 'rev-parse', 'HEAD')),
        ('origin_main', ('git', 'rev-parse', 'origin/main')),
        ('remote_main', ('git', 'ls-remote', 'origin', 'refs/heads/main')),
        ('github_main', ('gh', 'api', 'repos/ahmadmhdnabilalzain-bot/djai-engine/commits/main', '--jq', '.sha')),
    )
    with ThreadPoolExecutor(max_workers=4) as pool:
        result = dict(pool.map(lambda row: (row[0], run(*row[1]).decode().strip().split()[0]), args))
    if set(result.values()) != {COMMIT}:
        raise ValueError('Publication changed: '+repr(result))
    return result


def main():
    if sys.version_info[:3] != (3, 14, 5) or Path(sys.executable) != PYTHON:
        raise ValueError('Fixed native Python3.14.5 required')
    if Path(__file__).resolve().parent != OUT:
        raise ValueError('Fresh fixed proposal folder required')
    publication = refs()
    old_raw, old_proof = read_bound(OLD)
    old = json.loads(old_raw)
    if old['candidate_count'] != 8 or len(old['rows']) != 8:
        raise ValueError('Exactly original eight candidates required')
    registry_raw, registry_proof = read_bound(REGISTRY)
    published = run('git', 'show', COMMIT+':'+REGISTRY.relative_to(ROOT).as_posix())
    registry = json.loads(registry_raw)
    if registry_raw != published or len(registry['files']) != 1155:
        raise ValueError('Current registry must equal published1155 bytes')
    sources = [Path(row['source']['path']) for row in old['rows']]
    names = [p.name for p in sources]
    excluded = set()
    active = []
    for name in ACTIVE:
        raw, proof = read_bound(ROOT/name)
        hits = [leaf for leaf in names if leaf in raw.decode('utf-8')]
        if hits:
            excluded.update(hits)
        active.append({'path': name, **digest(raw), 'selected_receipt_references': hits})
    # Text-only checks in explicit active code directories: no source inventory
    # or full physical/hash recapture of unrelated model, media or receipts.
    code_paths = sorted({p for name in CODE_DIRS for p in (ROOT/name).glob('*')
                         if p.is_file() and p.suffix in ('.py', '.ps1', '.sh')})
    code_hits = []
    for p in code_paths:
        text = p.read_text(encoding='utf-8', errors='replace')
        hits = [leaf for leaf in names if leaf in text]
        if hits:
            excluded.update(hits)
            code_hits.append({'path': p.relative_to(ROOT).as_posix(), 'references': hits})
    selected, rejected = [], []
    for oldrow in old['rows']:
        path = Path(oldrow['source']['path'])
        if path.parent != ROOT/'.runtime/cloud-reports' or path.name in excluded:
            rejected.append({'path': str(path), 'reason': 'Outside exact root or named by active authority/code'})
            continue
        raw, source = read_bound(path)
        if digest(raw) != {k: oldrow['source'][k] for k in ('bytes', 'sha256')}:
            rejected.append({'path': str(path), 'reason': 'Bytes changed since original proposal'})
            continue
        if source['physical'] != oldrow['source']['physical']:
            rejected.append({'path': str(path), 'reason': 'Original physical identity changed; no rebasing'})
            continue
        matches = [row for row in registry['files'] if row.get('original_local_path') == str(path)]
        if len(matches) != 1 or matches[0] != oldrow['registry_record']:
            raise ValueError('Registered selected row changed: '+path.name)
        record = matches[0]
        archive = ROOT/record['tracked_path']
        archived_raw, archive_proof = read_bound(archive)
        if not archive.is_relative_to(ROOT/'evidence') or archived_raw != raw:
            raise ValueError('Archive association failed: '+path.name)
        relative = archive.relative_to(ROOT).as_posix()
        lines = run('git', 'ls-files', '--stage', '--', relative).decode().splitlines()
        if len(lines) != 1:
            raise ValueError('Expected exact one index row')
        mode, blob, stage = lines[0].split('\t')[0].split()
        commit_blob = run('git', 'rev-parse', COMMIT+':'+relative).decode().strip()
        if mode != '100644' or stage != '0' or blob != commit_blob:
            raise ValueError('Index/commit mismatch: '+relative)
        if run('git', 'cat-file', 'blob', blob) != raw:
            raise ValueError('Git blob bytes differ: '+relative)
        selected.append({'source': source, 'archive': archive_proof,
                         'registry_record': record, 'archive_relative': relative,
                         'git': {'commit': COMMIT, 'index_blob': blob,
                                 'commit_blob': commit_blob, 'mode': mode}})
    for row in selected:
        verify(row['source']); verify(row['archive'])
    verify(old_proof); verify(registry_proof)
    for row in active:
        if digest((ROOT/row['path']).read_bytes()) != {k:row[k] for k in ('bytes', 'sha256')}:
            raise ValueError('Active reference changed during proposal')
    final_refs = refs()
    result = {'schema': 'small-eight-literal-receipt-cleanup-proposal-v1',
        'status': 'read_only_proposal_no_deletion', 'created_utc': datetime.now(timezone.utc).isoformat(),
        'commit': COMMIT, 'publication_before': publication, 'publication_after': final_refs,
        'candidate_count': len(selected), 'candidate_bytes': sum(row['source']['bytes'] for row in selected),
        'directory_count': 0, 'rows': selected, 'rejected': rejected,
        'registry': {'proof': registry_proof, 'rows': 1155, 'working_equals_published': True},
        'original_proposal': old_proof, 'active_reference_documents': active,
        'explicit_code_reference_scan': {'directories': list(CODE_DIRS),
            'file_count': len(code_paths), 'matches': code_hits,
            'limit': 'Literal references only; no arbitrary dynamic-reference proof.'},
        'scope': 'Only original eight immediate cloud-reports duplicate leaves; no full unrelated authority recapture, no deletion/executor, no production or candidate/model/media/environment/original targets.'}
    with (OUT/'READ-ONLY-PROPOSAL.json').open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(result, stream, sort_keys=True, indent=2); stream.write('\n')
    print(json.dumps({'count': result['candidate_count'], 'bytes': result['candidate_bytes'],
                      'rejected': rejected, 'proposal': digest((OUT/'READ-ONLY-PROPOSAL.json').read_bytes())}))


if __name__ == '__main__':
    main()
