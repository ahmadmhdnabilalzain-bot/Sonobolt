"""One-use metadata/source transfer; no media, model, environment or execution."""
import concurrent.futures
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path.cwd()
FOLDER = ROOT/'development/generated-intro-tempo-candidate/musical_qualification'
CLOUD = 'djai-development-6v9g59vpxqjj25jg9'
FREEZE = FOLDER/'B03-REVIEWED-LAUNCH-FREEZE.json'
raw = FREEZE.read_bytes()
assert (len(raw),hashlib.sha256(raw).hexdigest()) == (22652,
    '45b5a107cbbfc68dcd39dae56cb7279cd155da0617d4c57c4389872500390f53')
spec = json.loads(raw)
paths = [FREEZE]
for field,base in [('files',FOLDER),('external_files',ROOT)]:
    for name,row in spec[field].items():
        path = base/name; value = path.read_bytes()
        assert (len(value),hashlib.sha256(value).hexdigest()) == (row['bytes'],row['sha256']), name
        if field == 'files' or not name.startswith(('src/djai/','scripts/')):
            paths.append(path)
assert len(paths) == len(set(paths))
assert all(p.suffix.lower() in {'.json','.py','.txt','.md','.jams'} for p in paths)
parents = sorted({'/workspaces/djai-engine/'+p.relative_to(ROOT).parent.as_posix() for p in paths})
subprocess.run(['gh','codespace','ssh','-c',CLOUD,'--','mkdir -p '+' '.join(parents)],check=True)

def copy(path):
    relative = path.relative_to(ROOT).as_posix()
    completed = subprocess.run(['gh','codespace','cp','-c',CLOUD,'--','-O','-T',
        str(path),'remote:/workspaces/djai-engine/'+relative])
    return {'path':relative,'exit_code':completed.returncode}

with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
    copied = list(pool.map(copy,paths))
result = {'scope':'B03143 frozen source/metadata only; no audio/model/environment copied',
          'copies':copied,'copy_count':len(copied),'all_actual_exit_zero':all(r['exit_code']==0 for r in copied)}
with (FOLDER/'B03-TRANSFER-RECEIPT.json').open('x',encoding='utf-8',newline='\n') as handle:
    json.dump(result,handle,indent=2);handle.write('\n')
print(json.dumps(result))
if not result['all_actual_exit_zero']:
    raise SystemExit(1)
