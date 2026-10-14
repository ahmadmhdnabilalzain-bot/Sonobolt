"""Exact source-only transfer packet; no model, media or authority activation."""
import hashlib
import json
from pathlib import Path
import zipfile

root = Path(__file__).resolve().parents[1]
source = root/'.runtime/staged-compact-pilot'
target = root/'development/jam-alt-compact-pilot-candidate'
archive = root/'.runtime/compact-pilot-source-transfer.zip'
assert not target.exists() and not archive.exists()
freeze = source/'GATE10-FREEZE.json'
raw = freeze.read_bytes()
assert (len(raw),hashlib.sha256(raw).hexdigest()) == (28752,'eabef5cc798afbdc7f3e77af7320e8d9c08935e4a727af37c643f39dfaf33996')
data = json.loads(raw)
for field,base in [('files',source),('external_files',root)]:
    for name,row in data[field].items():
        contents = (base/name).read_bytes()
        assert (len(contents),hashlib.sha256(contents).hexdigest()) == (row['bytes'],row['sha256']), name
names = [*data['files'],'GATE10-FREEZE.json']
with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED) as stream:
    for name in names:
        assert not Path(name).is_absolute() and '..' not in Path(name).parts
        contents = (source/name).read_bytes()
        output = target/name
        output.parent.mkdir(parents=True,exist_ok=True)
        output.write_bytes(contents)
        assert output.read_bytes() == contents
        stream.writestr(name,contents)
print(json.dumps({'files':len(names),'zip_bytes':archive.stat().st_size,'zip_sha256':hashlib.sha256(archive.read_bytes()).hexdigest()}))
