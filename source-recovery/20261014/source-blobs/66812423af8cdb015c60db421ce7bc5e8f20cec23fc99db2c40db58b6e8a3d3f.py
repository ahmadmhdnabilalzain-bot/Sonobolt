"""Stage only the new owned family, registered metadata and three root docs."""
import json
from pathlib import Path
import subprocess
ROOT=Path(__file__).resolve().parents[1]
def git(*args): return subprocess.check_output(['git',*args],cwd=ROOT)
assert git('rev-parse','HEAD').decode().strip() == 'a63c4a9ef0c7097d9e36e31fc131e621c2c1550f'
assert not git('diff','--cached','--name-only')
family=ROOT/'development/jam-alt-local-pulse-pilot-candidate'
files=sorted(p.relative_to(ROOT).as_posix() for p in family.rglob('*') if p.is_file())
assert len(files)==28
registry=json.loads((ROOT/'evidence/cloud/2026-10-07/RECEIPTS.json').read_bytes())
published=json.loads(git('show','HEAD:evidence/cloud/2026-10-07/RECEIPTS.json'))
assert len(published['files'])==1063 and len(registry['files'])==1091
assert registry['files'][:1063]==published['files']
new=[r['tracked_path'] for r in registry['files'][1063:]]
assert len(new)==28 and len(set(new))==28 and all(p.startswith('evidence/cloud/2026-10-08/posta63c4a9/') for p in new)
owned=files+new+['evidence/cloud/2026-10-07/RECEIPTS.json','evidence/cloud/2026-10-07/README.md','docs/PROGRESS.md','docs/ACTIVE-CHECKPOINT.md']
ignored=[p for p in owned if subprocess.run(['git','check-ignore','-q','--',p],cwd=ROOT).returncode==0]
expected={f'evidence/cloud/2026-10-08/posta63c4a9/ci/{platform}/verification/{name}'
          for platform,names in [('ubuntu-24.04',['base-tests.xml','runtime.json']),('windows-2022',['base-tests.xml','runtime.json','ffmpeg-acquisition.json'])]
          for name in names}
assert set(ignored)==expected
subprocess.run(['git','add','--']+[p for p in owned if p not in ignored],cwd=ROOT,check=True)
subprocess.run(['git','add','-f','--']+ignored,cwd=ROOT,check=True)
staged=git('diff','--cached','--name-only','-z').decode().split('\0')
assert set(filter(None,staged))==set(owned)
print(json.dumps({'owned_files':len(owned),'family':28,'registered_metadata':28,'forced_literal_ci_files':len(ignored)}))
