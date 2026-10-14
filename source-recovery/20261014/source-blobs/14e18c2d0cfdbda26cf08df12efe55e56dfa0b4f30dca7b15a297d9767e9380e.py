"""One-use exact staging of cleanup, CI, initial RED and required priority scope."""
import hashlib,json,subprocess
from pathlib import Path
root=Path.cwd()
def git(*args): return subprocess.check_output(['git',*args],cwd=root)
assert git('diff','--cached','--name-only')==b''
assert git('rev-parse','HEAD').decode().strip()=='04e30b04ed6ac9dd76db0c2f64ed79921ba8f725'
assert git('diff','--name-only','--','src')==b''
regpath='evidence/cloud/2026-10-07/RECEIPTS.json'
registry=json.loads((root/regpath).read_bytes()); published=json.loads(git('show','HEAD:'+regpath))
assert len(published['files'])==1198 and len(registry['files'])==1213 and registry['files'][:1198]==published['files']
selected={'PLAN.md','docs/ACTIVE-CHECKPOINT.md','docs/PROGRESS.md','docs/CAPABILITIES.md','docs/PRODUCT-ACCEPTANCE.md',regpath}
for name,count in (('paired-word-overlap-candidate',4),('paired-word-overlap-tests',6)):
    paths={p.relative_to(root).as_posix() for p in (root/'development'/name).rglob('*') if p.is_file()}
    assert len(paths)==count and all(Path(p).suffix in {'.py','.txt','.md','.json'} for p in paths)
    selected.update(paths)
for row in registry['files'][1198:]:
    path=root/row['tracked_path']; raw=path.read_bytes()
    assert path.is_relative_to(root/'evidence/cloud/2026-10-08/post04e30b0')
    assert (len(raw),hashlib.sha256(raw).hexdigest())==(row['bytes'],row['sha256'])
    selected.add(row['tracked_path'])
assert len(selected)==31
git('add','--',*sorted(selected))
assert set(git('diff','--cached','--name-only','-z').decode().strip('\0').split('\0'))==selected
print(json.dumps({'exact_staged_files':31,'new_receipts':15,'paired_initial_source_packet':10,'docs_and_registry':6,'private_repair_and_intro_work_excluded':True}))
