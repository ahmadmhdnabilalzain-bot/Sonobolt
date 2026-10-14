"""Stage only the explicitly owned repair, archives and verified metadata."""
import hashlib
import json
from pathlib import Path
import subprocess

root = Path(__file__).resolve().parents[1]
paths = ['src/djai/automatic_analysis.py','src/djai/jobs.py',
         'tests/test_optional_budget_allocation.py','docs/ACTIVE-CHECKPOINT.md',
         'docs/PROGRESS.md','docs/REPOSITORY-TRANSFER.md','evidence/cloud/2026-10-07/README.md',
         'evidence/cloud/2026-10-07/RECEIPTS.json',
         'development/OPTIONAL-BUDGET-AFFECTED-PINS.json']
folders = ['development/optional-budget-allocation-candidate']
pilot = root/'development/jam-alt-budget-pilot-candidate'
if pilot.exists():
    assert (pilot/'FAMILY-VERIFIED-RELEASE.json').is_file(), 'Pilot release is not ready.'
    rows = json.loads((pilot/'FAMILY-VERIFIED-RELEASE.json').read_bytes())['files']
    for name, row in rows.items():
        raw = (pilot/name).read_bytes()
        assert (len(raw), hashlib.sha256(raw).hexdigest()) == (row['bytes'], row['sha256']), name
    folders.append(pilot.relative_to(root).as_posix())
for name in folders:
    for path in sorted((root/name).rglob('*')):
        if path.is_dir():
            continue
        assert not path.is_symlink() and path.suffix in {'.py','.json','.md','.txt'}, str(path)
        paths.append(path.relative_to(root).as_posix())
receipts = json.loads((root/'evidence/cloud/2026-10-07/RECEIPTS.json').read_bytes())['files']
for row in receipts:
    name = row['tracked_path']
    raw = (root/name).read_bytes()
    assert (len(raw), hashlib.sha256(raw).hexdigest()) == (row['bytes'],row['sha256']), name
    if name.startswith('evidence/cloud/2026-10-08/post6920b30/'):
        assert Path(name).suffix in {'.json','.xml','.txt','.log'}, name
        paths.append(name)
assert len(paths) == len(set(paths))
for name in paths:
    assert (root/name).is_file()
force = [name for name in paths if name.startswith('evidence/cloud/2026-10-08/post6920b30/ci/') and '/verification/' in name]
assert len(force) == 5, force
ordinary = [name for name in paths if name not in force]
for offset in range(0,len(ordinary),40):
    subprocess.run(['git','add','--',*ordinary[offset:offset+40]],cwd=root,check=True)
subprocess.run(['git','add','-f','--',*force],cwd=root,check=True)
print(json.dumps({'explicit_staged':len(paths),'receipts_checked':len(receipts),'force_metadata_paths':force}))
