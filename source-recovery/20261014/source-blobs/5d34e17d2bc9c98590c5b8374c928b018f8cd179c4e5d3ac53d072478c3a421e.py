import hashlib,json
from pathlib import Path
root=Path.cwd();p=root/'development/generated-intro-tempo-candidate/musical_qualification/temporal_comparison/dependency_preparation/runtime_composition_candidate/SOURCE-FREEZE.json'
raw=p.read_bytes();assert (len(raw),hashlib.sha256(raw).hexdigest())==(55871,'8733d2d6bc5754d289b08a6aa94434a532e12e4eb880fba436b202b399af5c5d')
s=json.loads(raw);assert len(s['files'])+len(s['external_files'])==326
missing=[];different=[]
for rows,base in ((s['files'],p.parent),(s['external_files'],root)):
 for name,row in rows.items():
  q=base/name
  if not q.is_file():missing.append(q.relative_to(root).as_posix());continue
  assert not q.is_symlink() and q.resolve().is_relative_to(root)
  value=q.read_bytes()
  if (len(value),hashlib.sha256(value).hexdigest())!=(row['bytes'],row['sha256']):different.append(q.relative_to(root).as_posix())
print(json.dumps({'checked':326,'missing':missing,'different':different}))
raise SystemExit(1 if missing or different else 0)
