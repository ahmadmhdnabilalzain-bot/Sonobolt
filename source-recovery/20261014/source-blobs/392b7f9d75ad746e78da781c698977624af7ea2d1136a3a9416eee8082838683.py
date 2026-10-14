"""One-use explicit staging of the verified integrated word release."""
import hashlib,json,subprocess
from pathlib import Path
root=Path.cwd()
assert root==Path(r'C:\Users\Opera\Projects\DJAI')
def git(*args): return subprocess.check_output(['git',*args],cwd=root)
assert git('diff','--cached','--name-only')==b''
assert git('rev-parse','HEAD').decode().strip()=='4466c31ff696fbfc634ef42e448b23cbddb3d36b'
registry_name='evidence/cloud/2026-10-07/RECEIPTS.json'
registry=json.loads((root/registry_name).read_bytes())
published=json.loads(git('show','HEAD:'+registry_name))
assert len(published['files'])==1162 and len(registry['files'])==1198
assert registry['files'][:1162]==published['files']
selected={'docs/ACTIVE-CHECKPOINT.md','docs/PROGRESS.md','docs/PRODUCT-ACCEPTANCE.md',registry_name,
    'src/djai/cut_boundaries.py','src/djai/set_planner.py','src/djai/word_execution.py','src/djai/mix_job.py',
    'tests/test_mix_job.py','tests/test_mix_automatic_job.py','tests/test_mix_job_integrity.py','tests/test_mix_performance_contract.py',
    'tests/test_accepted_word_projection.py','tests/test_observed_word_planner.py','tests/test_observed_word_unknown_coverage.py',
    'tests/fixtures/observed-word/FIXTURE-REFERENCE.json','tests/fixtures/observed-word/original-set_planner.py.txt'}
families={'retained-word-decision-comparison':24,'observed-word-production-regression-preparation':8,
    'observed-word-production-integration':2,'observed-word-fixture-compatibility':10,'public-twenty-word-production-candidate':11}
for name,count in families.items():
    base=root/'development'/name
    files={p.relative_to(root).as_posix() for p in base.rglob('*') if p.is_file()}
    assert len(files)==count and all(Path(p).suffix in {'.py','.txt','.json','.md'} for p in files)
    selected.update(files)
for row in registry['files'][1162:]:
    path=root/row['tracked_path']; raw=path.read_bytes()
    assert path.is_relative_to(root/'evidence/cloud/2026-10-08/post4466c31')
    assert (len(raw),hashlib.sha256(raw).hexdigest())==(row['bytes'],row['sha256'])
    selected.add(row['tracked_path'])
assert len(selected)==108
git('add','--',*sorted(selected))
assert set(git('diff','--cached','--name-only','-z').decode().strip('\0').split('\0'))==selected
print(json.dumps({'explicit_staged_files':108,'development_files':55,'new_receipt_rows':36,'production_source_files':4,'test_and_fixture_files':9,'paired_candidate_excluded':True}))
