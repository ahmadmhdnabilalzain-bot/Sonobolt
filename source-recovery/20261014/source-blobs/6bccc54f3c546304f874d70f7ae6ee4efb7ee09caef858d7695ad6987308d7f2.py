"""One-use literal cloud copy of repaired fixtures and their closed origins."""
from concurrent.futures import ThreadPoolExecutor
import hashlib,json
from pathlib import Path
import subprocess
root=Path.cwd(); remote='/workspaces/djai-engine'; space='djai-development-6v9g59vpxqjj25jg9'
manifest=root/'development/observed-word-fixture-compatibility/FIXTURE-COMPATIBILITY-FREEZE.json'
raw=manifest.read_bytes()
assert (len(raw),hashlib.sha256(raw).hexdigest())==(4042,'778b24c8983f862f5da8020ff32d7a9fda2a807b4afb81a8badba5911e1e4587')
doc=json.loads(raw); paths=[manifest]
for group,base in (('files',manifest.parent),('external_files',root)):
    for name,row in doc[group].items():
        p=base/name; value=p.read_bytes()
        assert (len(value),hashlib.sha256(value).hexdigest())==(row['bytes'],row['sha256'])
        if group=='files' or name.startswith(('tests/','evidence/')): paths.append(p)
assert len(paths)==19 and len(set(paths))==19
def run(args):
    r=subprocess.run(args,cwd=root,capture_output=True,text=True)
    if r.returncode: raise RuntimeError(repr(args)+'\n'+r.stdout+r.stderr)
parents=sorted({remote+'/'+p.parent.relative_to(root).as_posix() for p in paths})
assert all(' ' not in p and "'" not in p for p in parents)
run(['gh','codespace','ssh','-c',space,'--','mkdir -p '+' '.join(parents)])
def copy(p):
    run(['gh','codespace','cp','-c',space,'--','-O','-T',str(p),'remote:'+remote+'/'+p.relative_to(root).as_posix()])
    return p.relative_to(root).as_posix()
with ThreadPoolExecutor(max_workers=4) as pool: done=list(pool.map(copy,paths))
assert manifest.read_bytes()==raw
print(json.dumps({'copies_completed_exit_zero':len(done),'paths':done,'runtime_gate':'pending'}))
