"""Fresh compact-stage duplicate audit. Writes metadata only beside this script.

No deletion, move, archive extraction, project import or Git mutation.
"""
from pathlib import Path
import ast
import hashlib
import json
import os
import stat
import subprocess
from datetime import datetime, timezone

ROOT = Path(r'C:\Users\Opera\Projects\DJAI')
OUT = ROOT / '.runtime/cleanup-postceef54-compact-preparation'
COMMIT = 'ceef54b25c59baca903d318d4f24726d3e4e852a'
SPECS = (
    ('.runtime/staged-compact-analysis', 'development/compact-analysis-candidate', {}),
    ('.runtime/staged-compact-pilot', 'development/jam-alt-compact-pilot-candidate',
     {'child_candidate.py': 'frozen-gate10-inactive-child_candidate.py.txt'}),
)
FAMILY = ROOT / 'development/jam-alt-compact-pilot-candidate'
FAMILY_MANIFEST = FAMILY / 'FAMILY-VERIFIED-RELEASE.json'
PRODUCTION_MANIFEST = ROOT / '.runtime/COMPACT-ANALYSIS-PRODUCTION-PINS.json'


def git(*args):
    result = subprocess.run(['git', *args], cwd=ROOT, check=True,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return result.stdout


def digest(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def stamp(row):
    return {'device': row.st_dev, 'inode': row.st_ino, 'mode': row.st_mode,
            'links': row.st_nlink, 'bytes': row.st_size,
            'mtime_ns': row.st_mtime_ns, 'ctime_ns': row.st_ctime_ns,
            'file_attributes': getattr(row, 'st_file_attributes', 0)}


def physical(path, *, directory=False):
    path = Path(path)
    if not path.is_absolute() or path.resolve(strict=True) != path:
        raise ValueError('Path is not original physical absolute authority: ' + str(path))
    if not path.is_relative_to(ROOT):
        raise ValueError('Path escaped the declared workspace: ' + str(path))
    ancestors = []
    for item in [*reversed(path.parents), path]:
        row = item.lstat()
        if stat.S_ISLNK(row.st_mode) or getattr(row, 'st_file_attributes', 0) & 0x400:
            raise ValueError('Links/reparse points are excluded: ' + str(item))
        if item != path:
            if not stat.S_ISDIR(row.st_mode):
                raise ValueError('Non-directory ancestor: ' + str(item))
            ancestors.append({'path': str(item), 'device': row.st_dev, 'inode': row.st_ino,
                              'file_attributes': getattr(row, 'st_file_attributes', 0)})
    if directory:
        if not stat.S_ISDIR(row.st_mode):
            raise ValueError('Expected a physical directory: ' + str(path))
    elif not stat.S_ISREG(row.st_mode) or row.st_nlink != 1:
        raise ValueError('Expected a single-link regular file: ' + str(path))
    return {'path': str(path), 'leaf': stamp(row), 'ancestors': ancestors}


def read_bound(path):
    before = physical(path)
    raw = path.read_bytes()
    if physical(path) != before:
        raise ValueError('Physical file changed during read: ' + str(path))
    return raw, {'path': str(path), **digest(raw), 'physical': before}


def files_under(folder):
    todo, result = [folder], []
    while todo:
        parent = todo.pop()
        physical(parent, directory=True)
        with os.scandir(parent) as entries:
            for entry in entries:
                path = Path(entry.path)
                row = path.lstat()
                if stat.S_ISLNK(row.st_mode) or getattr(row, 'st_file_attributes', 0) & 0x400:
                    raise ValueError('Unexpected aliased entry: ' + str(path))
                if stat.S_ISDIR(row.st_mode):
                    todo.append(path)
                elif stat.S_ISREG(row.st_mode):
                    physical(path)
                    result.append(path)
                else:
                    raise ValueError('Unexpected nonregular entry: ' + str(path))
    return sorted(result)


def parse_git_rows(raw, *, index):
    result = {}
    for line in raw.decode('utf-8').splitlines():
        header, name = line.split('\t', 1)
        mode, oid, last = header.split() if index else (None, None, None)
        if not index:
            mode, kind, oid = header.split()
            if kind != 'blob':
                raise ValueError('Archive is not a commit blob: ' + name)
        elif last != '0':
            raise ValueError('Archive has a nonzero index stage: ' + name)
        if mode != '100644' or name in result:
            raise ValueError('Unexpected archive mode/duplicate: ' + name)
        result[name] = oid
    return result


def main():
    if OUT.resolve() != OUT or Path(__file__).resolve().parent != OUT:
        raise ValueError('This audit has one fixed metadata-output directory.')
    if git('rev-parse', 'HEAD').decode().strip() != COMMIT:
        raise ValueError('Published HEAD changed before this read-only audit.')
    rows, counts = [], {}
    for source_relative, archive_relative, remap in SPECS:
        source_root, archive_root = ROOT/source_relative, ROOT/archive_relative
        members = files_under(source_root)
        counts[source_relative] = len(members)
        for source in members:
            relative = source.relative_to(source_root).as_posix()
            archive = archive_root/remap.get(relative, relative)
            source_raw, source_proof = read_bound(source)
            archive_raw, archive_proof = read_bound(archive)
            if source_raw != archive_raw:
                raise ValueError('Working archive differs: ' + str(source))
            rows.append({'source': source_proof, 'archive': archive_proof,
                         'archive_relative': archive.relative_to(ROOT).as_posix()})
    if counts != {'.runtime/staged-compact-analysis': 13, '.runtime/staged-compact-pilot': 19}:
        raise ValueError('Unexpected fresh inventory; do not delete: ' + str(counts))
    archive_names = [row['archive_relative'] for row in rows]
    indexed = parse_git_rows(git('ls-files', '--stage', '--', *archive_names), index=True)
    committed = parse_git_rows(git('ls-tree', '-r', '--full-tree', COMMIT, '--', *archive_names), index=False)
    if set(indexed) != set(archive_names) or set(committed) != set(archive_names):
        raise ValueError('An exact archive is missing from index or published commit.')
    blobs = {}
    for oid in sorted(set(indexed.values()) | set(committed.values())):
        blobs[oid] = git('cat-file', 'blob', oid)
    for row in rows:
        name = row['archive_relative']
        expected = {key: row['source'][key] for key in ('bytes', 'sha256')}
        if digest(blobs[indexed[name]]) != expected or digest(blobs[committed[name]]) != expected:
            raise ValueError('Index/commit bytes differ from the removable duplicate: ' + name)
        row['git'] = {'commit': COMMIT, 'index_blob': indexed[name],
                      'commit_blob': committed[name], 'index_identity': expected,
                      'commit_identity': expected, 'regular_mode': '100644'}
    family_raw, family_proof = read_bound(FAMILY_MANIFEST)
    production_raw, production_proof = read_bound(PRODUCTION_MANIFEST)
    family, production = json.loads(family_raw), json.loads(production_raw)
    if digest(family_raw) != {'bytes': 30724, 'sha256': 'ac35e0f7a91c5d8e7213599b19d34770df2b1151a6f83f100a445c4ea9dd2cac'}:
        raise ValueError('Current family manifest identity changed.')
    if digest(production_raw) != {'bytes': 18608, 'sha256': 'bcbd3d82eea8040f51bf6aa9d88eb2e33e5a6da21c50b9afad2e63e3bfe2e693'}:
        raise ValueError('Current production manifest identity changed.')
    declared = {str(FAMILY/name): row for name, row in family['files'].items()}
    for name, expected in family['external_files'].items():
        declared[str(ROOT/name)] = expected
    if len(declared) != 192 or len(production['files']) != 121:
        raise ValueError('Current authority coverage changed.')
    for name, expected in production['files'].items():
        if declared.get(str(ROOT/name)) != expected:
            raise ValueError('Production authority is not retained by the current family: ' + name)
    targets = {row['source']['path'] for row in rows}
    if targets & set(declared):
        raise ValueError('A staged duplicate remains a current declared authority.')
    if any(Path(name).is_relative_to(ROOT/spec[0]) for name in declared for spec in SPECS):
        raise ValueError('A current authority still points inside a removable staging root.')
    retained = []
    for name, expected in sorted(declared.items()):
        _, proof = read_bound(Path(name))
        if {key: proof[key] for key in ('bytes', 'sha256')} != expected:
            raise ValueError('Current retained authority differs: ' + name)
        retained.append(proof)
    # Parse executable literals without importing any project module. Historical
    # receipt commands/preparation prose are provenance, not runtime dependency keys.
    literal_matches = []
    for source in sorted(FAMILY.rglob('*.py')):
        tree = ast.parse(source.read_bytes())
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                if any(spec[0] in node.value.replace('\\', '/') for spec in SPECS):
                    literal_matches.append({'path': str(source), 'line': node.lineno})
    if literal_matches:
        raise ValueError('Current executable source retains a staging literal: ' + repr(literal_matches))
    # Fresh final bound reads preserve original expectations; do not rebase rows.
    for proof in [*[r['source'] for r in rows], *[r['archive'] for r in rows],
                  *retained, family_proof, production_proof]:
        _, observed = read_bound(Path(proof['path']))
        if observed != proof:
            raise ValueError('Authority changed before audit completion: ' + proof['path'])
    for relative, _, _ in SPECS:
        if {str(q) for q in files_under(ROOT/relative)} != {r['source']['path'] for r in rows if Path(r['source']['path']).is_relative_to(ROOT/relative)}:
            raise ValueError('Staged inventory changed during audit.')
    if git('rev-parse', 'HEAD').decode().strip() != COMMIT:
        raise ValueError('Published HEAD changed during audit.')
    if parse_git_rows(git('ls-files', '--stage', '--', *archive_names), index=True) != indexed:
        raise ValueError('Archive index changed during audit.')
    audit = {'status': 'read_only_duplicate_proof_complete_no_deletion',
             'observed_utc': datetime.now(timezone.utc).isoformat(),
             'workspace': str(ROOT), 'published_commit': COMMIT, 'counts': counts,
             'candidate_files': len(rows), 'candidate_logical_bytes': sum(r['source']['bytes'] for r in rows),
             'rows': rows, 'retained_authorities': retained,
             'family_manifest': family_proof, 'production_manifest': production_proof,
             'authority_counts': {'family_declared': 192, 'production_rows': 121},
             'stage_dependency_check': {'current_authority_paths': 0, 'current_executable_literals': literal_matches,
                 'historical_metadata': 'Retained preparation paths and old receipt commands are historical provenance, not current authority-map dependencies.'},
             'scope': 'Files only. No directories, runtime helpers, models, media, raw receipts, current pins, final family, core, or ZIPs are deletion candidates. Fresh native validation and independent review remain necessary before root deletion.'}
    allowlist = {'status': 'proposed_explicit_file_allowlist_no_deletion_performed',
                 'workspace': str(ROOT), 'published_commit': COMMIT,
                 'source_roots': [str(ROOT/spec[0]) for spec in SPECS],
                 'count': len(rows), 'logical_bytes': audit['candidate_logical_bytes'],
                 'files': [{'path': r['source']['path'], 'bytes': r['source']['bytes'],
                            'sha256': r['source']['sha256'], 'physical': r['source']['physical'],
                            'archive_path': r['archive']['path'], 'archive_relative': r['archive_relative'],
                            'git': r['git']} for r in rows],
                 'exclude': ['all directories', 'runtime helpers', 'models', 'media', 'raw receipts',
                             'current pins', 'final development families', 'core source', 'ZIPs']}
    for name, value in [('READ-ONLY-AUDIT.json', audit), ('DELETE-ALLOWLIST.json', allowlist)]:
        with (OUT/name).open('x', encoding='utf-8', newline='\n') as stream:
            stream.write(json.dumps(value, ensure_ascii=False, indent=2)+'\n')
    print(json.dumps({'status': audit['status'], 'counts': counts, 'logical_bytes': audit['candidate_logical_bytes'],
                      'retained_authorities': len(retained), 'production_rows': 121}))


if __name__ == '__main__':
    main()
