"""Validate and retain original JSON/text only; no media or target imports."""
from pathlib import Path, PurePosixPath
import hashlib
import json
import zipfile

folder = Path(r'C:\Users\Opera\Projects\DJAI\.runtime\anchor-cli-public-actual')
archive = folder / 'terminal-metadata.zip'
manifest = folder / 'terminal-metadata.json'
for path, size, digest in [
    (archive, 800079, 'e09a78dcc3b9cf17e7092eb52c882eb6722595664b13c51a6379f5a837f0a6c6'),
    (manifest, 72266, '768bcbd4311189cf8e6017c90f19e8343770703c1d43e0b6629cc9b5e2f6dc0b')]:
    body = path.read_bytes()
    assert (len(body), hashlib.sha256(body).hexdigest()) == (size, digest)
rows = json.loads(manifest.read_bytes())['rows']
assert len(rows) == 141 and len({r['member'] for r in rows}) == 141
payloads = []
with zipfile.ZipFile(archive) as bundle:
    assert set(bundle.namelist()) == {r['member'] for r in rows} and len(bundle.infolist()) == 141
    for row in rows:
        name = row['member']
        spelling = PurePosixPath(name)
        assert str(spelling) == name and not spelling.is_absolute() and '..' not in spelling.parts and '\\' not in name
        assert spelling.suffix in ('.json', '.txt') and 0 <= row['bytes'] <= 16*1024*1024
        assert bundle.getinfo(name).file_size == row['bytes']
        body = bundle.read(name)
        assert (len(body), hashlib.sha256(body).hexdigest()) == (row['bytes'], row['sha256'])
        destination = folder / 'case' / name
        assert not destination.exists()
        payloads.append((destination, body))
for path, body in payloads:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as stream:
        stream.write(body)
print(json.dumps({'members_retained': len(payloads), 'audio_read': False, 'target_imports': False}))
for path, body in payloads:
    if path.name == 'controller-result.json':
        value = json.loads(body)
        print(json.dumps({'controller': str(path), 'status': value.get('status'), 'error': value.get('error'), 'returncode': value.get('returncode'), 'stderr': value.get('stderr_path'), 'cleanup_complete': value.get('cleanup_complete')}))
    if path.name.endswith('stderr.txt') and body:
        print(str(path))
        print(body.decode(errors='replace')[-6500:])
