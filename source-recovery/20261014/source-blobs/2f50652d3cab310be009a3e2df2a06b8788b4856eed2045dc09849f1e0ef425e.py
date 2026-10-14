"""Keep closed failed/successful guards and original metadata without audio."""
import hashlib
import json
from pathlib import Path
import zipfile

root = Path('/tmp/djai-three-song-rightnow-v3-20261013')
members = {}
for name in ('.runtime/verification', 'kick-source-v4', 'kick-source-v4-refined', 'remake-v4', 'remake-v4-final',
             'operator_v4', 'operator_v4_final', 'operator_v4_exports', 'operator_v4_exports_final'):
    for p in (root / name).rglob('*'):
        if p.is_file() and p.suffix in {'.json', '.txt', '.py'}:
            members[p.relative_to(root).as_posix()] = p
guards = []
members[Path(__file__).name] = Path(__file__).resolve()
for p in sorted((root / '.runtime/verification').glob('guarded-*/result.json')):
    r = json.loads(p.read_text())
    assert r['status'] in ('complete', 'failed')
    guards.append({k: r.get(k) for k in ('status', 'returncode', 'error', 'elapsed_seconds', 'peak_process_tree_rss_mib')}
                  | {'id': p.parent.name, 'command': r['command']})
manifest = [{'name': n, 'bytes': p.stat().st_size, 'sha256': hashlib.sha256(p.read_bytes()).hexdigest()}
            for n, p in sorted(members.items())]
archive = root / 'KICK-GROOVE-EVIDENCE-V4.zip'
with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED) as z:
    for n, p in sorted(members.items()):
        z.write(p, n)
    z.writestr('EVIDENCE-MANIFEST.json', json.dumps(manifest, indent=2) + '\n')
    z.writestr('GUARD-SUMMARY.json', json.dumps(guards, indent=2) + '\n')
print(json.dumps({'archive_bytes': archive.stat().st_size, 'archive_sha256': hashlib.sha256(archive.read_bytes()).hexdigest(),
                  'manifest_members': len(manifest), 'guards': guards}))
