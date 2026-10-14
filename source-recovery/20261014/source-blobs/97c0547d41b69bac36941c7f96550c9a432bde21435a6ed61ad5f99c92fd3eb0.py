"""One-use exact transfer of the scoped first GREEN word planner epoch."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess

root = Path(r'C:\Users\Opera\Projects\DJAI')
space = 'djai-development-6v9g59vpxqjj25jg9'
remote = '/workspaces/djai-engine'
freeze = root/'development/observed-word-planner-candidate/GREEN-FREEZE.json'
raw = freeze.read_bytes()
assert (len(raw),hashlib.sha256(raw).hexdigest()) == (29705,'40b8480831706fabc0df708b35869edf855caeba87d63434a459437f8eccfd01')
document = json.loads(raw)
assert len(document['files']) == 31 and len(document['external_files']) == 152
paths = [freeze]
for name,row in document['files'].items():
    path = freeze.parent/name
    assert path.resolve().is_relative_to(freeze.parent.resolve())
    value = path.read_bytes()
    assert (len(value),hashlib.sha256(value).hexdigest()) == (row['bytes'],row['sha256'])
    paths.append(path)
aliases = [(name,row) for name,row in document['external_files'].items()
           if name.startswith('.runtime/cloud-reports/observed-word-initial-red-')]
assert len(aliases) == 4
for name,row in aliases:
    path = root/name
    value = path.read_bytes()
    assert (len(value),hashlib.sha256(value).hexdigest()) == (row['bytes'],row['sha256'])
    paths.append(path)


def run(args):
    result = subprocess.run(args,cwd=root,capture_output=True,text=True)
    if result.returncode:
        raise RuntimeError(repr(args)+'\n'+result.stdout+result.stderr)


parents = sorted({remote+'/'+path.parent.relative_to(root).as_posix() for path in paths})
assert all(' ' not in name and "'" not in name for name in parents)
run(['gh','codespace','ssh','-c',space,'--','mkdir -p '+' '.join(parents)])


def copy(path):
    run(['gh','codespace','cp','-c',space,'--','-O','-T',str(path),
         'remote:'+remote+'/'+path.relative_to(root).as_posix()])
    return path.relative_to(root).as_posix()


with ThreadPoolExecutor(max_workers=4) as pool:
    copied = list(pool.map(copy,paths))
assert freeze.read_bytes() == raw
print(json.dumps({'copies_completed_exit_zero':len(copied),'paths':copied,
                  'scope':'First unchanged16 GREEN epoch; outside-coverage accepted-word corner unresolved.'}))
