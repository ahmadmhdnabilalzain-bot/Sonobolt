"""One-use registration of the seven already verified cleanup-nine copies."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path

root=Path.cwd()
registry_path=root/'evidence/cloud/2026-10-07/RECEIPTS.json'
original=registry_path.read_bytes()
registry=json.loads(original); prior=deepcopy(registry['files'])
assert len(prior)==1155
folder=root/'evidence/cloud/2026-10-08/post483593a/cleanup-nine'
raw=(folder/'MANIFEST.json').read_bytes()
assert (len(raw),hashlib.sha256(raw).hexdigest())==(3101,'2ec1ceae6dfaf261cc290e01bd4c130d943a27a9653a253380898502d979f47f')
manifest=json.loads(raw)
assert manifest['cleanup']['removed_files']==8 and manifest['cleanup']['removed_logical_bytes']==308842
assert manifest['independent_postflight']['errors']==0
assert set(p.name for p in folder.iterdir())==set(manifest['files'])|{'MANIFEST.json'}
new=[]
for name,row in manifest['files'].items():
    value=(folder/name).read_bytes()
    assert (len(value),hashlib.sha256(value).hexdigest())==(row['bytes'],row['sha256'])
    source=Path(row['original_local_path'])
    assert source.is_absolute() and source.resolve().is_relative_to(root/'.runtime/cleanup-post483593a-small')
    assert source.read_bytes()==value
    new.append({'tracked_path':(folder/name).relative_to(root).as_posix(),
                'original_local_path':str(source),'bytes':len(value),'sha256':hashlib.sha256(value).hexdigest()})
new.append({'tracked_path':(folder/'MANIFEST.json').relative_to(root).as_posix(),
            'original_local_path':str(Path(__file__).resolve()),'bytes':len(raw),
            'sha256':hashlib.sha256(raw).hexdigest(),'copy_kind':'explicitly_derived_manifest'})
assert not ({r['tracked_path'] for r in prior}&{r['tracked_path'] for r in new})
registry['files'].extend(new)
assert registry['files'][:1155]==prior and len(registry['files'])==1162
assert registry_path.read_bytes()==original
registry_path.write_text(json.dumps(registry,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf-8')
print(json.dumps({'registered':7,'before':1155,'after':1162,'prior_rows_unchanged':True}))
