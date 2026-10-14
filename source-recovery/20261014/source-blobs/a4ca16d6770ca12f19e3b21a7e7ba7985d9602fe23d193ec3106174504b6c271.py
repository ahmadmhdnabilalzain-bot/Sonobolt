"""Validate every original collected metadata payload before exclusive writes."""
from pathlib import Path, PurePosixPath
import hashlib
import json
import zipfile

root=Path(r'C:\Users\Opera\Projects\DJAI')
archive=root/'.runtime/pyin-full176-terminal-metadata.zip'
manifest=root/'.runtime/pyin-full176-terminal-metadata.json'
raw=archive.read_bytes()
assert (len(raw),hashlib.sha256(raw).hexdigest())==(215051,'456d2d643c1bc3b96a82bbc927bc3c4576e6609af3a69ef74073f65fe14097dd')
raw=manifest.read_bytes()
assert (len(raw),hashlib.sha256(raw).hexdigest())==(1776,'50650712c72c20cba1c50e7ddc7cd47af05e6508e3eece4b20e203f81f33781d')
rows=json.loads(raw)['rows'];assert len(rows)==5
base='/workspaces/djai-engine/.runtime/cloud-reports/pyin-exact-full-worker-ae8b9addb1ef4d2ba9afb9eee55ea3f8/'
names=[row['member'] for row in rows];assert len(set(names))==5
held=[]
with zipfile.ZipFile(archive) as z:
    assert z.namelist()==names and z.testzip() is None
    for row in rows:
        name=row['member'];p=PurePosixPath(name)
        assert not p.is_absolute() and '..' not in p.parts and '\\' not in name
        assert p.suffix in {'.json','.jsonl','.txt','.log'}
        assert row['path']==base+name and 0<=row['bytes']<=16*1024**2
        body=z.read(name)
        assert (len(body),hashlib.sha256(body).hexdigest())==(row['bytes'],row['sha256'])
        if p.suffix=='.json':json.loads(body)
        elif p.suffix=='.jsonl':
            for line in body.splitlines():json.loads(line)
        held.append((name,body))
assert sum(len(body) for _,body in held)<=32*1024**2
dest=root/'.runtime/pyin-full176-actual'
for name,body in held:
    p=dest/name;p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('xb') as stream:stream.write(body)
    assert p.read_bytes()==body
print(json.dumps({'scope':'metadata-only originals, all five members validated before writes','payloads':5,'audio_read':False}))
