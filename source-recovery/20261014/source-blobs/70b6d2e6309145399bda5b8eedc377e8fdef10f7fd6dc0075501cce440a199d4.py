"""Package only byte-pinned, cloud-observed missing source/metadata; stdlib only."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import zipfile
root = Path(__file__).resolve().parents[1]
probe = json.loads((root / '.runtime/timing333-source-probe-before-transfer.json').read_bytes())
assert probe['checked_members'] == 333 and probe['hold'] is False
assert probe['counts']['owned']['missing'] == 39
assert probe['counts']['external']['missing'] == 35
assert len(probe['noncurrent_rows']) == 74
assert all(r['classification'] == 'missing' for r in probe['noncurrent_rows'])
assert probe['source_freeze']['classification'] == 'missing'
rows = [r['expected'] for r in probe['noncurrent_rows']] + [probe['source_freeze']['expected']]
assert len(rows) == len({r['path'] for r in rows}) == 75
adapter = json.loads((root / '.runtime/artbeat-timing333-transfer-preparation/PREFLIGHT-ROWS.json').read_bytes())
authority = {r['path']: r for r in adapter['files'] + adapter['external_files'] + [adapter['original_source_freeze']]}
archive = root / '.runtime/timing333-missing-source-transfer.zip'
with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED) as bundle:
    for row in rows:
        name = PurePosixPath(row['path'])
        assert str(name) == row['path'] and not name.is_absolute() and '..' not in name.parts
        assert row == authority[row['path']]
        assert name.suffix in ('.json', '.py', '.md', '.txt')
        assert row['path'].startswith(('development/artbeat-timing-diagnostic-candidate/', '.runtime/artbeat-eight-'))
        raw = (root / row['path']).read_bytes()
        assert (len(raw), hashlib.sha256(raw).hexdigest()) == (row['bytes'], row['sha256'])
        bundle.writestr(row['path'], raw)
body = archive.read_bytes()
receipt = {'path': archive.relative_to(root).as_posix(), 'bytes': len(body),
           'sha256': hashlib.sha256(body).hexdigest(), 'exact_missing_paths': rows,
           'existing_leaves_overwritten': False, 'target_imports_or_tests': False}
with (root / '.runtime/timing333-missing-source-transfer.json').open('x', encoding='utf-8') as stream:
    stream.write(json.dumps(receipt, indent=2, sort_keys=True) + '\n')
print(json.dumps({k: v for k, v in receipt.items() if k != 'exact_missing_paths'}))
