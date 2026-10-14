"""One-use exact cloud transfer for the nineteen-case interval correction."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess

root = Path(r'C:\Users\Opera\Projects\DJAI')
space = 'djai-development-6v9g59vpxqjj25jg9'
remote = '/workspaces/djai-engine'
freeze = root/'development/observed-word-unknown-coverage-candidate/GREEN-FREEZE.json'
raw = freeze.read_bytes()
assert (len(raw),hashlib.sha256(raw).hexdigest()) == (38314,'ea7440e5e9b0d7fcb029dfaf3623a8ee4be9a9b945fd44acc2038d9444a5f90d')
document = json.loads(raw)
assert len(document['files']) == 23 and len(document['external_files']) == 192
paths = [freeze]
for name,row in document['files'].items():
    path = freeze.parent/name
    assert path.resolve().is_relative_to(freeze.parent.resolve())
    value = path.read_bytes()
    assert (len(value),hashlib.sha256(value).hexdigest()) == (row['bytes'],row['sha256'])
    paths.append(path)
aliases = [(name,row) for name,row in document['external_files'].items()
           if name.startswith(('.runtime/cloud-reports/observed-word-first-green-',
                               '.runtime/cloud-reports/observed-word-coverage-red-'))]
assert len(aliases) == 8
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
                  'scope':'Final private positive-interval correction; numerical nineteen-case gate pending.'}))
