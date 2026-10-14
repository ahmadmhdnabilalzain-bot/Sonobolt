"""Retain closed guards and native receipts after the full-remake export."""
import hashlib
import json
from pathlib import Path
import zipfile

root = Path('/tmp/djai-three-song-rightnow-20261013')
members = {}
for base in (root / '.runtime/verification', root / 'remake-v2-full', root / 'operator_v2_full'):
    for path in base.rglob('*'):
        if path.is_file() and path.suffix in {'.json', '.txt', '.py'}:
            members[path.relative_to(root).as_posix()] = path
members['export_remake.py'] = Path('/tmp/djai-rightnow-v2-export.py')
guards = []
for path in sorted((root / '.runtime/verification').glob('guarded-*/result.json')):
    row = json.loads(path.read_text())
    if row['status'] not in {'complete', 'failed'}:
        raise ValueError('Unclosed guard must be inspected before final collection.')
    guards.append({'id': path.parent.name, 'status': row['status'], 'returncode': row.get('returncode'),
                   'elapsed_seconds': row['elapsed_seconds'], 'peak_process_tree_rss_mib': row['peak_process_tree_rss_mib']})
manifest = [{'name': name, 'bytes': path.stat().st_size, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}
            for name, path in sorted(members.items())]
archive = root / 'REMAKE-EVIDENCE-V2.zip'
with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED) as z:
    for name, path in sorted(members.items()):
        z.write(path, name)
    z.writestr('EVIDENCE-MANIFEST.json', json.dumps(manifest, indent=2) + '\n')
    z.writestr('GUARD-SUMMARY.json', json.dumps(guards, indent=2) + '\n')
print(json.dumps({'archive_bytes': archive.stat().st_size, 'archive_sha256': hashlib.sha256(archive.read_bytes()).hexdigest(),
                  'members': len(manifest), 'guards': guards}))
