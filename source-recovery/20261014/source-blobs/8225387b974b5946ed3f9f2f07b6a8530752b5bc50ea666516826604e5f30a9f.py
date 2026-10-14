"""Literal metadata/source packet transfer; no numerical execution."""
import concurrent.futures, hashlib, json, subprocess
from pathlib import Path
root = Path.cwd()
folder = root/'development/public-twenty-word-production-candidate'
raw = (folder/'CURRENT-FREEZE.json').read_bytes()
assert (len(raw),hashlib.sha256(raw).hexdigest()) == (27986,'76d9607a0a679f561b01f4208dae34f223d2342ef30268c994dac51d4f5a49af')
spec = json.loads(raw)
for group,base in (('files',folder),('external_files',root)):
    for name,row in spec[group].items():
        value = (base/name).read_bytes()
        assert (len(value),hashlib.sha256(value).hexdigest()) == (row['bytes'],row['sha256'])
paths = [folder/name for name in spec['files']] + [folder/'CURRENT-FREEZE.json']
assert len(paths) == 11
cloud = 'djai-development-6v9g59vpxqjj25jg9'
subprocess.run(['gh','codespace','ssh','-c',cloud,'--','mkdir -p /workspaces/djai-engine/development/public-twenty-word-production-candidate'],check=True)
def copy(path):
    relative = path.relative_to(root).as_posix()
    subprocess.run(['gh','codespace','cp','-c',cloud,'--','-O','-T',str(path),'remote:/workspaces/djai-engine/'+relative],check=True)
    return relative
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
    copied = list(pool.map(copy,paths))
print(json.dumps({'copies_actual_exit_zero':len(copied),'paths':copied,'runtime_gate':'pending'}))
