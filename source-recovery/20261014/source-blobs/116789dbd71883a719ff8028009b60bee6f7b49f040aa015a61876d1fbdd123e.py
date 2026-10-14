"""Literal transfer of the frozen seven-control packet and required metadata."""
import concurrent.futures,hashlib,json,subprocess
from pathlib import Path
root=Path.cwd(); folder=root/'development/paired-word-overlap-tests'
raw=(folder/'INITIAL-RED-FREEZE.json').read_bytes()
assert (len(raw),hashlib.sha256(raw).hexdigest())==(39631,'a8ea950afe1c4ed3c30ac2205751b6c321ac48e25e75d9e74b5c5ed6052d941c')
spec=json.loads(raw)
for group,base in (('files',folder),('external_files',root)):
    for name,row in spec[group].items():
        value=(base/name).read_bytes()
        assert (len(value),hashlib.sha256(value).hexdigest())==(row['bytes'],row['sha256'])
paths=[folder/name for name in spec['files']]+[folder/'INITIAL-RED-FREEZE.json']
paths.extend(root/name for name in spec['external_files'] if name.startswith('development/paired-word-overlap-candidate/') or name.startswith('.runtime/cloud-reports/observed-word-production-full-compatible-'))
assert len(paths)==14
cloud='djai-development-6v9g59vpxqjj25jg9'
parents=sorted({('/workspaces/djai-engine/'+p.relative_to(root).parent.as_posix()) for p in paths})
subprocess.run(['gh','codespace','ssh','-c',cloud,'--','mkdir -p '+' '.join(parents)],check=True)
def copy(path):
    relative=path.relative_to(root).as_posix()
    subprocess.run(['gh','codespace','cp','-c',cloud,'--','-O','-T',str(path),'remote:/workspaces/djai-engine/'+relative],check=True)
    return relative
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool: copied=list(pool.map(copy,paths))
print(json.dumps({'copies_actual_exit_zero':len(copied),'paths':copied,'initial_red_runtime':'pending'}))
