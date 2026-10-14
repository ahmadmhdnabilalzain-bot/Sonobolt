"""Retain exact bounded original JSON/text; no audio or project imports."""
from pathlib import Path, PurePosixPath
import hashlib
import json
import zipfile

root = Path(r'C:\Users\Opera\Projects\DJAI')
archive = root / '.runtime/jamalt-current116-pair70b4-metadata.zip'
body = archive.read_bytes()
assert (len(body), hashlib.sha256(body).hexdigest()) == (
    5259182, 'fc0c89fb8b753a8493a330d3bb501be4974dd107af1f3de9578918c94deec08e')
folder = root / '.runtime/jamalt-current116-pair70b4-actual'
assert not folder.exists()
payload = []
with zipfile.ZipFile(archive) as bundle:
    assert len(bundle.infolist()) == 44 and len(set(bundle.namelist())) == 44
    manifest = json.loads(bundle.read('MANIFEST.json'))
    rows = manifest['files']
    assert len(rows) == 43 and set(bundle.namelist()) == set(rows) | {'MANIFEST.json'}
    assert sum(i.file_size for i in bundle.infolist()) <= 64 * 1024**2
    for entry in bundle.infolist():
        name = entry.filename
        spelling = PurePosixPath(name)
        assert spelling.as_posix() == name and not spelling.is_absolute()
        assert '..' not in spelling.parts and '\\' not in name and ':' not in name
        assert spelling.suffix in ('.json', '.txt') and 0 <= entry.file_size <= 16 * 1024**2
        assert not entry.flag_bits & 1
        raw = bundle.read(entry)
        if name != 'MANIFEST.json':
            row = rows[name]
            assert (len(raw), hashlib.sha256(raw).hexdigest()) == (row['bytes'], row['sha256'])
        payload.append((folder.joinpath(*spelling.parts), raw))
for path, raw in payload:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as stream:
        stream.write(raw)
for path, raw in payload:
    assert path.read_bytes() == raw
    if path.name in ('summary.json', 'error.txt'):
        print(str(path))
        print(raw.decode('utf-8', errors='replace')[:16000])
print(json.dumps({'retained_exact_leaves': len(payload), 'target_imports': False,
                  'media_read': False, 'producer_status': manifest['producer_status']}))
