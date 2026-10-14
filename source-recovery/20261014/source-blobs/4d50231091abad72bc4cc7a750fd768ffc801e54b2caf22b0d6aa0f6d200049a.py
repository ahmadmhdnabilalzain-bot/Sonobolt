"""Retain one original JSON member locally; metadata only, no target imports."""
from pathlib import Path
import hashlib
import json
import zipfile

root = Path(r'C:\Users\Opera\Projects\DJAI')
archive = root / '.runtime/natural-analysis-queue-preparation/canonical-verification-preparation/full_permanent_suite/actual-metadata.zip'
body = archive.read_bytes()
assert len(body) == 47235
assert hashlib.sha256(body).hexdigest() == '630d8ce8a3ba3ec8e1d3a2d3756989ddd431caf0e118166d52784afa7bed2750'
with zipfile.ZipFile(archive) as source:
    assert source.testzip() is None
    raw = source.read('result.json')
assert len(raw) == 15468
assert hashlib.sha256(raw).hexdigest() == '04d6588e81d14b3ef699c8736439c9a99965ecb3678b81e6db8ef9020c92467b'
value = json.loads(raw)
assert value['status'] == 'failed' and value['returncode'] == 1
target = archive.parent / 'ORIGINAL-FAILED-GUARD.json'
assert not target.exists()
with target.open('xb') as output:
    output.write(raw)
assert target.read_bytes() == raw and archive.read_bytes() == body
print(json.dumps({'path': target.relative_to(root).as_posix(), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}))
