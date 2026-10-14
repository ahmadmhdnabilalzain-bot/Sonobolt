"""One-use registration of the seven closed retained-comparison records."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path

root=Path.cwd(); registry_path=root/'evidence/cloud/2026-10-07/RECEIPTS.json'
original=registry_path.read_bytes(); registry=json.loads(original)
prior=deepcopy(registry['files']); assert len(prior)==1162
folder=root/'evidence/cloud/2026-10-08/post4466c31/retained-word-comparison'
raw=(folder/'MANIFEST.json').read_bytes()
assert (len(raw),hashlib.sha256(raw).hexdigest())==(12069,'1393026d747691ab6f998d6a29b88477b05652ab57f64d4b632df42e05fa1c2a')
manifest=json.loads(raw); assert manifest['literal_file_count']==6
assert manifest['actual_guard']['id']=='2051c8d5377b4f9895825cc1eba7b4d8'
assert manifest['actual_guard']['status']=='complete' and manifest['actual_guard']['returncode']==0
assert set(p.name for p in folder.iterdir())==set(manifest['files'])|{'MANIFEST.json'}
new=[]
for name,row in manifest['files'].items():
    value=(folder/name).read_bytes()
    assert (len(value),hashlib.sha256(value).hexdigest())==(row['bytes'],row['sha256'])
    source=Path(row['copied_from_local_path'])
    assert source.is_absolute() and source.resolve().is_relative_to(root/'.runtime/cloud-reports')
    assert source.read_bytes()==value
    new.append({'tracked_path':(folder/name).relative_to(root).as_posix(),
                'original_local_path':str(source),'bytes':len(value),'sha256':hashlib.sha256(value).hexdigest()})
new.append({'tracked_path':(folder/'MANIFEST.json').relative_to(root).as_posix(),
            'original_local_path':str(Path(__file__).resolve()),'bytes':len(raw),
            'sha256':hashlib.sha256(raw).hexdigest(),'copy_kind':'explicitly_derived_manifest'})
assert not ({r['tracked_path'] for r in prior}&{r['tracked_path'] for r in new})
registry['files'].extend(new)
assert registry['files'][:1162]==prior and len(registry['files'])==1169
assert registry_path.read_bytes()==original
registry_path.write_text(json.dumps(registry,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf-8')
print(json.dumps({'registered':7,'before':1162,'after':1169,'prior_rows_unchanged':True}))
