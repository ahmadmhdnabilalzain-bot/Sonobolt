"""One-use explicit staging of three verified word families and thirty receipts."""
import hashlib
import json
from pathlib import Path
import subprocess

root = Path.cwd()
assert root == Path(r'C:\Users\Opera\Projects\DJAI')


def git(*args):
    return subprocess.run(['git',*args],cwd=root,check=True,capture_output=True).stdout


assert git('diff','--cached','--name-only') == b''
registry_path = 'evidence/cloud/2026-10-07/RECEIPTS.json'
registry = json.loads((root/registry_path).read_bytes())
published = json.loads(git('show','83eadaaed192b04f9d73393cad27852f6eb91d5f:'+registry_path))
assert len(published['files']) == 1125 and len(registry['files']) == 1155
assert registry['files'][:1125] == published['files']
selected = {'docs/ACTIVE-CHECKPOINT.md','docs/PROGRESS.md',registry_path}
families = [('accepted-word-projection-candidate',15),('observed-word-planner-candidate',32),
            ('observed-word-unknown-coverage-candidate',27)]
for folder,count in families:
    base = root/'development'/folder
    files = {p.relative_to(root).as_posix() for p in base.rglob('*') if p.is_file()}
    assert len(files) == count and all(Path(name).suffix in {'.json','.md','.txt','.py'} for name in files)
    selected.update(files)
new_rows = registry['files'][1125:]
assert len(new_rows) == 30
for row in new_rows:
    path = root/row['tracked_path']
    raw = path.read_bytes()
    assert (len(raw),hashlib.sha256(raw).hexdigest()) == (row['bytes'],row['sha256'])
    assert path.is_relative_to(root/'evidence/cloud/2026-10-08/post83eadaa')
    selected.add(row['tracked_path'])
assert len(selected) == 107
git('add','--',*sorted(selected))
staged = set(git('diff','--cached','--name-only','-z').decode().strip('\0').split('\0'))
assert staged == selected
print(json.dumps({'explicit_owned_staged':len(selected),'verified_family_files':74,
                  'new_receipt_records':30,'other_unpublished_proposal_excluded':True}))
