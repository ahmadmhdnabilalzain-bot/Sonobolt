"""One-use registration of the closed five-record initial failed full-suite gate."""
from copy import deepcopy
import hashlib,json
from pathlib import Path
root=Path.cwd(); registry_path=root/'evidence/cloud/2026-10-07/RECEIPTS.json'
original=registry_path.read_bytes(); registry=json.loads(original); prior=deepcopy(registry['files'])
assert len(prior)==1174
folder=root/'evidence/cloud/2026-10-08/post4466c31/observed-word-production-full-initial'
raw=(folder/'MANIFEST.json').read_bytes()
assert (len(raw),hashlib.sha256(raw).hexdigest())==(12499,'cf60eff0697ba9294c0f1890d9c705c266fc356d9ae57d12a3e5d96d0823ba79')
manifest=json.loads(raw); assert len(manifest['files'])==4
new=[]
for name,row in manifest['files'].items():
    value=(folder/name).read_bytes(); source=Path(row['original_local_path'])
    assert source.read_bytes()==value
    assert (len(value),hashlib.sha256(value).hexdigest())==(row['bytes'],row['sha256'])
    new.append({'tracked_path':(folder/name).relative_to(root).as_posix(),'original_local_path':str(source),
                'bytes':len(value),'sha256':hashlib.sha256(value).hexdigest()})
new.append({'tracked_path':(folder/'MANIFEST.json').relative_to(root).as_posix(),'original_local_path':str(Path(__file__).resolve()),
            'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'copy_kind':'explicitly_derived_manifest'})
assert not ({r['tracked_path'] for r in prior}&{r['tracked_path'] for r in new})
registry['files'].extend(new)
assert registry['files'][:1174]==prior and len(registry['files'])==1179
assert registry_path.read_bytes()==original
registry_path.write_text(json.dumps(registry,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf-8')
print(json.dumps({'registered':5,'before':1174,'after':1179,'prior_rows_unchanged':True}))
