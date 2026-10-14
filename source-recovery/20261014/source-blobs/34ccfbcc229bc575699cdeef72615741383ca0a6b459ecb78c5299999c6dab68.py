"""Stage explicit registered terminal and completed cleanup metadata only."""
import json
from pathlib import Path
import subprocess
ROOT=Path(__file__).resolve().parents[1]
def git(*args):return subprocess.check_output(['git',*args],cwd=ROOT)
assert git('rev-parse','HEAD').decode().strip()=='f05890cffb55c1850bc6d6029793d196257a92d5'
assert not git('diff','--cached','--name-only')
reg=json.loads((ROOT/'evidence/cloud/2026-10-07/RECEIPTS.json').read_bytes())
old=json.loads(git('show','HEAD:evidence/cloud/2026-10-07/RECEIPTS.json'))
assert len(old['files'])==1091 and len(reg['files'])==1108 and reg['files'][:1091]==old['files']
receipts=[r['tracked_path'] for r in reg['files'][1091:]]
assert len(receipts)==17 and all(p.startswith('evidence/cloud/2026-10-08/postf05890c/') for p in receipts)
cleanup=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'evidence/cleanup/postf05890c').iterdir() if p.is_file())
assert len(cleanup)==14
owned=receipts+cleanup+['docs/ACTIVE-CHECKPOINT.md','docs/PROGRESS.md','docs/REPOSITORY-TRANSFER.md','evidence/cloud/2026-10-07/README.md','evidence/cloud/2026-10-07/RECEIPTS.json']
assert len(owned)==len(set(owned))==36
ignored=[p for p in owned if subprocess.run(['git','check-ignore','-q','--',p],cwd=ROOT).returncode==0]
expected={f'evidence/cloud/2026-10-08/postf05890c/ci/{platform}/verification/{name}'
    for platform,names in [('ubuntu-24.04',['base-tests.xml','runtime.json']),('windows-2022',['base-tests.xml','runtime.json','ffmpeg-acquisition.json'])]
    for name in names}
assert set(ignored)==expected
subprocess.run(['git','add','--']+[p for p in owned if p not in ignored],cwd=ROOT,check=True)
subprocess.run(['git','add','-f','--']+ignored,cwd=ROOT,check=True)
assert set(filter(None,git('diff','--cached','--name-only','-z').decode().split('\0')))==set(owned)
print(json.dumps({'owned':36,'terminal_receipts':17,'cleanup_files':14,'root_docs':5,'forced_ci_paths':5,'new_staged_candidate_excluded':True}))
