"""One-use eleven literal transfers for the exact integrated word epoch."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess

root=Path.cwd(); space='djai-development-6v9g59vpxqjj25jg9'; remote='/workspaces/djai-engine'
manifest=root/'development/observed-word-production-integration/PRODUCTION-PINS.json'
raw=manifest.read_bytes()
assert (len(raw),hashlib.sha256(raw).hexdigest())==(20902,'dbe852ff73f4795d75b716a821a22b5498a3647f7335800fa44caec00690a164')
doc=json.loads(raw)
for name,row in doc['files'].items():
    value=(root/name).read_bytes()
    assert (len(value),hashlib.sha256(value).hexdigest())==(row['bytes'],row['sha256']),name
paths=[root/name for name in doc['changed_core']+doc['installed_regressions']]
paths += [manifest,root/'.runtime/OBSERVED-WORD-PRODUCTION-PINS.json']
assert len(paths)==11 and len(set(paths))==11
assert paths[-1].read_bytes()==raw
def run(args):
    r=subprocess.run(args,cwd=root,capture_output=True,text=True)
    if r.returncode: raise RuntimeError(repr(args)+'\n'+r.stdout+r.stderr)
parents=sorted({remote+'/'+p.parent.relative_to(root).as_posix() for p in paths})
assert all(' ' not in p and "'" not in p for p in parents)
run(['gh','codespace','ssh','-c',space,'--','mkdir -p '+' '.join(parents)])
def copy(path):
    run(['gh','codespace','cp','-c',space,'--','-O','-T',str(path),
         'remote:'+remote+'/'+path.relative_to(root).as_posix()])
    return path.relative_to(root).as_posix()
with ThreadPoolExecutor(max_workers=4) as pool: done=list(pool.map(copy,paths))
assert manifest.read_bytes()==raw
print(json.dumps({'copies_completed_exit_zero':len(done),'paths':done,'production_gate':'pending'}))
