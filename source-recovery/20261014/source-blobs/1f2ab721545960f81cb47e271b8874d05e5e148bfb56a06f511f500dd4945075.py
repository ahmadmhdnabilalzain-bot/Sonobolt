"""Root-authorized finite missing-only source transfer; stdlib, no target execution."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import stat
import zipfile
ROOT = Path('/workspaces/djai-engine')
assert Path.cwd() == ROOT
archive = ROOT / '.runtime/timing333-missing-source-transfer.zip'
raw = archive.read_bytes()
assert len(raw) == 426140
assert hashlib.sha256(raw).hexdigest() == '9ba830b7612e1be847f5d9aa720e7c6ac14b34006d44db1153e5e7bc7af0f263'
adapter = json.loads((ROOT / '.runtime/artbeat-timing333-transfer-preparation/PREFLIGHT-ROWS.json').read_bytes())
authority = {r['path']: r for r in adapter['files'] + adapter['external_files'] + [adapter['original_source_freeze']]}
with zipfile.ZipFile(archive) as bundle:
    members = bundle.infolist()
    assert len(members) == len({r.filename for r in members}) == 75
    prepared = []
    for item in members:
        name = PurePosixPath(item.filename)
        assert str(name) == item.filename and not name.is_absolute() and '..' not in name.parts
        assert name.suffix in ('.json', '.py', '.md', '.txt')
        assert item.filename.startswith(('development/artbeat-timing-diagnostic-candidate/', '.runtime/artbeat-eight-'))
        assert not item.is_dir() and not stat.S_ISLNK(item.external_attr >> 16)
        ref = authority[item.filename]
        assert item.file_size == ref['bytes'] and item.file_size <= 16*1024**2
        body = bundle.read(item)
        assert hashlib.sha256(body).hexdigest() == ref['sha256']
        path = ROOT / item.filename
        try:
            path.lstat()
        except FileNotFoundError:
            pass
        else:
            raise ValueError('Refuse to overwrite existing source: ' + item.filename)
        prepared.append((path, body))
    for path, body in prepared:
        path.parent.mkdir(parents=True, exist_ok=True)
        for parent in path.parents:
            st = parent.lstat()
            assert stat.S_ISDIR(st.st_mode) and not stat.S_ISLNK(st.st_mode)
        with path.open('xb') as stream:
            stream.write(body)
        assert path.read_bytes() == body
print(json.dumps({'installed_missing_source_metadata': len(prepared), 'overwritten': 0,
                  'target_imports_or_tests': False}))
