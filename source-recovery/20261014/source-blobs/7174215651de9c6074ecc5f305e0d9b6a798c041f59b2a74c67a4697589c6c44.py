"""One-use registration of the closed five-record production 29-case gate."""
from copy import deepcopy
import hashlib,json
from pathlib import Path
root=Path.cwd(); registry_path=root/'evidence/cloud/2026-10-07/RECEIPTS.json'
original=registry_path.read_bytes(); registry=json.loads(original); prior=deepcopy(registry['files'])
assert len(prior)==1169
folder=root/'evidence/cloud/2026-10-08/post4466c31/observed-word-production-29'
raw=(folder/'MANIFEST.json').read_bytes()
assert (len(raw),hashlib.sha256(raw).hexdigest())==(7673,'d977fb3618332ec6a5fb631d2204b0ccea506def7889bb5ac6bd0b75238c5e7e')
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
assert registry['files'][:1169]==prior and len(registry['files'])==1174
assert registry_path.read_bytes()==original
registry_path.write_text(json.dumps(registry,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf-8')
print(json.dumps({'registered':5,'before':1169,'after':1174,'prior_rows_unchanged':True}))
