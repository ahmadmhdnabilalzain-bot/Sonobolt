"""Transfer one exact reviewed proposal; no execution or protocol mutation."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess
import sys

root = Path(r'C:\Users\Opera\Projects\DJAI')
folder = root/'development/retained-word-decision-comparison'
manifest = folder/'SOURCE-PROPOSAL.json'
raw = manifest.read_bytes()
assert (len(raw), hashlib.sha256(raw).hexdigest()) == (int(sys.argv[1]), sys.argv[2])
document = json.loads(raw)
paths = [manifest]
for name, row in document['files'].items():
    path = folder/name
    assert path.resolve().is_relative_to(folder.resolve())
    value = path.read_bytes()
    assert (len(value), hashlib.sha256(value).hexdigest()) == (row['bytes'], row['sha256'])
    paths.append(path)
assert {p.relative_to(folder).as_posix() for p in folder.rglob('*') if p.is_file()} == {
    p.relative_to(folder).as_posix() for p in paths}
space = 'djai-development-6v9g59vpxqjj25jg9'
remote = '/workspaces/djai-engine'

def run(args):
    result = subprocess.run(args, cwd=root, capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError(repr(args)+'\n'+result.stdout+result.stderr)

parents = sorted({remote+'/'+p.parent.relative_to(root).as_posix() for p in paths})
assert all(' ' not in p and "'" not in p for p in parents)
run(['gh','codespace','ssh','-c',space,'--','mkdir -p '+' '.join(parents)])

def copy(path):
    run(['gh','codespace','cp','-c',space,'--','-O','-T',str(path),
         'remote:'+remote+'/'+path.relative_to(root).as_posix()])
    return path.relative_to(root).as_posix()

with ThreadPoolExecutor(max_workers=4) as pool:
    copied = list(pool.map(copy, paths))
assert manifest.read_bytes() == raw
print(json.dumps({'copies_completed_exit_zero':len(copied), 'paths':copied,
                  'scope':'Exact retained comparison proposal only; no numerical launch.'}))
