"""Transfer only frozen initial intro subjects and tests; no audio execution."""
import concurrent.futures,hashlib,json,subprocess
from pathlib import Path
root=Path.cwd(); folder=root/'development/generated-intro-tempo-candidate'
raw=(folder/'SOURCE-GREEN-FREEZE.json').read_bytes()
assert (len(raw),hashlib.sha256(raw).hexdigest())==(27606,'490d544797e0f5243e5504054db2f7377166e5a26d962c85d462936a1813ec2a')
spec=json.loads(raw)
for group,base in (('files',folder),('external_files',root)):
    for name,row in spec[group].items():
        value=(base/name).read_bytes()
        assert (len(value),hashlib.sha256(value).hexdigest())==(row['bytes'],row['sha256'])
paths=[folder/name for name in spec['files']]+[folder/'SOURCE-GREEN-FREEZE.json']
paths.extend(root/name for name in spec['external_files'] if name.startswith('.runtime/cloud-reports/generated-intro-initial-'))
assert len(paths)==42
cloud='djai-development-6v9g59vpxqjj25jg9'
parents=sorted({('/workspaces/djai-engine/'+p.relative_to(root).parent.as_posix()) for p in paths})
subprocess.run(['gh','codespace','ssh','-c',cloud,'--','mkdir -p '+' '.join(parents)],check=True)
def copy(path):
    relative=path.relative_to(root).as_posix()
    subprocess.run(['gh','codespace','cp','-c',cloud,'--','-O','-T',str(path),'remote:/workspaces/djai-engine/'+relative],check=True)
    return relative
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool: copied=list(pool.map(copy,paths))
print(json.dumps({'copies_actual_exit_zero':len(copied),'paths':copied}))
