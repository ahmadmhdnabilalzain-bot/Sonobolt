"""Stage only exact metadata declared by the current committed receipt manifest."""
import hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def git(*args):return subprocess.check_output(['git',*args],cwd=ROOT)
commit='d6bd40df73700ace9a5b6f9b5a8a6617d9d4d73d'
if git('rev-parse','HEAD').decode().strip()!=commit:raise ValueError('Unexpected HEAD')
rows=json.loads(git('show',commit+':evidence/cloud/2026-10-07/RECEIPTS.json'))['files']
tracked=set(git('ls-tree','-r','--name-only','-z',commit).decode().split('\0'))
missing=[]
for row in rows:
    name=row['tracked_path']
    if name in tracked:continue
    path=ROOT/name
    if not path.is_relative_to(ROOT/'evidence/cloud/2026-10-07') or path.suffix not in {'.xml','.json','.txt','.log'}:
        raise ValueError('Unexpected metadata path')
    raw=path.read_bytes()
    if (len(raw),hashlib.sha256(raw).hexdigest())!=(row['bytes'],row['sha256']):raise ValueError('Receipt differs')
    missing.append(name)
if len(missing)!=27:raise ValueError('Expected exact27 untracked metadata receipts')
subprocess.run(['git','add','-f','--',*missing],cwd=ROOT,check=True)
print(json.dumps({'exact_metadata_staged':len(missing),'audio_or_models_staged':False}))
