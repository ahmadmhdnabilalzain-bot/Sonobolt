"""Seal the explicit source publication list; no staging or payload imports."""
from pathlib import Path
import hashlib, json, subprocess
root=Path(r'C:\Users\Opera\Projects\DJAI')
assert Path.cwd()==root
def git(*args): return subprocess.check_output(['git',*args],cwd=root)
assert git('rev-parse','HEAD').strip()==b'ccba761a9873da6a04a98e4c34831a05f66442c0'
assert git('branch','--show-current').strip()==b'codex/generated-intro-paired-verification'
assert not git('diff','--cached','--name-only','-z')
p=root/'.runtime/discovery-current-ci-publication-active-after-review'
raw=(p/'ACTIVE-AFTER-PUBLICATION-INTAKE.json').read_bytes()
assert (len(raw),hashlib.sha256(raw).hexdigest())==(1095561,'3fb95cd36e8e45f92ae136053d7715c424d14d090f1d346d55e0901a7b099204')
rows=json.loads(raw)['rows']; assert len(rows)==646
pathspec=(p/'STAGE-PATHSPEC.nul').read_bytes()
assert (len(pathspec),hashlib.sha256(pathspec).hexdigest())==(2475,'5b38998a710e3f60bddebfc25e9f3044fd6917c5cf87ea49ff50c548bc25b1b8')
paths=pathspec.decode().split('\0'); assert paths.pop()=='' and len(set(paths))==35
actual=[]
for row in rows:
    path=row['path']; body=(root/path).read_bytes(); expected=row['expected_after']
    if path!='docs/PROGRESS.md':assert (len(body),hashlib.sha256(body).hexdigest())==(expected['bytes'],expected['sha256']),path
    else:assert body.startswith(b'#') and b'Discovery controls connected to current CI' in body
    if path in paths:actual.append({'path':path,'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest(),'git_blob':git('hash-object','--path='+path,path).decode().strip()})
assert len(actual)==35
tracked=set(git('diff','--name-only','-z').decode().rstrip('\0').split('\0'))
assert tracked.issubset(paths) and len(tracked)==24
receipt={'status':'root_sealed_explicit_35_source_paths','required_files':646,'stage_paths':actual,'head_before':git('rev-parse','HEAD').decode().strip(),'pathspec_sha256':hashlib.sha256(pathspec).hexdigest(),'docs_only_append_rebound':True,'staged':False}
dest=root/'.runtime/discovery-current-ci-publication-active-after-review/ROOT-PUBLICATION-SEAL.json'
with dest.open('x',encoding='utf-8') as stream:json.dump(receipt,stream,sort_keys=True,indent=2)
print(json.dumps({'required_files':646,'stage_paths':35,'seal_bytes':dest.stat().st_size,'seal_sha256':hashlib.sha256(dest.read_bytes()).hexdigest()}))
