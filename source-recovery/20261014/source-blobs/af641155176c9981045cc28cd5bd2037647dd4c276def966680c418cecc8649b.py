"""Literal transfer of frozen private sources and unchanged-body GREEN controls."""
import concurrent.futures,hashlib,json,subprocess
from pathlib import Path
root=Path.cwd(); folder=root/'development/paired-word-overlap-green-tests'
raw=(folder/'GREEN-FREEZE.json').read_bytes()
assert (len(raw),hashlib.sha256(raw).hexdigest())==(43777,'45233f5a18b7c11c5cce0c6cd5a2535a265d5ae540f483bcd093eaa93cd31ea4')
spec=json.loads(raw)
for group,base in (('files',folder),('external_files',root)):
    for name,row in spec[group].items():
        value=(base/name).read_bytes()
        assert (len(value),hashlib.sha256(value).hexdigest())==(row['bytes'],row['sha256'])
paths=[folder/name for name in spec['files']]+[folder/'GREEN-FREEZE.json']
paths.extend(root/name for name in spec['external_files'] if name.startswith('development/paired-word-overlap-repair/') or name.startswith('evidence/cloud/2026-10-08/post04e30b0/paired-word-overlap-initial-red/') or name.startswith('.runtime/cloud-reports/paired-word-overlap-initial-red-'))
assert len(paths)==22
cloud='djai-development-6v9g59vpxqjj25jg9'
parents=sorted({('/workspaces/djai-engine/'+p.relative_to(root).parent.as_posix()) for p in paths})
subprocess.run(['gh','codespace','ssh','-c',cloud,'--','mkdir -p '+' '.join(parents)],check=True)
def copy(path):
    relative=path.relative_to(root).as_posix()
    subprocess.run(['gh','codespace','cp','-c',cloud,'--','-O','-T',str(path),'remote:/workspaces/djai-engine/'+relative],check=True)
    return relative
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool: copied=list(pool.map(copy,paths))
print(json.dumps({'copies_actual_exit_zero':len(copied),'paths':copied,'private_green_runtime':'pending'}))
