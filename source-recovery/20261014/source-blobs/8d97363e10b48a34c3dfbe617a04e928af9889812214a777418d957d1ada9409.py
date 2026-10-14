"""One-use post-exit metadata collection; no audio opens or native execution."""
import hashlib
import json
import os
from pathlib import Path
import stat
import zipfile
import sys

ROOT = Path('/workspaces/djai-engine')
BASE = ROOT / '.runtime/cloud-reports/pyin-exact-full-worker-ae8b9addb1ef4d2ba9afb9eee55ea3f8'
OUT = ROOT / '.runtime/pyin-full176-terminal-metadata.zip'
FIELDS = ('st_dev', 'st_ino', 'st_mode', 'st_nlink', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
guard_path = Path(sys.argv[1])
guard_path.relative_to(ROOT / '.runtime/verification')
assert guard_path.name == 'result.json'
guard = json.loads(guard_path.read_bytes())
assert guard['status'] in ('complete', 'failed') and type(guard['returncode']) is int
assert Path.cwd() == ROOT
rows = []
payloads = []
for path in sorted(BASE.rglob('*')):
    if not path.is_file() or path.suffix not in ('.json', '.txt', '.jsonl', '.log'):
        continue
    assert path.resolve(strict=True) == path
    for parent in path.parents:
        assert stat.S_ISDIR(parent.lstat().st_mode) and not stat.S_ISLNK(parent.lstat().st_mode)
    before = path.lstat()
    stamp = tuple(getattr(before, key) for key in FIELDS)
    assert stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= 16*1024*1024
    with path.open('rb') as stream:
        assert tuple(getattr(os.fstat(stream.fileno()), key) for key in FIELDS) == stamp
        body = stream.read(before.st_size + 1)
        assert tuple(getattr(os.fstat(stream.fileno()), key) for key in FIELDS) == stamp
    assert tuple(getattr(path.lstat(), key) for key in FIELDS) == stamp and len(body) == before.st_size
    name = path.relative_to(BASE).as_posix()
    rows.append({'path': str(path), 'member': name, 'bytes': len(body),
                 'sha256': hashlib.sha256(body).hexdigest()})
    payloads.append((name, body))
assert len(rows) in ({5} if guard['status'] == 'complete' else {4,5,6}) and sum(row['bytes'] for row in rows) <= 32*1024*1024
with zipfile.ZipFile(OUT, 'x', compression=zipfile.ZIP_DEFLATED) as archive:
    for name, body in payloads:
        archive.writestr(name, body)
manifest = OUT.with_suffix('.json')
raw = (json.dumps({'scope': 'post-exit original JSON/text only; no media', 'rows': rows}, indent=2)+'\n').encode()
manifest.open('xb').write(raw)
print(json.dumps({'archive': str(OUT), 'bytes': OUT.stat().st_size,
    'sha256': hashlib.sha256(OUT.read_bytes()).hexdigest(), 'members': len(rows),
    'manifest_bytes': len(raw), 'manifest_sha256': hashlib.sha256(raw).hexdigest(),
    'audio_read': False, 'native_execution': False}))
