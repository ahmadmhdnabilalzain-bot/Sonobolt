"""Retain completed guard metadata after the actual delivery guard has closed."""
import hashlib
import json
from pathlib import Path
import zipfile

root = Path('/tmp/djai-three-song-rightnow-20261013')
guards = []
for path in sorted((root / '.runtime/verification').glob('guarded-*/result.json')):
    row = json.loads(path.read_text())
    if row['status'] not in ('complete', 'failed'):
        raise ValueError('A guard has not closed.')
    guards.append({'id': path.parent.name, 'status': row['status'],
                   'returncode': row.get('returncode'), 'elapsed_seconds': row['elapsed_seconds'],
                   'peak_process_tree_rss_mib': row['peak_process_tree_rss_mib'],
                   'error': row.get('error')})
files = {}
for subtree in (root / '.runtime/verification', root / 'operator', root / 'analysis', root / 'intro-output/qa-jobs'):
    for path in subtree.rglob('*'):
        if path.is_file() and path.suffix in ('.json', '.txt', '.py'):
            files[path.relative_to(root).as_posix()] = path
files['BASE-MANIFEST.json'] = root / 'BASE-MANIFEST.json'
files['intro-output/RESULT.json'] = root / 'intro-output/RESULT.json'
files['intro-output/delivery/RECEIPT.json'] = root / 'intro-output/delivery/RECEIPT.json'
manifest = [{'name': name, 'bytes': path.stat().st_size, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}
            for name, path in sorted(files.items())]
archive = root / 'EVIDENCE-FINAL.zip'
with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED) as z:
    for name, path in sorted(files.items()):
        z.write(path, name)
    z.writestr('EVIDENCE-MANIFEST.json', json.dumps(manifest, indent=2) + '\n')
    z.writestr('GUARD-SUMMARY.json', json.dumps(guards, indent=2) + '\n')
print(json.dumps({'archive_bytes': archive.stat().st_size,
                  'archive_sha256': hashlib.sha256(archive.read_bytes()).hexdigest(), 'guards': guards}))
