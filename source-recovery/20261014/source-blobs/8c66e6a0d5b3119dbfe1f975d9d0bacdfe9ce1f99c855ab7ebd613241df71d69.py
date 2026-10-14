"""Pack explicit frozen source rows only, with full literal identities."""
import hashlib,json,sys,zipfile
from pathlib import Path
root=Path.cwd(); manifest=root/sys.argv[1];raw=manifest.read_bytes()
assert (len(raw),hashlib.sha256(raw).hexdigest())==(int(sys.argv[2]),sys.argv[3])
spec=json.loads(raw); selected={}
for group,base in [('files',manifest.parent),('external_files',root)]:
    for name,row in spec.get(group,{}).items():
        path=base/name; value=path.read_bytes()
        assert (len(value),hashlib.sha256(value).hexdigest())==(row['bytes'],row['sha256']),name
        if group=='files' or any(name.startswith(prefix) for prefix in sys.argv[5:]):
            selected[path.relative_to(root).as_posix()]=value
selected[manifest.relative_to(root).as_posix()]=raw
rows={name:{'bytes':len(value),'sha256':hashlib.sha256(value).hexdigest()} for name,value in selected.items()}
destination=root/sys.argv[4]
with zipfile.ZipFile(destination,'x',compression=zipfile.ZIP_DEFLATED) as bundle:
    bundle.writestr('TRANSFER-MANIFEST.json',json.dumps({'files':rows},sort_keys=True))
    for name,value in selected.items():bundle.writestr(name,value)
print(json.dumps({'path':str(destination),'files':len(rows),'bytes':destination.stat().st_size,'sha256':hashlib.sha256(destination.read_bytes()).hexdigest()}))
